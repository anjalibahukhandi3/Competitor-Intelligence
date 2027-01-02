"""Limits on what one account may use."""

import asyncio
from contextlib import aclosing, asynccontextmanager
from unittest.mock import AsyncMock, patch

import pytest

from src.config import settings
from src.core.usage import UsageLimitException, spend_allowance
from src.redis import redis_manager
from tests.helpers import add_competitor, signed_in_client

pytestmark = pytest.mark.usefixtures("test_database")


@asynccontextmanager
async def usage_counted():
    """Redis, as the running app has it, and a queue that takes every job."""
    redis_manager.init_pool(settings.redis.url)
    try:
        await redis_manager.client.flushdb()
        with patch("src.jobs.queue.enqueue", AsyncMock()), patch(
            "src.domains.evidence.start_job.queue.enqueue", AsyncMock()
        ):
            yield
        await redis_manager.client.flushdb()
    finally:
        await redis_manager.close()


async def test_reports_stop_at_the_daily_limit_of_an_account(monkeypatch) -> None:
    monkeypatch.setattr(settings.usage, "reports_per_day", 2)
    client, _ = await signed_in_client()
    other, _ = await signed_in_client()
    async with usage_counted(), aclosing(client), aclosing(other):
        companies = [await add_competitor(client, name) for name in ("Orbitdesk", "Northline", "Tallybird")]
        answers = [await client.post(f"/reports/trigger/{c['id']}") for c in companies]
        assert [a.status_code for a in answers] == [202, 202, 429]
        assert answers[2].json()["detail"].startswith("You have used all 2 reports for today.")

        theirs = await add_competitor(other)
        assert (await other.post(f"/reports/trigger/{theirs['id']}")).status_code == 202


async def test_one_company_has_one_report_under_way() -> None:
    client, _ = await signed_in_client()
    async with usage_counted(), aclosing(client):
        company = await add_competitor(client)
        assert (await client.post(f"/reports/trigger/{company['id']}")).status_code == 202
        assert (await client.post(f"/reports/trigger/{company['id']}")).status_code == 409


async def test_all_accounts_share_a_limit_and_a_refusal_costs_nothing(monkeypatch) -> None:
    monkeypatch.setattr(settings.usage, "reports_per_day_total", 1)
    async with usage_counted():
        await spend_allowance("reports", "one")
        with pytest.raises(UsageLimitException, match="No more reports can be made today"):
            await spend_allowance("reports", "two")
        assert await redis_manager.client.get("usage:reports:two") == "0"


async def test_a_check_of_many_companies_counts_each_once(monkeypatch) -> None:
    monkeypatch.setattr(settings.usage, "website_checks_per_day", 3)
    client, _ = await signed_in_client()
    async with usage_counted(), aclosing(client):
        ids = [(await add_competitor(client, name))["id"] for name in ("Orbitdesk", "Northline")]
        repeated = await client.post("/monitor/run", json={"competitor_ids": [ids[0], *ids]})
        assert repeated.json()["enqueued"] == 2
        refused = await client.post("/monitor/run", json={"competitor_ids": ids})
        assert refused.status_code == 429
        assert "you have 1 left" in refused.json()["detail"]
        # The refusal took nothing, so the last one still works.
        assert (await client.post("/monitor/run", json={"competitor_ids": ids[:1]})).status_code == 202


async def test_requests_at_the_same_moment_cannot_pass_the_limit(monkeypatch) -> None:
    monkeypatch.setattr(settings.usage, "questions_per_day", 5)
    async with usage_counted():
        answers = await asyncio.gather(
            *(spend_allowance("questions", "one") for _ in range(20)), return_exceptions=True
        )
        assert answers.count(None) == 5


async def test_companies_stop_at_the_limit_even_when_added_together(monkeypatch) -> None:
    monkeypatch.setattr(settings.usage, "max_competitors", 2)
    client, _ = await signed_in_client()
    async with aclosing(client):
        answers = await asyncio.gather(
            *(
                client.post("/competitors/", json={"company_name": n, "website": "https://example.com"})
                for n in ("One", "Two", "Three", "Four", "Five")
            )
        )
        assert sorted(a.status_code for a in answers) == [201, 201, 429, 429, 429]


async def test_zero_means_no_limit(monkeypatch) -> None:
    monkeypatch.setattr(settings.usage, "questions_per_day", 0)
    async with usage_counted():
        for _ in range(60):
            await spend_allowance("questions", "one")
