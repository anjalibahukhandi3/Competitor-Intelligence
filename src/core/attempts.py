"""Limits how often something can be tried, counted in Redis."""

from __future__ import annotations

import hashlib
import math

import structlog
from redis.exceptions import RedisError

from src.exceptions import AppException
from src.redis import redis_manager

logger = structlog.get_logger(__name__)


class TooManyAttemptsException(AppException):
    """Raised when a limit is reached."""

    def __init__(self, seconds_left: int) -> None:
        minutes = max(1, math.ceil(seconds_left / 60))
        super().__init__(
            f"Too many attempts. Please try again in {minutes} minute{'' if minutes == 1 else 's'}.",
            status_code=429,
            code="too_many_attempts",
        )


def _key(action: str, who: str) -> str:
    # Hashed, so Redis holds no email or network addresses.
    return f"attempts:{action}:{hashlib.sha256(who.lower().encode()).hexdigest()}"


async def count_attempt(action: str, who: str, limit: int, seconds: int) -> None:
    """Counts one attempt, and raises once there are more than ``limit`` in ``seconds``.

    The attempt is counted before it is made, so many at the same moment cannot
    slip past the limit. Allows everything while Redis cannot be asked.
    """
    if redis_manager.client is None:
        return
    key = _key(action, who)
    try:
        # In one step, so a counter can never be left without an end.
        async with redis_manager.client.pipeline(transaction=True) as steps:
            steps.set(key, 0, ex=seconds, nx=True)
            steps.incr(key)
            steps.ttl(key)
            _, attempts, seconds_left = await steps.execute()
    except RedisError:
        logger.warning("Attempts could not be counted", action=action)
        return
    if attempts > limit:
        logger.warning("Attempt limit reached", action=action)
        raise TooManyAttemptsException(seconds_left)


async def forget_attempts(action: str, who: str) -> None:
    """Starts the count again, such as after a correct password."""
    if redis_manager.client is None:
        return
    try:
        await redis_manager.client.delete(_key(action, who))
    except RedisError:
        logger.warning("Attempts could not be reset", action=action)
