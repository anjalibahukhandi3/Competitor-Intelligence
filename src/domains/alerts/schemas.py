"""Alerts domain — request and response schemas."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

AlertChannel = Literal["email", "slack", "whatsapp"]
AlertRule = Literal["prices", "important", "all"]

# Only Slack's own address: the server posts to whatever is stored here.
_SLACK_WEBHOOK = re.compile(r"https://hooks\.slack(?:-gov)?\.com/[A-Za-z0-9/_-]+")
_PHONE_NUMBER = re.compile(r"\+[1-9]\d{7,14}")


class ChannelState(BaseModel):
    """One way to be alerted, and whether it can be switched on."""

    enabled: bool
    ready: bool = Field(description="False while something still has to be set up")
    setup_needed: str | None = Field(default=None, description="What is missing, in plain words")
    destination: str | None = Field(default=None, description="Where messages go; secrets are left out")


class AlertDeliveryResponse(BaseModel):
    """A message that was sent, or could not be."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    channel: AlertChannel
    title: str
    status: str
    error: str | None
    created_at: datetime


class AlertSettingsResponse(BaseModel):
    """The user's alert settings and latest messages."""

    rule: AlertRule
    email: ChannelState
    slack: ChannelState
    whatsapp: ChannelState
    recent: list[AlertDeliveryResponse]


class AlertSettingsUpdate(BaseModel):
    """Only the supplied fields are changed. An empty address removes it."""

    rule: AlertRule | None = None
    email_enabled: bool | None = None
    slack_enabled: bool | None = None
    slack_webhook_url: str | None = None
    whatsapp_enabled: bool | None = None
    whatsapp_number: str | None = None

    @field_validator("slack_webhook_url")
    @classmethod
    def check_webhook(cls, value: str | None) -> str | None:
        value = (value or "").strip()
        if value and not _SLACK_WEBHOOK.fullmatch(value):
            raise ValueError("Paste the webhook address from Slack. It starts with https://hooks.slack.com/")
        return value or None

    @field_validator("whatsapp_number")
    @classmethod
    def check_number(cls, value: str | None) -> str | None:
        value = re.sub(r"[\s().-]", "", value or "")
        if value and not _PHONE_NUMBER.fullmatch(value):
            raise ValueError("Enter the number with its country code, such as +91 98765 43210")
        return value or None


class AlertTestRequest(BaseModel):
    """Which channel to send a test message through."""

    channel: AlertChannel
