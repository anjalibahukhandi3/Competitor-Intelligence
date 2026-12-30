"""Render the same fictional reports shown in the Pages preview, without API calls."""

import json
import sys
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from src.core.pdf import PDFReportGenerator

# The demo intentionally uses fictional evidence, including reserved .example URLs.
EVIDENCE = {
    "Orbitdesk": (
        "Projects",
        "Project templates",
        "Product analyst",
        "Compare annual seat costs for teams of 10 and 50 before renewal.",
    ),
    "Finchflow": (
        "Support",
        "Queue management",
        "Solutions engineer",
        "Measure first response time on tickets routed across multiple queues.",
    ),
    "Northpaper": (
        "Documents",
        "Enterprise publishing",
        "Account executive",
        "Request a security review checklist for enterprise buyers.",
    ),
    "Pixeltrail": (
        "Analytics",
        "Cohort reporting",
        "Mobile engineer",
        "Compare the retention curves for two releases over the same period.",
    ),
    "Relaynest": (
        "Sales",
        "Team workflows",
        "Partnership manager",
        "Test a four-person team to identify the first paid requirement.",
    ),
    "Cedarview": (
        "Finance",
        "Forecast exports",
        "Technical writer",
        "Compare a CSV export with an existing monthly finance report.",
    ),
}


def render(stage: Path) -> None:
    examples = json.loads(
        (stage / "src/services/examples.json").read_text(encoding="utf-8")
    )
    generator = PDFReportGenerator()
    for row in examples:
        company = SimpleNamespace(**row["company"])
        report = SimpleNamespace(**row["report"])
        change = SimpleNamespace(**row["change"])
        report.competitor = company
        report.created_at = change.created_at = datetime.fromisoformat(
            report.created_at
        )
        report.summary = "Fictional example. " + report.summary
        change.added_content = change.removed_content = None
        department, feature, role, action = EVIDENCE[company.company_name]
        signals = {
            "research": {
                "source_urls": [company.website],
                "primary_use_cases": [feature],
                "target_customers": [f"{department} teams"],
            },
            "news": {
                "items": [
                    {
                        "headline": feature,
                        "source": "Sample product bulletin",
                        "summary": change.summary,
                        "published_at": change.created_at.date().isoformat(),
                    }
                ],
                "source_urls": [company.website + "/updates"],
            },
            "hiring": {
                "postings": [
                    {
                        "title": role,
                        "location": company.country,
                        "department": department,
                    }
                ],
                "total_open_roles": 1,
                "source_urls": [company.website + "/careers"],
            },
            "recommendations": [action],
        }
        if company.company_name == "Orbitdesk":
            signals["pricing"] = {
                "tiers": [
                    {
                        "tier_name": "Team",
                        "price": "$12 per seat per month",
                        "billing_cycle": "Annual commitment",
                    }
                ],
                "source_urls": [company.website + "/pricing"],
            }
            change.removed_content, change.added_content = (
                "$15 per seat",
                "$12 per seat",
            )
        report.raw_ai_response = json.dumps(signals)
        generator.generate_pdf(report, stage / "public/examples", [change])


if __name__ == "__main__":
    render(Path(sys.argv[1]))
