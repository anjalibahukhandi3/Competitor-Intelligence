"""The schedule must not depend on how long the scheduler has been running."""

from datetime import datetime, timedelta, timezone

import pytest
from celery.schedules import crontab

from src.jobs.celery_app import celery_app

SCHEDULE = celery_app.conf.beat_schedule


def test_every_job_runs_at_a_fixed_time() -> None:
    """An interval starts again from zero when the scheduler's state is lost."""
    assert all(isinstance(entry["schedule"], crontab) for entry in SCHEDULE.values())


@pytest.mark.parametrize("started_days_before", [0.1, 1, 6])
def test_weekly_reports_run_on_monday_after_any_restart(started_days_before: float) -> None:
    monday = datetime(2026, 12, 28, 3, 0, tzinfo=timezone.utc)
    schedule = SCHEDULE["weekly-report-email-delivery"]["schedule"]
    started = monday - timedelta(days=started_days_before)

    schedule.nowfun = lambda: monday - timedelta(minutes=1)
    assert not schedule.is_due(started).is_due

    schedule.nowfun = lambda: monday
    assert schedule.is_due(started).is_due


def test_weekly_reports_run_after_the_daily_check() -> None:
    daily = SCHEDULE["daily-competitor-monitoring"]["schedule"]
    weekly = SCHEDULE["weekly-report-email-delivery"]["schedule"]
    assert max(daily.hour) < min(weekly.hour)
