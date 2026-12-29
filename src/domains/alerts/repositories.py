"""Alerts — persistence layer only."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.domains.alerts.models import AlertDelivery, AlertSettings


class AlertRepository:
    """Database operations for alert settings and deliveries."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_settings(self, user_id: str) -> AlertSettings | None:
        """Returns the user's settings, or None when they never saved any."""
        return await self.db.get(AlertSettings, user_id)

    async def get_delivery(self, snapshot_id: str, channel: str) -> AlertDelivery | None:
        """Returns the message already recorded for a check and channel, or None."""
        statement = select(AlertDelivery).where(
            AlertDelivery.snapshot_id == snapshot_id, AlertDelivery.channel == channel
        )
        return (await self.db.execute(statement)).scalar_one_or_none()

    async def get_recent_deliveries(self, user_id: str, limit: int = 20) -> list[AlertDelivery]:
        """Returns the user's latest messages, newest first."""
        statement = (
            select(AlertDelivery)
            .where(AlertDelivery.user_id == user_id)
            .order_by(AlertDelivery.created_at.desc())
            .limit(limit)
        )
        return list((await self.db.execute(statement)).scalars().all())

    async def save(self, row: AlertSettings | AlertDelivery) -> None:
        """Inserts or updates a row."""
        self.db.add(row)
        await self.db.commit()
