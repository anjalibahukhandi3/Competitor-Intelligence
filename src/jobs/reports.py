"""Report jobs: one report on request, and one for every company each Monday.

A failed report is retried up to 3 times when the cause can pass, such as a
network error. A missing key or a used-up daily quota fails at once. When
nothing is left to try, ``_ReportTaskBase.on_failure`` marks the report as
failed so the website stops waiting. Email problems never fail a report.
"""

import asyncio
import uuid

import structlog
from celery import Task
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.ai.exceptions import GeminiQuotaException
from src.ai.orchestrator import IntelligenceOrchestrator
from src.ai.schemas import PricingAgentOutput
from src.config import settings
from src.core.pdf.generator import PDFReportGenerator
from src.domains.competitors.repositories import CompetitorRepository
from src.domains.prices.models import PriceReading
from src.domains.prices.repositories import PriceReadingRepository
from src.domains.reports.models import (
    REPORT_STATUS_COMPLETED,
    REPORT_STATUS_FAILED,
    REPORT_STATUS_PENDING,
    REPORT_STATUS_PROCESSING,
    Report,
)
from src.domains.reports.repositories import ReportRepository
from src.domains.snapshots.repositories import ChangeEventRepository
from src.jobs.celery_app import celery_app
from src.jobs.common import RETRYABLE_EXCEPTIONS, task_session_maker
from src.jobs.report_email import deliver_report_email

logger = structlog.get_logger(__name__)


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
    async with task_session_maker() as session_maker:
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
    event-loop-bound engine (see jobs/common.py).
    """
    async with task_session_maker() as session_maker:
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
        # fully contained inside `deliver_report_email` and never propagate.
        await deliver_report_email(session_maker, report_id, log)


@celery_app.task(
    name="tasks.generate_report_task",
    base=_ReportTaskBase,
    bind=True,                              # `self` gives access to retry(), request etc.
    autoretry_for=RETRYABLE_EXCEPTIONS,  # retry only plausibly-transient errors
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


@celery_app.task(name="tasks.trigger_weekly_report_emails")
def trigger_weekly_report_emails() -> None:
    """Celery Beat task — runs every Monday at 03:00 UTC (see celery_app.py).

    For every active competitor, creates a fresh pending Report row and
    enqueues `generate_report_task` for it — the exact same pipeline used by
    `POST /reports/trigger/{competitor_id}` (agents -> SWOT -> PDF -> email).
    Each competitor's owner automatically receives the PDF report by email
    once their report finishes, with no manual trigger required.
    """
    if not settings.usage.weekly_reports:
        logger.info("Weekly reports are switched off")
        return
    logger.info("Weekly report email delivery triggered — loading active competitors")
    asyncio.run(_enqueue_weekly_reports_for_all_active_competitors())


async def _enqueue_weekly_reports_for_all_active_competitors() -> None:
    """Creates a pending Report row per active competitor and enqueues generation."""
    async with task_session_maker() as session_maker:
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
