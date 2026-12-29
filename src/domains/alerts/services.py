"""Alerts domain — deciding what to send, sending it once, and the settings."""

from __future__ import annotations

import uuid

import structlog

from src.config import settings as app_settings
from src.core.utils.email import is_email_configured
from src.domains.alerts.channels import (
    AlertConfigurationException,
    AlertDeliveryException,
    AlertMessage,
    is_whatsapp_configured,
    send_alert_email,
    send_slack,
    send_whatsapp,
)
from src.domains.alerts.models import (
    ALERT_STATUS_FAILED,
    ALERT_STATUS_PENDING,
    ALERT_STATUS_SENT,
    AlertDelivery,
    AlertSettings,
)
from src.domains.alerts.repositories import AlertRepository
from src.domains.alerts.schemas import (
    AlertChannel,
    AlertDeliveryResponse,
    AlertSettingsResponse,
    AlertSettingsUpdate,
    ChannelState,
)
from src.domains.prices.repositories import PriceReadingRepository
from src.domains.prices.schemas import PriceMove
from src.domains.prices.services import find_moves
from src.domains.snapshots.models import ChangeEvent, CompetitorSnapshot
from src.domains.snapshots.repositories import ChangeEventRepository
from src.domains.users.models import User

logger = structlog.get_logger(__name__)

EMAIL_SETUP = "Add RESEND_API_KEY and SENDER_EMAIL to .env, then restart the API and worker."
WHATSAPP_SETUP = (
    "Add WHATSAPP_ACCESS_TOKEN and WHATSAPP_PHONE_NUMBER_ID to .env, then restart the API and worker."
)


def describe_move(move: PriceMove) -> str:
    """Says in words what happened to a plan."""
    if move.kind == "added":
        return f"New plan {move.plan}: {move.after}" if move.after else f"New plan {move.plan}"
    if move.kind == "removed":
        return f"{move.plan} is no longer offered (was {move.before})" if move.before else f"{move.plan} is no longer offered"
    percent = f" ({move.percent:+g}%)" if move.percent is not None else ""
    return f"{move.plan} {'went up' if move.kind == 'raised' else 'went down'}: {move.before} → {move.after}{percent}"


def compose_alert(
    company_name: str, rule: str, events: list[ChangeEvent], moves: list[PriceMove]
) -> AlertMessage | None:
    """Builds the message for one check, or None when the rule filters everything out."""
    if rule == "prices":
        events = [e for e in events if e.category == "Pricing"]
    elif rule == "important":
        events = [e for e in events if e.category == "Pricing" or e.impact_score == "High"]
    if not events and not moves:
        return None

    if any(move.kind == "raised" for move in moves):
        title = f"{company_name} raised a price"
    elif any(move.kind == "lowered" for move in moves):
        title = f"{company_name} lowered a price"
    elif moves or any(e.category == "Pricing" for e in events):
        title = f"{company_name} changed its pricing"
    else:
        title = f"{company_name} changed its website"
    # One check can file the same summary under several categories.
    lines = [describe_move(move) for move in moves] + [event.summary for event in events]
    return AlertMessage(
        title=title,
        lines=list(dict.fromkeys(lines)),
        link=f"{app_settings.app_url.rstrip('/')}/monitoring",
    )


class AlertService:
    """Settings and delivery of alerts."""

    def __init__(self, repository: AlertRepository) -> None:
        self.repo = repository

    # ------------------------------------------------------------------
    # Settings
    # ------------------------------------------------------------------

    async def get_settings(self, user: User) -> AlertSettingsResponse:
        """Returns the settings with what each channel still needs."""
        saved = await self.repo.get_settings(user.id) or AlertSettings(rule="prices")
        email_ready, whatsapp_ready = is_email_configured(), is_whatsapp_configured()
        webhook, number = saved.slack_webhook_url, saved.whatsapp_number
        return AlertSettingsResponse(
            rule=saved.rule,
            email=ChannelState(
                enabled=bool(saved.email_enabled),
                ready=email_ready,
                setup_needed=None if email_ready else EMAIL_SETUP,
                destination=user.email,
            ),
            slack=ChannelState(
                enabled=bool(saved.slack_enabled),
                ready=bool(webhook),
                setup_needed=None if webhook else "Paste a webhook address from Slack.",
                destination=f"Webhook ending in {webhook[-4:]}" if webhook else None,
            ),
            whatsapp=ChannelState(
                enabled=bool(saved.whatsapp_enabled),
                ready=whatsapp_ready and bool(number),
                setup_needed=(
                    WHATSAPP_SETUP if not whatsapp_ready
                    else None if number
                    else "Add your WhatsApp number."
                ),
                destination=number,
            ),
            recent=[
                AlertDeliveryResponse.model_validate(delivery)
                for delivery in await self.repo.get_recent_deliveries(user.id)
            ],
        )

    async def update_settings(self, user: User, data: AlertSettingsUpdate) -> AlertSettingsResponse:
        """Saves the supplied fields. A channel that is not set up cannot be switched on."""
        saved = await self.repo.get_settings(user.id) or AlertSettings(user_id=user.id, rule="prices")
        for key, value in data.model_dump(exclude_unset=True).items():
            if value is None and key not in ("slack_webhook_url", "whatsapp_number"):
                continue
            setattr(saved, key, value)
        # Removing the address switches the channel off, unless both were sent.
        if not saved.slack_webhook_url and not data.slack_enabled:
            saved.slack_enabled = False
        if not saved.whatsapp_number and not data.whatsapp_enabled:
            saved.whatsapp_enabled = False

        if data.email_enabled and not is_email_configured():
            raise AlertConfigurationException(f"Email is not set up yet. {EMAIL_SETUP}")
        if data.slack_enabled and not saved.slack_webhook_url:
            raise AlertConfigurationException("Paste a webhook address from Slack first.")
        if data.whatsapp_enabled and not is_whatsapp_configured():
            raise AlertConfigurationException(f"WhatsApp is not set up yet. {WHATSAPP_SETUP}")
        if data.whatsapp_enabled and not saved.whatsapp_number:
            raise AlertConfigurationException("Add your WhatsApp number first.")

        await self.repo.save(saved)
        return await self.get_settings(user)

    async def send_test(self, user: User, channel: AlertChannel) -> None:
        """Sends a sample message, whether or not the channel is switched on."""
        saved = await self.repo.get_settings(user.id) or AlertSettings(user_id=user.id)
        message = AlertMessage(
            title="Test alert",
            lines=["Alerts work. You will hear here when a competitor changes something."],
            link=f"{app_settings.app_url.rstrip('/')}/alerts",
        )
        await self._send(channel, user, saved, message)

    # ------------------------------------------------------------------
    # Delivery
    # ------------------------------------------------------------------

    async def send_for_snapshot(
        self,
        snapshot: CompetitorSnapshot,
        event_repository: ChangeEventRepository,
        reading_repository: PriceReadingRepository,
    ) -> int:
        """Tells the owner about the changes found in one check.

        Safe to repeat: a channel that already got the message is skipped.
        Raises ``AlertDeliveryException`` when a channel should be tried again.
        """
        competitor = snapshot.competitor
        saved = await self.repo.get_settings(competitor.user_id)
        channels: list[AlertChannel] = []
        if saved:
            channels = [c for c in ("email", "slack", "whatsapp") if getattr(saved, f"{c}_enabled")]
        if not channels or competitor.is_own_company:
            return 0

        readings = await reading_repository.get_by_competitor(competitor.id)
        reading = next((r for r in readings if r.snapshot_id == snapshot.id), None)
        moves = []
        if reading:
            moves = [m for m in find_moves(readings) if m.at == reading.captured_at]
        message = compose_alert(
            competitor.company_name, saved.rule, await event_repository.get_by_snapshot(snapshot.id), moves
        )
        if message is None:
            return 0

        sent, try_again = 0, None
        for channel in channels:
            delivery = await self.repo.get_delivery(snapshot.id, channel)
            if delivery and delivery.status == ALERT_STATUS_SENT:
                continue
            delivery = delivery or AlertDelivery(
                id=str(uuid.uuid4()),
                user_id=competitor.user_id,
                snapshot_id=snapshot.id,
                channel=channel,
                title=message.title,
                status=ALERT_STATUS_PENDING,
            )
            await self.repo.save(delivery)
            try:
                await self._send(channel, competitor.user, saved, message)
            except (AlertConfigurationException, AlertDeliveryException) as exc:
                delivery.status, delivery.error = ALERT_STATUS_FAILED, exc.message
                if isinstance(exc, AlertDeliveryException):
                    try_again = exc
            else:
                delivery.status, delivery.error = ALERT_STATUS_SENT, None
                sent += 1
            await self.repo.save(delivery)
        if try_again:
            raise try_again
        return sent

    @staticmethod
    async def _send(channel: AlertChannel, user: User, saved: AlertSettings, message: AlertMessage) -> None:
        if channel == "email":
            await send_alert_email(user.email, message)
        elif channel == "slack":
            if not saved.slack_webhook_url:
                raise AlertConfigurationException("Paste a webhook address from Slack first.")
            await send_slack(saved.slack_webhook_url, message)
        else:
            if not saved.whatsapp_number:
                raise AlertConfigurationException("Add your WhatsApp number first.")
            await send_whatsapp(saved.whatsapp_number, message)
