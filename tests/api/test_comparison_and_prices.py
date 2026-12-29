"""Comparison and price history against the real test database."""

import json
from datetime import datetime, timedelta, timezone

import pytest

from src.database import async_session_maker
from src.domains.prices.models import PriceReading
from src.domains.reports.models import Report
from tests.helpers import add_competitor, signed_in_client

pytestmark = pytest.mark.usefixtures("test_database")

NOW = datetime.now(timezone.utc)


async def save(*rows) -> None:
    async with async_session_maker() as session:
        session.add_all(rows)
        await session.commit()


def reading(competitor_id: str, days_ago: int, price: str) -> PriceReading:
    return PriceReading(
        competitor_id=competitor_id,
        captured_at=NOW - timedelta(days=days_ago),
        tiers=[
            {"tier_name": "Free", "price": "$0", "key_features": []},
            {"tier_name": "Team", "price": price, "key_features": ["Unlimited boards"]},
        ],
    )


async def test_comparison_shows_own_company_first_with_the_latest_facts() -> None:
    client, _ = await signed_in_client()
    rival = await add_competitor(client, "Aardvark")
    await add_competitor(client, "My Shop", is_own_company=True)
    findings = {
        "research": {"tagline": "Plan together", "key_differentiators": ["Fast"], "target_customers": ["SMBs"]},
        "pricing": None,
        "hiring": {"total_open_roles": 7, "top_departments": ["Sales"], "growth_signal": "hiring"},
    }
    await save(
        reading(rival["id"], 9, "$20/mo"),
        reading(rival["id"], 1, "$25/mo"),
        Report(competitor_id=rival["id"], status="completed", raw_ai_response="old", created_at=NOW - timedelta(days=5)),
        Report(competitor_id=rival["id"], status="completed", raw_ai_response=json.dumps(findings)),
        Report(competitor_id=rival["id"], status="failed", created_at=NOW + timedelta(days=1)),
    )

    mine, other = (await client.get("/comparison")).json()["items"]

    assert (mine["company_name"], mine["is_own_company"], mine["plans"], mine["has_free_plan"]) == (
        "My Shop", True, [], None,
    )
    assert other["lowest_paid_plan"]["price"] == "$25/mo"
    assert other["lowest_paid_plan"]["features"] == ["Unlimited boards"]
    assert other["has_free_plan"] is True
    assert (other["open_roles"], other["hiring_trend"], other["features"]) == (7, "hiring", ["Fast"])


async def test_only_one_company_can_be_your_own() -> None:
    client, _ = await signed_in_client()
    first = await add_competitor(client, "First", is_own_company=True)
    second = await add_competitor(client, "Second", is_own_company=True)

    async def own() -> list[str]:
        items = (await client.get("/competitors/")).json()["items"]
        return [c["company_name"] for c in items if c["is_own_company"]]

    assert await own() == ["Second"]
    assert (await client.patch(f"/competitors/{first['id']}", json={"is_own_company": True})).status_code == 200
    assert await own() == ["First"]
    await client.patch(f"/competitors/{second['id']}", json={"is_own_company": False})
    assert await own() == ["First"]


async def test_price_history_belongs_to_its_owner() -> None:
    client, _ = await signed_in_client()
    rival = await add_competitor(client)
    await save(reading(rival["id"], 9, "$20/mo"), reading(rival["id"], 1, "$25/mo"))

    (item,) = (await client.get("/prices")).json()["items"]
    assert [p["amount"] for p in item["plans"][1]["points"]] == [20, 25]
    assert [(m["kind"], m["percent"]) for m in item["moves"]] == [("raised", 25)]

    stranger, _ = await signed_in_client()
    assert (await stranger.get("/prices")).json() == {"items": []}
    assert (await stranger.get("/comparison")).json() == {"items": []}
