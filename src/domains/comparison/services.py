"""Comparison domain — puts the latest known facts of each company side by side."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from src.domains.comparison.schemas import ComparedCompany, ComparedPlan, ComparisonResponse
from src.domains.competitors.models import Competitor
from src.domains.competitors.repositories import CompetitorRepository
from src.domains.competitors.schemas import own_company_first
from src.domains.prices.models import PriceReading
from src.domains.prices.parsing import read_plans
from src.domains.prices.repositories import PriceReadingRepository
from src.domains.reports.models import Report
from src.domains.reports.repositories import ReportRepository
from src.domains.snapshots.repositories import ChangeEventRepository

CHANGE_PERIOD = timedelta(days=30)


def report_findings(report: Report | None) -> dict:
    """Returns the structured findings stored with a report, or {} when there are none."""
    try:
        findings = json.loads(report.raw_ai_response or "{}") if report else {}
    except ValueError:
        return {}
    return findings if isinstance(findings, dict) else {}


class ComparisonService:
    """Builds the comparison from reports, price readings and recorded changes."""

    def __init__(
        self,
        competitor_repository: CompetitorRepository,
        report_repository: ReportRepository,
        reading_repository: PriceReadingRepository,
        change_event_repository: ChangeEventRepository,
    ) -> None:
        self.competitor_repo = competitor_repository
        self.report_repo = report_repository
        self.reading_repo = reading_repository
        self.event_repo = change_event_repository

    async def compare(self, user_id: str) -> ComparisonResponse:
        """Returns one entry for each company the user follows."""
        competitors = await self.competitor_repo.get_by_user(user_id)
        reports = await self.report_repo.get_latest_completed_by_user(user_id)
        latest_reading = {
            reading.competitor_id: reading
            for reading in await self.reading_repo.get_by_user(user_id)
            if reading.tiers
        }
        change_counts = await self.event_repo.count_by_competitor_since(
            user_id, datetime.now(timezone.utc) - CHANGE_PERIOD
        )
        companies = [
            self._describe(
                competitor,
                reports.get(competitor.id),
                latest_reading.get(competitor.id),
                change_counts.get(competitor.id, 0),
            )
            for competitor in competitors
        ]
        companies.sort(key=own_company_first)
        return ComparisonResponse(items=companies)

    @staticmethod
    def _describe(
        competitor: Competitor, report: Report | None, reading: PriceReading | None, changes: int
    ) -> ComparedCompany:
        findings = report_findings(report)
        # A source that could not be reached is stored as null.
        research = findings.get("research") or {}
        pricing = findings.get("pricing") or {}
        hiring = findings.get("hiring") or {}

        tiers = reading.tiers if reading else []
        features = {t.get("tier_name"): t.get("key_features") or [] for t in tiers}
        plans = [
            ComparedPlan(
                name=plan.name,
                price=plan.price,
                monthly_amount=plan.amount,
                currency=plan.currency,
                features=features.get(plan.name.removesuffix(" (yearly)"), []),
            )
            for plan in read_plans(tiers)
        ]
        paid = [plan for plan in plans if plan.monthly_amount]
        has_free_plan = None
        if plans:
            has_free_plan = any(plan.monthly_amount == 0 for plan in plans)

        return ComparedCompany(
            competitor_id=competitor.id,
            company_name=competitor.company_name,
            website=competitor.website,
            is_own_company=competitor.is_own_company,
            prices_read_at=reading.captured_at if reading else None,
            report_created_at=report.created_at if report else None,
            tagline=research.get("tagline"),
            plans=plans,
            lowest_paid_plan=min(paid, key=lambda plan: plan.monthly_amount or 0, default=None),
            has_free_plan=has_free_plan,
            pricing_model=pricing.get("pricing_model"),
            features=research.get("key_differentiators") or [],
            target_customers=research.get("target_customers") or [],
            open_roles=hiring.get("total_open_roles"),
            hiring_departments=hiring.get("top_departments") or [],
            hiring_trend=hiring.get("growth_signal"),
            changes_last_30_days=changes,
        )
