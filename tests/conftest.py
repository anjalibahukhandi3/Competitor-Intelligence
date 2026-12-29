"""Keeps every test run away from the database and queue the app uses.

The tests register users, add competitors and queue jobs. They run against a
second database on the same server, named after the app's with ``_test`` added,
and against Redis database 15, which no worker reads. ``TEST_DATABASE_URL`` and
``TEST_REDIS_URL`` choose other ones.
"""

import asyncio
import os
import subprocess
import sys
from pathlib import Path

import asyncpg
import pytest
from sqlalchemy.engine import URL, make_url

# This must come before anything else from `src`: the database engine and the
# Celery app read their addresses once, when they are first imported.
from src.config import settings

if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def _test_database_url() -> URL:
    if override := os.environ.get("TEST_DATABASE_URL"):
        return make_url(override)
    url = make_url(settings.db.url)
    name = url.database or "postgres"
    return url if name.endswith("_test") else url.set(database=f"{name}_test")


def _test_redis_url() -> str:
    if override := os.environ.get("TEST_REDIS_URL"):
        return override
    return make_url(settings.redis.url).set(database="15").render_as_string(hide_password=False)


TEST_DATABASE_URL = _test_database_url()
settings.db.url = TEST_DATABASE_URL.render_as_string(hide_password=False)
settings.redis.url = _test_redis_url()


async def _create_database_if_missing() -> None:
    connection = await asyncpg.connect(
        host=TEST_DATABASE_URL.host,
        port=TEST_DATABASE_URL.port,
        user=TEST_DATABASE_URL.username,
        password=TEST_DATABASE_URL.password,
        database="postgres",
    )
    try:
        name = TEST_DATABASE_URL.database
        if not await connection.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", name):
            await connection.execute('CREATE DATABASE "{}"'.format(name.replace('"', '""')))
    finally:
        await connection.close()


@pytest.fixture(scope="session")
def test_database() -> None:
    """Creates the test database when needed and brings its tables up to date."""
    address = f"{TEST_DATABASE_URL.host}:{TEST_DATABASE_URL.port or 5432}"
    try:
        asyncio.run(_create_database_if_missing())
    except OSError:
        pytest.fail(f"These tests need PostgreSQL, and none is running on {address}.", pytrace=False)

    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=Path(__file__).parent.parent,
        env={**os.environ, "DATABASE_URL": settings.db.url},
        capture_output=True,
        text=True,
    )
    if result.returncode:
        pytest.fail(f"The test database could not be updated:\n{result.stderr}", pytrace=False)
