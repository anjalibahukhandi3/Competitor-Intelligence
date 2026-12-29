"""Prices domain — SQLAlchemy 2.0 declarative model."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from src.database import Base


class PriceReading(Base):
    """The plans one competitor offered at one moment.

    A reading is taken when a check finds a pricing page it has not read before
    and whenever a report collects prices. ``tiers`` keeps the plans as they
    were shown; amounts are worked out when they are read (see ``parsing``).
    """

    __tablename__ = "price_readings"
    __table_args__ = (Index("ix_price_readings_competitor_captured", "competitor_id", "captured_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    competitor_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("competitors.id", ondelete="CASCADE"), nullable=False
    )
    snapshot_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("competitor_snapshots.id", ondelete="SET NULL"), nullable=True, index=True
    )
    page_hash: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="SHA256 of the pricing page text; empty for readings from reports"
    )
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    tiers: Mapped[list[dict]] = mapped_column(
        JSON, nullable=False, comment="Plans as shown: tier_name, price, billing_cycle, key_features"
    )
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
