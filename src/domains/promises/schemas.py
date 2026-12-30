"""Promises domain — what the AI returns and what the API answers."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from src.domains.evidence.job_state import JobStatus

Verdict = Literal["kept", "mixed", "broken", "not_enough_reviews"]


class FoundMatch(BaseModel):
    """A review that speaks about a claim, as returned by the AI."""

    review: int = Field(description="Number of the review")
    agrees: bool = Field(description="True when the review says the promise is kept, false when broken")
    words: str = Field(description="The exact words of the review that speak about this very point")
    names_person: bool = Field(description="True when the review contains a person's name")


class FoundClaim(BaseModel):
    """A claim as returned by the AI, with the reviews about it."""

    claim: str = Field(description="The promise in a few words, e.g. 'Instant refunds'")
    quote: str = Field(description="The exact words of the page that make the promise")
    matches: list[FoundMatch] = Field(description="Reviews about exactly this point; may be empty")


class FoundClaims(BaseModel):
    """All claims the AI found."""

    claims: list[FoundClaim]


class ReviewExcerpt(BaseModel):
    """One review about a promise. The reviewer's name is never stored."""

    id: str
    stars: int
    text: str
    date: datetime | None = None
    agrees: bool = Field(description="True when the review says the promise is kept")


class PromiseResult(BaseModel):
    """A promise and what the reviews say about it."""

    id: str
    claim: str
    quote: str
    source_url: str
    verdict: Verdict
    supporting: int
    against: int
    reviews: list[ReviewExcerpt] = Field(default_factory=list)


class CompanyPromises(BaseModel):
    """The latest promise check of one company."""

    competitor_id: str
    company_name: str
    is_own_company: bool
    app_store_url: str | None = None
    app_name: str | None = None
    checked_at: datetime | None = None
    status: JobStatus = "idle"
    error: str | None = None
    rating: float | None = Field(default=None, description="Average rating in that country's App Store")
    reviews_read: int = 0
    reviews_from: datetime | None = None
    reviews_to: datetime | None = None
    promises: list[PromiseResult] = Field(default_factory=list)


class PromisesResponse(BaseModel):
    """Every company the user follows, their own first."""

    items: list[CompanyPromises]
    total: int


class PromiseCheckRequest(BaseModel):
    """Which app to read reviews of; the saved one when left out."""

    app_store_url: str | None = Field(default=None, max_length=500)
