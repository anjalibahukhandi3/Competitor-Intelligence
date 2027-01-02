"""Website checks: finds the companies that are due and records what changed."""

import asyncio
from datetime import datetime, timezone

import structlog
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.ai.exceptions import GeminiQuotaException
from src.ai.quotes import figures_in
from src.domains.competitors.repositories import CompetitorRepository
from src.domains.prices.repositories import PriceReadingRepository
from src.domains.prices.services import PriceReader, find_moves
from src.domains.snapshots.capture import SnapshotCapture, SnapshotService
from src.domains.snapshots.change_detector import ChangeDetector
from src.domains.snapshots.pages import pages_of
from src.domains.snapshots.picture_service import PictureService
from src.domains.snapshots.repositories import SnapshotRepository
from src.jobs.alerts import send_change_alerts_task
from src.jobs.celery_app import celery_app
from src.jobs.common import RETRYABLE_EXCEPTIONS, task_session_maker

logger = structlog.get_logger(__name__)


@celery_app.task(name="tasks.trigger_monitoring_polling")
def trigger_monitoring_polling() -> None:
    """Celery Beat cron task — runs every hour.

    Finds the active competitors whose own interval has passed and enqueues an
    individual ``run_competitor_monitoring_task`` for each one so that
    monitoring work is parallelized across available workers.
    """
    asyncio.run(_enqueue_due_checks())


async def _enqueue_due_checks() -> None:
    """Enqueues a check for every competitor that is due."""
    async with task_session_maker() as session_maker:
        async with session_maker() as session:
            repo = CompetitorRepository(session)
            now = datetime.now(timezone.utc)
            due = [competitor.id for competitor in await repo.get_due_for_check(now)]
            logger.info("Enqueuing monitoring tasks", count=len(due))
            # Marked first: a check still waiting an hour from now is not queued again.
            await repo.mark_checked(due, now)
            for competitor_id in due:
                run_competitor_monitoring_task.delay(competitor_id)


@celery_app.task(
    name="tasks.run_competitor_monitoring_task",
    autoretry_for=RETRYABLE_EXCEPTIONS,
    dont_autoretry_for=(GeminiQuotaException,),
    max_retries=2,
    default_retry_delay=120,
    time_limit=900,
    soft_time_limit=840,
)
def run_competitor_monitoring_task(competitor_id: str) -> dict:
    """Runs the full snapshot + change detection pipeline for a single competitor.

    Workflow
    --------
    1. SnapshotService crawls the chosen pages via Firecrawl.
    2. SHA256 hash is compared against the latest stored snapshot.
    3. If content changed → ChangeDetector diffs previous vs. new via Gemini.
    4. The new CompetitorSnapshot and its ChangeEvent rows are persisted together.
    5. Prices and pictures are saved, then the owner's alerts are queued.
    6. Returns a summary dict for observability.
    """
    logger.info("run_competitor_monitoring_task received", competitor_id=competitor_id)
    result = asyncio.run(_run_monitoring_pipeline(competitor_id))
    logger.info("run_competitor_monitoring_task completed", competitor_id=competitor_id, result=result)
    return result


async def _run_monitoring_pipeline(competitor_id: str) -> dict:
    """Async monitoring pipeline — runs inside a dedicated asyncio event loop."""
    async with task_session_maker() as session_maker:
        async with session_maker() as session:
            snapshot_repo = SnapshotRepository(session)
            competitor_repo = CompetitorRepository(session)

            snapshot_service = SnapshotService(
                snapshot_repository=snapshot_repo,
                competitor_repository=competitor_repo,
            )
            change_detector = ChangeDetector()

            await competitor_repo.mark_checked([competitor_id], datetime.now(timezone.utc))
            capture = await snapshot_service.capture_snapshot(competitor_id)
            if not capture.is_new:
                logger.info("Monitoring skipped — content unchanged", competitor_id=competitor_id)
                if await _save_extras(session_maker, capture):
                    _queue_alerts(capture.snapshot.id)
                return {"competitor_id": competitor_id, "skipped": True, "reason": "no_change"}

            events = []
            if capture.previous:
                events = await change_detector.detect_changes(
                    competitor_id=competitor_id,
                    previous_snapshot=capture.previous,
                    new_snapshot=capture.snapshot,
                )
            else:
                logger.info("New baseline — nothing to compare with", competitor_id=competitor_id)

            # Saved last and together: if the task dies before this point, the
            # next check finds the same change again.
            snapshot = await snapshot_repo.create_with_events(capture.snapshot, events)
            logger.info(
                "Snapshot saved",
                competitor_id=competitor_id,
                snapshot_id=snapshot.id,
                change_count=len(events),
            )

        price_moved = await _save_extras(session_maker, capture)
        if events or price_moved:
            _queue_alerts(snapshot.id)

        return {
            "competitor_id": competitor_id,
            "snapshot_id": snapshot.id,
            "change_count": len(events),
            "skipped": False,
        }


async def _save_extras(
    session_maker: async_sessionmaker[AsyncSession], capture: SnapshotCapture
) -> bool:
    """Saves the prices and pictures that belong to a check, and tells whether a price moved.

    The check is already stored, so a failure here is logged and nothing more.
    Also runs when nothing changed, to fill in what failed the last time.
    """
    price_moved = False
    snapshot_id = capture.snapshot.id
    log = logger.bind(snapshot_id=snapshot_id)
    try:
        async with session_maker() as session:
            snapshot = await SnapshotRepository(session).get_by_id(snapshot_id)
            page = next((p for p in pages_of(snapshot) if p.kind == "pricing"), None)
            if page:
                readings = PriceReadingRepository(session)
                reading = await PriceReader(readings).read_if_changed(
                    snapshot.competitor, page.content, page.url, snapshot_id
                )
                if reading:
                    # Plans the AI merely named differently, and amounts that are
                    # not on the page, are no reason to alert anyone.
                    on_page = figures_in(page.content or "")
                    price_moved = any(
                        move.at == reading.captured_at
                        and move.kind in ("raised", "lowered")
                        and figures_in(move.after or "") <= on_page
                        for move in find_moves(await readings.get_by_competitor(snapshot.competitor_id))
                    )
    except Exception as exc:  # noqa: BLE001 - see the docstring
        log.warning("Prices could not be read", error=str(exc))
    try:
        async with session_maker() as session:
            await PictureService(SnapshotRepository(session)).save_pictures(
                snapshot_id, capture.picture_urls
            )
    except Exception as exc:  # noqa: BLE001 - see the docstring
        log.warning("Pictures could not be saved", error=str(exc))
    return price_moved


def _queue_alerts(snapshot_id: str) -> None:
    """Hands the alerts to a job of their own, so that a retry never repeats the check."""
    try:
        send_change_alerts_task.delay(snapshot_id)
    except Exception as exc:  # noqa: BLE001 - the check itself is done and saved
        logger.error("Alerts could not be queued", snapshot_id=snapshot_id, error=str(exc))
