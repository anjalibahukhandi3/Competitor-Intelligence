"""Both features from the request to the stored result, on the test database."""

import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import update

from src.ai.exceptions import FirecrawlException, GeminiQuotaException
from src.database import async_session_maker
from src.domains.evidence.job_state import LOST_JOB_MESSAGE, UNFINISHED_JOB_LIMIT
from src.domains.fees.models import FeeReading
from src.domains.fees.schemas import FoundFees
from src.domains.promises.app_store import AppReviews, Review
from src.domains.promises.schemas import FoundClaims
from src.exceptions import QueueUnavailableException
from src.jobs.evidence import check_promises_task, read_fees_task
from tests.evidence.test_quotes import fee
from tests.helpers import add_competitor, signed_in_client

pytestmark = pytest.mark.usefixtures("test_database")

SITE = "https://example.com"
FEES = {"url": f"{SITE}/fees", "label": "Fees", "kind": "fees"}
TERMS = {"url": f"{SITE}/terms", "label": "Terms", "kind": "terms"}
APP = "https://apps.apple.com/in/app/example/id473941634"


@pytest.fixture
def world(monkeypatch):
    """The services around the feature, and the jobs that were queued."""
    state = SimpleNamespace(
        pages={SITE: "We promise instant refunds.", f"{SITE}/fees": "Loan processing up to 6% (min ₹99)"},
        jobs=[], prompts=[], error=None, queue_error=None,
    )

    async def scrape(self, url, retries=3, screenshot=False):
        if url not in state.pages:
            raise FirecrawlException("No usable page content")
        return {"markdown": state.pages[url]}

    async def generate(self, prompt, schema_class, system_prompt="", retries=4):
        state.prompts.append(prompt)
        if state.error:
            raise state.error
        if schema_class is FoundFees:
            return FoundFees(fees=[fee(), fee(), fee(high=9)])
        return FoundClaims.model_validate({"claims": [
            {"claim": "Instant refunds", "quote": "instant refunds", "matches": [
                {"review": n, "agrees": False, "words": "No refund", "names_person": False} for n in (1, 2, 3)]},
            {"claim": "Made up", "quote": "never on the page", "matches": []},
        ]})

    async def read(self, app):
        when = datetime(2026, 12, 1, tzinfo=timezone.utc)
        return AppReviews("Example", 3.9, [Review(str(n), 1, "No refund", when + timedelta(days=n)) for n in range(3)])

    async def enqueue(task, *args):
        if state.queue_error:
            raise state.queue_error
        state.jobs.append((task, *args))

    monkeypatch.setattr("src.ai.clients.firecrawl.FirecrawlClient.scrape", scrape)
    monkeypatch.setattr("src.ai.clients.gemini.GeminiClient.generate_structured", generate)
    monkeypatch.setattr("src.domains.promises.app_store.AppStoreClient.read", read)
    monkeypatch.setattr("src.domains.fees.services.ensure_public_address", AsyncMock())
    monkeypatch.setattr("src.domains.promises.services.ensure_public_address", AsyncMock())
    monkeypatch.setattr("src.jobs.queue.ensure_queue_available", AsyncMock())
    monkeypatch.setattr("src.jobs.queue.enqueue", enqueue)
    return state


async def item(client, path: str) -> dict:
    return (await client.get(path)).json()["items"][0]


async def fee_company(client, *pages) -> str:
    company = await add_competitor(client)
    await client.patch(f"/competitors/{company['id']}", json={"watched_pages": list(pages)})
    return company["id"]


async def test_fees_are_read_checked_and_kept_when_a_later_reading_fails(world) -> None:
    client, _ = await signed_in_client()
    company = await fee_company(client, FEES, TERMS)
    assert (await item(client, "/fees"))["read_at"] is None

    for _ in range(2):  # Pressing twice queues one job.
        response = await client.post(f"/fees/{company}/read")
        assert (response.status_code, response.json()) == (202, {"status": "running"})
    assert world.jobs == [(read_fees_task, company)]
    assert (await item(client, "/fees"))["status"] == "running"

    assert await asyncio.to_thread(read_fees_task, company) == "done"
    found = await item(client, "/fees")
    assert (found["status"], found["left_out"], len(found["fees"])) == ("idle", 1, 1)
    assert found["fees"][0]["source_url"] == f"{SITE}/fees"
    assert [(page["label"], page["read"]) for page in found["pages"]] == [("Fees", True), ("Terms", False)]

    world.error = GeminiQuotaException("secret detail")
    await client.post(f"/fees/{company}/read")
    assert await asyncio.to_thread(read_fees_task, company) == "failed"
    after = await item(client, "/fees")
    assert after["status"] == "failed" and "tomorrow" in after["error"]
    assert after["fees"] == found["fees"]


async def test_fees_need_a_page_and_explain_unreadable_ones(world) -> None:
    client, _ = await signed_in_client()
    company = await fee_company(client, {"url": SITE, "label": "Home", "kind": "homepage"})
    response = await client.post(f"/fees/{company}/read")
    assert (response.status_code, response.json()["code"]) == (409, "NO_FEE_PAGES")

    await client.patch(f"/competitors/{company}", json={"watched_pages": [TERMS]})
    await client.post(f"/fees/{company}/read")
    await asyncio.to_thread(read_fees_task, company)
    assert "could be opened" in (await item(client, "/fees"))["error"]
    assert world.prompts == []


async def test_a_lost_job_can_be_started_again(world) -> None:
    client, _ = await signed_in_client()
    company = await fee_company(client, FEES)
    await client.post(f"/fees/{company}/read")
    async with async_session_maker() as session:
        long_ago = datetime.now(timezone.utc) - UNFINISHED_JOB_LIMIT - timedelta(minutes=1)
        await session.execute(
            update(FeeReading).where(FeeReading.competitor_id == company).values(started_at=long_ago)
        )
        await session.commit()
    lost = await item(client, "/fees")
    assert (lost["status"], lost["error"]) == ("failed", LOST_JOB_MESSAGE)
    await client.post(f"/fees/{company}/read")
    assert len(world.jobs) == 2


async def test_a_job_that_cannot_be_queued_does_not_stay_running(world) -> None:
    client, _ = await signed_in_client()
    company = await fee_company(client, FEES)
    world.queue_error = QueueUnavailableException()
    assert (await client.post(f"/fees/{company}/read")).status_code == 503
    assert (await item(client, "/fees"))["status"] == "failed"


async def test_promises_are_checked_against_the_saved_app(world) -> None:
    client, _ = await signed_in_client()
    company = (await add_competitor(client))["id"]
    address = f"/promises/{company}/check"
    missing = await client.post(address)
    assert (missing.status_code, missing.json()["code"]) == (409, "NO_APP_STORE_LINK")
    wrong = await client.post(address, json={"app_store_url": "https://example.com"})
    assert (wrong.status_code, wrong.json()["code"]) == (400, "BAD_APP_STORE_LINK")

    assert (await client.post(address, json={"app_store_url": APP})).status_code == 202
    other = await client.post(address, json={"app_store_url": APP.replace("473941634", "999999999")})
    assert (other.status_code, other.json()["code"]) == (409, "CHECK_RUNNING")
    assert world.jobs == [(check_promises_task, company)]
    assert await asyncio.to_thread(check_promises_task, company) == "done"

    found = await item(client, "/promises")
    assert found["app_store_url"] == "https://apps.apple.com/in/app/id473941634"
    assert (found["app_name"], found["rating"], found["reviews_read"], found["status"]) == ("Example", 3.9, 3, "idle")
    assert found["reviews_from"] < found["reviews_to"]
    (promise,) = found["promises"]
    assert (promise["verdict"], promise["supporting"], promise["against"]) == ("broken", 0, 3)

    assert (await client.post(address)).status_code == 202  # The saved app is used.
    await asyncio.to_thread(check_promises_task, company)
    await client.post(address, json={"app_store_url": APP.replace("473941634", "999999999")})
    assert (await item(client, "/promises"))["promises"] == []


@pytest.mark.parametrize("path", ["/fees/{}/read", "/promises/{}/check"])
async def test_other_users_companies_stay_out_of_reach(world, path) -> None:
    owner, _ = await signed_in_client()
    company = await fee_company(owner, FEES)
    stranger, _ = await signed_in_client()
    assert (await stranger.post(path.format(company), json={"app_store_url": APP})).status_code == 404
    assert (await stranger.get("/fees")).json() == {"items": [], "total": 0}
    assert (await stranger.get("/promises")).json() == {"items": [], "total": 0}
    assert world.jobs == []


async def test_deleting_a_company_deletes_its_findings(world) -> None:
    client, _ = await signed_in_client()
    company = await fee_company(client, FEES)
    await client.post(f"/fees/{company}/read")
    assert (await client.delete(f"/competitors/{company}")).status_code in (200, 204)
    assert await asyncio.to_thread(read_fees_task, company) == "done"
