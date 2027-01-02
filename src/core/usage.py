"""Daily allowances for the features that cost money, counted in Redis.

Every report, check and question uses paid outside services. Each account gets
a number of them a day, set in ``UsageSettings``, and all accounts together get
a number of reports.
"""

from __future__ import annotations

import math
from typing import Literal

import structlog
from redis.exceptions import RedisError

from src.config import settings
from src.exceptions import AppException
from src.redis import redis_manager

logger = structlog.get_logger(__name__)

DAY_SECONDS = 24 * 60 * 60

Feature = Literal["reports", "website checks", "fee and promise checks", "questions", "test alerts"]


class UsageLimitException(AppException):
    """Raised when an allowance is used up, or does not cover the request."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=429, code="usage_limit")


def _limit(feature: Feature) -> int:
    usage = settings.usage
    return {
        "reports": usage.reports_per_day,
        "website checks": usage.website_checks_per_day,
        "fee and promise checks": usage.evidence_checks_per_day,
        "questions": usage.questions_per_day,
        "test alerts": usage.test_alerts_per_day,
    }[feature]


def _wait(seconds: int) -> str:
    """Returns the time left in words, such as "3 hours"."""
    minutes = max(1, math.ceil(seconds / 60))
    number, unit = (minutes, "minute") if minutes < 60 else (math.ceil(minutes / 60), "hour")
    return f"{number} {unit}{'' if number == 1 else 's'}"


async def _spend(key: str, amount: int, limit: int) -> tuple[int, int] | None:
    """Takes ``amount`` from an allowance. When it is not enough, returns what is left and for how long."""
    # One step, so that requests at the same moment cannot slip past the limit.
    async with redis_manager.client.pipeline(transaction=True) as steps:
        steps.set(key, 0, ex=DAY_SECONDS, nx=True)
        steps.incrby(key, amount)
        steps.ttl(key)
        _, used, seconds_left = await steps.execute()
    if used <= limit:
        return None
    await redis_manager.client.decrby(key, amount)
    return max(0, limit - (used - amount)), seconds_left


async def spend_allowance(feature: Feature, user_id: str, amount: int = 1) -> None:
    """Counts a use of a feature, and raises ``UsageLimitException`` when none is left.

    The day starts with the first use. A limit of 0 means no limit. Allows
    everything while Redis cannot be asked; background jobs need Redis anyway.
    """
    if redis_manager.client is None:
        return
    limit = _limit(feature)
    own_key = f"usage:{feature}:{user_id}"
    try:
        if limit and (short := await _spend(own_key, amount, limit)):
            left, seconds = short
            logger.warning("Usage limit reached", feature=feature, user_id=user_id)
            if left:
                raise UsageLimitException(
                    f"This needs {amount} {feature}, and you have {left} left. "
                    f"You get {limit} a day, and the next ones in {_wait(seconds)}."
                )
            raise UsageLimitException(
                f"You have used all {limit} {feature} for today. Please try again in {_wait(seconds)}."
            )
        total = settings.usage.reports_per_day_total if feature == "reports" else 0
        if total and await _spend("usage:reports:everyone", amount, total):
            if limit:
                await redis_manager.client.decrby(own_key, amount)
            logger.error("Daily report limit for all accounts reached", limit=total)
            raise UsageLimitException("No more reports can be made today. Please try again tomorrow.")
    except RedisError:
        logger.warning("Usage could not be counted", feature=feature)
