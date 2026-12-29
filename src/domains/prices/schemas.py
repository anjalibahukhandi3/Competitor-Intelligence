"""Prices domain — response schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class PricePoint(BaseModel):
    """A plan's price on one date."""

    at: datetime
    amount: float = Field(description="Price per month")
    price: str = Field(description="Price as shown on the page")


class PlanHistory(BaseModel):
    """One plan's price over time, in one currency."""

    key: str
    name: str
    currency: str | None
    current_price: str | None = Field(description="Latest price as shown; None when the plan is gone")
    points: list[PricePoint]


class PriceMove(BaseModel):
    """One difference between two consecutive readings."""

    at: datetime
    plan: str
    kind: Literal["raised", "lowered", "added", "removed"]
    before: str | None = None
    after: str | None = None
    percent: float | None = None


class CompetitorPriceHistory(BaseModel):
    """Everything known about one competitor's prices."""

    competitor_id: str
    company_name: str
    is_own_company: bool
    first_read_at: datetime | None = None
    last_read_at: datetime | None = None
    plans: list[PlanHistory]
    moves: list[PriceMove] = Field(description="Newest first")


class PriceHistoryResponse(BaseModel):
    """Price history of all the caller's companies."""

    items: list[CompetitorPriceHistory]
