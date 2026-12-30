"""What every background job shares: database access and the retry rule.

Workers are separate processes from the API, and each job drives its async code
with its own ``asyncio.run()``. A connection pool belongs to the event loop
that created it, so a job must never use the API's shared engine or one from
an earlier job: that ends in "Event loop is closed". ``task_session_maker()``
gives each run an engine of its own and disposes it before the loop closes.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.ai.exceptions import FirecrawlException, GeminiException, TavilyException
from src.database import create_task_engine

#: Exceptions worth retrying: transient network/rate-limit/server errors from
#: external services. Deliberately does NOT include `AIConfigurationException`
#: (missing/placeholder API key) — retrying a bad key can never succeed.
RETRYABLE_EXCEPTIONS = (
    FirecrawlException,
    TavilyException,
    GeminiException,
    ConnectionError,
    TimeoutError,
    OSError,
)


@asynccontextmanager
async def task_session_maker() -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    """Yields an `async_sessionmaker` bound to a fresh engine scoped to THIS call's event loop.

    Must be entered from inside the coroutine passed to `asyncio.run()` (i.e. after
    the event loop already exists) and must not be held open past that loop's
    lifetime. The engine is always disposed on exit, success or failure.
    """
    task_engine, task_session_maker = create_task_engine()
    try:
        yield task_session_maker
    finally:
        await task_engine.dispose()
