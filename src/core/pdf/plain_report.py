"""PDF layout drawn with reportlab alone, for computers without Pango.

``PDFReportGenerator`` uses it when WeasyPrint cannot run.
"""

import json
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate

from src.domains.reports.models import Report


def _fonts() -> tuple[str, str]:
    for directory, normal, bold in [
        ("/usr/share/fonts/truetype/dejavu", "DejaVuSans.ttf", "DejaVuSans-Bold.ttf"),
        ("C:/Windows/Fonts", "arial.ttf", "arialbd.ttf"),
    ]:
        if all((Path(directory) / f).exists() for f in (normal, bold)):
            for name, file in [("Body", normal), ("Heading", bold)]:
                if name not in pdfmetrics.getRegisteredFontNames():
                    pdfmetrics.registerFont(TTFont(name, str(Path(directory) / file)))
            return "Body", "Heading"
    return "Helvetica", "Helvetica-Bold"


def _text(value: Any) -> str:
    if isinstance(value, list):
        return "  •  ".join(map(str, value))
    return "" if value is None else str(value).strip()


def _recommendation(item: Any) -> str:
    """Reads a title and description; older reports may hold plain text."""
    if isinstance(item, dict):
        return ": ".join(filter(None, (_text(item.get("title")), _text(item.get("description")))))
    return _text(item)


class PlainReportRenderer:
    """Draws a report from its database row and stored evidence."""

    def write(self, report: Report, file_path: Path, changes: list[Any] | None = None) -> None:
        """Writes the finished PDF to ``file_path``."""
        try:
            data = json.loads(report.raw_ai_response or "{}")
        except (TypeError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        company = report.competitor
        name = company.company_name if company else report.competitor_id
        date = (report.created_at or datetime.now(UTC)).strftime("%d %B %Y")
        regular, bold = _fonts()
        ink, blue, slate = "#142D46", "#135E70", "#41566A"
        story = []

        def add(value: Any, kind: str = "body") -> None:
            text = _text(value)
            if not text:
                return
            size, font, color, space = {
                "title": (27, bold, ink, 4),
                "section": (15, bold, ink, 11),
                "label": (10, bold, blue, 6),
                "meta": (9, regular, slate, 0),
                "body": (10.5, regular, ink, 0),
            }[kind]
            style = ParagraphStyle(
                kind,
                fontName=font,
                fontSize=size,
                leading=size * 1.4,
                textColor=HexColor(color),
                spaceBefore=space,
                spaceAfter=3.5,
                keepWithNext=kind in ("section", "label"),
            )
            story.append(Paragraph(escape(text).replace("\n", "<br/>"), style))

        def field(label: str, value: Any) -> None:
            if _text(value):
                add(label, "label")
                add(value)

        add(name, "title")
        add(
            date + "    /    " + (str(company.website) if company else report.id),
            "meta",
        )
        add("Executive Summary", "section")
        add(report.summary)
        sources: dict[str, list[str]] = {}
        for key, title, narrative in [
            ("research", "Competitor Overview", report.market_position),
            ("pricing", "Pricing Strategy", report.pricing_analysis),
            ("features", "Feature Comparison", report.feature_analysis),
            ("news", "News and coverage", None),
            ("hiring", "Hiring activity", None),
        ]:
            add(title, "section")
            add(narrative)
            info = data.get(key)
            if not isinstance(info, dict) or not info:
                if not narrative:
                    add("No evidence available for this section.", "meta")
                continue
            for url in info.get("source_urls") or []:
                if isinstance(url, str) and url.startswith(("http://", "https://")):
                    sources.setdefault(url, []).append(title)
            for k, label in [
                ("tagline", "Positioning"),
                ("target_customers", "Target customers"),
                ("primary_use_cases", "Use cases"),
                ("key_differentiators", "Differentiators"),
                ("tech_stack_signals", "Technology signals"),
                ("pricing_model", "Pricing model"),
                ("overall_sentiment", "Overall sentiment"),
                ("key_themes", "Themes"),
                ("growth_signal", "Hiring trend"),
                ("total_open_roles", "Open roles"),
                ("top_departments", "Departments"),
            ]:
                field(label, info.get(k))
            if key == "pricing":
                if (
                    info.get("source_urls")
                    and company
                    and str(company.website) in info["source_urls"]
                ):
                    add(
                        "The pricing page was unavailable. Pricing evidence comes from the homepage.",
                        "meta",
                    )
                for flag, label in [
                    ("has_free_tier", "Free plan"),
                    ("has_enterprise_tier", "Enterprise plan"),
                ]:
                    if flag in info:
                        add(
                            label + (" offered" if info[flag] else " not identified"),
                            "meta",
                        )
            for group, columns in [
                ("tiers", ["tier_name", "price", "billing_cycle", "key_features"]),
                (
                    "items",
                    ["headline", "source", "published_at", "sentiment", "summary"],
                ),
                (
                    "postings",
                    ["title", "department", "location", "posted_at", "inferred_skills"],
                ),
            ]:
                if group in info and not info[group]:
                    add(
                        {
                            "tiers": "No published plans identified.",
                            "items": "No relevant articles identified.",
                            "postings": "No individual postings identified.",
                        }[group],
                        "meta",
                    )
                for row in info.get(group) or []:
                    if isinstance(row, dict):
                        add(row.get(columns[0]), "label")
                        add(
                            "   /   ".join(
                                _text(row[c]) for c in columns[1:-1] if row.get(c)
                            ),
                            "meta",
                        )
                        if row.get(columns[-1]):
                            story[-1].keepWithNext = True
                            add(row.get(columns[-1]))
            if "confidence" in info:
                add(f"Extraction confidence   {_text(info['confidence'])} / 1", "meta")

        add("Detected Changes", "section")
        if not changes:
            add("No changes were supplied for this report.", "meta")
        for event in changes or []:
            when = event.created_at.strftime("%d %b %Y") if event.created_at else ""
            add(
                f"{event.category}   /   {event.impact_score or 'Unknown'} impact   /   {when}",
                "label",
            )
            add(event.summary)
            field("Added", event.added_content)
            field("Removed", event.removed_content)
        add("SWOT Analysis", "section")
        swot = data.get("swot") or {}
        for key in ("strengths", "weaknesses", "opportunities", "threats"):
            structured = swot.get(key) if isinstance(swot, dict) else None
            narrative = getattr(report, key, None)
            field(key.title(), narrative or structured or "No evidence available.")
            if narrative and isinstance(structured, list):
                for point in structured:
                    if _text(point).casefold() not in narrative.casefold():
                        add("•  " + _text(point))
        if data.get("recommendations"):
            add("Strategic Recommendations", "section")
            for i, item in enumerate(data["recommendations"], 1):
                add(f"{i}.  {_recommendation(item)}")
        if sources:
            add("Sources reviewed", "section")
            for url, sections in sources.items():
                field(" / ".join(dict.fromkeys(sections)), url)

        def page(canvas: Any, doc: Any) -> None:
            canvas.saveState()
            canvas.setFillColor(HexColor(blue))
            canvas.setFont(bold, 9)
            canvas.drawString(52, A4[1] - 42, "COMPETITOR INTELLIGENCE")
            canvas.setStrokeColor(HexColor("#B9CDD4"))
            canvas.line(52, A4[1] - 53, A4[0] - 52, A4[1] - 53)
            canvas.setFont(regular, 8)
            canvas.drawString(52, 32, report.id)
            canvas.drawRightString(A4[0] - 52, 32, f"{date}     /     {doc.page}")
            canvas.restoreState()

        buffer = BytesIO()
        document = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            title=f"{name} | Competitor Intelligence",
            leftMargin=46,
            rightMargin=46,
            topMargin=64,
            bottomMargin=52,
        )
        document.build(story, onFirstPage=page, onLaterPages=page)
        file_path.write_bytes(buffer.getvalue())
