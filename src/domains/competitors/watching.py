"""Which pages of a competitor are checked, and how often."""

from __future__ import annotations

from typing import Literal, TypedDict

PageKind = Literal["homepage", "pricing", "features", "product", "careers", "blog", "docs", "fees", "terms"]
CheckInterval = Literal[6, 12, 24, 72, 168]

DEFAULT_CHECK_HOURS = 24
#: Every page costs one crawl per check.
MAX_WATCHED_PAGES = 8


class PageToWatch(TypedDict):
    """One page as stored in ``competitors.watched_pages``."""

    url: str
    label: str
    kind: PageKind


def default_pages(website: str) -> list[PageToWatch]:
    """The pages watched until the user chooses others."""
    website = website.rstrip("/")
    return [
        {"url": website, "label": "Homepage", "kind": "homepage"},
        {"url": f"{website}/pricing", "label": "Pricing", "kind": "pricing"},
    ]


def pricing_url(pages: list[PageToWatch], website: str) -> str:
    """The page to read prices from, whether or not it is being watched."""
    chosen = next((page["url"] for page in pages if page["kind"] == "pricing"), None)
    return chosen or f"{website.rstrip('/')}/pricing"
