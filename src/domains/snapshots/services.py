"""Snapshots domain — business logic services.

This module contains three service classes:
  - SnapshotService:  Crawls competitor websites, hashes content, captures snapshots.
  - ChangeDetector:   Diffs consecutive snapshots, uses Gemini to categorize changes.
  - TimelineService:  Collates snapshots, changes, and reports into a unified timeline.

Architecture rules
------------------
- No FastAPI imports. No HTTP exceptions. Raise ValueError only.
- DB access only via injected repositories (Clean Architecture / DI).
- All async — compatible with SQLAlchemy 2.0 AsyncSession.
"""

from __future__ import annotations

import asyncio
import hashlib
import ipaddress
import socket
import uuid
from dataclasses import dataclass, field, replace
from pathlib import Path
from urllib.parse import urlsplit

import structlog

from src.ai.clients.firecrawl import FirecrawlClient
from src.ai.clients.gemini import GeminiClient
from src.ai.exceptions import AIConfigurationException, FirecrawlException, PageNotFoundException
from src.domains.competitors.repositories import CompetitorRepository
from src.domains.reports.repositories import ReportRepository
from src.domains.snapshots import pictures
from src.domains.snapshots.models import ChangeEvent, CompetitorSnapshot
from src.domains.snapshots.pages import CapturedPage, pages_of, store_pages
from src.domains.snapshots.repositories import ChangeEventRepository, SnapshotRepository
from src.domains.snapshots.schemas import (
    ComparedPage,
    DetectedChangeAnalysis,
    MonitoringRunResult,
    PictureReference,
    SnapshotComparison,
    SnapshotPage,
    SnapshotResponse,
    TimelineItemResponse,
    TimelineResponse,
)

logger = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# SnapshotService
# ---------------------------------------------------------------------------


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

        Nothing is written: the caller saves a new snapshot together with the
        changes found in it (``SnapshotRepository.create_with_events``).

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
        await self._validate_public_target(website)
        log.info("Taking snapshot", website=website)

        slots = asyncio.Semaphore(PARALLEL_READS)

        async def read(url: str) -> tuple[str | None, str | None]:
            async with slots:
                return await self._read_page(url, website)

        chosen = competitor.pages_to_watch
        results = await asyncio.gather(*(read(page["url"]) for page in chosen))
        pages = [
            CapturedPage(**page, content=text)
            for page, (text, _) in zip(chosen, results, strict=True)
        ]
        picture_urls = {
            page["url"]: picture
            for page, (_, picture) in zip(chosen, results, strict=True)
            if picture
        }
        if not any(page.content for page in pages):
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

    async def _read_page(self, url: str, website: str) -> tuple[str | None, str | None]:
        """Returns a page's markdown and the address of its picture.

        The markdown is "" when the page is gone and None when it could not be read.
        """
        log = logger.bind(page_url=url)
        try:
            if urlsplit(url).netloc != urlsplit(website).netloc:
                await self._validate_public_target(url)
            result = await self.firecrawl.scrape(url, screenshot=True)
        except AIConfigurationException:
            raise
        except PageNotFoundException:
            log.info("Page does not exist")
            return "", None
        except Exception as exc:
            log.warning("Page crawl failed", error=str(exc))
            return None, None

        markdown = result.get("markdown") or ""
        if not markdown.strip():
            log.warning("Page crawl returned no content")
            return None, None
        return markdown, result.get("screenshot")

    @staticmethod
    async def _validate_public_target(url: str) -> None:
        """Rejects non-public destinations before sending a URL to the crawler."""
        parsed = urlsplit(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("Competitor URL must use http or https and include a hostname")
        if parsed.username or parsed.password:
            raise ValueError("Competitor URL must not contain credentials")

        hostname = parsed.hostname.rstrip(".").lower()
        if hostname in {"localhost", "localhost.localdomain"} or hostname.endswith(".localhost") or hostname.endswith(".local"):
            raise ValueError("Local network targets cannot be monitored")
        try:
            addresses = await asyncio.to_thread(
                lambda: {
                    item[4][0]
                    for item in socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
                }
            )
        except OSError as exc:
            raise ValueError("Competitor hostname could not be resolved") from exc
        if not addresses or any(not ipaddress.ip_address(address).is_global for address in addresses):
            raise ValueError("Competitor URL must resolve only to public IP addresses")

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


# ---------------------------------------------------------------------------
# ChangeDetector
# ---------------------------------------------------------------------------


#: Characters of changed text sent to the AI for one check.
DIFF_PROMPT_LIMIT = 8000


class ChangeDetector:
    """Diffs two consecutive competitor snapshots and describes what changed.

    Uses a simple line-diff to find added/removed content, then invokes
    GeminiClient to classify changes and assess business impact.

    Change categories: Pricing | Features | Homepage | Hiring | Marketing |
                       Product | Documentation
    """

    def __init__(self, gemini_client: GeminiClient | None = None) -> None:
        self.gemini = gemini_client or GeminiClient()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def detect_changes(
        self,
        competitor_id: str,
        previous_snapshot: CompetitorSnapshot,
        new_snapshot: CompetitorSnapshot,
    ) -> list[ChangeEvent]:
        """Diffs the two snapshots and returns the change events, not yet saved.

        If Gemini cannot classify the diff, one event per changed page is
        returned with the raw text, so a change is never lost.
        """
        log = logger.bind(
            competitor_id=competitor_id,
            prev_id=previous_snapshot.id,
            new_id=new_snapshot.id,
        )

        known = {page.url: page.content for page in pages_of(previous_snapshot)}
        diffs: list[tuple[CapturedPage, list[str], list[str]]] = []
        for page in pages_of(new_snapshot):
            old = known.get(page.url)
            # None means the page has never been read, so there is nothing to compare.
            if old is None or page.content is None:
                continue
            added, removed = self._diff_lines(old, page.content)
            if added or removed:
                diffs.append((page, added, removed))

        if not diffs:
            log.info("No textual diff detected between snapshots")
            return []

        analysis = await self._classify_with_gemini(
            competitor_id=competitor_id,
            # Every page gets an equal share, so a long one cannot push out the rest.
            diff_text="\n\n".join(
                self._format_diff(page.label, added, removed)[: DIFF_PROMPT_LIMIT // len(diffs)]
                for page, added, removed in diffs
            ),
        )
        if analysis is None:
            log.warning("Recording changes without an AI summary", pages=[page.url for page, _, _ in diffs])
            return [
                self._make_event(
                    new_snapshot,
                    category=page.category,
                    summary=f"The page “{page.label}” changed. No AI summary was available.",
                    added_content=self._excerpt(added),
                    removed_content=self._excerpt(removed),
                    impact_score="Medium",
                )
                for page, added, removed in diffs
            ]

        log.info(
            "Changes classified",
            categories=analysis.categories,
            impact=analysis.impact_score,
        )
        return [
            self._make_event(
                new_snapshot,
                category=category,
                summary=analysis.summary,
                added_content=analysis.added_highlights,
                removed_content=analysis.removed_highlights,
                impact_score=analysis.impact_score,
            )
            for category in analysis.categories
        ]

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _make_event(snapshot: CompetitorSnapshot, **fields: str | None) -> ChangeEvent:
        return ChangeEvent(
            id=str(uuid.uuid4()),
            competitor_id=snapshot.competitor_id,
            snapshot_id=snapshot.id,
            **fields,
        )

    @staticmethod
    def _excerpt(lines: list[str], limit: int = 20) -> str | None:
        """Joins the first lines of a diff for display, noting how many were left out."""
        if not lines:
            return None
        shown = lines[:limit]
        if len(lines) > limit:
            shown.append(f"… and {len(lines) - limit} more lines")
        return "\n".join(shown)

    @staticmethod
    def _diff_lines(old: str, new: str) -> tuple[list[str], list[str]]:
        """Returns the non-blank lines that were added and removed."""
        old_lines = set(old.splitlines())
        new_lines = set(new.splitlines())
        added = [line for line in new.splitlines() if line not in old_lines and line.strip()]
        removed = [line for line in old.splitlines() if line not in new_lines and line.strip()]
        return added, removed

    @staticmethod
    def _format_diff(label: str, added: list[str], removed: list[str]) -> str:
        """Returns a compact diff for the prompt; unchanged lines are left out."""
        parts = [f"=== {label.upper()} CHANGES ==="]
        if added:
            parts.append("ADDED:")
            parts.extend(f"+ {line}" for line in added[:100])
        if removed:
            parts.append("REMOVED:")
            parts.extend(f"- {line}" for line in removed[:100])
        return "\n".join(parts)

    async def _classify_with_gemini(
        self,
        competitor_id: str,
        diff_text: str,
    ) -> DetectedChangeAnalysis | None:
        """Sends the diff to Gemini and parses the structured classification."""
        prompt = (
            f"A competitor's website has changed. Analyze the diff below and classify what changed.\n\n"
            f"Diff:\n{diff_text}\n\n"
            f"Identify: change categories, a concise human-readable summary, key additions, "
            f"key removals, and business impact level."
        )
        system_prompt = (
            "You are a competitive intelligence analyst. "
            "Examine website content diffs and classify what changed, summarize the business implications, "
            "and rate the impact on a competitor's strategic position."
        )
        try:
            return await self.gemini.extract_structured(
                prompt=prompt,
                schema_class=DetectedChangeAnalysis,
                system_prompt=system_prompt,
            )
        except Exception as exc:
            logger.warning("Gemini change classification failed", error=str(exc))
            return None


# ---------------------------------------------------------------------------
# PictureService
# ---------------------------------------------------------------------------


class PictureService:
    """Keeps a picture of every page and compares it with the one before."""

    def __init__(self, snapshot_repository: SnapshotRepository) -> None:
        self.snapshot_repo = snapshot_repository

    async def save_pictures(self, snapshot_id: str, picture_urls: dict[str, str]) -> None:
        """Downloads the pictures a snapshot does not have yet and marks what changed."""
        snapshot = await self.snapshot_repo.get_by_id(snapshot_id)
        if snapshot is None:
            return
        pages = pages_of(snapshot)
        if all(page.picture for page in pages):
            return
        earlier = await self.snapshot_repo.get_previous(snapshot)
        before = {page.url: page for page in pages_of(earlier)} if earlier else {}
        store_pages(
            snapshot,
            [
                await self._add_picture(
                    page, before.get(page.url), picture_urls.get(page.url),
                    snapshot.competitor_id, f"{snapshot_id}-{index}.webp",
                )
                for index, page in enumerate(pages)
            ],
        )
        await self.snapshot_repo.db.commit()

    @staticmethod
    async def _add_picture(
        page: CapturedPage, before: CapturedPage | None, url: str | None, competitor_id: str, name: str
    ) -> CapturedPage:
        if page.picture:
            return page
        unchanged = before is not None and before.content == page.content
        if url is None:
            # Not photographed this time. The last picture still shows this text.
            return replace(page, picture=before.picture) if before and unchanged else page
        try:
            data = await pictures.download_picture(url)
            await asyncio.to_thread(pictures.store_picture, data, competitor_id, name)
            areas = None
            if before and before.picture and not unchanged:
                areas = await asyncio.to_thread(
                    pictures.find_changed_areas,
                    pictures.picture_path(competitor_id, before.picture),
                    pictures.picture_path(competitor_id, name),
                )
        except Exception as exc:  # noqa: BLE001 - one bad picture must not cost the others
            logger.warning("Picture could not be saved", page_url=page.url, error=type(exc).__name__)
            return page
        return replace(page, picture=name, areas=areas)

    async def get_comparison(self, snapshot_id: str, user_id: str) -> SnapshotComparison:
        """Returns a check's pages next to the same pages one check earlier."""
        snapshot = await self._get_owned(snapshot_id, user_id)
        earlier = await self.snapshot_repo.get_previous(snapshot)
        before = {page.url: (i, page) for i, page in enumerate(pages_of(earlier))} if earlier else {}
        compared = []
        for index, page in enumerate(pages_of(snapshot)):
            old_index, old = before.get(page.url, (None, None))
            areas = page.areas or {}
            compared.append(
                ComparedPage(
                    label=page.label,
                    url=page.url,
                    changed=bool(old and old.content is not None and old.content != page.content),
                    before=PictureReference(snapshot_id=earlier.id, page=old_index)
                    if old and old.picture else None,
                    after=PictureReference(snapshot_id=snapshot.id, page=index) if page.picture else None,
                    before_areas=areas.get("before", []),
                    after_areas=areas.get("after", []),
                )
            )
        # Changed pages first; the order is otherwise the user's own.
        compared.sort(key=lambda page: not page.changed)
        return SnapshotComparison(
            snapshot_id=snapshot.id,
            taken_at=snapshot.created_at,
            compared_with=earlier.created_at if earlier else None,
            pages=compared,
        )

    async def get_picture_path(self, snapshot_id: str, page_index: int, user_id: str) -> Path:
        """Returns the file of one page's picture."""
        snapshot = await self._get_owned(snapshot_id, user_id)
        pages = pages_of(snapshot)
        name = pages[page_index].picture if page_index < len(pages) else None
        path = pictures.picture_path(snapshot.competitor_id, name) if name else None
        if path is None or not path.is_file():
            raise ValueError("Picture not found")
        return path

    async def _get_owned(self, snapshot_id: str, user_id: str) -> CompetitorSnapshot:
        snapshot = await self.snapshot_repo.get_by_id(snapshot_id)
        if snapshot is None or snapshot.competitor.user_id != user_id:
            raise ValueError("Snapshot not found")
        return snapshot


# ---------------------------------------------------------------------------
# TimelineService
# ---------------------------------------------------------------------------


class TimelineService:
    """Aggregates snapshots, change events, and reports into a unified timeline."""

    def __init__(
        self,
        snapshot_repository: SnapshotRepository,
        change_event_repository: ChangeEventRepository,
        report_repository: ReportRepository,
        competitor_repository: CompetitorRepository,
    ) -> None:
        self.snapshot_repo = snapshot_repository
        self.event_repo = change_event_repository
        self.report_repo = report_repository
        self.competitor_repo = competitor_repository

    async def get_timeline(
        self, competitor_id: str, user_id: str, limit: int = 50
    ) -> TimelineResponse:
        """Returns a unified chronological timeline for a competitor.

        Raises
        ------
        ValueError
            If the competitor does not exist or does not belong to the user.
        """
        competitor = await self.competitor_repo.get_by_id(competitor_id)
        if not competitor:
            raise ValueError("Competitor not found")
        if competitor.user_id != user_id:
            raise ValueError("Access denied")

        items: list[TimelineItemResponse] = []

        # Snapshots
        snapshots = await self.snapshot_repo.get_by_competitor(competitor_id, limit=limit)
        for s in snapshots:
            items.append(
                TimelineItemResponse(
                    event_type="snapshot",
                    event_id=s.id,
                    competitor_id=competitor_id,
                    title="Website Snapshot Taken",
                    description=f"Content hash: {s.content_hash[:12]}…",
                    created_at=s.created_at,
                )
            )

        # Change events
        events = await self.event_repo.get_by_competitor(competitor_id, limit=limit)
        for e in events:
            items.append(
                TimelineItemResponse(
                    event_type="change",
                    event_id=e.id,
                    competitor_id=competitor_id,
                    title=f"{e.category} Change Detected",
                    description=e.summary,
                    category=e.category,
                    impact_score=e.impact_score,
                    created_at=e.created_at,
                )
            )

        # Reports
        reports = await self.report_repo.get_by_competitor(competitor_id)
        for r in reports:
            items.append(
                TimelineItemResponse(
                    event_type="report",
                    event_id=r.id,
                    competitor_id=competitor_id,
                    title="AI Intelligence Report Generated",
                    description=f"Status: {r.status}",
                    created_at=r.created_at,
                )
            )

        # Sort by timestamp descending, take `limit` most recent
        # A change and its snapshot share a timestamp; the change is listed above it.
        items.sort(key=lambda x: (x.created_at, x.event_type == "change"), reverse=True)
        items = items[:limit]

        return TimelineResponse(
            competitor_id=competitor_id,
            items=items,
            total=len(items),
        )

# ---------------------------------------------------------------------------
# MonitoringService  (coordinates bulk runs, called by Celery task & API)
# ---------------------------------------------------------------------------


class MonitoringService:
    """Coordinates bulk monitoring runs across multiple active competitors."""

    def __init__(
        self,
        snapshot_repository: SnapshotRepository,
        change_event_repository: ChangeEventRepository,
        report_repository: ReportRepository,
        competitor_repository: CompetitorRepository,
        firecrawl_client: FirecrawlClient | None = None,
        gemini_client: GeminiClient | None = None,
    ) -> None:
        self.snapshot_repo = snapshot_repository
        self.event_repo = change_event_repository
        self.report_repo = report_repository
        self.competitor_repo = competitor_repository
        self.firecrawl = firecrawl_client or FirecrawlClient()
        self.gemini = gemini_client or GeminiClient()

    async def run_monitoring(
        self, user_id: str, competitor_ids: list[str] | None = None
    ) -> MonitoringRunResult:
        """Enqueues monitoring tasks for the given competitor IDs.

        If competitor_ids is None or empty, targets all active competitors owned by the user.
        Returns a result summary immediately — actual monitoring runs as background task.
        """
        if not competitor_ids:
            competitors = await self.competitor_repo.get_active_by_user(user_id)
            competitor_ids = [c.id for c in competitors]
        else:
            owned = {c.id for c in await self.competitor_repo.get_by_user(user_id)}
            if any(competitor_id not in owned for competitor_id in competitor_ids):
                raise ValueError("Competitor not found")

        if not competitor_ids:
            return MonitoringRunResult(
                enqueued=0,
                competitor_ids=[],
                message="No active competitors found to monitor",
            )

        # Enqueue one Celery task per competitor (fire-and-forget)
        from src.jobs.queue import enqueue, ensure_queue_available  # noqa: PLC0415
        from src.jobs.tasks import run_competitor_monitoring_task  # noqa: PLC0415
        await ensure_queue_available()
        for cid in competitor_ids:
            await enqueue(run_competitor_monitoring_task, cid)

        logger.info("Monitoring tasks enqueued", count=len(competitor_ids))
        return MonitoringRunResult(
            enqueued=len(competitor_ids),
            competitor_ids=competitor_ids,
            message=f"Monitoring enqueued for {len(competitor_ids)} competitor(s)",
        )
