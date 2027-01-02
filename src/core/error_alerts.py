"""Reports errors to Sentry, which emails whoever runs the service.

Does nothing until ``SENTRY_DSN`` is set. Sent are the error, where it happened
and the fields of the log entry, but no request contents, cookies or variables.
"""

from __future__ import annotations

import logging
from typing import Any

import sentry_sdk
from sentry_sdk.integrations.logging import LoggingIntegration

from src.config import settings


def _readable(event: dict[str, Any], hint: dict[str, Any]) -> dict[str, Any]:
    """Names an error after its log message. structlog hands over a dictionary."""
    record = hint.get("log_record")
    if record is not None and isinstance(record.msg, dict):
        fields = {k: v for k, v in record.msg.items() if not k.startswith("_")}
        event["logentry"] = {"message": str(fields.pop("event", "Error"))}
        event["extra"] = {k: str(v)[:500] for k, v in fields.items()}
    return event


def start_error_alerts() -> bool:
    """Call once in every process. Errors in the log and crashes are sent from then on."""
    if not settings.error_alerts.sentry_dsn:
        return False
    sentry_sdk.init(
        dsn=settings.error_alerts.sentry_dsn,
        environment=settings.env,
        before_send=_readable,
        # Most failures are caught and logged, so logged errors count too. The log itself stays here.
        integrations=[LoggingIntegration(level=None, event_level=logging.ERROR)],
        data_collection={
            "user_info": False,
            "cookies": {"mode": "off"},
            "http_headers": {"request": {"mode": "off"}},
            "http_bodies": [],
            "url_query_params": {"mode": "off"},
            "database_query_data": False,
            "queues": False,
            "stack_frame_variables": False,
        },
    )
    return True
