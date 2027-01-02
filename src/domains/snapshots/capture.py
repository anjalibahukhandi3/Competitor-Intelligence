"""Reads the watched pages of a website and compares them with the last check."""

from __future__ import annotations

import asyncio
import hashlib
import uuid
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from urllib.parse import urlsplit

import structlog

from src.ai.clients.firecrawl import FirecrawlClient
from src.ai.exceptions import (
    AIConfigurationException,
    CrawlerUnavailableException,
    FirecrawlException,
    PageBlockedException,
    PageNotFoundException,
)
from src.core.public_address import ensure_public_address
from src.domains.competitors.repositories import CompetitorRepository
from src.domains.competitors.watching import ProblemReason
from src.domains.snapshots.models import CompetitorSnapshot
from src.domains.snapshots.pages import CapturedPage, pages_of, store_pages
from src.domains.snapshots.repositories import SnapshotRepository
from src.domains.snapshots.schemas import SnapshotPage, SnapshotResponse

logger = structlog.get_logger(__name__)


@dataclass(frozen=True)
class SnapshotCapture:
    """Result of one crawl, before anything is saved.

    ``previous`` is the snapshot to compare with; None makes this a new baseline.
    ``picture_urls`` holds the temporary address of each page's picture, by page URL.
    """

    snapshot: CompetitorSnapshot
    previous: CompetitorSnapshot | None
    is_new: bool
    picture_urls: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class PageRead:
    """What came back for one page.

    ``content`` is "" when the page is gone and None when it could not be read.
    ``problem`` says why there is no content.
    """

    content: str | None = None
    picture_url: str | None = None
    problem: ProblemReason | None = None


#: Pages read at the same time. Small Firecrawl plans reject more.
PARALLEL_READS = 2


class SnapshotService:
    """Crawls competitor websites and captures content snapshots.

    Duplicate prevention: if the SHA256 of all page contents matches the latest
    snapshot of the same website, there is nothing new to save.
    """

    def __init__(
        self,
        snapshot_repository: SnapshotRepository,
        competitor_repository: CompetitorRepository,
        firecrawl_client: FirecrawlClient | None = None,
    ) -> None:
        self.snapshot_repo = snapshot_repository
        self.competitor_repo = competitor_repository
        self.firecrawl = firecrawl_client or FirecrawlClient()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def capture_snapshot(self, competitor_id: str) -> SnapshotCapture:
        """Crawls a competitor's website and compares it with the latest snapshot.

        Only which pages could be read is written here, also when the check
        fails. The caller saves a new snapshot together with the changes found
        in it (``SnapshotRepository.create_with_events``).

        Raises
        ------
        ValueError
            When the competitor does not exist or its URL cannot be monitored.
        FirecrawlException
            When none of the pages has any content to record.
        """
        log = logger.bind(competitor_id=competitor_id)

        competitor = await self.competitor_repo.get_by_id(competitor_id)
        if not competitor:
            raise ValueError(f"Competitor not found: {competitor_id!r}")

        website = competitor.website.rstrip("/")
        chosen = competitor.pages_to_watch
        try:
            await ensure_public_address(website)
        except ValueError:
            await self._record(competitor_id, {page["url"]: "address" for page in chosen})
            raise
        log.info("Taking snapshot", website=website)

        slots = asyncio.Semaphore(PARALLEL_READS)

        async def read(url: str) -> PageRead:
            async with slots:
                return await self._read_page(url, website)

        try:
            results = await asyncio.gather(*(read(page["url"]) for page in chosen))
        except AIConfigurationException:
            await self._record(competitor_id, {page["url"]: "service" for page in chosen})
            raise
        pages = [
            CapturedPage(**page, content=result.content)
            for page, result in zip(chosen, results, strict=True)
        ]
        picture_urls = {
            page["url"]: result.picture_url
            for page, result in zip(chosen, results, strict=True)
            if result.picture_url
        }
        any_page_read = any(page.content for page in pages)
        await self._record(
            competitor_id,
            {
                page["url"]: result.problem
                for page, result in zip(chosen, results, strict=True)
                if result.problem
            },
            any_page_read,
        )
        if not any_page_read:
            raise FirecrawlException("All competitor page crawls failed; no snapshot was recorded")

        previous = await self.snapshot_repo.get_latest_by_competitor(competitor_id)
        if previous and previous.source_url != website:
            # Also true for snapshots without an address: those were read with
            # older crawl settings, so comparing them would show false changes.
            log.info("Latest snapshot is not comparable — starting a new baseline")
            previous = None

        # A page that could not be read keeps its last known content, so it is
        # compared the next time it loads instead of being reported as removed.
        if previous:
            known = {page.url: page.content for page in pages_of(previous)}
            pages = [
                replace(page, content=known.get(page.url)) if page.content is None else page
                for page in pages
            ]
        content_hash = self._hash(pages)

        # Only the latest snapshot counts: a page that goes back to an older
        # version has changed too.
        if previous and previous.content_hash == content_hash:
            log.info("Snapshot skipped — content unchanged", content_hash=content_hash[:12])
            return SnapshotCapture(previous, previous, is_new=False, picture_urls=picture_urls)

        snapshot = CompetitorSnapshot(
            id=str(uuid.uuid4()),
            competitor_id=competitor_id,
            source_url=website,
            content_hash=content_hash,
        )
        store_pages(snapshot, pages)
        return SnapshotCapture(snapshot, previous, is_new=True, picture_urls=picture_urls)

    @staticmethod
    def _hash(pages: list[CapturedPage]) -> str:
        """Hashes the page texts. Homepage and pricing come first, as they always have."""
        text = {page.kind: page.content or "" for page in pages}
        raw = text.get("homepage", "") + text.get("pricing", "")
        for page in pages:
            if page.kind not in ("homepage", "pricing"):
                raw += f"\n{page.url}\n{page.content or ''}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    async def _record(
        self, competitor_id: str, problems: dict[str, ProblemReason], any_page_read: bool = False
    ) -> None:
        await self.competitor_repo.record_reading(
            competitor_id, problems, any_page_read, datetime.now(timezone.utc)
        )

    async def _read_page(self, url: str, website: str) -> PageRead:
        """Reads one page. A failure is part of the answer, so the other pages still count."""
        log = logger.bind(page_url=url)
        try:
            if urlsplit(url).netloc != urlsplit(website).netloc:
                await ensure_public_address(url)
            result = await self.firecrawl.scrape(url, screenshot=True)
        except AIConfigurationException:
            raise
        except PageNotFoundException:
            log.info("Page does not exist")
            return PageRead("", problem="missing")
        except Exception as exc:
            problem = self._reason(exc)
            log.warning("Page crawl failed", reason=problem, error=str(exc))
            return PageRead(problem=problem)

        markdown = result.get("markdown") or ""
        if not markdown.strip():
            log.warning("Page crawl returned no content")
            return PageRead(problem="unreadable")
        return PageRead(markdown, result.get("screenshot"))

    @staticmethod
    def _reason(exc: Exception) -> ProblemReason:
        if isinstance(exc, PageBlockedException):
            return "blocked"
        if isinstance(exc, CrawlerUnavailableException):
            return "service"
        # ensure_public_address() raises it for an address that leads nowhere.
        return "address" if isinstance(exc, ValueError) else "unreadable"

    async def get_snapshot(self, snapshot_id: str, user_id: str) -> SnapshotResponse:
        """Returns a snapshot only when its competitor belongs to the user."""
        snapshot = await self.snapshot_repo.get_by_id(snapshot_id)
        if not snapshot:
            raise ValueError(f"Snapshot not found: {snapshot_id!r}")
        competitor = await self.competitor_repo.get_by_id(snapshot.competitor_id)
        if not competitor or competitor.user_id != user_id:
            raise ValueError(f"Snapshot not found: {snapshot_id!r}")
        response = SnapshotResponse.model_validate(snapshot)
        response.pages = [
            SnapshotPage(label=page.label, url=page.url, content=page.content)
            for page in pages_of(snapshot)
        ]
        return response
