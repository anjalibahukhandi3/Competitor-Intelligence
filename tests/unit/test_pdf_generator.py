"""Unit tests for the PDFReportGenerator module."""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from pypdf import PdfReader

from src.core.pdf.generator import PDFReportGenerator
from src.domains.reports.models import Report


@pytest.fixture
def sample_report() -> Report:
    """Fixture providing a mock Report model populated with AI analysis data."""
    raw_ai = {
        "recommendations": ["Compare support coverage before renewal."],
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
            "source_urls": ["https://acme.example.com/pricing"],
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


def test_pdf_content(sample_report: Report, tmp_path: Path) -> None:
    change = SimpleNamespace(
        category="Pricing",
        impact_score="High",
        created_at=None,
        summary="Pro tier price increased",
        added_content="$49",
        removed_content="$39",
    )
    path = PDFReportGenerator().generate_pdf(sample_report, tmp_path, [change])
    text = " ".join(page.extract_text() for page in PdfReader(path).pages)
    for expected in [
        "Acme Corporation",
        "accelerating product development",
        "Enterprise",
        "Real-time diff tracking",
        "$49/mo",
        "Daily alerts",
        "Acme launches v2",
        "Backend Dev",
        "FastAPI",
        "Pro tier price increased",
        "$39",
        "Strong brand recognition",
        "Compare support coverage",
        "https://acme.example.com/pricing",
    ]:
        assert expected in text


def test_long_report_preserves_final_item(
    sample_report: Report, tmp_path: Path
) -> None:
    raw = json.loads(sample_report.raw_ai_response)
    raw["news"]["items"] = [
        {"headline": f"Product & pricing <update> {i}", "summary": "Details " * 40}
        for i in range(40)
    ]
    sample_report.raw_ai_response = json.dumps(raw)
    pdf = PdfReader(PDFReportGenerator().generate_pdf(sample_report, tmp_path))
    assert len(pdf.pages) > 2
    assert "Product & pricing <update> 39" in " ".join(
        p.extract_text() for p in pdf.pages
    )


def test_missing_summary_cannot_publish(sample_report: Report, tmp_path: Path) -> None:
    sample_report.summary = ""
    with pytest.raises(ValueError, match="summary"):
        PDFReportGenerator().generate_pdf(sample_report, tmp_path)
    assert not list(tmp_path.glob("*.pdf"))
