"""Errors reach Sentry with a readable name and without personal data."""

import sentry_sdk
import structlog
from sentry_sdk.transport import Transport

from src.config import settings
from src.core.error_alerts import start_error_alerts
from src.logging_config import setup_logging


def test_nothing_is_sent_without_an_address(monkeypatch) -> None:
    monkeypatch.setattr(settings.error_alerts, "sentry_dsn", None)
    assert start_error_alerts() is False


def test_a_logged_error_is_sent_under_its_message(monkeypatch) -> None:
    sent = []
    monkeypatch.setattr(settings.error_alerts, "sentry_dsn", "https://key@errors.invalid/1")
    real_init = sentry_sdk.init

    class Caught(Transport):
        def capture_envelope(self, envelope) -> None:
            sent.append(envelope)

    monkeypatch.setattr(sentry_sdk, "init", lambda **options: real_init(**options, transport=Caught))
    setup_logging()
    try:
        assert start_error_alerts()
        structlog.get_logger("test").error("report_pipeline_failed", report_id="r1")
        sentry_sdk.flush()
    finally:
        real_init()
    events = [e for envelope in sent for item in envelope.items if (e := item.get_event())]
    assert [e["logentry"]["message"] for e in events] == ["report_pipeline_failed"]
    assert events[0]["extra"]["report_id"] == "r1"
