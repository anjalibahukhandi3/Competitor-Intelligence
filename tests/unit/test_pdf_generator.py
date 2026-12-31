"""Unit tests for the PDFReportGenerator module."""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from pypdf import PdfReader

from src.core.pdf.content import build_content, shorten, to_list
from src.core.pdf.generator import PDFGenerationError, PDFReportGenerator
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
            "other_charges": [
                {"name": "Late payment", "product": "Card", "amount": "$15", "condition": "after 7 days", "quote": "Late payment: $15"},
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


def section_titles(report: Report, changes: list | None = None) -> list[str]:
    return [section.title for section in build_content(report, changes).sections]


def test_sections_come_in_reading_order(sample_report: Report) -> None:
    raw = json.loads(sample_report.raw_ai_response)
    raw["recommendations"] = [{"title": "Offer a free plan", "description": "Acme has one."}]
    raw["research"]["source_urls"] = ["https://acme.example.com"]
    sample_report.raw_ai_response = json.dumps(raw)
    change = SimpleNamespace(category="Pricing", summary="Pro costs more", impact_score="High",
                             added_content="$39", removed_content="$29", created_at=None)

    assert section_titles(sample_report, [change]) == [
        "Summary", "What to do next", "Prices and fees", "What they offer", "Market position",
        "What changed on their website", "In the news", "Hiring", "SWOT analysis", "Sources reviewed",
    ]


def test_missing_findings_are_named_and_never_guessed(sample_report: Report) -> None:
    sample_report.raw_ai_response = json.dumps({
        "news": {"overall_sentiment": "unknown", "key_themes": [], "items": []},
        "pricing": {"pricing_model": "unknown", "has_free_tier": False, "tiers": []},
        "hiring": None,
    })
    html = PDFReportGenerator().generate_html(sample_report)

    missing = build_content(sample_report).sections[-1]
    assert missing.title == "What we could not find"
    assert "A published price list" in missing.blocks[0].items
    assert "Open jobs" in missing.blocks[0].items
    # Earlier versions printed these when nothing had been found.
    for guess in ("Subscription", "Neutral", "Stable", "Steady", "unknown", "None listed"):
        assert guess not in html


def test_text_from_the_model_is_tidied(sample_report: Report) -> None:
    sample_report.summary = "**Acme** grew.\n\n## Fees\n• Loan fee ₹99 • Card fee ₹49"

    blocks = build_content(sample_report).sections[0].blocks

    assert [(block.kind, block.items) for block in blocks] == [
        ("text", ["Acme grew.", "Fees"]),
        ("list", ["Loan fee ₹99", "Card fee ₹49"]),
    ]


def test_a_change_recorded_twice_is_listed_once(sample_report: Report) -> None:
    change = SimpleNamespace(category="Pricing", summary="Pro costs more", impact_score="High",
                             added_content=None, removed_content=None, created_at=None)
    sections = {s.title: s for s in build_content(sample_report, [change, change]).sections}
    assert len(sections["What changed on their website"].blocks[0].items) == 1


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


def test_text_helpers_clean_bullets_and_shorten_on_words() -> None:
    assert to_list("• One\n- Two\n* Three\n-5% churn\n") == ["One", "Two", "Three", "-5% churn"]
    assert to_list("plain text") == ["plain text"]
    assert shorten("Short text.") == "Short text."
    assert shorten("alpha beta gamma", limit=12) == "alpha beta…"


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
        "Card: Late payment",
        "after 7 days",
        "Acme launches v2",
        "Backend Dev",
        "Backend Dev, Remote",
        "Pro tier price increased",
        "$39",
        "Brand recognition",
        "SWOT analysis",
        "Sources reviewed",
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
