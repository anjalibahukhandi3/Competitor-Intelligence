"""What a report says, in reading order, independent of how it is drawn.

Both PDF layouts draw the sections built here, so they always say the same.
A detail that was not found is left out or listed under "What we could not
find". Nothing is filled in with a guess.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal

import structlog

from src.domains.reports.models import Report

logger = structlog.get_logger(__name__)

BlockKind = Literal["text", "list", "facts", "table", "cards", "steps", "swot", "note"]

#: Printed at the end of every report.
ABOUT = (
    "This report was written by AI from the public pages listed above. "
    "Check prices and other key facts with the company before you act on them."
)

#: Values the agents use for "not found".
_UNKNOWN = frozenset({"", "unknown", "n/a", "na", "none", "null", "not specified", "not stated", "not available", "not found"})
_BULLET = re.compile(r"^\s*(?:[•*\-–]\s+|•|\d{1,2}[.)]\s+)")
_INLINE_BULLET = re.compile(r"\s+•\s+")
_MARKDOWN = re.compile(r"\*\*|__|`|^\s*#{1,6}\s+", re.MULTILINE)
_MAX_QUOTE = 280

_PRICING_MODELS = {
    "subscription": "Subscription",
    "usage-based": "Pay for what you use",
    "one-time": "One-time payment",
    "freemium": "Free to start, paid upgrades",
}
_BILLING = {"monthly": "Monthly", "annual": "Yearly", "one-time": "Once", "custom": "By agreement"}
_HIRING = {"hiring": "Growing", "stable": "Steady", "contracting": "Shrinking"}


@dataclass
class Block:
    """One piece of a section. ``items`` depends on the kind: see ``build_content``."""

    kind: BlockKind
    items: list[Any]
    title: str = ""
    columns: list[str] = field(default_factory=list)


@dataclass
class Card:
    title: str
    meta: str = ""
    text: str = ""
    before: str = ""
    after: str = ""


@dataclass
class Section:
    title: str
    blocks: list[Block]


@dataclass
class ReportContent:
    company: str
    website: str
    date: str
    sections: list[Section]


def clean(value: Any) -> str:
    """Plain text without Markdown marks. Placeholder words such as "unknown" become empty."""
    if value is None:
        return ""
    text = _MARKDOWN.sub("", str(value)).strip()
    return "" if text.casefold().rstrip(".") in _UNKNOWN else text


def to_list(value: Any) -> list[str]:
    """Reads a list, or text with one point per line, into points without bullets or repeats."""
    if not value:
        return []
    lines = value if isinstance(value, list) else _INLINE_BULLET.sub("\n", str(value)).splitlines()
    points = (clean(_BULLET.sub("", str(line))) for line in lines if line)
    return list(dict.fromkeys(point for point in points if point))


def shorten(text: str, limit: int = _MAX_QUOTE) -> str:
    """Cuts text at a word boundary, adding an ellipsis only when it was cut."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(" ,.;:") + "…"


def format_date(value: Any) -> str:
    """Writes dates as 5 January 2026; other text is returned unchanged."""
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            return clean(value)
    return f"{value.day} {value:%B %Y}" if isinstance(value, datetime) else ""


def prose(value: Any) -> list[Block]:
    """Turns written analysis into paragraphs and bullet lists, in their order."""
    blocks: list[Block] = []
    for line in _INLINE_BULLET.sub("\n• ", str(value or "")).splitlines():
        text = clean(_BULLET.sub("", line))
        if not text:
            continue
        kind: BlockKind = "list" if _BULLET.match(line) else "text"
        if blocks and blocks[-1].kind == kind:
            blocks[-1].items.append(text)
        else:
            blocks.append(Block(kind, [text]))
    return blocks


def _load(report: Report) -> dict[str, Any]:
    """The stored agent results, keeping only the parts that have the expected shape."""
    try:
        data = json.loads(report.raw_ai_response or "{}")
    except (TypeError, ValueError) as exc:
        logger.warning("Stored report data is unreadable", report_id=report.id, error=str(exc))
        return {}
    return data if isinstance(data, dict) else {}


def _rows(value: Any) -> list[dict[str, Any]]:
    return [row for row in value if isinstance(row, dict)] if isinstance(value, list) else []


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _joined(parts: Iterable[Any], separator: str = " · ") -> str:
    return separator.join(filter(None, map(clean, parts)))


def _list_block(title: str, value: Any) -> list[Block]:
    points = to_list(value)
    return [Block("list", points, title)] if points else []


def _facts(pairs: Iterable[tuple[str, Any]]) -> list[Block]:
    known = [(label, clean(value)) for label, value in pairs if clean(value)]
    return [Block("facts", known)] if known else []


def _recommendations(data: dict[str, Any]) -> list[Block]:
    steps = []
    raw = data.get("recommendations")
    for item in raw if isinstance(raw, list) else []:
        # Older reports hold plain text instead of a title and a description.
        item = item if isinstance(item, dict) else {"description": item}
        step = (clean(item.get("title")), clean(item.get("description")))
        if any(step):
            steps.append(step)
    return [Block("steps", steps)] if steps else []


def _pricing(report: Report, pricing: dict[str, Any], website: str) -> list[Block]:
    tiers = _rows(pricing.get("tiers"))
    blocks = prose(report.pricing_analysis)
    if tiers:
        # "No" is only a finding when plans were read.
        blocks += _facts([
            ("How they charge", _PRICING_MODELS.get(pricing.get("pricing_model"), "")),
            ("Free plan", "Yes" if pricing.get("has_free_tier") else "None listed"),
            ("Custom plan for large companies", "Yes" if pricing.get("has_enterprise_tier") else ""),
        ])
        blocks.append(Block("table", [
            [
                clean(tier.get("tier_name")) or "Unnamed",
                clean(tier.get("price")) or "Not stated",
                _BILLING.get(tier.get("billing_cycle"), "Not stated"),
                to_list(tier.get("key_features")),
            ]
            for tier in tiers
        ], columns=["Plan or product", "Price", "Billed", "What it includes"]))
    charges = [
        [
            ": ".join(filter(None, (clean(charge.get("product")), clean(charge.get("name"))))),
            clean(charge.get("amount")),
            clean(charge.get("condition")) or "None stated",
        ]
        for charge in _rows(pricing.get("other_charges"))
        if clean(charge.get("name")) and clean(charge.get("amount"))
    ]
    if charges:
        blocks.append(Block("table", charges, "Other charges", ["Charge", "Amount", "Condition"]))
    pages = [str(url).rstrip("/") for url in pricing.get("source_urls") or []]
    if website and pages == [website.rstrip("/")]:
        blocks.append(Block("note", ["No separate pricing page could be read, so this comes from the homepage."]))
    return blocks


def _change_cards(changes: list[Any]) -> list[Card]:
    cards: dict[tuple[str, str], Card] = {}
    for change in changes:
        summary = clean(getattr(change, "summary", ""))
        impact = clean(getattr(change, "impact_score", ""))
        category = clean(getattr(change, "category", "")) or "General"
        # The same change can be recorded again on a later check. The first one listed is kept.
        cards.setdefault((category, summary), Card(
            title=summary or category,
            meta=_joined([
                category if summary else "",
                f"{impact} impact" if impact else "",
                format_date(getattr(change, "created_at", None)),
            ]),
            before=shorten(clean(getattr(change, "removed_content", None))),
            after=shorten(clean(getattr(change, "added_content", None))),
        ))
    return list(cards.values())


def _news(news: dict[str, Any]) -> list[Block]:
    cards = [
        Card(
            title=clean(item.get("headline")) or clean(item.get("summary")),
            meta=_joined([item.get("source"), format_date(item.get("published_at"))]),
            text=clean(item.get("summary")) if clean(item.get("headline")) else "",
        )
        for item in _rows(news.get("items"))
        if clean(item.get("headline")) or clean(item.get("summary"))
    ]
    if not cards:
        return []
    return [*_list_block("Main topics", news.get("key_themes")), Block("cards", cards, "Articles")]


def _hiring(hiring: dict[str, Any]) -> list[Block]:
    postings = _rows(hiring.get("postings"))
    blocks = _facts([
        # Job boards disagree widely on a company's total, so only the ads that were read are counted.
        ("Job ads we read", len(postings) or ""),
        ("Hiring trend", _HIRING.get(hiring.get("growth_signal"), "")),
        ("Hiring most in", ", ".join(to_list(hiring.get("top_departments")))),
    ])
    teams: dict[str, list[str]] = {}
    for job in postings:
        title, location = clean(job.get("title")), clean(job.get("location"))
        if title:
            teams.setdefault(clean(job.get("department")) or "Not stated", []).append(
                f"{title}, {location}" if location else title
            )
    if teams:
        # Skills are left out: the AI infers them from the job title.
        rows = sorted(teams.items(), key=lambda team: -len(team[1]))
        blocks.append(Block("table", [[team, jobs] for team, jobs in rows], columns=["Team", "Jobs"]))
    return blocks


def _swot(report: Report, swot: dict[str, Any], company: str) -> list[Block]:
    quadrants = [
        (heading, key, points)
        for key, heading in (
            ("strengths", f"Strengths of {company}"),
            ("weaknesses", f"Weaknesses of {company}"),
            ("opportunities", "Opportunities"),
            ("threats", "Threats"),
        )
        # The website shows the report's own fields, so they come first.
        if (points := to_list(getattr(report, key)) or to_list(swot.get(key)))
    ]
    return [Block("swot", quadrants)] if quadrants else []


def _sources(data: dict[str, Any]) -> list[Block]:
    """The pages behind the findings, each listed once under the first section that used it."""
    seen: set[str] = set()
    blocks = []
    for key, title in (
        ("research", "Product and market position"),
        ("pricing", "Prices and fees"),
        ("news", "News"),
        ("hiring", "Hiring"),
    ):
        urls = []
        for url in _dict(data.get(key)).get("source_urls") or []:
            if isinstance(url, str) and url.startswith(("http://", "https://")) and url.rstrip("/") not in seen:
                seen.add(url.rstrip("/"))
                urls.append(url)
        blocks += [Block("list", urls, title)] if urls else []
    return blocks


def build_content(report: Report, changes: list[Any] | None = None) -> ReportContent:
    """Arranges a report for a reader who may stop after the first page.

    Block items by kind: ``text``, ``list`` and ``note`` hold strings, ``facts``
    and ``steps`` hold pairs, ``table`` holds rows, ``cards`` holds ``Card`` and
    ``swot`` holds (heading, key, points).
    """
    data = _load(report)
    research, pricing, news, hiring = (
        _dict(data.get(key)) for key in ("research", "pricing", "news", "hiring")
    )
    competitor = report.competitor
    company = competitor.company_name if competitor else "This company"
    website = str(competitor.website or "") if competitor else ""
    change_cards = _change_cards(changes or [])
    swot = _swot(report, _dict(data.get("swot")), company)

    candidates = [
        ("Summary", prose(report.summary), ""),
        ("What to do next", _recommendations(data), "Recommended actions"),
        ("Prices and fees", _pricing(report, pricing, website), "Prices and fees"),
        ("What they offer", [
            *prose(report.feature_analysis),
            *_list_block("What people use it for", research.get("primary_use_cases")),
            *_list_block("What they say sets them apart", research.get("key_differentiators")),
        ], "Products and features"),
        ("Market position", [
            *prose(report.market_position),
            *_facts([("In their own words", research.get("tagline"))]),
            *_list_block("Who they sell to", research.get("target_customers")),
        ], "Market position"),
        ("What changed on their website", [Block("cards", change_cards)] if change_cards else [],
         "Changes on their website: none were recorded before this report"),
        ("In the news", _news(news), "Recent news"),
        ("Hiring", _hiring(hiring), "Open jobs"),
        ("SWOT analysis", swot, "Strengths and weaknesses"),
    ]
    sections = [Section(title, blocks) for title, blocks, _ in candidates if blocks]
    missing = [label for _, blocks, label in candidates if not blocks and label]
    if pricing and not _rows(pricing.get("tiers")) and not _rows(pricing.get("other_charges")) and report.pricing_analysis:
        missing.insert(0, "A published price list")
    if missing:
        sections.append(Section("What we could not find", [Block("list", missing)]))
    if sources := _sources(data):
        sections.append(Section("Sources reviewed", sources))

    return ReportContent(
        company=company,
        website=website,
        date=format_date(report.created_at or datetime.now(UTC)),
        sections=sections,
    )
