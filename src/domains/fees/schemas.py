"""Fees domain — what the AI returns and what the API answers."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from src.domains.evidence.job_state import JobStatus

FeeUse = Literal["loan", "card", "merchant", "transfer", "other"]
ChargeKind = Literal["fixed", "percent", "percent_per_month", "percent_per_year"]
FeeMoment = Literal["always", "monthly", "yearly", "late", "early_repayment", "optional"]


class FeeDetails(BaseModel):
    """One fee. Descriptions are read by the AI as well."""

    product: str = Field(description="Product the fee belongs to, e.g. 'Personal loan'")
    use: FeeUse = Field(
        description="loan, card, merchant (a business accepting payments), transfer (sending money or wallet) or other"
    )
    name: str = Field(description="Name of the fee, e.g. 'Processing fee'. Interest is a fee too")
    charge: ChargeKind = Field(
        description="fixed for an amount of money; percent of the amount once; or percent for each month or year"
    )
    low: float | None = Field(
        default=None, description="Lowest figure. Equal to high for a single figure; null for 'up to'"
    )
    high: float | None = Field(
        default=None, description="Highest figure. Equal to low for a single figure; null for 'from'"
    )
    minimum: float | None = Field(default=None, description="Least amount of money a percent fee comes to")
    maximum: float | None = Field(default=None, description="Most money a percent fee comes to")
    currency: str | None = Field(
        default=None, description="ISO code such as INR when an amount of money is given, else null"
    )
    tax_extra: bool | None = Field(
        default=None, description="True if tax such as GST comes on top, false if included, null if not stated"
    )
    when: FeeMoment = Field(
        description=(
            "always (each loan, payment or transfer), monthly or yearly (rent or subscription), late (paid late "
            "or bounced), early_repayment (closed early) or optional (only for an extra the customer chooses)"
        )
    )
    condition: str | None = Field(default=None, description="Short limit, e.g. 'after 3 free transfers a month'")
    note: str | None = Field(
        default=None,
        description="Warning that does not change this fee, e.g. 'Your mobile operator may charge for the SMS'",
    )
    quote: str = Field(description="The exact words of the page that give every figure of this fee")


class FoundFee(FeeDetails):
    """A fee as returned by the AI."""

    page: int = Field(description="Number of the page the quote is on")


class FoundFees(BaseModel):
    """All fees the AI found."""

    fees: list[FoundFee]


class Fee(FeeDetails):
    """A fee whose quote and figures were found on the page."""

    id: str
    source_url: str


class FeePage(BaseModel):
    """A page that was asked for."""

    url: str
    label: str
    read: bool = Field(default=True, description="False when the page could not be opened")
    shortened: bool = Field(default=False, description="True when only the first part was read")


class CompanyFees(BaseModel):
    """The latest fees of one company."""

    competitor_id: str
    company_name: str
    is_own_company: bool
    read_at: datetime | None = None
    status: JobStatus = "idle"
    error: str | None = None
    pages: list[FeePage] = Field(default_factory=list)
    fees: list[Fee] = Field(default_factory=list)
    left_out: int = Field(default=0, description="Fees dropped because the page does not prove them")


class FeesResponse(BaseModel):
    """Every company the user follows, their own first."""

    items: list[CompanyFees]
    total: int
