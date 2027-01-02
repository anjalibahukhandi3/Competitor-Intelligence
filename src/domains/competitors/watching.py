"""Which pages of a competitor are checked, and how often."""

from __future__ import annotations

from typing import Literal, TypedDict

PageKind = Literal["homepage", "pricing", "features", "product", "careers", "blog", "docs", "fees", "terms"]
CheckInterval = Literal[6, 12, 24, 72, 168]

#: Why a page could not be read: the site refused, the page does not exist, the
#: address leads nowhere, Firecrawl itself failed, or anything else.
ProblemReason = Literal["blocked", "missing", "address", "service", "unreadable"]

DEFAULT_CHECK_HOURS = 24
#: Every page costs one crawl per check.
MAX_WATCHED_PAGES = 8


class PageToWatch(TypedDict):
    """One page as stored in ``competitors.watched_pages``."""

    url: str
    label: str
    kind: PageKind


class PageProblem(TypedDict):
    """A page the latest check could not read, as stored in ``competitors.page_problems``."""

    url: str
    reason: ProblemReason
    since: str


def default_pages(website: str) -> list[PageToWatch]:
    """The pages watched until the user chooses others."""
    website = website.rstrip("/")
    return [
        {"url": website, "label": "Homepage", "kind": "homepage"},
        {"url": f"{website}/pricing", "label": "Pricing", "kind": "pricing"},
    ]


def pricing_url(pages: list[PageToWatch], website: str) -> str:
    """The page to read prices from, whether or not it is being watched.

    The usual address is a guess, so a fees page the user added comes before it.
    """
    guess = f"{website.rstrip('/')}/pricing"
    by_kind = {page["kind"]: page["url"] for page in reversed(pages)}
    chosen = by_kind.get("pricing")
    if chosen in (None, guess):
        chosen = by_kind.get("fees")
    return chosen or guess
