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
from dataclasses import dataclass
from urllib.parse import urlsplit

import structlog

from src.ai.clients.firecrawl import FirecrawlClient
from src.ai.clients.gemini import GeminiClient
from src.ai.exceptions import AIConfigurationException, FirecrawlException, PageNotFoundException
from src.domains.competitors.repositories import CompetitorRepository
from src.domains.reports.repositories import ReportRepository
from src.domains.snapshots.models import ChangeEvent, CompetitorSnapshot
from src.domains.snapshots.repositories import ChangeEventRepository, SnapshotRepository
from src.domains.snapshots.schemas import (
    ChangeCategory,
    DetectedChangeAnalysis,
    MonitoringRunResult,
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
    """

    snapshot: CompetitorSnapshot
    previous: CompetitorSnapshot | None
    is_new: bool


class SnapshotService:
    """Crawls competitor websites and captures content snapshots.

    Duplicate prevention: if the SHA256 of (homepage_content + pricing_content)
    matches the latest snapshot of the same website, there is nothing new to save.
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
            When neither page has any content to record.
        """
        log = logger.bind(competitor_id=competitor_id)

        competitor = await self.competitor_repo.get_by_id(competitor_id)
        if not competitor:
            raise ValueError(f"Competitor not found: {competitor_id!r}")

        website = competitor.website.rstrip("/")
        await self._validate_public_target(website)
        log.info("Taking snapshot", website=website)

        homepage_md = await self._read_page(website)
        pricing_md = await self._read_page(f"{website}/pricing")
        if not homepage_md and not pricing_md:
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
            if homepage_md is None:
                homepage_md = previous.homepage_content
            if pricing_md is None:
                pricing_md = previous.pricing_content

        raw = ((homepage_md or "") + (pricing_md or "")).encode("utf-8")
        content_hash = hashlib.sha256(raw).hexdigest()

        # Only the latest snapshot counts: a page that goes back to an older
        # version has changed too.
        if previous and previous.content_hash == content_hash:
            log.info("Snapshot skipped — content unchanged", content_hash=content_hash[:12])
            return SnapshotCapture(snapshot=previous, previous=previous, is_new=False)

        snapshot = CompetitorSnapshot(
            id=str(uuid.uuid4()),
            competitor_id=competitor_id,
            source_url=website,
            content_hash=content_hash,
            homepage_content=homepage_md,
            pricing_content=pricing_md,
        )
        return SnapshotCapture(snapshot=snapshot, previous=previous, is_new=True)

    async def _read_page(self, url: str) -> str | None:
        """Returns a page's markdown, "" when it is gone, or None when it could not be read."""
        log = logger.bind(page_url=url)
        try:
            result = await self.firecrawl.scrape(url)
        except AIConfigurationException:
            raise
        except PageNotFoundException:
            log.info("Page does not exist")
            return ""
        except Exception as exc:
            log.warning("Page crawl failed", error=str(exc))
            return None

        markdown = result.get("markdown") or ""
        if not markdown.strip():
            log.warning("Page crawl returned no content")
            return None
        return markdown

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
        return SnapshotResponse.model_validate(snapshot)


# ---------------------------------------------------------------------------
# ChangeDetector
# ---------------------------------------------------------------------------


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

        diffs: dict[ChangeCategory, tuple[list[str], list[str]]] = {}
        for category, old, new in (
            ("Homepage", previous_snapshot.homepage_content, new_snapshot.homepage_content),
            ("Pricing", previous_snapshot.pricing_content, new_snapshot.pricing_content),
        ):
            # None means the page has never been read, so there is nothing to compare.
            if old is None or new is None:
                continue
            added, removed = self._diff_lines(old, new)
            if added or removed:
                diffs[category] = (added, removed)

        if not diffs:
            log.info("No textual diff detected between snapshots")
            return []

        analysis = await self._classify_with_gemini(
            competitor_id=competitor_id,
            diff_text="\n\n".join(
                self._format_diff(category, added, removed)
                for category, (added, removed) in diffs.items()
            ),
        )
        if analysis is None:
            log.warning("Recording changes without an AI summary", pages=list(diffs))
            return [
                self._make_event(
                    new_snapshot,
                    category=category,
                    summary=f"The {category.lower()} page changed. No AI summary was available.",
                    added_content=self._excerpt(added),
                    removed_content=self._excerpt(removed),
                    impact_score="Medium",
                )
                for category, (added, removed) in diffs.items()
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
            f"Diff:\n{diff_text[:8000]}\n\n"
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
