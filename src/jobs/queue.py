"""Hands jobs to the Celery worker without leaving a request waiting on Redis.

``task.delay()`` is a blocking call that keeps retrying for about 20 seconds
when Redis is down. In the API that froze every other request and ended in a
server error. Here Redis is checked first, and the hand-over runs in a thread.
"""

import asyncio

import structlog
from celery import Task
from redis import asyncio as aioredis
from redis.exceptions import RedisError

from src.config import settings
from src.exceptions import QueueUnavailableException

logger = structlog.get_logger(__name__)

#: Longest time to wait for Redis to answer before calling it unavailable.
REDIS_CHECK_SECONDS = 2.0


async def ensure_queue_available() -> None:
    """Raises ``QueueUnavailableException`` when Redis does not answer."""
    client = aioredis.from_url(settings.redis.url)
    try:
        async with asyncio.timeout(REDIS_CHECK_SECONDS):
            await client.ping()
    except (RedisError, OSError, TimeoutError) as exc:
        logger.error("Job queue is unavailable", error=str(exc) or type(exc).__name__)
        raise QueueUnavailableException() from exc
    finally:
        await client.aclose()


async def enqueue(task: Task, *args: str) -> None:
    """Queues one job. Call ``ensure_queue_available`` first."""
    try:
        await asyncio.to_thread(task.delay, *args)
    except Exception as exc:
        logger.error("Job could not be queued", task=task.name, error=str(exc))
        raise QueueUnavailableException() from exc
