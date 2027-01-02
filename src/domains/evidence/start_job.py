"""Starts the job behind a "Read" or "Check" button."""

from celery import Task

from src.core.usage import spend_allowance
from src.domains.evidence.job_state import JobStateRepository
from src.exceptions import AppException
from src.jobs import queue


async def start_job(
    repository: JobStateRepository, task: Task, competitor_id: str, user_id: str
) -> None:
    """Queues ``task`` unless one is under way. A job that can't be queued is marked as failed."""
    await queue.ensure_queue_available()
    if await repository.start(competitor_id):
        try:
            await spend_allowance("fee and promise checks", user_id)
            await queue.enqueue(task, competitor_id)
        except AppException as exc:
            await repository.fail(competitor_id, exc.message)
            raise
