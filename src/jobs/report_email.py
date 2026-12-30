"""Emails a finished report to its owner. Never changes the report's own status."""

from pathlib import Path

import structlog
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.core.utils.email import EmailConfigurationException, send_intelligence_report_email
from src.domains.reports.models import (
    REPORT_EMAIL_STATUS_FAILED,
    REPORT_EMAIL_STATUS_SENT,
    Report,
)
from src.domains.reports.repositories import ReportRepository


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


async def deliver_report_email(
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
