"""Promises domain — SQLAlchemy 2.0 declarative model."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from src.database import Base
from src.domains.evidence.job_state import JobStateMixin


class PromiseCheck(JobStateMixin, Base):
    """What one competitor claims, next to what its app reviews say."""

    __tablename__ = "promise_checks"

    app_store_url: Mapped[str | None] = mapped_column(String(200), nullable=True)
    app_name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rating: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="Average rating in that country's App Store"
    )
    reviews_read: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    reviews_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reviews_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    promises: Mapped[list[dict] | None] = mapped_column(
        JSON(none_as_null=True), nullable=True, comment="Claims with counts and a few reviews, without names"
    )
