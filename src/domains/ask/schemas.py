"""Ask domain — request, response and AI schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class AskTurn(BaseModel):
    """An earlier question of the same conversation, so follow-ups make sense."""

    question: str = Field(max_length=500)
    answer: str = Field(max_length=4000)


class AskRequest(BaseModel):
    """A question about the user's saved data."""

    question: str = Field(min_length=3, max_length=500)
    earlier: list[AskTurn] = Field(default_factory=list, max_length=5)
    utc_offset_minutes: int = Field(
        default=0, ge=-840, le=840, description="The user's time zone, so that 'this month' is theirs"
    )


class AskSource(BaseModel):
    """A saved record the answer is based on."""

    kind: Literal["price", "change", "report", "prices_now"]
    company_name: str
    text: str
    at: datetime


class AskResponse(BaseModel):
    """The answer and what it is based on."""

    answer: str
    sources: list[AskSource]


class GroundedAnswer(BaseModel):
    """Structured output expected from Gemini."""

    answer: str = Field(description="Direct answer in one to four short sentences of plain text")
    source_ids: list[str] = Field(
        description="IDs of the records the answer rests on, such as P1 or C3. Empty when none apply"
    )
