"""Comparison domain — response schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class ComparedPlan(BaseModel):
    """One plan of a company."""

    name: str
    price: str
    monthly_amount: float | None = None
    currency: str | None = None
    features: list[str] = Field(default_factory=list)


class ComparedCompany(BaseModel):
    """One column of the comparison. Lists are empty while nothing is known."""

    competitor_id: str
    company_name: str
    website: str
    is_own_company: bool
    prices_read_at: datetime | None = None
    report_created_at: datetime | None = None
    tagline: str | None = None
    plans: list[ComparedPlan] = Field(default_factory=list)
    lowest_paid_plan: ComparedPlan | None = None
    has_free_plan: bool | None = None
    pricing_model: str | None = None
    features: list[str] = Field(default_factory=list)
    target_customers: list[str] = Field(default_factory=list)
    open_roles: int | None = None
    hiring_departments: list[str] = Field(default_factory=list)
    hiring_trend: str | None = None
    changes_last_30_days: int = 0


class ComparisonResponse(BaseModel):
    """The user's own company first, then the competitors by name."""

    items: list[ComparedCompany]
