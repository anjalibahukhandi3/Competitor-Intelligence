"""Pydantic v2 schemas for Competitor domain requests and responses."""

from datetime import datetime

from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    TypeAdapter,
    field_validator,
)

from src.domains.competitors.watching import MAX_WATCHED_PAGES, CheckInterval, PageKind, ProblemReason


class WatchedPage(BaseModel):
    """One page to check for changes."""

    url: str = Field(max_length=500, description="Full address of the page")
    label: str = Field(min_length=1, max_length=60, description="Name shown in the app")
    kind: PageKind = Field(description="Decides how a change on this page is filed")

    @field_validator("url")
    @classmethod
    def check_url(cls, value: str) -> str:
        return str(TypeAdapter(HttpUrl).validate_python(value.strip())).rstrip("/")


class UnreadPage(WatchedPage):
    """A watched page that the latest check could not read."""

    reason: ProblemReason
    since: datetime


class CompetitorCreate(BaseModel):
    """Schema for creating a new competitor profile."""

    company_name: str = Field(
        ..., min_length=2, description="Name of competitor company (min 2 chars)"
    )
    website: HttpUrl = Field(
        ..., description="Valid website domain or URL (e.g. https://example.com)"
    )
    industry: str | None = Field(
        default=None, description="Industry sector (optional)"
    )
    country: str | None = Field(
        default=None, description="Headquarters country (optional)"
    )
    description: str | None = Field(
        default=None, description="Brief description or notes (optional)"
    )
    is_own_company: bool = Field(
        default=False, description="True when this is the user's own company"
    )


class CompetitorUpdate(BaseModel):
    """Schema for updating an existing competitor profile (all fields optional)."""

    company_name: str | None = Field(
        default=None, min_length=2, description="Updated company name"
    )
    website: HttpUrl | None = Field(
        default=None, description="Updated website URL"
    )
    industry: str | None = Field(
        default=None, description="Updated industry sector"
    )
    country: str | None = Field(
        default=None, description="Updated country location"
    )
    description: str | None = Field(
        default=None, description="Updated notes/description"
    )
    is_active: bool | None = Field(
        default=None, description="Active status for automated tracking"
    )
    is_own_company: bool | None = Field(
        default=None, description="True marks this as the user's own company"
    )
    watched_pages: list[WatchedPage] | None = Field(
        default=None,
        min_length=1,
        max_length=MAX_WATCHED_PAGES,
        description="Pages to check; null goes back to the homepage and pricing page",
    )
    check_every_hours: CheckInterval | None = Field(
        default=None, description="Hours between automatic checks"
    )

    @field_validator("watched_pages")
    @classmethod
    def check_pages(cls, pages: list[WatchedPage] | None) -> list[WatchedPage] | None:
        if pages is None:
            return None
        if len({page.url for page in pages}) < len(pages):
            raise ValueError("Each page can only be listed once")
        for kind, name in (("homepage", "homepage"), ("pricing", "pricing page")):
            if sum(page.kind == kind for page in pages) > 1:
                raise ValueError(f"Only one page can be the {name}")
        return pages


class CompetitorResponse(BaseModel):
    """Schema for returning competitor details in API responses."""

    id: str
    user_id: str
    company_name: str
    website: str
    industry: str | None = None
    country: str | None = None
    description: str | None = None
    is_active: bool
    is_own_company: bool = False
    watched_pages: list[WatchedPage] = Field(
        validation_alias=AliasChoices("pages_to_watch", "watched_pages")
    )
    check_every_hours: int
    last_checked_at: datetime | None = Field(
        default=None, description="When the latest check was queued or started, whether or not it worked"
    )
    last_read_at: datetime | None = Field(
        default=None, description="When a check last got content from at least one page"
    )
    unread_pages: list[UnreadPage] = []
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CompetitorListResponse(BaseModel):
    """Paginated response wrapper for competitor lists."""

    items: list[CompetitorResponse]
    total: int
    page: int
    page_size: int


def own_company_first(company) -> tuple[bool, str]:
    """Sort key for company lists: the user's own company, then the rest by name."""
    return not company.is_own_company, company.company_name.casefold()
