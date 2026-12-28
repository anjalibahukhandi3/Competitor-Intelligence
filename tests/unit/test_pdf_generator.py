"""Unit tests for the PDFReportGenerator module."""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from pypdf import PdfReader

from src.core.pdf.generator import (
    PDFGenerationError,
    PDFReportGenerator,
    _shorten,
    _to_list,
)
from src.domains.reports.models import Report


@pytest.fixture
def sample_report() -> Report:
    """Fixture providing a mock Report model populated with AI analysis data."""
    raw_ai = {
        "swot": {
            "strengths": ["Strong brand recognition", "Patented AI core"],
            "weaknesses": ["High tier price"],
            "opportunities": ["Global expansion"],
            "threats": ["New entrants"],
        },
        "research": {
            "target_customers": ["Enterprise", "Mid-market"],
            "primary_use_cases": ["Automated intelligence"],
            "key_differentiators": ["Real-time diff tracking"],
        },
        "pricing": {
            "pricing_model": "subscription",
            "has_free_tier": True,
            "has_enterprise_tier": True,
            "tiers": [
                {
                    "tier_name": "Pro",
                    "price": "$49/mo",
                    "billing_cycle": "monthly",
                    "key_features": ["Full tracking", "Daily alerts"],
                }
            ],
        },
        "news": {
            "overall_sentiment": "positive",
            "key_themes": ["Product launch"],
            "items": [
                {
                    "headline": "Acme launches v2",
                    "source": "Tech News",
                    "published_at": "2026-08-01",
                    "sentiment": "positive",
                    "summary": "Acme releases v2 platform.",
                }
            ],
        },
        "hiring": {
            "growth_signal": "hiring",
            "total_open_roles": 5,
            "top_departments": ["Engineering"],
            "postings": [
                {
                    "title": "Backend Dev",
                    "department": "Engineering",
                    "location": "Remote",
                    "inferred_skills": ["Python", "FastAPI"],
                }
            ],
        },
    }

    report = Report(
        id="rep-12345",
        competitor_id="comp-67890",
        summary="Acme Corp is accelerating product development in AI space.",
        strengths="- Brand recognition\n- Technology stack",
        weaknesses="- High cost",
        opportunities="- Market expansion",
        threats="- Aggressive rivals",
        pricing_analysis="Tiered subscription structure with free tier.",
        feature_analysis="Advanced tracking and real-time alerts.",
        market_position="Market Leader in SaaS intelligence.",
        raw_ai_response=json.dumps(raw_ai),
    )
    # Mock relationship
    mock_competitor = MagicMock()
    mock_competitor.company_name = "Acme Corporation"
    mock_competitor.website = "https://acme.example.com"
    report.competitor = mock_competitor
    return report


def test_pdf_generator_html_rendering(sample_report: Report) -> None:
    """Tests that HTML generation includes all 10 required report section elements."""
    generator = PDFReportGenerator()
    html = generator.generate_html(sample_report)

    assert "Acme Corporation" in html
    assert "Acme Corp is accelerating product development" in html
    assert "Executive Summary" in html
    assert "Competitor Overview" in html
    assert "Pricing Strategy" in html
    assert "Feature Comparison" in html
    # HTML-escaped variant due to Jinja autoescape
    assert "News" in html
    assert "Hiring" in html
    assert "SWOT Analysis" in html
    assert "Strategic Recommendations" in html
    # SWOT bullet points from raw_ai_response
    assert "Strong brand recognition" in html
    # Pricing from raw_ai_response
    assert "Pro" in html or "$49/mo" in html


def test_pdf_generator_renders_detected_changes_section(sample_report: Report) -> None:
    """Tests that ChangeEvent-like objects passed as `changes` render into a
    'Detected Changes' section with category, summary, and impact badge.
    """
    from datetime import datetime, timezone

    fake_change = MagicMock()
    fake_change.category = "Pricing"
    fake_change.summary = "Pro tier price increased from $29 to $39/mo."
    fake_change.impact_score = "High"
    fake_change.added_content = "New $39/mo Pro tier"
    fake_change.removed_content = "Old $29/mo Pro tier"
    fake_change.created_at = datetime(2026, 9, 1, tzinfo=timezone.utc)

    generator = PDFReportGenerator()
    html = generator.generate_html(sample_report, changes=[fake_change])

    assert "Detected Changes" in html
    assert "Pricing" in html
    assert "Pro tier price increased" in html
    assert "High Impact" in html


def test_pdf_generator_detected_changes_section_empty_state(sample_report: Report) -> None:
    """With no changes passed, the section must render a clear empty-state
    message rather than an empty or broken section.
    """
    generator = PDFReportGenerator()
    html = generator.generate_html(sample_report, changes=None)

    assert "Detected Changes" in html
    assert "No changes have been detected" in html


def test_pdf_generator_pdf_creation(sample_report: Report, tmp_path: Path) -> None:
    """Tests that generate_pdf writes a PDF file to the specified output directory."""
    generator = PDFReportGenerator()
    pdf_path_str = generator.generate_pdf(sample_report, output_dir=tmp_path)

    pdf_path = Path(pdf_path_str)
    assert pdf_path.exists()
    assert pdf_path.stat().st_size > 0
    assert pdf_path.suffix == ".pdf"


def test_pdf_generator_fallback(sample_report: Report, tmp_path: Path) -> None:
    """Tests fallback PDF writing when WeasyPrint is unavailable (missing GTK C-deps).

    Patches ``_try_load_weasyprint`` at the module level so the test does not
    need to import ``weasyprint`` (which crashes on Windows without GTK).
    """
    generator = PDFReportGenerator()
    # Patch the helper that loads WeasyPrint to return None (GTK not available)
    with patch("src.core.pdf.generator._try_load_weasyprint", return_value=None):
        pdf_path_str = generator.generate_pdf(sample_report, output_dir=tmp_path)

    pdf_path = Path(pdf_path_str)
    assert pdf_path.exists()
    assert pdf_path.stat().st_size > 0
    content = pdf_path.read_bytes()
    assert b"%PDF-1.4" in content


def test_to_namespace_renames_items_key() -> None:
    """Tests that _to_namespace renames the 'items' key to 'news_items' to prevent dict.items() collision."""
    from src.core.pdf.generator import _to_namespace

    raw = {
        "overall_sentiment": "positive",
        "key_themes": ["AI"],
        "items": [{"headline": "Test", "source": "Test Source", "sentiment": "positive", "summary": "Test"}],
    }
    result = _to_namespace(raw)
    assert isinstance(result, SimpleNamespace)
    assert hasattr(result, "news_items")
    assert not hasattr(result, "items")
    assert result.overall_sentiment == "positive"
    assert isinstance(result.news_items, list)
    assert result.news_items[0].headline == "Test"


def test_no_blank_pdf_is_saved_when_every_renderer_fails(sample_report: Report, tmp_path: Path) -> None:
    """Fails loudly, keeping an existing PDF, instead of writing an unreadable file."""
    existing = tmp_path / f"report_{sample_report.id}.pdf"
    existing.write_bytes(b"earlier good pdf")
    with (
        patch("src.core.pdf.generator._try_load_weasyprint", return_value=None),
        patch("src.core.pdf.plain_report.SimpleDocTemplate", side_effect=OSError("disk full")),
        pytest.raises(PDFGenerationError),
    ):
        PDFReportGenerator().generate_pdf(sample_report, output_dir=tmp_path)
    assert existing.read_bytes() == b"earlier good pdf"
    assert list(tmp_path.iterdir()) == [existing]


def test_fallback_accepts_text_that_looks_like_markup(sample_report: Report, tmp_path: Path) -> None:
    sample_report.summary = "It's a < b & c <para> or <b>unclosed \"text\""
    with patch("src.core.pdf.generator._try_load_weasyprint", return_value=None):
        path = PDFReportGenerator().generate_pdf(sample_report, output_dir=tmp_path)
    assert Path(path).stat().st_size > 1000


def test_recommendations_come_from_report_data(sample_report: Report) -> None:
    generator = PDFReportGenerator()
    assert "No recommendations were generated" in generator.generate_html(sample_report)

    raw = json.loads(sample_report.raw_ai_response)
    raw["recommendations"] = [{"title": "Offer a free plan", "description": "Acme has one."}]
    sample_report.raw_ai_response = json.dumps(raw)
    html = generator.generate_html(sample_report)
    assert "Offer a free plan" in html
    assert "No recommendations were generated" not in html


def test_text_helpers_clean_bullets_and_shorten_on_words() -> None:
    assert _to_list("• One\n- Two\n* Three\n-5% churn\n") == ["One", "Two", "Three", "-5% churn"]
    assert _to_list("plain text") == ["plain text"]
    assert _shorten("Short text.") == "Short text."
    assert _shorten("alpha beta gamma", limit=12) == "alpha beta…"


@pytest.fixture(params=["weasyprint", "plain"])
def read_pdf(request: pytest.FixtureRequest, tmp_path: Path):
    """Writes a report with one renderer and returns the text of its pages."""

    def read(report: Report, changes: list | None = None) -> list[str]:
        generator = PDFReportGenerator()
        if request.param == "plain":
            with patch("src.core.pdf.generator._try_load_weasyprint", return_value=None):
                path = generator.generate_pdf(report, tmp_path, changes)
        else:
            pytest.importorskip("weasyprint", exc_type=(ImportError, OSError))
            path = generator.generate_pdf(report, tmp_path, changes)
        return [" ".join(page.extract_text().split()) for page in PdfReader(path).pages]

    return read


def test_both_layouts_contain_the_evidence(sample_report: Report, read_pdf) -> None:
    raw = json.loads(sample_report.raw_ai_response)
    raw["pricing"]["source_urls"] = ["https://acme.example.com/pricing", "javascript:alert(1)"]
    raw["recommendations"] = [
        {"title": "Compare support", "description": "Before renewal."},
        "Plain text from an older report.",
    ]
    sample_report.raw_ai_response = json.dumps(raw)
    change = SimpleNamespace(
        category="Pricing",
        impact_score="High",
        created_at=None,
        summary="Pro tier price increased",
        added_content="$49",
        removed_content="$39",
    )

    text = " ".join(read_pdf(sample_report, [change]))

    for expected in [
        "Acme Corporation",
        "accelerating product development",
        "Real-time diff tracking",
        "$49/mo",
        "Daily alerts",
        "Acme launches v2",
        "Backend Dev",
        "FastAPI",
        "Pro tier price increased",
        "$39",
        "Strong brand recognition",
        "Compare support",
        "Plain text from an older report.",
        "https://acme.example.com/pricing",
    ]:
        assert expected in text
    assert "javascript:" not in text


def test_long_report_keeps_its_last_item(sample_report: Report, read_pdf) -> None:
    raw = json.loads(sample_report.raw_ai_response)
    raw["news"]["items"] = [
        {"headline": f"Product & pricing <update> {i}", "summary": "Details " * 40}
        for i in range(40)
    ]
    sample_report.raw_ai_response = json.dumps(raw)

    pages = read_pdf(sample_report)

    assert len(pages) > 2
    assert "Product & pricing <update> 39" in " ".join(pages)


def test_report_without_a_summary_is_not_published(sample_report: Report, tmp_path: Path) -> None:
    sample_report.summary = " "
    with pytest.raises(PDFGenerationError, match="summary"):
        PDFReportGenerator().generate_pdf(sample_report, tmp_path)
    assert not list(tmp_path.iterdir())
