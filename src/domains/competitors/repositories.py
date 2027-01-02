"""Competitor repository layer responsible for database queries and persistence."""

from datetime import datetime, timedelta

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.domains.competitors.models import Competitor
from src.domains.competitors.watching import PageProblem, ProblemReason
from src.domains.users.models import User


class CompetitorRepository:
    """Repository handling database operations for the Competitor entity."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, competitor: Competitor) -> Competitor:
        """Persists a new competitor record in the database."""
        self.db.add(competitor)
        await self.db.commit()
        await self.db.refresh(competitor)
        return competitor

    async def get_by_id(self, competitor_id: str) -> Competitor | None:
        """Retrieves a competitor by its unique primary key ID."""
        statement = select(Competitor).where(Competitor.id == competitor_id)
        result = await self.db.execute(statement)
        return result.scalar_one_or_none()

    async def get_by_user(self, user_id: str) -> list[Competitor]:
        """Retrieves all competitors belonging to a specific user ordered by created_at DESC."""
        statement = (
            select(Competitor)
            .where(Competitor.user_id == user_id)
            .order_by(Competitor.created_at.desc())
        )
        result = await self.db.execute(statement)
        return list(result.scalars().all())

    async def get_by_user_paginated(
        self, user_id: str, offset: int = 0, limit: int = 10
    ) -> list[Competitor]:
        """Retrieves a paginated list of competitors belonging to a user."""
        statement = (
            select(Competitor)
            .where(Competitor.user_id == user_id)
            .order_by(Competitor.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        result = await self.db.execute(statement)
        return list(result.scalars().all())

    async def count_by_user(self, user_id: str) -> int:
        """Returns total count of competitors owned by a user."""
        statement = (
            select(func.count())
            .select_from(Competitor)
            .where(Competitor.user_id == user_id)
        )
        result = await self.db.execute(statement)
        return result.scalar() or 0

    async def count_before_adding(self, user_id: str) -> int:
        """Counts a user's competitors and keeps others from being added until the next commit."""
        await self.db.execute(select(User.id).where(User.id == user_id).with_for_update())
        return await self.count_by_user(user_id)

    async def update(self, competitor: Competitor) -> Competitor:
        """Commits changes to an existing competitor model and refreshes state."""
        await self.db.commit()
        await self.db.refresh(competitor)
        return competitor

    async def clear_own_company(self, user_id: str) -> None:
        """Unmarks the user's own company, in the same transaction as the next change."""
        await self.db.execute(
            update(Competitor)
            .where(Competitor.user_id == user_id, Competitor.is_own_company.is_(True))
            .values(is_own_company=False)
        )

    async def delete(self, competitor: Competitor) -> None:
        """Deletes a competitor entity from the database."""
        await self.db.delete(competitor)
        await self.db.commit()

    async def get_due_for_check(self, now: datetime) -> list[Competitor]:
        """Returns active competitors, across all users, whose next check is due.

        The half hour of slack keeps a daily check at the same time of day: the
        scheduler looks once an hour, and never at exactly the same second.
        """
        interval = func.make_interval(0, 0, 0, 0, Competitor.check_every_hours)
        statement = select(Competitor).where(
            Competitor.is_active.is_(True),
            or_(
                Competitor.last_checked_at.is_(None),
                Competitor.last_checked_at + interval <= now + timedelta(minutes=30),
            ),
        )
        return list((await self.db.execute(statement)).scalars().all())

    async def mark_checked(self, competitor_ids: list[str], now: datetime) -> None:
        """Records that a check was queued or started."""
        await self.db.execute(
            update(Competitor).where(Competitor.id.in_(competitor_ids)).values(last_checked_at=now)
        )
        await self.db.commit()

    async def record_reading(
        self, competitor_id: str, problems: dict[str, ProblemReason], any_page_read: bool, now: datetime
    ) -> None:
        """Records how a check went: the pages it could not read, by address, and the reason.

        A page that was already unreadable keeps the time it first went wrong.
        """
        known = await self.db.scalar(
            select(Competitor.page_problems).where(Competitor.id == competitor_id).with_for_update()
        )
        since = {problem["url"]: problem["since"] for problem in known or []}
        found: list[PageProblem] = [
            {"url": url, "reason": reason, "since": since.get(url, now.isoformat())}
            for url, reason in problems.items()
        ]
        values: dict = {"page_problems": found or None}
        if any_page_read:
            values["last_read_at"] = now
        await self.db.execute(update(Competitor).where(Competitor.id == competitor_id).values(**values))
        await self.db.commit()

    async def get_all_active(self) -> list[Competitor]:
        """Returns all competitors with is_active=True, across all users.

        Used by the weekly report job.
        """
        statement = (
            select(Competitor)
            .where(Competitor.is_active.is_(True))
            .order_by(Competitor.created_at.desc())
        )
        result = await self.db.execute(statement)
        return list(result.scalars().all())

    async def get_active_by_user(self, user_id: str) -> list[Competitor]:
        """Returns only active competitors owned by one user."""
        statement = (
            select(Competitor)
            .where(Competitor.user_id == user_id, Competitor.is_active.is_(True))
            .order_by(Competitor.created_at.desc())
        )
        result = await self.db.execute(statement)
        return list(result.scalars().all())

    async def exists_for_user(self, user_id: str, company_name: str) -> bool:
        """Checks if a user already has a competitor registered with the given company name."""
        statement = select(Competitor).where(
            Competitor.user_id == user_id,
            func.lower(Competitor.company_name) == func.lower(company_name),
        )
        result = await self.db.execute(statement)
        return result.scalar_one_or_none() is not None

