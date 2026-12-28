"""PDF Report Generator — WeasyPrint & Jinja2 PDF compiler for competitive analysis.

Clean Architecture boundary
----------------------------
This core module renders HTML templates using Jinja2 and converts them into
professional consulting-style PDF documents via WeasyPrint.

Design decisions
----------------
- raw_ai_response JSON dicts are converted to SimpleNamespace objects via
  _to_namespace() so Jinja templates can access nested fields with dot-notation
  (e.g. ``news.items``, ``pricing.tiers``) without triggering Python's built-in
  ``dict.items()`` method.
- WeasyPrint is imported lazily inside generate_pdf() to keep module-level
  startup safe in environments where GTK/Pango C-libraries are absent.
  This also allows tests to patch ``src.core.pdf.generator.HTML`` cleanly.
- When WeasyPrint cannot run (e.g. Pango is missing on Windows) a plain but
  readable backup PDF is written with reportlab and an error is logged. If that
  fails too, PDFGenerationError is raised: a blank PDF is never saved.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import structlog
from jinja2 import Environment, FileSystemLoader

from src.domains.reports.models import Report
from src.exceptions import AppException

logger = structlog.get_logger(__name__)

TEMPLATES_DIR = Path(__file__).parent / "templates"
DEFAULT_OUTPUT_DIR = Path("storage") / "reports"

# Module-level alias so tests can patch ``src.core.pdf.generator.HTML``
# without needing to import weasyprint at module load time.
HTML: Any = None


def _try_load_weasyprint() -> Any:
    """Attempt to import weasyprint.HTML, returning None on failure."""
    try:
        from weasyprint import HTML as _HTML  # noqa: PLC0415
        return _HTML
    except (ImportError, OSError):
        return None


def _to_namespace(obj: Any) -> Any:
    """Recursively convert dicts and lists from JSON into SimpleNamespace objects.

    This allows Jinja2 templates to access dict fields via dot notation
    (e.g. ``{{ news.overall_sentiment }}`` or ``{{ news.news_items }}``)
    without accidentally resolving Python built-in dict methods like
    ``dict.items()`` when the template uses ``{{ news.items }}``.

    The JSON key ``items`` inside the news dict is renamed to ``news_items``
    to prevent shadowing the Python built-in attribute.
    """
    if isinstance(obj, dict):
        renamed: dict[str, Any] = {}
        for k, v in obj.items():
            # Rename the 'items' key inside news/hiring sub-dicts to avoid
            # clashing with dict.items() at the SimpleNamespace attribute level.
            new_key = "news_items" if k == "items" else k
            renamed[new_key] = _to_namespace(v)
        return SimpleNamespace(**renamed)
    elif isinstance(obj, list):
        return [_to_namespace(item) for item in obj]
    return obj


class PDFGenerationError(AppException):
    """Raised when no readable PDF could be produced for a report."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=500)


_BULLET_PREFIX = re.compile(r"^\s*(?:[•*\-–]\s+|•)")


def _to_list(value: Any) -> list[str]:
    """Normalises a list or multi-line string into clean bullet texts."""
    if not value:
        return []
    lines = value if isinstance(value, list) else str(value).splitlines()
    cleaned = (_BULLET_PREFIX.sub("", str(line)).strip() for line in lines if line)
    return [line for line in cleaned if line]


def _shorten(text: str, limit: int = 160) -> str:
    """Cuts text at a word boundary, adding an ellipsis only when it was cut."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(" ,.;:") + "…"


def _format_date(value: Any) -> str:
    """Formats ISO date strings and datetimes; other text is returned unchanged."""
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            return value
    return value.strftime("%B %d, %Y") if isinstance(value, datetime) else ""


class _BlockExtractor(HTMLParser):
    """Collects the text of rendered HTML as (tag, text) blocks for the backup PDF."""

    _SKIP = {"script", "style", "title"}
    _BLOCKS = {"h1", "h2", "h3", "h4", "p", "li", "div", "tr"}

    def __init__(self) -> None:
        super().__init__()
        self.blocks: list[tuple[str, str]] = []
        self._tag = "p"
        self._parts: list[str] = []
        self._skipping = False

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag in self._SKIP:
            self._skipping = True
        elif tag in self._BLOCKS:
            self.flush()
            self._tag = tag
        elif tag in {"td", "th"} and self._parts:
            self._parts.append(" | ")

    def handle_endtag(self, tag: str) -> None:
        if tag in self._SKIP:
            self._skipping = False
        elif tag in self._BLOCKS:
            self.flush()

    def handle_data(self, data: str) -> None:
        if not self._skipping:
            self._parts.append(data)

    def flush(self) -> None:
        text = " ".join("".join(self._parts).split()).strip(" |")
        if text:
            self.blocks.append((self._tag, text))
        self._parts = []
        self._tag = "p"


class PDFReportGenerator:
    """Generates professional PDF reports from Report ORM models."""

    def __init__(self, templates_dir: Path | str | None = None) -> None:
        self.templates_dir = Path(templates_dir) if templates_dir else TEMPLATES_DIR
        self.env = Environment(
            loader=FileSystemLoader(str(self.templates_dir)),
            autoescape=True,
        )
        self.env.filters["format_date"] = _format_date
        self._css_path = self.templates_dir / "styles.css"

    def _load_css(self) -> str:
        if self._css_path.exists():
            return self._css_path.read_text(encoding="utf-8")
        return ""

    def _extract_context(self, report: Report, changes: list[Any] | None = None) -> dict[str, Any]:
        """Extracts and formats template context variables from a Report model."""
        competitor_name = "Target Competitor"
        competitor_url = "N/A"
        if hasattr(report, "competitor") and report.competitor:
            competitor_name = getattr(report.competitor, "company_name", competitor_name)
            competitor_url = str(getattr(report.competitor, "website", competitor_url))

        created_date = report.created_at
        if isinstance(created_date, datetime):
            generated_at = created_date.strftime("%B %d, %Y")
        else:
            generated_at = datetime.now(UTC).strftime("%B %d, %Y")

        # Parse raw_ai_response if present for structured signals
        raw_data: dict[str, Any] = {}
        if report.raw_ai_response:
            try:
                parsed = json.loads(report.raw_ai_response)
                if isinstance(parsed, dict):
                    raw_data = parsed
            except Exception as exc:
                logger.warning(
                    "Failed to parse raw_ai_response JSON — structured sections will be empty",
                    report_id=report.id,
                    error=str(exc),
                )

        # SWOT parsing
        swot_data = raw_data.get("swot") or {}
        if not isinstance(swot_data, dict):
            swot_data = {}

        swot = SimpleNamespace(
            **{
                part: _to_list(swot_data.get(part)) or _to_list(getattr(report, part))
                for part in ("strengths", "weaknesses", "opportunities", "threats")
            }
        )

        raw_recommendations = raw_data.get("recommendations")
        recommendations = [
            SimpleNamespace(
                title=item.get("title") or "", description=item.get("description") or ""
            )
            for item in (raw_recommendations if isinstance(raw_recommendations, list) else [])
            if isinstance(item, dict) and (item.get("title") or item.get("description"))
        ]

        # Convert raw agent output dicts into SimpleNamespace trees for clean
        # Jinja2 dot-notation access (avoids dict.items() method collision).
        research = _to_namespace(raw_data.get("research")) if raw_data.get("research") else None
        news = _to_namespace(raw_data.get("news")) if raw_data.get("news") else None
        pricing = _to_namespace(raw_data.get("pricing")) if raw_data.get("pricing") else None
        hiring = _to_namespace(raw_data.get("hiring")) if raw_data.get("hiring") else None

        # Detected changes come from the existing snapshot/change-detection
        # pipeline (ChangeEvent rows), passed in by the caller — this method
        # only formats them for the template, it does not detect anything.
        changes_list = [
            SimpleNamespace(
                category=getattr(change, "category", "General"),
                summary=getattr(change, "summary", ""),
                impact_score=getattr(change, "impact_score", None) or "Medium",
                added_content=getattr(change, "added_content", None),
                removed_content=getattr(change, "removed_content", None),
                created_at=_format_date(getattr(change, "created_at", None)),
            )
            for change in (changes or [])
        ]

        return {
            "report_id": report.id,
            "competitor_name": competitor_name,
            "competitor_url": competitor_url,
            "generated_at": generated_at,
            "summary": report.summary or "",
            "market_position": report.market_position or "",
            "pricing_analysis": report.pricing_analysis or "",
            "feature_analysis": report.feature_analysis or "",
            "swot": swot,
            "research": research,
            "news": news,
            "pricing": pricing,
            "hiring": hiring,
            "changes": changes_list,
            "key_takeaways": [
                SimpleNamespace(title=title, description=_shorten(text))
                for title, text in (
                    ("Market Positioning", report.market_position),
                    ("Pricing Structure", report.pricing_analysis),
                )
                if text
            ],
            "recommendations": recommendations,
        }

    def generate_html(self, report: Report, changes: list[Any] | None = None) -> str:
        """Renders HTML string for the report using Jinja2 templates."""
        template = self.env.get_template("base.html")
        css_content = self._load_css()
        context = self._extract_context(report, changes=changes)
        context["css_content"] = css_content
        return template.render(**context)

    def generate_pdf(
        self,
        report: Report,
        output_dir: Path | str | None = None,
        changes: list[Any] | None = None,
    ) -> str:
        """Converts Report into a PDF file and returns the saved file path.

        Parameters
        ----------
        report:
            The Report ORM object containing AI analysis results.
        output_dir:
            Directory where PDF report files are stored. Defaults to ``storage/reports``.
        changes:
            Optional list of ``ChangeEvent`` rows (or any object exposing the
            same attributes) detected by the existing change-detection
            pipeline, rendered as a "Detected Changes" section.

        Returns
        -------
        str
            File path string to the generated PDF document (forward-slash delimited).

        Raises
        ------
        PDFGenerationError
            Neither WeasyPrint nor the reportlab backup could produce a PDF.
        """
        out_dir = Path(output_dir) if output_dir else DEFAULT_OUTPUT_DIR
        out_dir.mkdir(parents=True, exist_ok=True)

        filename = f"report_{report.id}.pdf"
        file_path = out_dir / filename
        # Written under a temporary name first, so a failed run never leaves a
        # broken file behind or damages an existing PDF.
        temp_path = out_dir / f"{filename}.tmp"

        html_content = self.generate_html(report, changes=changes)

        # Lazy import — allows test patching of ``src.core.pdf.generator.HTML``
        # and avoids crashing the module on environments without GTK C-libraries.
        weasyprint_html = _try_load_weasyprint()

        try:
            try:
                if weasyprint_html is None:
                    raise OSError("WeasyPrint could not load (is Pango installed?)")
                weasyprint_html(string=html_content).write_pdf(target=str(temp_path))
                logger.info("PDF report generated via WeasyPrint", pdf_path=str(file_path))
            except Exception as exc:  # noqa: BLE001 - any failure falls back to the plain PDF
                logger.error(
                    "WeasyPrint failed — writing plain backup PDF without the report design",
                    report_id=report.id,
                    error=str(exc),
                )
                self._write_fallback_pdf(file_path=temp_path, html_content=html_content)
            temp_path.replace(file_path)
        except Exception as exc:
            raise PDFGenerationError(
                f"Could not generate a PDF for report {report.id}: {exc}"
            ) from exc
        finally:
            temp_path.unlink(missing_ok=True)

        return str(file_path).replace("\\", "/")

    def _write_fallback_pdf(self, file_path: Path, html_content: str) -> None:
        """Writes the report text as a plain PDF with reportlab (no design or tables)."""
        from reportlab.lib.pagesizes import A4  # noqa: PLC0415
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet  # noqa: PLC0415
        from reportlab.platypus import Paragraph, SimpleDocTemplate  # noqa: PLC0415

        base = getSampleStyleSheet()
        body = ParagraphStyle("Body", parent=base["BodyText"], fontSize=10, leading=14)
        styles = {
            "h1": base["Title"],
            "h2": base["Heading2"],
            "h3": base["Heading3"],
            "h4": base["Heading4"],
            "li": ParagraphStyle("Item", parent=body, leftIndent=14, bulletIndent=4),
        }

        parser = _BlockExtractor()
        parser.feed(html_content)
        parser.close()
        parser.flush()

        # Text is escaped because reportlab parses paragraph text as markup.
        story = [
            Paragraph(escape(text), styles.get(tag, body), bulletText="•" if tag == "li" else None)
            for tag, text in parser.blocks
        ]
        SimpleDocTemplate(
            str(file_path),
            pagesize=A4,
            rightMargin=50,
            leftMargin=50,
            topMargin=50,
            bottomMargin=50,
        ).build(story)
        logger.info("Backup PDF written via reportlab")
