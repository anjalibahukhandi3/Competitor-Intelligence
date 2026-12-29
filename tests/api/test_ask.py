"""Questions are answered from the caller's own records only."""

from datetime import datetime, timedelta, timezone

import pytest

from src.ai.exceptions import AIConfigurationException, GeminiException
from src.database import async_session_maker
from src.domains.ask.schemas import GroundedAnswer
from src.domains.prices.models import PriceReading
from src.domains.snapshots.models import ChangeEvent
from tests.helpers import add_competitor, signed_in_client

pytestmark = pytest.mark.usefixtures("test_database")

QUESTION = {"question": "Who raised prices this month?"}


@pytest.fixture
def gemini(monkeypatch):
    """Stands in for Gemini: records the prompt and gives a fixed answer."""
    state = {"prompt": None, "answer": GroundedAnswer(answer=" Orbitdesk did. ", source_ids=["P1", "P1", "X9"])}

    async def generate(self, prompt, schema_class, system_prompt="", retries=3):
        state["prompt"] = prompt
        if isinstance(state["answer"], Exception):
            raise state["answer"]
        return state["answer"]

    monkeypatch.setattr("src.ai.clients.gemini.GeminiClient.generate_structured", generate)
    return state


async def client_with_data():
    client, _ = await signed_in_client()
    rival = await add_competitor(client)
    async with async_session_maker() as session:
        now = datetime.now(timezone.utc)
        for days, price in ((9, "$20/mo"), (1, "$25/mo")):
            session.add(PriceReading(competitor_id=rival["id"], captured_at=now - timedelta(days=days),
                                     tiers=[{"tier_name": "Team", "price": price}]))
        session.add(ChangeEvent(competitor_id=rival["id"], category="Hiring", summary="Opened\nfive roles " + "x" * 900))
        await session.commit()
    return client


async def test_answer_comes_with_the_records_it_used(gemini) -> None:
    client = await client_with_data()
    body = (await client.post("/ask", json={**QUESTION, "earlier": [{"question": "Hi", "answer": "Hello"}]})).json()
    assert body["answer"] == "Orbitdesk did."
    (source,) = body["sources"]  # repeated and invented IDs are dropped
    assert (source["kind"], source["text"]) == ("price", "Team went up: $20/mo → $25/mo (+25%)")

    prompt = gemini["prompt"]
    assert "| Orbitdesk | Current plans: Team: $25/mo" in prompt
    assert "Hiring change, medium impact: Opened five roles xx" in prompt and "x" * 700 not in prompt
    assert "Q: Hi\nA: Hello" in prompt and prompt.endswith("Question: Who raised prices this month?")


async def test_other_accounts_are_never_included(gemini) -> None:
    await client_with_data()
    stranger, _ = await signed_in_client()
    body = (await stranger.post("/ask", json=QUESTION)).json()
    assert "nothing saved yet" in body["answer"]
    assert gemini["prompt"] is None


@pytest.mark.parametrize(
    ("error", "message"),
    [(AIConfigurationException("no key"), "Gemini key"), (GeminiException("quota details"), "try again")],
)
async def test_ai_problems_are_explained(gemini, error, message) -> None:
    gemini["answer"] = error
    response = await (await client_with_data()).post("/ask", json=QUESTION)
    assert response.status_code == 503
    assert message in response.json()["detail"]
