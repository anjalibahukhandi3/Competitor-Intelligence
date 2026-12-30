"""True cost and Promise check: jobs that someone started and is waiting for."""

import asyncio
from collections.abc import Callable

import structlog

from src.domains.competitors.repositories import CompetitorRepository
from src.domains.evidence.job_errors import sentence_for
from src.domains.fees.repositories import FeeReadingRepository
from src.domains.fees.services import FeeReader
from src.domains.promises.repositories import PromiseCheckRepository
from src.domains.promises.services import PromiseChecker
from src.jobs.celery_app import celery_app
from src.jobs.common import task_session_maker

logger = structlog.get_logger(__name__)

#: These jobs are started by someone who watches the page, so a failure is
#: shown with a "try again" instead of being repeated in the background. The
#: clients already repeat single requests.
_WATCHED_JOB = {"time_limit": 900, "soft_time_limit": 840}


@celery_app.task(name="tasks.read_fees_task", **_WATCHED_JOB)
def read_fees_task(competitor_id: str) -> str:
    """Reads the fees on a competitor's own pages."""
    return _run_watched_job(
        competitor_id, FeeReadingRepository, lambda competitor, _: FeeReader().read(competitor)
    )


@celery_app.task(name="tasks.check_promises_task", **_WATCHED_JOB)
def check_promises_task(competitor_id: str) -> str:
    """Compares a competitor's promises with its app reviews."""
    return _run_watched_job(
        competitor_id,
        PromiseCheckRepository,
        lambda competitor, row: PromiseChecker().check(competitor, row.app_store_url or ""),
    )


def _run_watched_job(competitor_id: str, repository_class: type, work: Callable) -> str:
    """Runs ``work(competitor, row)`` and stores its result or a sentence about the failure."""
    async def run() -> None:
        async with task_session_maker() as session_maker:
            async with session_maker() as session:
                competitor = await CompetitorRepository(session).get_by_id(competitor_id)
                row = await repository_class(session).get(competitor_id)
            if competitor is None or row is None:
                return  # Deleted in the meantime.
            # No database connection is held while the pages and the AI are read.
            result = await work(competitor, row)
            async with session_maker() as session:
                await repository_class(session).finish(competitor_id, **result)

    async def fail(message: str) -> None:
        async with task_session_maker() as session_maker:
            async with session_maker() as session:
                await repository_class(session).fail(competitor_id, message)

    try:
        asyncio.run(run())
    except Exception as exc:  # noqa: BLE001 - whatever happens, the page must stop waiting
        logger.error(
            "watched_job_failed",
            competitor_id=competitor_id,
            job=repository_class.__name__,
            error_type=type(exc).__name__,
            error=str(exc),
        )
        asyncio.run(fail(sentence_for(exc)))
        return "failed"
    return "done"
