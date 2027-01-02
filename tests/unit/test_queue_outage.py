"""What people see when Redis is down, or when a report's job was lost."""

import time
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from src.api.dependencies import get_current_user
from src.config import settings
from src.database import get_db
from src.domains.reports.models import Report
from src.domains.reports.services import UNFINISHED_REPORT_LIMIT, ReportService
from src.exceptions import QueueUnavailableException
from src.main import app

#: Nothing listens on port 1, so every connection is refused.
NO_REDIS = "redis://127.0.0.1:1/0"


def _service(report: Report | None = None) -> ReportService:
    reports, competitors = MagicMock(), MagicMock()
    competitors.get_by_id = AsyncMock(return_value=MagicMock(user_id="user-1"))
    reports.get_by_id = AsyncMock(return_value=report)
    reports.get_by_competitor = AsyncMock(return_value=[report] if report else [])
    reports.count_by_competitor = AsyncMock(return_value=1)
    reports.create = AsyncMock(side_effect=lambda new: new)
    reports.update = AsyncMock(side_effect=lambda changed: changed)
    return ReportService(report_repository=reports, competitor_repository=competitors)


def _report(status: str, age: timedelta) -> Report:
    return Report(
        id="report-1",
        competitor_id="competitor-1",
        status=status,
        email_status="pending",
        created_at=datetime.now(timezone.utc) - age,
    )


@pytest.mark.asyncio
async def test_no_report_is_created_while_redis_is_down(monkeypatch) -> None:
    monkeypatch.setattr(settings.redis, "url", NO_REDIS)
    service = _service()

    started = time.perf_counter()
    with pytest.raises(QueueUnavailableException):
        await service.trigger_report("user-1", "competitor-1")

    assert time.perf_counter() - started < 5
    service.report_repo.create.assert_not_awaited()


@pytest.mark.asyncio
async def test_report_fails_when_redis_stops_after_the_check() -> None:
    service = _service()
    with (
        patch("src.jobs.queue.ensure_queue_available"),
        patch("src.jobs.reports.generate_report_task.delay", side_effect=ConnectionError),
        pytest.raises(QueueUnavailableException),
    ):
        await service.trigger_report("user-1", "competitor-1")

    assert service.report_repo.update.await_args.args[0].status == "failed"


@pytest.mark.asyncio
@pytest.mark.parametrize("path", ["/reports/trigger/c1", "/monitoring/c1/trigger"])
async def test_redis_outage_gives_a_readable_503(monkeypatch, path: str) -> None:
    monkeypatch.setattr(settings.redis, "url", NO_REDIS)
    user, competitor = MagicMock(id="user-1"), MagicMock(id="c1", user_id="user-1")
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: user)
    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: MagicMock())
    repo = "src.domains.competitors.repositories.CompetitorRepository"

    with (
        patch(f"{repo}.get_by_id", return_value=competitor),
        patch(f"{repo}.get_by_user", return_value=[competitor]),
    ):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(path)

    assert response.status_code == 503
    assert "try again" in response.json()["detail"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "age", "expected"),
    [
        ("pending", UNFINISHED_REPORT_LIMIT + timedelta(minutes=1), "failed"),
        ("processing", UNFINISHED_REPORT_LIMIT + timedelta(minutes=1), "failed"),
        ("pending", timedelta(hours=1), "pending"),
        ("completed", timedelta(days=30), "completed"),
    ],
)
async def test_only_abandoned_reports_are_marked_failed(status, age, expected) -> None:
    listed = await _service(_report(status, age)).list_reports("user-1", "competitor-1")
    opened = await _service(_report(status, age)).get_report("user-1", "report-1")

    assert listed.items[0].status == expected
    assert opened.status == expected


@pytest.mark.asyncio
@pytest.mark.parametrize("down", [None, "database", "redis"])
async def test_health_check_names_what_is_down(down: str | None) -> None:
    def check(name: str) -> AsyncMock:
        return AsyncMock(side_effect=ConnectionError if name == down else None)

    with (
        patch("src.main.verify_db_connection", check("database")),
        patch("src.main.redis_manager.verify_connection", check("redis")),
    ):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/")

    body = response.json()
    assert response.status_code == (503 if down else 200)
    assert body["status"] == ("unhealthy" if down else "healthy")
    assert {k for k in ("database", "redis") if body[k] != "ok"} == ({down} if down else set())
