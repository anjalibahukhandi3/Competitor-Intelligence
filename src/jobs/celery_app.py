"""Celery application factory for the Competitor Intelligence platform.

Design decisions
----------------
1.  **Single Celery instance, imported everywhere** — `celery_app` is the
    singleton Celery object. Both the FastAPI process (which enqueues tasks
    via `.delay()`) and the Celery worker process import this exact module.

2.  **Redis as both broker and result backend** — The broker is the message
    bus (Celery sends task payloads there; workers consume from it). The
    result backend stores task state and return values so callers can do
    `AsyncResult(task_id).get()` if they need to poll.

3.  **`task_track_started=True`** — Celery immediately writes a STARTED
    state to the result backend when a worker picks up a task. Without this,
    the state jumps directly from PENDING to SUCCESS/FAILURE and you lose
    observability of in-flight tasks.

4.  **`task_acks_late=True`** — The task message is acknowledged AFTER the
    worker finishes (not when it receives the message). If the worker crashes
    mid-task, Redis still has the message and another worker can retry.

5.  **`worker_prefetch_multiplier=1`** — Each worker fetches only one task at
    a time. Critical for long-running AI tasks: without this, a worker could
    reserve many tasks from the queue while processing one, starving other
    workers and making retry/timeout logic unreliable.

6.  **Result expiry of 24 h** — Task results are pruned from Redis after
    24 hours. The canonical source of truth is the `reports` DB table, not
    Celery's result backend.

7.  **`include=[...]`** — Lists every module with jobs, so that the worker
    knows them all on start-up. Add new modules here. Job names such as
    `tasks.read_fees_task` are fixed in the decorators: moving a job must not
    rename it, or jobs already queued and the schedule below stop working.
"""

from celery import Celery
from celery.schedules import crontab

from celery.signals import celeryd_init, setup_logging as logging_setup

from src.config import settings
from src.core.error_alerts import start_error_alerts
from src.logging_config import setup_logging


@logging_setup.connect
def _use_app_logging(**_) -> None:
    """Writes the worker's log like the API's, as JSON in production."""
    setup_logging(env=settings.env)


@celeryd_init.connect
def _report_worker_errors(**_) -> None:
    start_error_alerts()


celery_app = Celery(
    "competitor_intelligence",       # Application name — appears in worker logs
    broker=settings.redis.url,       # redis://localhost:6379/0
    backend=settings.redis.url,      # same Redis DB for result storage
    include=[
        "src.jobs.alerts",
        "src.jobs.evidence",
        "src.jobs.monitoring",
        "src.jobs.reports",
    ],
)

celery_app.conf.update(
    # ── Serialisation ────────────────────────────────────────────────────────
    task_serializer="json",          # task payloads are JSON dicts
    result_serializer="json",        # stored results are JSON
    accept_content=["json"],         # reject any non-JSON content type

    # ── Time zone ────────────────────────────────────────────────────────────
    timezone="UTC",
    enable_utc=True,

    # ── Reliability ──────────────────────────────────────────────────────────
    task_acks_late=True,             # ack AFTER completion, not on receipt
    task_reject_on_worker_lost=True, # re-queue if worker dies mid-task
    worker_prefetch_multiplier=1,    # one task per worker at a time

    # ── Observability ────────────────────────────────────────────────────────
    task_track_started=True,         # emit STARTED state to result backend
    result_expires=86_400,           # prune results after 24 h (seconds)

    # ── Beat schedules ────────────────────────────────────────────────────────
    # Looks every hour for competitors whose own check interval has passed.
    # Celery Beat must be running alongside the worker for this to fire:
    #   celery -A src.jobs.celery_app beat --loglevel=info
    beat_schedule={
        "competitor-monitoring": {
            "task": "tasks.trigger_monitoring_polling",
            "schedule": crontab(minute=0),          # every hour, on the hour
            "options": {"expires": 3000},           # discard before the next one is sent
        },
        # Weekly intelligence report + email delivery, every Monday at 03:00 UTC.
        # A fixed time matters: an interval starts again from zero whenever the
        # scheduler loses its state, for example when its container is replaced.
        # Generates a fresh report (agents -> SWOT -> PDF) for every active
        # competitor and emails the PDF to that competitor's owner — reuses
        # the exact same generate_report_task pipeline triggered manually via
        # POST /reports/trigger/{competitor_id}.
        "weekly-report-email-delivery": {
            "task": "tasks.trigger_weekly_report_emails",
            "schedule": crontab(hour=3, minute=0, day_of_week="monday"),
            "options": {"expires": 3600},           # discard if not consumed within 1 h
        },
    },
)

