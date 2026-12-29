"""How prices moved between readings, and when a page is read at all."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

from src.ai.schemas import PricingAgentOutput, PricingTier
from src.domains.prices.models import PriceReading
from src.domains.prices.services import PriceReader, build_history, find_moves

START = datetime(2026, 1, 1, tzinfo=timezone.utc)
COMPANY = SimpleNamespace(id="c1", company_name="Orbitdesk", is_own_company=False)


def reading(day: int, **prices: str) -> PriceReading:
    return PriceReading(
        tiers=[{"tier_name": name, "price": price} for name, price in prices.items()],
        captured_at=START + timedelta(days=day),
    )


def test_moves_are_found_between_readings() -> None:
    moves = find_moves(
        [
            reading(0, Team="$20/mo", Basic="Free", Old="$5/mo"),
            reading(1),  # a page that loaded without prices
            reading(2, Team="$25/mo", Basic="$4/mo", New="$50/mo"),
            reading(3, Team="$15/mo", Basic="$4/mo", New="$50/mo"),
        ]
    )
    assert [(m.kind, m.plan, m.before, m.after, m.percent) for m in moves] == [
        ("raised", "Team", "$20/mo", "$25/mo", 25.0),
        ("raised", "Basic", "Free", "$4/mo", None),
        ("added", "New", None, "$50/mo", None),
        ("removed", "Old", "$5/mo", None, None),
        ("lowered", "Team", "$25/mo", "$15/mo", -40.0),
    ]


def test_another_currency_is_not_a_price_change() -> None:
    readings = [reading(0, Team="$20/mo"), reading(1, Team="€18/mo")]
    assert find_moves(readings) == []
    assert [p.amount for p in build_history(COMPANY, readings).plans[0].points] == [20.0]


def test_a_plan_that_is_gone_keeps_its_history_without_a_current_price() -> None:
    history = build_history(COMPANY, [reading(0, Team="$20/mo", Pro="$40/mo"), reading(1, Pro="$45/mo")])
    team, pro = history.plans
    assert (team.name, team.current_price, len(team.points)) == ("Team", None, 1)
    assert (pro.current_price, [p.amount for p in pro.points]) == ("$45/mo", [40.0, 45.0])
    assert history.last_read_at == START + timedelta(days=1)


async def test_a_page_is_only_read_again_when_it_changed_or_failed_before() -> None:
    repo, agent = AsyncMock(), AsyncMock()
    repo.create.side_effect = lambda r: r
    repo.get_last_page_hash.return_value = None
    agent.extract.return_value = PricingAgentOutput(
        tiers=[PricingTier(tier_name="Team", price="$20/mo")],
        has_free_tier=False, has_enterprise_tier=False, confidence=1,
    )
    reader = PriceReader(repo, agent)

    first = await reader.read_if_changed(COMPANY, "Team $20", "https://example.com/pricing", "s1")
    assert first.tiers[0]["price"] == "$20/mo"

    repo.get_last_page_hash.return_value = first.page_hash
    assert await reader.read_if_changed(COMPANY, "Team $20", "https://example.com/pricing", "s2") is None
    assert await reader.read_if_changed(COMPANY, "", "https://example.com/pricing", "s2") is None
    agent.extract.assert_awaited_once()
