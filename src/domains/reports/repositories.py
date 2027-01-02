"""Report repository — persistence layer for the Report domain.

Contains ONLY database access logic. No business rules, no HTTP exceptions,
no validation. Every method speaks directly to PostgreSQL via SQLAlchemy 2.0
async ORM and returns plain ORM entities (or None / int).
"""

from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.domains.competitors.models import Competitor
from src.domains.reports.models import (
    REPORT_STATUS_COMPLETED,
    REPORT_STATUS_FAILED,
    REPORT_STATUS_PENDING,
    REPORT_STATUS_PROCESSING,
    Report,
)
from src.domains.reports.schemas import ReportIndexItem


class ReportRepository:
    """Handles all database operations for the Report entity."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # CREATE
    # ------------------------------------------------------------------

    async def create(self, report: Report) -> Report:
        """Persists a new Report row and returns the refreshed entity.

        The caller is responsible for building the Report ORM object;
        this method only handles the INSERT → commit → refresh cycle.
        """
        self.db.add(report)
        await self.db.commit()
        await self.db.refresh(report)
        return report

    # ------------------------------------------------------------------
    # READ
    # ------------------------------------------------------------------

    async def get_by_id(self, report_id: str) -> Report | None:
        """Retrieves a single Report by its UUID primary key.

        Returns None when no row matches — callers decide what that means.
        """
        statement = select(Report).where(Report.id == report_id)
        result = await self.db.execute(statement)
        return result.scalar_one_or_none()

    async def get_by_competitor(self, competitor_id: str) -> list[Report]:
        """Returns all reports for a competitor, newest first.

        Used by the report list endpoint and by the monitoring service
        to inspect the full history for a given competitor.
        """
        statement = (
            select(Report)
            .where(Report.competitor_id == competitor_id)
            .order_by(Report.created_at.desc())
        )
        result = await self.db.execute(statement)
        return list(result.scalars().all())

    async def get_pdf_paths(self, competitor_ids: list[str]) -> list[str]:
        """Returns the files of all reports about these competitors."""
        statement = select(Report.pdf_path).where(
            Report.competitor_id.in_(competitor_ids), Report.pdf_path.is_not(None)
        )
        return list((await self.db.execute(statement)).scalars())

    async def get_latest_completed_by_user(self, user_id: str) -> dict[str, Report]:
        """Returns each competitor's newest finished report, by competitor ID."""
        statement = (
            select(Report)
            .join(Competitor, Competitor.id == Report.competitor_id)
            .where(Competitor.user_id == user_id, Report.status == REPORT_STATUS_COMPLETED)
            .distinct(Report.competitor_id)
            .order_by(Report.competitor_id, Report.created_at.desc())
        )
        result = await self.db.execute(statement)
        return {report.competitor_id: report for report in result.scalars().all()}

    async def get_unfinished_findings(self, competitor_id: str, since: datetime) -> str | None:
        """Returns what the newest report had collected when it is recent and unfinished."""
        statement = (
            select(Report.status, Report.raw_ai_response)
            .where(
                Report.competitor_id == competitor_id,
                Report.raw_ai_response.is_not(None),
                Report.created_at >= since,
            )
            .order_by(Report.created_at.desc())
            .limit(1)
        )
        row = (await self.db.execute(statement)).first()
        return row.raw_ai_response if row and row.status != REPORT_STATUS_COMPLETED else None

    async def count_by_competitor(self, competitor_id: str) -> int:
        """Returns the total number of reports for a competitor.

        Used by the report list endpoint to populate the 'total' field
        in ReportListResponse for client-side pagination controls.
        """
        statement = (
            select(func.count())
            .select_from(Report)
            .where(Report.competitor_id == competitor_id)
        )
        result = await self.db.execute(statement)
        return result.scalar() or 0

    # ------------------------------------------------------------------
    # UPDATE
    # ------------------------------------------------------------------

    async def update(self, report: Report) -> Report:
        """Flushes in-memory mutations to the database and refreshes state.

        The caller mutates the ORM object's attributes (e.g. status,
        strengths, summary) and then calls this method. No field-level
        arguments are accepted — the repository is unaware of which fields
        changed, keeping it completely generic.
        """
        await self.db.commit()
        await self.db.refresh(report)
        return report

    # ------------------------------------------------------------------
    # DELETE
    # ------------------------------------------------------------------

    async def delete(self, report: Report) -> None:
        """Permanently removes a Report row from the database."""
        await self.db.delete(report)
        await self.db.commit()

    async def fail_unfinished_before(self, user_id: str, before: datetime) -> None:
        """Marks the user's reports as failed that are older and still not finished."""
        owned = select(Competitor.id).where(Competitor.user_id == user_id)
        await self.db.execute(
            update(Report)
            .where(
                Report.competitor_id.in_(owned),
                Report.status.in_((REPORT_STATUS_PENDING, REPORT_STATUS_PROCESSING)),
                Report.created_at < before,
            )
            .values(status=REPORT_STATUS_FAILED)
        )
        await self.db.commit()

    async def list_for_owner(
        self, user_id: str, competitor_id: str | None, page: int, size: int
    ) -> tuple[list[ReportIndexItem], int]:
        """Project only the fields used by report cards, scoped to the current owner."""
        filters = [Competitor.user_id == user_id]
        if competitor_id:
            filters.append(Competitor.id == competitor_id)
        stmt = (
            select(Report.id, Report.competitor_id, Competitor.company_name.label("competitor_name"),
                   Report.status, Report.summary, Report.created_at,
                   Report.pdf_path.is_not(None).label("downloadable"))
            .join(Competitor, Report.competitor_id == Competitor.id)
            .where(*filters)
        )
        total = await self.db.scalar(select(func.count()).select_from(stmt.subquery()))
        rows = await self.db.execute(
            stmt.order_by(Report.created_at.desc(), Report.id.desc()).offset((page-1)*size).limit(size)
        )
        return [ReportIndexItem.model_validate(row) for row in rows.mappings()], total or 0
