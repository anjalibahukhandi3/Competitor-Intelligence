"""Rebuild the PDF files of completed reports from the data already in the database.

Usage:
    python regenerate_pdfs.py --user-id <uuid>
    python regenerate_pdfs.py --all
"""

import argparse
import asyncio

from sqlalchemy import select

from src.core.pdf.generator import PDFGenerationError, PDFReportGenerator
from src.database import async_session_maker
from src.domains.competitors.models import Competitor
from src.domains.reports.models import REPORT_STATUS_COMPLETED, Report
from src.domains.snapshots.models import ChangeEvent

MAX_CHANGES = 10  # same number the report pipeline includes


async def regenerate_pdfs(user_id: str | None) -> int:
    """Regenerates PDFs for one user, or for everyone when user_id is None.

    Returns the number of reports whose PDF could not be generated.
    """
    generator = PDFReportGenerator()
    done = failed = 0

    async with async_session_maker() as db:
        statement = (
            select(Report)
            .join(Competitor, Report.competitor_id == Competitor.id)
            .where(Report.status == REPORT_STATUS_COMPLETED)
            .order_by(Report.created_at)
        )
        if user_id:
            statement = statement.where(Competitor.user_id == user_id)

        for report in (await db.execute(statement)).scalars().all():
            # Only changes known when the report was created belong in its PDF.
            changes = (
                await db.execute(
                    select(ChangeEvent)
                    .where(
                        ChangeEvent.competitor_id == report.competitor_id,
                        ChangeEvent.created_at <= report.created_at,
                    )
                    .order_by(ChangeEvent.created_at.desc())
                    .limit(MAX_CHANGES)
                )
            ).scalars().all()
            try:
                report.pdf_path = generator.generate_pdf(report, changes=list(changes))
            except PDFGenerationError as exc:
                failed += 1
                print(f"FAILED {report.competitor.company_name}: {exc}")
                continue
            done += 1
            print(f"{report.competitor.company_name}: {report.pdf_path}")
        await db.commit()

    print(f"Regenerated {done} PDF(s), {failed} failed.")
    return failed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Rebuild PDFs of completed reports.")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--user-id", help="only this user's reports")
    target.add_argument("--all", action="store_true", help="every user's reports")
    args = parser.parse_args()
    raise SystemExit(1 if asyncio.run(regenerate_pdfs(args.user_id)) else 0)
