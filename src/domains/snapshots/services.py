"""Snapshots domain — the timeline, and starting checks by hand.

Reading pages is in ``capture.py``, describing changes in ``change_detector.py``
and page pictures in ``picture_service.py``.
"""

from __future__ import annotations

import structlog

from src.core.usage import spend_allowance
from src.domains.competitors.repositories import CompetitorRepository
from src.domains.reports.repositories import ReportRepository
from src.domains.snapshots.repositories import ChangeEventRepository, SnapshotRepository
from src.domains.snapshots.schemas import MonitoringRunResult, TimelineItemResponse, TimelineResponse

logger = structlog.get_logger(__name__)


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


class MonitoringService:
    """Coordinates bulk monitoring runs across multiple active competitors."""

    def __init__(self, competitor_repository: CompetitorRepository) -> None:
        self.competitor_repo = competitor_repository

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
            competitor_ids = list(dict.fromkeys(competitor_ids))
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
        from src.jobs.monitoring import run_competitor_monitoring_task  # noqa: PLC0415
        await ensure_queue_available()
        await spend_allowance("website checks", user_id, len(competitor_ids))
        for cid in competitor_ids:
            await enqueue(run_competitor_monitoring_task, cid)

        logger.info("Monitoring tasks enqueued", count=len(competitor_ids))
        return MonitoringRunResult(
            enqueued=len(competitor_ids),
            competitor_ids=competitor_ids,
            message=f"Monitoring enqueued for {len(competitor_ids)} competitor(s)",
        )
