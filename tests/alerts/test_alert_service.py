"""Which changes are sent, to whom, and only once. Runs against the test database."""

from types import SimpleNamespace

import pytest

from src.config import settings
from src.database import async_session_maker
from src.domains.alerts.channels import AlertDeliveryException
from src.domains.alerts.repositories import AlertRepository
from src.domains.alerts.services import AlertService, compose_alert
from src.domains.prices.models import PriceReading
from src.domains.prices.repositories import PriceReadingRepository
from src.domains.snapshots.models import ChangeEvent, CompetitorSnapshot
from src.domains.snapshots.repositories import ChangeEventRepository, SnapshotRepository
from tests.helpers import add_competitor, signed_in_client

WEBHOOK = "https://hooks.slack.com/services/T0/B0/not-a-real-secret"


def event(category: str, impact: str = "Low", summary: str = "Something changed") -> SimpleNamespace:
    return SimpleNamespace(category=category, impact_score=impact, summary=summary)


def test_rules_decide_what_is_worth_a_message() -> None:
    hiring, launch, pricing = event("Hiring"), event("Product", "High", "Launch"), event("Pricing", summary="Price")
    everything = [hiring, launch, pricing]
    assert compose_alert("Co", "prices", everything, []).lines == ["Price"]
    assert compose_alert("Co", "important", everything, []).lines == ["Launch", "Price"]
    assert len(compose_alert("Co", "all", everything, []).lines) == 3
    assert compose_alert("Co", "prices", [hiring, launch], []) is None
    # One check files the same summary under every category it touches.
    assert compose_alert("Co", "all", [event("Hiring"), event("Product")], []).lines == ["Something changed"]


@pytest.fixture
def slack(monkeypatch):
    """Stands in for Slack. Set ``fail`` to make it unavailable."""
    outbox = SimpleNamespace(messages=[], fail=False)

    async def send(url, message):
        if outbox.fail:
            raise AlertDeliveryException("Slack is busy.")
        outbox.messages.append((url, message))

    monkeypatch.setattr("src.domains.alerts.services.send_slack", send)
    return outbox


async def save_check(competitor_id: str) -> str:
    """Stores a check that found a price rise, and returns its snapshot ID."""
    async with async_session_maker() as session:
        old = CompetitorSnapshot(competitor_id=competitor_id, content_hash="a")
        session.add(old)
        await session.flush()
        session.add(PriceReading(competitor_id=competitor_id, snapshot_id=old.id,
                                 tiers=[{"tier_name": "Team", "price": "$20/mo"}]))
        await session.commit()
        new = CompetitorSnapshot(competitor_id=competitor_id, content_hash="b")
        session.add(new)
        await session.flush()
        session.add(PriceReading(competitor_id=competitor_id, snapshot_id=new.id,
                                 tiers=[{"tier_name": "Team", "price": "$25/mo"}]))
        session.add(ChangeEvent(competitor_id=competitor_id, snapshot_id=new.id,
                                category="Pricing", summary="Team costs more"))
        await session.commit()
        return new.id


async def send_alerts(snapshot_id: str) -> int:
    async with async_session_maker() as session:
        snapshot = await SnapshotRepository(session).get_by_id(snapshot_id)
        return await AlertService(AlertRepository(session)).send_for_snapshot(
            snapshot, ChangeEventRepository(session), PriceReadingRepository(session)
        )


@pytest.mark.usefixtures("test_database")
class TestDelivery:
    async def test_a_price_rise_is_sent_once(self, slack) -> None:
        client, _ = await signed_in_client()
        snapshot_id = await save_check((await add_competitor(client))["id"])
        assert await send_alerts(snapshot_id) == 0  # nothing is switched on yet

        response = await client.patch("/alerts", json={"slack_webhook_url": WEBHOOK, "slack_enabled": True})
        assert response.status_code == 200
        assert "not-a-real-secret" not in response.text

        assert await send_alerts(snapshot_id) == 1
        assert await send_alerts(snapshot_id) == 0
        ((url, message),) = slack.messages
        assert url == WEBHOOK
        assert message.title == "Orbitdesk raised a price"
        assert message.lines == ["Team went up: $20/mo → $25/mo (+25%)", "Team costs more"]
        (recent,) = (await client.get("/alerts")).json()["recent"]
        assert (recent["channel"], recent["status"]) == ("slack", "sent")

    async def test_a_failed_message_is_tried_again(self, slack) -> None:
        client, _ = await signed_in_client()
        snapshot_id = await save_check((await add_competitor(client))["id"])
        await client.patch("/alerts", json={"slack_webhook_url": WEBHOOK, "slack_enabled": True})

        slack.fail = True
        with pytest.raises(AlertDeliveryException):
            await send_alerts(snapshot_id)
        assert (await client.get("/alerts")).json()["recent"][0]["error"] == "Slack is busy."

        slack.fail = False
        assert await send_alerts(snapshot_id) == 1
        assert [d["status"] for d in (await client.get("/alerts")).json()["recent"]] == ["sent"]

    async def test_your_own_company_never_alerts(self, slack) -> None:
        client, _ = await signed_in_client()
        snapshot_id = await save_check((await add_competitor(client, is_own_company=True))["id"])
        await client.patch("/alerts", json={"slack_webhook_url": WEBHOOK, "slack_enabled": True})
        assert await send_alerts(snapshot_id) == 0

    async def test_channels_stay_off_until_they_are_set_up(self, monkeypatch) -> None:
        monkeypatch.setattr(settings.external, "resend_api_key", None)
        monkeypatch.setattr(settings.external, "whatsapp_access_token", None)
        client, _ = await signed_in_client()

        state = (await client.get("/alerts")).json()
        assert state["rule"] == "prices"
        assert not any(state[c]["enabled"] or state[c]["ready"] for c in ("email", "slack", "whatsapp"))
        for channel in ("email", "slack", "whatsapp"):
            response = await client.patch("/alerts", json={f"{channel}_enabled": True})
            assert response.status_code == 400, channel
            assert (await client.post("/alerts/test", json={"channel": channel})).status_code == 400
        state = (await client.get("/alerts")).json()
        assert not any(state[c]["enabled"] for c in ("email", "slack", "whatsapp"))

    async def test_only_slack_addresses_and_real_numbers_are_accepted(self, slack) -> None:
        client, _ = await signed_in_client()
        for url in ("http://localhost:8000/", "https://hooks.slack.com.evil.example/x", "https://hooks.slack.com@evil.example/"):
            assert (await client.patch("/alerts", json={"slack_webhook_url": url})).status_code == 422, url
        assert (await client.patch("/alerts", json={"whatsapp_number": "98765"})).status_code == 422
        saved = await client.patch("/alerts", json={"whatsapp_number": "+91 98765 43210", "slack_webhook_url": WEBHOOK, "slack_enabled": True})
        assert saved.json()["whatsapp"]["destination"] == "+919876543210"
        removed = (await client.patch("/alerts", json={"slack_webhook_url": ""})).json()["slack"]
        assert (removed["enabled"], removed["ready"]) == (False, False)
        assert (await client.post("/alerts/test", json={"channel": "slack"})).status_code == 400
