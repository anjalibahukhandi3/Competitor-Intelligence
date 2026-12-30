"""Celery tasks for the Competitor Intelligence background pipeline.

Process boundary problem
------------------------
Celery workers are completely separate OS processes from the FastAPI server.
They do NOT share:
  - The FastAPI lifespan context
  - The asyncpg connection pool managed by `database.py`
  - Any in-memory state (including active DB sessions)

Solution: Each task creates its own async event loop via `asyncio.run()` and
acquires a task-scoped engine + `async_sessionmaker` via
`src.database.create_task_engine()` that lives only for the duration of that
one task, then disposes it before the loop closes. This keeps the async
SQLAlchemy 2.0 stack intact without introducing a second sync driver
(psycopg2), and — critically — never lets an asyncpg connection pool created
in one event loop get reused from a different event loop. Reusing the
FastAPI process's shared `engine`/`async_session_maker` here was the root
cause of intermittent `RuntimeError: Event loop is closed` and
`AttributeError: 'NoneType' object has no attribute 'send'` failures: the
first task to touch the pool bound it to its own `asyncio.run()` loop, and
every subsequent task ran on a *new* loop that inherited a pool full of
connections tied to an already-closed one.

Extensibility contract
----------------------
`generate_report_task` is structured as a pipeline of discrete async steps
wired through `_run_pipeline()`:
  1. Mark report as processing.
  2. Run the AI orchestrator (Research, Pricing, News, Hiring agents + SWOT
     + report synthesis via Gemini) and persist the result fields.
  3. Load recently detected changes (from the existing snapshot/change
     detection pipeline) and generate the PDF.
  4. Mark the report completed.
  5. Attempt to email the PDF to the report owner — best-effort, never
     flips a completed report back to failed.

Error handling strategy
-----------------------
- `autoretry_for=RETRYABLE_PIPELINE_EXCEPTIONS`: only exceptions that can
  plausibly be transient (network blips, rate limits, DB hiccups) are
  auto-retried up to 3 times with a 60-second delay. Permanent configuration
  problems (`AIConfigurationException` — a missing/placeholder API key) are
  deliberately excluded so a bad key fails fast instead of burning three
  wasted retries.
- On permanent failure (`max_retries` exceeded, or a non-retryable
  exception) Celery invokes the `on_failure` hook defined on the base class
  below, which flips the report status to "failed" so the UI reflects the
  terminal state.
- Explicit `try/except` inside `_run_pipeline` ensures a status="failed"
  write even if the retry mechanism is bypassed (e.g. during testing).
- Email delivery failures are caught and recorded on the report's
  `email_status` field — they never re-raise into the pipeline's exception
  handling, so a broken mail provider can never undo a successful report.
"""

import asyncio
import uuid
from collections.abc import Callable
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, AsyncIterator

import structlog
from celery import Task
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.ai.exceptions import (
    FirecrawlException,
    GeminiException,
    GeminiQuotaException,
    TavilyException,
)
from src.ai.orchestrator import IntelligenceOrchestrator
from src.ai.schemas import PricingAgentOutput
from src.core.pdf.generator import PDFReportGenerator
from src.core.utils.email import EmailConfigurationException, send_intelligence_report_email
from src.database import create_task_engine
from src.domains.alerts.channels import AlertDeliveryException
from src.domains.prices.models import PriceReading
from src.domains.prices.repositories import PriceReadingRepository
from src.domains.reports.models import (
    REPORT_EMAIL_STATUS_FAILED,
    REPORT_EMAIL_STATUS_SENT,
    REPORT_STATUS_COMPLETED,
    REPORT_STATUS_FAILED,
    REPORT_STATUS_PENDING,
    REPORT_STATUS_PROCESSING,
    Report,
)
from src.domains.reports.repositories import ReportRepository
from src.jobs.celery_app import celery_app

if TYPE_CHECKING:
    from src.domains.snapshots.services import SnapshotCapture

logger = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Retry policy — see module docstring "Error handling strategy"
# ---------------------------------------------------------------------------

#: Exceptions worth retrying: transient network/rate-limit/server errors from
#: external services. Deliberately does NOT include `AIConfigurationException`
#: (missing/placeholder API key) — retrying a bad key can never succeed.
RETRYABLE_PIPELINE_EXCEPTIONS = (
    FirecrawlException,
    TavilyException,
    GeminiException,
    ConnectionError,
    TimeoutError,
    OSError,
)


# ---------------------------------------------------------------------------
# Task-scoped database access — see module docstring "Process boundary problem"
# ---------------------------------------------------------------------------


@asynccontextmanager
async def _task_db_session_maker() -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    """Yields an `async_sessionmaker` bound to a fresh engine scoped to THIS call's event loop.

    Must be entered from inside the coroutine passed to `asyncio.run()` (i.e. after
    the event loop already exists) and must not be held open past that loop's
    lifetime. The engine is always disposed on exit, success or failure.
    """
    task_engine, task_session_maker = create_task_engine()
    try:
        yield task_session_maker
    finally:
        await task_engine.dispose()


# ---------------------------------------------------------------------------
# Base task class — shared retry / failure behaviour
# ---------------------------------------------------------------------------


class _ReportTaskBase(Task):
    """Custom Celery Task base that writes status='failed' on permanent failure.

    Subclassing Task and setting `abstract = True` means Celery does NOT
    register this class itself as a task; it is purely a mixin for the
    concrete tasks below.
    """

    abstract = True

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        """Called by Celery when all retries are exhausted or a non-retryable
        exception escapes the task function.

        We run a separate asyncio loop here because `on_failure` is a
        synchronous Celery callback and we need to write to the async DB —
        and, per the module docstring, that loop gets its own task-scoped
        engine rather than touching any engine from a previous task.
        """
        report_id: str | None = args[0] if args else kwargs.get("report_id")
        if report_id:
            logger.error(
                "report_pipeline_failed",
                report_id=report_id,
                task_id=task_id,
                exc=str(exc),
            )
            asyncio.run(_mark_report_failed_isolated(report_id))
        super().on_failure(exc, task_id, args, kwargs, einfo)


# ---------------------------------------------------------------------------
# Async helpers — run inside asyncio.run() from within Celery tasks
# ---------------------------------------------------------------------------


async def _update_report_status(
    session_maker: async_sessionmaker[AsyncSession], report_id: str, new_status: str
) -> None:
    """Opens a one-shot DB session, updates report status, and closes.

    Each call is a complete unit of work: open → update → commit → close,
    using the task-scoped `session_maker` passed in by the caller (never the
    FastAPI process's global `async_session_maker`).
    """
    async with session_maker() as session:
        repo = ReportRepository(session)
        report = await repo.get_by_id(report_id)
        if report is None:
            logger.warning("_update_report_status: report not found", report_id=report_id)
            return
        report.status = new_status
        await repo.update(report)
        logger.info(
            "Report status updated",
            report_id=report_id,
            status=new_status,
        )


async def _mark_report_failed(
    session_maker: async_sessionmaker[AsyncSession], report_id: str
) -> None:
    """Convenience wrapper — sets status to 'failed'."""
    await _update_report_status(session_maker, report_id, REPORT_STATUS_FAILED)


async def _mark_report_failed_isolated(report_id: str) -> None:
    """Same as `_mark_report_failed`, but acquires its own task-scoped engine.

    Used from `_ReportTaskBase.on_failure`, which runs in a fresh
    `asyncio.run()` call outside of `_run_pipeline`'s own engine lifetime.
    """
    async with _task_db_session_maker() as session_maker:
        await _mark_report_failed(session_maker, report_id)


async def _load_recent_change_events(
    session: AsyncSession, competitor_id: str, log: "structlog.BoundLogger"
) -> list:
    """Loads recently detected changes for a competitor to embed in the report/PDF.

    This reuses the existing, already-tested change-detection pipeline's output
    (`ChangeEvent` rows written by `run_competitor_monitoring_task` /
    `ChangeDetector`) rather than re-running detection — `generate_report_task`
    stays a consumer of that data, not a second implementation of it.
    """
    from src.domains.snapshots.repositories import ChangeEventRepository

    events = await ChangeEventRepository(session).get_by_competitor(competitor_id, limit=None)
    log.info("change_detection_completed", change_count=len(events), source="existing_snapshots")
    return events


async def _record_report_prices(
    session: AsyncSession, report_id: str, pricing: PricingAgentOutput
) -> None:
    """Adds the prices a report collected to the competitor's price history."""
    report = await ReportRepository(session).get_by_id(report_id)
    if report is None:
        return
    await PriceReadingRepository(session).create(
        PriceReading(
            id=str(uuid.uuid4()),
            competitor_id=report.competitor_id,
            source_url=next(iter(pricing.source_urls), None),
            tiers=[tier.model_dump(mode="json") for tier in pricing.tiers],
        )
    )


async def _run_pipeline(report_id: str) -> None:
    """Orchestrates the full report generation pipeline as async steps.

    Steps
    -----
    1. pending  → processing  (immediately on task pick-up)
    2. Run IntelligenceOrchestrator pipeline (Research/Pricing/News/Hiring
       agents, then SWOT + report synthesis via Gemini)
    3. Load recent detected changes + generate the PDF
    4. processing → completed (on success) | failed (on exception)
    5. Best-effort email delivery — never affects report/PDF status above

    All DB work in this function goes through ONE task-scoped
    `async_sessionmaker`, acquired once at the top and disposed at the
    bottom, so every step in a single task run shares the same
    event-loop-bound engine (see module docstring).
    """
    async with _task_db_session_maker() as session_maker:
        log = logger.bind(report_id=report_id)
        log.info("report_pipeline_started")

        try:
            # Step 1: Mark as processing
            await _update_report_status(session_maker, report_id, REPORT_STATUS_PROCESSING)

            # Step 2: Run AI orchestration pipeline (agents + SWOT + report synthesis)
            async with session_maker() as session:
                repository = ReportRepository(session)
                orchestrator = IntelligenceOrchestrator(
                    report_id=report_id,
                    repository=repository,
                )
                result = await orchestrator.run_pipeline()
                if result.pricing and result.pricing.tiers:
                    await _record_report_prices(session, report_id, result.pricing)
            log.info("swot_generation_completed", report_id=report_id)
            log.info("report_generation_completed", report_id=report_id)

            # Step 3: Load detected changes + generate PDF report artifact
            async with session_maker() as session:
                repository = ReportRepository(session)
                report = await repository.get_by_id(report_id)
                if report is None:
                    raise ValueError(f"Report not found after generation: {report_id}")

                change_events = await _load_recent_change_events(session, report.competitor_id, log)

                pdf_generator = PDFReportGenerator()
                pdf_path = pdf_generator.generate_pdf(report, changes=change_events)
                report.pdf_path = pdf_path
                await repository.update(report)
                log.info("pdf_generation_completed", pdf_path=pdf_path)

            # Step 4: Mark as completed
            await _update_report_status(session_maker, report_id, REPORT_STATUS_COMPLETED)
            log.info("report_pipeline_completed", status=REPORT_STATUS_COMPLETED)

        except Exception as exc:
            # Write failed status so the UI doesn't show "processing" indefinitely
            log.error("report_pipeline_failed", error=str(exc))
            await _mark_report_failed(session_maker, report_id)
            raise  # re-raise so Celery can apply its retry / failure logic

        # Step 5: Best-effort email delivery. Only reached when the try block
        # above completed without raising — a failed pipeline never attempts
        # to email a report that doesn't exist / has no PDF. Errors here are
        # fully contained inside `_deliver_report_email` and never propagate.
        await _deliver_report_email(session_maker, report_id, log)


def _compose_report_email(report: Report) -> tuple[str, str, str]:
    """Returns the subject, plain-text body and attachment file name for a report."""
    competitor_name = report.competitor.company_name if report.competitor else "the competitor"
    subject = f"Competitor Intelligence Report — {competitor_name}"
    generated_at = (
        report.created_at.strftime("%B %d, %Y at %H:%M UTC") if report.created_at else "just now"
    )
    text_summary = (
        "Your competitor intelligence report is ready.\n\n"
        f"Competitor:\n{competitor_name}\n\n"
        f"Report generated:\n{generated_at}\n\n"
        "The attached PDF contains:\n"
        "- Executive Summary\n"
        "- Competitor Analysis\n"
        "- Pricing Analysis\n"
        "- News & Updates\n"
        "- Hiring Signals\n"
        "- Change Detection\n"
        "- SWOT Analysis\n"
        "- Strategic Insights\n"
    )
    safe_filename = "".join(c if c.isalnum() else "_" for c in competitor_name).strip("_") or "report"
    return subject, text_summary, f"{safe_filename}_intelligence_report.pdf"


async def _record_email_status(
    repository: ReportRepository, report: Report, email_status: str
) -> None:
    """Persists the delivery outcome without touching the report's own `status`."""
    report.email_status = email_status
    await repository.update(report)


async def _deliver_report_email(
    session_maker: async_sessionmaker[AsyncSession], report_id: str, log: "structlog.BoundLogger"
) -> None:
    """Emails the generated PDF to the report owner. Best-effort — never raises.

    On any failure (missing recipient, unreadable PDF, Resend configuration
    or delivery error) this records `email_status='failed'` on the report and
    logs the reason, but leaves the report and its PDF exactly as they are.
    The report's `status` field (pending/processing/completed/failed) is
    never touched here — email delivery is a separate concern.
    """
    async with session_maker() as session:
        repository = ReportRepository(session)
        report = await repository.get_by_id(report_id)

        if report is None or not report.pdf_path:
            log.warning("report_email_skipped", reason="missing_report_or_pdf")
            return

        recipient = None
        if report.competitor is not None and report.competitor.user is not None:
            recipient = report.competitor.user.email

        if not recipient:
            log.warning("report_email_failed", reason="no_recipient_email")
            await _record_email_status(repository, report, REPORT_EMAIL_STATUS_FAILED)
            return

        try:
            pdf_bytes = Path(report.pdf_path).read_bytes()
        except OSError as exc:
            log.error("report_email_failed", reason="pdf_read_error", error=str(exc))
            await _record_email_status(repository, report, REPORT_EMAIL_STATUS_FAILED)
            return

        subject, text_summary, pdf_filename = _compose_report_email(report)

        try:
            await send_intelligence_report_email(
                to_email=recipient,
                subject=subject,
                pdf_bytes=pdf_bytes,
                text_summary=text_summary,
                pdf_filename=pdf_filename,
            )
            await _record_email_status(repository, report, REPORT_EMAIL_STATUS_SENT)
            log.info("report_email_sent", report_id=report_id)
        except EmailConfigurationException as exc:
            log.warning("report_email_failed", reason="configuration", error=str(exc))
            await _record_email_status(repository, report, REPORT_EMAIL_STATUS_FAILED)
        except Exception as exc:  # noqa: BLE001 - email failures must never bubble up
            log.error("report_email_failed", reason="delivery", error=str(exc))
            await _record_email_status(repository, report, REPORT_EMAIL_STATUS_FAILED)


# ---------------------------------------------------------------------------
# Celery tasks
# ---------------------------------------------------------------------------

@celery_app.task(
    name="tasks.generate_report_task",
    base=_ReportTaskBase,
    bind=True,                              # `self` gives access to retry(), request etc.
    autoretry_for=RETRYABLE_PIPELINE_EXCEPTIONS,  # retry only plausibly-transient errors
    dont_autoretry_for=(GeminiQuotaException,),   # no use before the next day
    max_retries=3,                          # up to 3 retries beyond the first attempt
    default_retry_delay=60,                 # wait 60 s between retries
    time_limit=1200,                        # hard kill the task after 20 minutes
    soft_time_limit=1140,                   # SIGTERM warning 1 minute before hard kill
)
def generate_report_task(self, report_id: str) -> dict:
    """Entry point for the Competitor Intelligence AI pipeline.

    Called by `ReportService.trigger_report()` via `.delay(report_id)`.

    Parameters
    ----------
    report_id : str
        UUID of the report row that was created (status='pending') by the
        service layer before this task was enqueued.

    Returns
    -------
    dict
        A JSON-serialisable summary written to the Celery result backend.
        The canonical source of truth is the `reports` DB table — this
        return value is secondary and used for debugging / monitoring only.
    """
    logger.info(
        "generate_report_task received",
        report_id=report_id,
        celery_task_id=self.request.id,
    )

    # Celery tasks are sync functions; we drive the async pipeline with
    # asyncio.run() which creates + closes a dedicated event loop per call.
    asyncio.run(_run_pipeline(report_id))

    logger.info(
        "generate_report_task completed",
        report_id=report_id,
        celery_task_id=self.request.id,
    )
    return {"report_id": report_id, "result": "completed"}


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
    from src.domains.competitors.repositories import CompetitorRepository  # noqa: PLC0415

    async with _task_db_session_maker() as session_maker:
        async with session_maker() as session:
            repo = CompetitorRepository(session)
            now = datetime.now(timezone.utc)
            due = [competitor.id for competitor in await repo.get_due_for_check(now)]
            logger.info("Enqueuing monitoring tasks", count=len(due))
            # Marked first: a check still waiting an hour from now is not queued again.
            await repo.mark_checked(due, now)
            for competitor_id in due:
                run_competitor_monitoring_task.delay(competitor_id)


@celery_app.task(name="tasks.trigger_weekly_report_emails")
def trigger_weekly_report_emails() -> None:
    """Celery Beat task — runs every Monday at 03:00 UTC (see celery_app.py).

    For every active competitor, creates a fresh pending Report row and
    enqueues `generate_report_task` for it — the exact same pipeline used by
    `POST /reports/trigger/{competitor_id}` (agents -> SWOT -> PDF -> email).
    Each competitor's owner automatically receives the PDF report by email
    once their report finishes, with no manual trigger required.
    """
    logger.info("Weekly report email delivery triggered — loading active competitors")
    asyncio.run(_enqueue_weekly_reports_for_all_active_competitors())


async def _enqueue_weekly_reports_for_all_active_competitors() -> None:
    """Creates a pending Report row per active competitor and enqueues generation."""
    from src.domains.competitors.repositories import CompetitorRepository  # noqa: PLC0415

    async with _task_db_session_maker() as session_maker:
        async with session_maker() as session:
            competitor_repo = CompetitorRepository(session)
            report_repo = ReportRepository(session)
            competitors = await competitor_repo.get_all_active()
            logger.info("Enqueuing weekly reports", count=len(competitors))
            for competitor in competitors:
                report = Report(
                    id=str(uuid.uuid4()),
                    competitor_id=competitor.id,
                    status=REPORT_STATUS_PENDING,
                )
                report = await report_repo.create(report)
                generate_report_task.delay(report.id)


@celery_app.task(
    name="tasks.run_competitor_monitoring_task",
    autoretry_for=RETRYABLE_PIPELINE_EXCEPTIONS,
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
    from src.domains.competitors.repositories import CompetitorRepository  # noqa: PLC0415
    from src.domains.snapshots.repositories import SnapshotRepository  # noqa: PLC0415
    from src.domains.snapshots.services import ChangeDetector, SnapshotService  # noqa: PLC0415

    async with _task_db_session_maker() as session_maker:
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
                await _save_extras(session_maker, capture)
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

        await _save_extras(session_maker, capture)
        if events:
            _queue_alerts(snapshot.id)

        return {
            "competitor_id": competitor_id,
            "snapshot_id": snapshot.id,
            "change_count": len(events),
            "skipped": False,
        }


async def _save_extras(
    session_maker: async_sessionmaker[AsyncSession], capture: "SnapshotCapture"
) -> None:
    """Saves the prices and pictures that belong to a check.

    The check is already stored, so a failure here is logged and nothing more.
    Also runs when nothing changed, to fill in what failed the last time.
    """
    from src.domains.prices.services import PriceReader  # noqa: PLC0415
    from src.domains.snapshots.pages import pages_of  # noqa: PLC0415
    from src.domains.snapshots.repositories import SnapshotRepository  # noqa: PLC0415
    from src.domains.snapshots.services import PictureService  # noqa: PLC0415

    snapshot_id = capture.snapshot.id
    log = logger.bind(snapshot_id=snapshot_id)
    try:
        async with session_maker() as session:
            snapshot = await SnapshotRepository(session).get_by_id(snapshot_id)
            page = next((p for p in pages_of(snapshot) if p.kind == "pricing"), None)
            if page:
                await PriceReader(PriceReadingRepository(session)).read_if_changed(
                    snapshot.competitor, page.content, page.url, snapshot_id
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


def _queue_alerts(snapshot_id: str) -> None:
    """Hands the alerts to a job of their own, so that a retry never repeats the check."""
    try:
        send_change_alerts_task.delay(snapshot_id)
    except Exception as exc:  # noqa: BLE001 - the check itself is done and saved
        logger.error("Alerts could not be queued", snapshot_id=snapshot_id, error=str(exc))


@celery_app.task(
    name="tasks.send_change_alerts_task",
    autoretry_for=(AlertDeliveryException,),
    max_retries=3,
    default_retry_delay=60,
    time_limit=180,
    soft_time_limit=150,
)
def send_change_alerts_task(snapshot_id: str) -> int:
    """Sends the changes found in one check by email, Slack and WhatsApp, as switched on."""
    return asyncio.run(_send_change_alerts(snapshot_id))


async def _send_change_alerts(snapshot_id: str) -> int:
    from src.domains.alerts.repositories import AlertRepository  # noqa: PLC0415
    from src.domains.alerts.services import AlertService  # noqa: PLC0415
    from src.domains.snapshots.repositories import (  # noqa: PLC0415
        ChangeEventRepository,
        SnapshotRepository,
    )

    async with _task_db_session_maker() as session_maker:
        async with session_maker() as session:
            snapshot = await SnapshotRepository(session).get_by_id(snapshot_id)
            if snapshot is None:
                return 0
            return await AlertService(AlertRepository(session)).send_for_snapshot(
                snapshot, ChangeEventRepository(session), PriceReadingRepository(session)
            )


# ---------------------------------------------------------------------------
# True cost and promises
# ---------------------------------------------------------------------------

#: These jobs are started by someone who watches the page, so a failure is
#: shown with a "try again" instead of being repeated in the background. The
#: clients already repeat single requests.
_WATCHED_JOB = {"time_limit": 900, "soft_time_limit": 840}


@celery_app.task(name="tasks.read_fees_task", **_WATCHED_JOB)
def read_fees_task(competitor_id: str) -> str:
    """Reads the fees on a competitor's own pages."""
    from src.domains.fees.repositories import FeeReadingRepository  # noqa: PLC0415
    from src.domains.fees.services import FeeReader  # noqa: PLC0415

    return _run_watched_job(
        competitor_id, FeeReadingRepository, lambda competitor, _: FeeReader().read(competitor)
    )


@celery_app.task(name="tasks.check_promises_task", **_WATCHED_JOB)
def check_promises_task(competitor_id: str) -> str:
    """Compares a competitor's promises with its app reviews."""
    from src.domains.promises.repositories import PromiseCheckRepository  # noqa: PLC0415
    from src.domains.promises.services import PromiseChecker  # noqa: PLC0415

    return _run_watched_job(
        competitor_id,
        PromiseCheckRepository,
        lambda competitor, row: PromiseChecker().check(competitor, row.app_store_url or ""),
    )


def _run_watched_job(competitor_id: str, repository_class: type, work: Callable) -> str:
    """Runs ``work(competitor, row)`` and stores its result or a sentence about the failure."""
    from src.domains.evidence.job_errors import sentence_for  # noqa: PLC0415

    async def run() -> None:
        from src.domains.competitors.repositories import CompetitorRepository  # noqa: PLC0415

        async with _task_db_session_maker() as session_maker:
            async with session_maker() as session:
                competitor = await CompetitorRepository(session).get_by_id(competitor_id)
                row = await repository_class(session).get(competitor_id)
            if competitor is None or row is None:
                return  # Deleted in the meantime.
            # No database connection is held while the pages and the AI are read.
            result = await work(competitor, row)
            async with session_maker() as session:
                await repository_class(session).finish(competitor_id, **result)

    async def fail(message: str) -> None:
        async with _task_db_session_maker() as session_maker:
            async with session_maker() as session:
                await repository_class(session).fail(competitor_id, message)

    try:
        asyncio.run(run())
    except Exception as exc:  # noqa: BLE001 - whatever happens, the page must stop waiting
        logger.error(
            "watched_job_failed",
            competitor_id=competitor_id,
            job=repository_class.__name__,
            error_type=type(exc).__name__,
            error=str(exc),
        )
        asyncio.run(fail(sentence_for(exc)))
        return "failed"
    return "done"
