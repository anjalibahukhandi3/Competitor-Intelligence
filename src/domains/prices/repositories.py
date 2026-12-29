"""Price readings — persistence layer only."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.domains.competitors.models import Competitor
from src.domains.prices.models import PriceReading


class PriceReadingRepository:
    """All database operations for the PriceReading entity."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, reading: PriceReading) -> PriceReading:
        """Persists a new reading."""
        self.db.add(reading)
        await self.db.commit()
        await self.db.refresh(reading)
        return reading

    async def get_by_user(self, user_id: str) -> list[PriceReading]:
        """Returns every reading of the user's competitors, oldest first."""
        statement = (
            select(PriceReading)
            .join(Competitor, Competitor.id == PriceReading.competitor_id)
            .where(Competitor.user_id == user_id)
            .order_by(PriceReading.captured_at)
        )
        return list((await self.db.execute(statement)).scalars().all())

    async def get_by_competitor(self, competitor_id: str) -> list[PriceReading]:
        """Returns a competitor's readings, oldest first."""
        statement = (
            select(PriceReading)
            .where(PriceReading.competitor_id == competitor_id)
            .order_by(PriceReading.captured_at)
        )
        return list((await self.db.execute(statement)).scalars().all())

    async def get_last_page_hash(self, competitor_id: str) -> str | None:
        """Returns the hash of the pricing page that was read last, or None."""
        statement = (
            select(PriceReading.page_hash)
            .where(PriceReading.competitor_id == competitor_id, PriceReading.page_hash.is_not(None))
            .order_by(PriceReading.captured_at.desc())
            .limit(1)
        )
        return (await self.db.execute(statement)).scalar_one_or_none()
