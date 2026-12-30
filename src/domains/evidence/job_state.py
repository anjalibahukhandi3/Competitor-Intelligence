"""One background job per competitor whose latest result is kept.

The fees and the promises of a competitor are each stored in a single row. It
says whether a job is under way and keeps the previous result until the next
one succeeds.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel
from sqlalchemy import DateTime, ForeignKey, String, Text, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from src.domains.competitors.models import Competitor

JobStatus = Literal["idle", "running", "failed"]

#: A job still unfinished after this long was lost, for example with its worker.
UNFINISHED_JOB_LIMIT = timedelta(minutes=45)
LOST_JOB_MESSAGE = "This did not finish. Please try again."


class JobStarted(BaseModel):
    """Answer to a request that starts a job."""

    status: JobStatus = "running"


class JobStateMixin:
    """Columns that tell how the latest job went."""

    competitor_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("competitors.id", ondelete="CASCADE"), primary_key=True
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="idle", server_default="idle")
    error: Mapped[str | None] = mapped_column(Text, nullable=True, comment="Plain sentence for the user")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    def visible_state(self) -> tuple[JobStatus, str | None]:
        """Returns the status and error to show; a lost job counts as failed."""
        if self.status == "running" and self.started_at < datetime.now(timezone.utc) - UNFINISHED_JOB_LIMIT:
            return "failed", LOST_JOB_MESSAGE
        return self.status, self.error


RowT = TypeVar("RowT", bound=JobStateMixin)


class JobStateRepository(Generic[RowT]):
    """Database operations shared by both kinds of rows."""

    model: type[RowT]

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get(self, competitor_id: str) -> RowT | None:
        """Returns the competitor's row."""
        return await self.db.get(self.model, competitor_id)

    async def get_by_user(self, user_id: str) -> dict[str, RowT]:
        """Returns the rows of the user's competitors by competitor ID."""
        statement = (
            select(self.model)
            .join(Competitor, Competitor.id == self.model.competitor_id)
            .where(Competitor.user_id == user_id)
        )
        return {row.competitor_id: row for row in (await self.db.execute(statement)).scalars()}

    async def start(self, competitor_id: str) -> bool:
        """Marks a job as running. False when one is running already."""
        now = datetime.now(timezone.utc)
        values = {"status": "running", "error": None, "started_at": now}
        started = await self.db.execute(
            insert(self.model)
            .values(competitor_id=competitor_id, **values)
            .on_conflict_do_update(
                index_elements=["competitor_id"],
                set_=values,
                where=or_(
                    self.model.status != "running",
                    self.model.started_at < now - UNFINISHED_JOB_LIMIT,
                ),
            )
            .returning(self.model.competitor_id)
        )
        await self.db.commit()
        return started.scalar_one_or_none() is not None

    async def fail(self, competitor_id: str, message: str) -> None:
        """Records why the job failed and leaves the previous result in place."""
        row = await self.get(competitor_id)
        if row:
            row.status, row.error = "failed", message
            await self.db.commit()

    async def finish(self, competitor_id: str, **result) -> None:
        """Replaces the result."""
        row = await self.get(competitor_id)
        if row:
            row.status, row.error = "idle", None
            for name, value in result.items():
                setattr(row, name, value)
            await self.db.commit()
