"""The pages inside a snapshot, whichever way they were stored.

``competitor_snapshots.pages`` lists the pages of a check. The homepage and
pricing text stay in their own columns; other pages carry their text in the
list. Snapshots from before pages could be chosen have no list.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from src.domains.competitors.watching import PageKind
from src.domains.snapshots.models import CompetitorSnapshot
from src.domains.snapshots.schemas import ChangeCategory

CATEGORY_BY_KIND: dict[PageKind, ChangeCategory] = {
    "homepage": "Homepage",
    "pricing": "Pricing",
    "features": "Features",
    "product": "Product",
    "careers": "Hiring",
    "blog": "Marketing",
    "docs": "Documentation",
    "fees": "Pricing",
    "terms": "Documentation",
}


@dataclass(frozen=True)
class CapturedPage:
    """One page of a snapshot.

    ``content`` is None when the page has never been read and "" when it does
    not exist. ``picture`` is a file name in the competitor's picture folder.
    ``areas`` are the parts that changed since the snapshot before.
    """

    url: str
    label: str
    kind: PageKind
    content: str | None
    picture: str | None = None
    areas: dict | None = None

    @property
    def category(self) -> ChangeCategory:
        return CATEGORY_BY_KIND[self.kind]


def pages_of(snapshot: CompetitorSnapshot) -> list[CapturedPage]:
    """Returns the snapshot's pages in the order they were chosen."""
    columns = {"homepage": snapshot.homepage_content, "pricing": snapshot.pricing_content}
    if snapshot.pages is None:
        website = snapshot.source_url or ""
        return [
            CapturedPage(website, "Homepage", "homepage", columns["homepage"]),
            CapturedPage(f"{website}/pricing", "Pricing", "pricing", columns["pricing"]),
        ]
    return [
        CapturedPage(
            url=page["url"],
            label=page["label"],
            kind=page["kind"],
            content=columns[page["kind"]] if page["kind"] in columns else page.get("content"),
            picture=page.get("picture"),
            areas=page.get("areas"),
        )
        for page in snapshot.pages
    ]


def store_pages(snapshot: CompetitorSnapshot, pages: Sequence[CapturedPage]) -> None:
    """Writes the pages into the snapshot's columns."""
    text = {page.kind: page.content for page in pages}
    snapshot.homepage_content = text.get("homepage")
    snapshot.pricing_content = text.get("pricing")
    snapshot.pages = [
        {
            "url": page.url,
            "label": page.label,
            "kind": page.kind,
            "picture": page.picture,
            "areas": page.areas,
            **({} if page.kind in ("homepage", "pricing") else {"content": page.content}),
        }
        for page in pages
    ]
