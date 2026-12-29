"""Snapshot & ChangeEvent repositories — persistence layer only.

No business logic. No HTTP exceptions. Pure async SQLAlchemy 2.0 ORM operations.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.domains.snapshots.models import ChangeEvent, CompetitorSnapshot


# ---------------------------------------------------------------------------
# SnapshotRepository
# ---------------------------------------------------------------------------


class SnapshotRepository:
    """All database operations for the CompetitorSnapshot entity."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # CREATE
    # ------------------------------------------------------------------

    async def create_with_events(
        self, snapshot: CompetitorSnapshot, events: list[ChangeEvent]
    ) -> CompetitorSnapshot:
        """Persists a snapshot and the changes found in it in one transaction.

        A snapshot saved without its changes would become the next baseline and
        hide them for good, so either both are stored or neither is.
        """
        self.db.add(snapshot)
        self.db.add_all(events)
        await self.db.commit()
        await self.db.refresh(snapshot)
        return snapshot

    # ------------------------------------------------------------------
    # READ
    # ------------------------------------------------------------------

    async def get_by_id(self, snapshot_id: str) -> CompetitorSnapshot | None:
        """Returns a snapshot by UUID primary key, or None."""
        stmt = select(CompetitorSnapshot).where(CompetitorSnapshot.id == snapshot_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_latest_by_competitor(
        self, competitor_id: str
    ) -> CompetitorSnapshot | None:
        """Returns the most recent snapshot for a competitor, or None."""
        stmt = (
            select(CompetitorSnapshot)
            .where(CompetitorSnapshot.competitor_id == competitor_id)
            .order_by(CompetitorSnapshot.created_at.desc())
            .limit(1)
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_previous(self, snapshot: CompetitorSnapshot) -> CompetitorSnapshot | None:
        """Returns the snapshot this one was compared with, or None for a baseline."""
        stmt = (
            select(CompetitorSnapshot)
            .where(
                CompetitorSnapshot.competitor_id == snapshot.competitor_id,
                CompetitorSnapshot.created_at < snapshot.created_at,
            )
            .order_by(CompetitorSnapshot.created_at.desc())
            .limit(1)
        )
        earlier = (await self.db.execute(stmt)).scalar_one_or_none()
        # One of another website is not comparable; see SnapshotService.
        return earlier if earlier and earlier.source_url == snapshot.source_url else None

    async def get_by_competitor(
        self, competitor_id: str, limit: int = 50
    ) -> list[CompetitorSnapshot]:
        """Returns snapshots for a competitor, newest first."""
        stmt = (
            select(CompetitorSnapshot)
            .where(CompetitorSnapshot.competitor_id == competitor_id)
            .order_by(CompetitorSnapshot.created_at.desc())
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())


# ---------------------------------------------------------------------------
# ChangeEventRepository
# ---------------------------------------------------------------------------


class ChangeEventRepository:
    """All database operations for the ChangeEvent entity."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # CREATE
    # ------------------------------------------------------------------

    async def create(self, event: ChangeEvent) -> ChangeEvent:
        """Persists a new change event and returns the refreshed entity."""
        self.db.add(event)
        await self.db.commit()
        await self.db.refresh(event)
        return event

    # ------------------------------------------------------------------
    # READ
    # ------------------------------------------------------------------

    async def get_by_id(self, event_id: str) -> ChangeEvent | None:
        """Returns a change event by UUID primary key, or None."""
        stmt = select(ChangeEvent).where(ChangeEvent.id == event_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_competitor(
        self,
        competitor_id: str,
        limit: int | None = 100,
        category: str | None = None,
    ) -> list[ChangeEvent]:
        """Returns change events for a competitor, newest first.

        Optionally filter by category (e.g. 'Pricing', 'Features').
        """
        stmt = select(ChangeEvent).where(
            ChangeEvent.competitor_id == competitor_id
        )
        if category:
            stmt = stmt.where(ChangeEvent.category == category)
        stmt = stmt.order_by(ChangeEvent.created_at.desc()).limit(limit)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_by_snapshot(self, snapshot_id: str) -> list[ChangeEvent]:
        """Returns the changes found in one check."""
        stmt = select(ChangeEvent).where(ChangeEvent.snapshot_id == snapshot_id)
        return list((await self.db.execute(stmt)).scalars().all())

    async def count_by_competitor_since(self, user_id: str, since: datetime) -> dict[str, int]:
        """Counts the user's changes since a moment, by competitor ID."""
        from src.domains.competitors.models import Competitor

        stmt = (
            select(ChangeEvent.competitor_id, func.count())
            .join(Competitor, Competitor.id == ChangeEvent.competitor_id)
            .where(Competitor.user_id == user_id, ChangeEvent.created_at >= since)
            .group_by(ChangeEvent.competitor_id)
        )
        return dict((await self.db.execute(stmt)).tuples().all())

    async def get_recent_for_user(
        self,
        user_id: str,
        limit: int = 100,
        category: str | None = None,
        impact: str | None = None,
    ) -> list[ChangeEvent]:
        """Returns recent events only for competitors owned by the user."""
        from src.domains.competitors.models import Competitor

        stmt = (
            select(ChangeEvent)
            .join(Competitor, Competitor.id == ChangeEvent.competitor_id)
            .where(Competitor.user_id == user_id)
        )
        if category:
            stmt = stmt.where(ChangeEvent.category == category)
        if impact:
            stmt = stmt.where(ChangeEvent.impact_score == impact)
        stmt = stmt.order_by(ChangeEvent.created_at.desc()).limit(limit)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())
