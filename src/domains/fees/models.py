"""Fees domain — SQLAlchemy 2.0 declarative model."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, Integer
from sqlalchemy.orm import Mapped, mapped_column

from src.database import Base
from src.domains.evidence.job_state import JobStateMixin


class FeeReading(JobStateMixin, Base):
    """The fees found on one competitor's fee, terms and pricing pages."""

    __tablename__ = "fee_readings"

    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    pages: Mapped[list[dict] | None] = mapped_column(
        JSON(none_as_null=True), nullable=True, comment="Pages asked for: url, label, read, shortened"
    )
    fees: Mapped[list[dict] | None] = mapped_column(
        JSON(none_as_null=True), nullable=True, comment="Fees whose quote was found on a page"
    )
    left_out: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0", comment="Fees dropped for lack of proof"
    )
