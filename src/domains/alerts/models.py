"""Alerts domain — SQLAlchemy 2.0 declarative models."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from src.database import Base

ALERT_STATUS_PENDING = "pending"
ALERT_STATUS_SENT = "sent"
ALERT_STATUS_FAILED = "failed"


class AlertSettings(Base):
    """What one user wants to hear about, and where. No row means no alerts."""

    __tablename__ = "alert_settings"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    rule: Mapped[str] = mapped_column(
        String(20), nullable=False, default="prices", server_default="prices",
        comment="Which changes to send: prices | important | all",
    )
    email_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    slack_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    slack_webhook_url: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="Secret: anyone who has it can post. Never returned by the API"
    )
    whatsapp_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    whatsapp_number: Mapped[str | None] = mapped_column(String(20), nullable=True)


class AlertDelivery(Base):
    """One message about one check through one channel. Prevents sending it twice."""

    __tablename__ = "alert_deliveries"
    __table_args__ = (UniqueConstraint("snapshot_id", "channel", name="uq_alert_deliveries_snapshot_channel"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    snapshot_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("competitor_snapshots.id", ondelete="CASCADE"), nullable=False
    )
    channel: Mapped[str] = mapped_column(String(20), nullable=False, comment="email | slack | whatsapp")
    title: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default=ALERT_STATUS_PENDING)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
