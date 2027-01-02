"""What is sent to Slack, WhatsApp and email. No message leaves the machine."""

import json
import logging

import httpx
import pytest

from src.config import settings
from src.domains.alerts import channels
from src.domains.alerts.channels import (
    AlertConfigurationException,
    AlertDeliveryException,
    AlertMessage,
    send_alert_email,
    send_slack,
    send_whatsapp,
)

WEBHOOK = "https://hooks.slack.com/services/T0/B0/not-a-real-secret"
MESSAGE = AlertMessage("Orbit & Co raised a price", ["Team went up:\n$20 → $25", "New <b>plan</b>"], "http://app/monitoring")


@pytest.fixture
def requests(monkeypatch):
    """Answers every call with 200 and records it."""
    seen: list[httpx.Request] = []
    answer = {"status": 200}

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(answer["status"], text="ok")

    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        channels.httpx, "AsyncClient",
        lambda **kwargs: real_client(transport=httpx.MockTransport(handle), **kwargs),
    )
    seen_and_answer = type("Recorder", (), {"seen": seen, "answer": answer})
    return seen_and_answer


async def test_slack_message_is_escaped(requests) -> None:
    await send_slack(WEBHOOK, MESSAGE)
    (request,) = requests.seen
    assert str(request.url) == WEBHOOK
    text = json.loads(request.content)["text"]
    assert text.startswith("*Orbit &amp; Co raised a price*")
    assert "New &lt;b&gt;plan&lt;/b&gt;" in text
    assert text.endswith("<http://app/monitoring|See the changes>")


async def test_whatsapp_fills_the_template_without_line_breaks(requests, monkeypatch) -> None:
    monkeypatch.setattr(settings.external, "whatsapp_access_token", "token")
    monkeypatch.setattr(settings.external, "whatsapp_phone_number_id", "123")
    await send_whatsapp("+919876543210", MESSAGE)
    (request,) = requests.seen
    body = json.loads(request.content)
    assert request.url.path.endswith("/123/messages")
    assert request.headers["Authorization"] == "Bearer token"
    assert (body["to"], body["template"]["name"]) == ("919876543210", "competitor_alert")
    title, details = [p["text"] for p in body["template"]["components"][0]["parameters"]]
    assert title == MESSAGE.title
    assert details == "Team went up: $20 → $25 | New <b>plan</b>"


async def test_email_escapes_the_page_text(monkeypatch) -> None:
    sent = {}
    monkeypatch.setattr(settings.external, "resend_api_key", "re_test")
    monkeypatch.setattr(settings.external, "sender_email", "alerts@orbitdesk.io")
    monkeypatch.setattr("resend.Emails.send", lambda params: sent.update(params) or {"id": "1"})
    await send_alert_email("me@example.com", MESSAGE)
    assert (sent["to"], sent["subject"]) == (["me@example.com"], MESSAGE.title)
    assert "New &lt;b&gt;plan&lt;/b&gt;" in sent["html"]
    assert "attachments" not in sent


@pytest.mark.parametrize(
    ("status", "error"), [(404, AlertConfigurationException), (503, AlertDeliveryException)]
)
async def test_failures_do_not_reveal_the_webhook(requests, caplog, status, error) -> None:
    requests.answer["status"] = status
    with caplog.at_level(logging.INFO, logger="root"), pytest.raises(error) as failure:
        await send_slack(WEBHOOK, MESSAGE)
    assert "not-a-real-secret" not in str(failure.value) + caplog.text


async def test_channels_without_keys_are_reported(monkeypatch) -> None:
    monkeypatch.setattr(settings.external, "whatsapp_access_token", None)
    monkeypatch.setattr(settings.external, "resend_api_key", None)
    with pytest.raises(AlertConfigurationException):
        await send_whatsapp("+919876543210", MESSAGE)
    with pytest.raises(AlertConfigurationException):
        await send_alert_email("me@example.com", MESSAGE)
