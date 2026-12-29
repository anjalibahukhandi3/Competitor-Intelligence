"""Prices domain — recording prices and describing how they moved."""

from __future__ import annotations

import hashlib
import uuid

import structlog

from src.ai.agents.pricing import PricingAgent
from src.domains.competitors.models import Competitor
from src.domains.competitors.repositories import CompetitorRepository
from src.domains.prices.models import PriceReading
from src.domains.prices.parsing import PlanPrice, read_plans
from src.domains.prices.repositories import PriceReadingRepository
from src.domains.prices.schemas import (
    CompetitorPriceHistory,
    PlanHistory,
    PriceHistoryResponse,
    PriceMove,
    PricePoint,
)

logger = structlog.get_logger(__name__)


def find_moves(readings: list[PriceReading]) -> list[PriceMove]:
    """Lists what changed between consecutive readings, oldest first.

    A reading without plans says nothing about the prices (the page may have
    loaded badly), so it is skipped.
    """
    moves: list[PriceMove] = []
    before: dict[str, PlanPrice] | None = None
    for reading in readings:
        after = {plan.key: plan for plan in read_plans(reading.tiers)}
        if not after:
            continue
        if before is not None:
            moves.extend(_compare(before, after, reading))
        before = after
    return moves


def _compare(
    before: dict[str, PlanPrice], after: dict[str, PlanPrice], reading: PriceReading
) -> list[PriceMove]:
    at = reading.captured_at
    moves = []
    for key, new in after.items():
        old = before.get(key)
        if old is None:
            moves.append(PriceMove(at=at, plan=new.name, kind="added", after=new.price))
            continue
        if old.amount is None or new.amount is None or old.amount == new.amount:
            continue
        # A free plan has no currency. Otherwise the site may just have shown
        # another country's prices.
        if old.currency and new.currency and old.currency != new.currency:
            continue
        moves.append(
            PriceMove(
                at=at,
                plan=new.name,
                kind="raised" if new.amount > old.amount else "lowered",
                before=old.price,
                after=new.price,
                percent=round((new.amount - old.amount) / old.amount * 100, 1) if old.amount else None,
            )
        )
    moves.extend(
        PriceMove(at=at, plan=old.name, kind="removed", before=old.price)
        for key, old in before.items()
        if key not in after
    )
    return moves


def build_history(competitor: Competitor, readings: list[PriceReading]) -> CompetitorPriceHistory:
    """Turns a competitor's readings, oldest first, into one line per plan."""
    readings = [reading for reading in readings if reading.tiers]
    plans: dict[str, PlanHistory] = {}
    latest: dict[str, PlanPrice] = {}
    for reading in readings:
        latest = {plan.key: plan for plan in read_plans(reading.tiers)}
        for key, plan in latest.items():
            history = plans.setdefault(
                key,
                PlanHistory(key=key, name=plan.name, currency=plan.currency, current_price=None, points=[]),
            )
            history.name = plan.name
            if plan.amount is None:
                continue
            if history.currency is None:
                history.currency = plan.currency
            elif plan.currency not in (None, history.currency):
                continue
            history.points.append(
                PricePoint(at=reading.captured_at, amount=plan.amount, price=plan.price)
            )
    for key, history in plans.items():
        history.current_price = latest[key].price if key in latest else None

    return CompetitorPriceHistory(
        competitor_id=competitor.id,
        company_name=competitor.company_name,
        is_own_company=competitor.is_own_company,
        first_read_at=readings[0].captured_at if readings else None,
        last_read_at=readings[-1].captured_at if readings else None,
        plans=list(plans.values()),
        moves=find_moves(readings)[::-1],
    )


class PriceHistoryService:
    """Answers questions about how prices developed."""

    def __init__(
        self, reading_repository: PriceReadingRepository, competitor_repository: CompetitorRepository
    ) -> None:
        self.reading_repo = reading_repository
        self.competitor_repo = competitor_repository

    async def get_history(self, user_id: str) -> PriceHistoryResponse:
        """Returns the price history of every company the user follows."""
        by_competitor: dict[str, list[PriceReading]] = {}
        for reading in await self.reading_repo.get_by_user(user_id):
            by_competitor.setdefault(reading.competitor_id, []).append(reading)
        competitors = await self.competitor_repo.get_by_user(user_id)
        return PriceHistoryResponse(
            items=[build_history(c, by_competitor.get(c.id, [])) for c in competitors]
        )


class PriceReader:
    """Reads the plans from a pricing page that a check has just captured."""

    def __init__(
        self, reading_repository: PriceReadingRepository, pricing_agent: PricingAgent | None = None
    ) -> None:
        self.reading_repo = reading_repository
        self.agent = pricing_agent or PricingAgent()

    async def read_if_changed(
        self, competitor: Competitor, page_text: str | None, page_url: str, snapshot_id: str
    ) -> PriceReading | None:
        """Saves a reading unless this exact page has been read already.

        Compared by the page's hash, so a page the AI could not read is tried
        again at the next check even if nothing on it changed since.
        """
        if not page_text:
            return None
        page_hash = hashlib.sha256(page_text.encode("utf-8")).hexdigest()
        if await self.reading_repo.get_last_page_hash(competitor.id) == page_hash:
            return None

        pricing = await self.agent.extract(competitor.company_name, page_url, page_text)
        return await self.reading_repo.create(
            PriceReading(
                id=str(uuid.uuid4()),
                competitor_id=competitor.id,
                snapshot_id=snapshot_id,
                page_hash=page_hash,
                source_url=page_url,
                tiers=[tier.model_dump(mode="json") for tier in pricing.tiers],
            )
        )
