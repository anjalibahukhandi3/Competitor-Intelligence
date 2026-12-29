"""Sends an alert by email, Slack or WhatsApp.

Each function raises ``AlertConfigurationException`` when a person has to fix
something first, and ``AlertDeliveryException`` when trying again may help.
"""

from __future__ import annotations

import html
import logging
from dataclasses import dataclass

import httpx
import structlog

from src.config import settings
from src.core.provider_policy import RETRYABLE_STATUS_CODES, is_api_key_configured
from src.core.utils.email import (
    EmailConfigurationException,
    EmailDeliveryException,
    is_email_configured,
    send_email,
)
from src.exceptions import AppException

logger = structlog.get_logger(__name__)
# httpx logs every address it calls, and a Slack webhook address is a secret.
logging.getLogger("httpx").setLevel(logging.WARNING)

TIMEOUT_SECONDS = 15.0
#: WhatsApp rejects long parameters; the rest is one click away in the app.
WHATSAPP_TEXT_LIMIT = 900


class AlertConfigurationException(AppException):
    """The channel is not set up, or the provider rejected its settings."""


class AlertDeliveryException(AppException):
    """The provider could not take the message right now."""


@dataclass(frozen=True)
class AlertMessage:
    """What to tell the user. ``lines`` are plain text, one fact each."""

    title: str
    lines: list[str]
    link: str


def is_whatsapp_configured() -> bool:
    """True when the server has the keys for the WhatsApp Cloud API."""
    external = settings.external
    return is_api_key_configured(external.whatsapp_access_token) and is_api_key_configured(
        external.whatsapp_phone_number_id
    )


async def send_alert_email(to_email: str, message: AlertMessage) -> None:
    """Sends the alert to the account's own address through Resend."""
    if not is_email_configured():
        raise AlertConfigurationException("Email is not set up on the server.")
    items = "".join(f"<li>{html.escape(line)}</li>" for line in message.lines)
    try:
        await send_email(
            to_email=to_email,
            subject=message.title,
            text="\n".join([message.title, "", *(f"- {line}" for line in message.lines), "", message.link]),
            html_body=(
                '<div style="font-family:Helvetica,Arial,sans-serif">'
                f"<h2>{html.escape(message.title)}</h2><ul>{items}</ul>"
                f'<p><a href="{html.escape(message.link)}">See the changes</a></p></div>'
            ),
        )
    except EmailConfigurationException as exc:
        raise AlertConfigurationException(exc.message) from exc
    except EmailDeliveryException as exc:
        raise AlertDeliveryException("The email service did not accept the message.") from exc


async def send_slack(webhook_url: str, message: AlertMessage) -> None:
    """Posts the alert to a Slack incoming webhook."""
    # Slack asks for exactly these three characters to be escaped.
    def escape(text: str) -> str:
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    text = "\n".join(
        [
            f"*{escape(message.title)}*",
            *(f"• {escape(line)}" for line in message.lines),
            f"<{message.link}|See the changes>",
        ]
    )
    await _post("Slack", webhook_url, {"text": text})


async def send_whatsapp(number: str, message: AlertMessage) -> None:
    """Sends the approved alert template through the WhatsApp Cloud API.

    WhatsApp only lets a business write first with a template it approved. Ours
    has two blanks: the title and the details.
    """
    if not is_whatsapp_configured():
        raise AlertConfigurationException("WhatsApp is not set up on the server.")
    external = settings.external
    # Line breaks are not allowed inside a template's blanks.
    details = " | ".join(" ".join(line.split()) for line in message.lines)
    if len(details) > WHATSAPP_TEXT_LIMIT:
        details = details[: WHATSAPP_TEXT_LIMIT - 1] + "…"
    await _post(
        "WhatsApp",
        f"https://graph.facebook.com/{external.whatsapp_api_version}"
        f"/{external.whatsapp_phone_number_id}/messages",
        {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": number.lstrip("+"),
            "type": "template",
            "template": {
                "name": external.whatsapp_template_name,
                "language": {"code": external.whatsapp_template_language},
                "components": [
                    {
                        "type": "body",
                        "parameters": [
                            {"type": "text", "text": " ".join(message.title.split())},
                            {"type": "text", "text": details},
                        ],
                    }
                ],
            },
        },
        headers={"Authorization": f"Bearer {external.whatsapp_access_token}"},
    )


async def _post(provider: str, url: str, payload: dict, headers: dict[str, str] | None = None) -> None:
    """Posts JSON and sorts failures into permanent and temporary ones.

    The address is never logged or repeated in an error: Slack's is a secret.
    """
    log = logger.bind(provider=provider)
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
            response = await client.post(url, json=payload, headers=headers)
    except httpx.HTTPError as exc:
        log.warning("Alert could not be sent", error=type(exc).__name__)
        raise AlertDeliveryException(f"{provider} could not be reached.") from exc
    if response.is_success:
        return
    log.warning("Alert was rejected", status_code=response.status_code, reply=response.text[:300])
    if response.status_code in RETRYABLE_STATUS_CODES:
        raise AlertDeliveryException(f"{provider} is busy (status {response.status_code}).")
    raise AlertConfigurationException(
        f"{provider} rejected the message (status {response.status_code}). Check its settings."
    )
