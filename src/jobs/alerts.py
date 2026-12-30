"""Tells people about changes by email, Slack and WhatsApp."""

import asyncio

from src.domains.alerts.channels import AlertDeliveryException
from src.domains.alerts.repositories import AlertRepository
from src.domains.alerts.services import AlertService
from src.domains.prices.repositories import PriceReadingRepository
from src.domains.snapshots.repositories import ChangeEventRepository, SnapshotRepository
from src.jobs.celery_app import celery_app
from src.jobs.common import task_session_maker


@celery_app.task(
    name="tasks.send_change_alerts_task",
    autoretry_for=(AlertDeliveryException,),
    max_retries=3,
    default_retry_delay=60,
    time_limit=180,
    soft_time_limit=150,
)
def send_change_alerts_task(snapshot_id: str) -> int:
    """Sends the changes found in one check by email, Slack and WhatsApp, as switched on."""
    return asyncio.run(_send_change_alerts(snapshot_id))


async def _send_change_alerts(snapshot_id: str) -> int:
    async with task_session_maker() as session_maker:
        async with session_maker() as session:
            snapshot = await SnapshotRepository(session).get_by_id(snapshot_id)
            if snapshot is None:
                return 0
            return await AlertService(AlertRepository(session)).send_for_snapshot(
                snapshot, ChangeEventRepository(session), PriceReadingRepository(session)
            )
