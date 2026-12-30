"""Promise checks — persistence layer only."""

from sqlalchemy.dialects.postgresql import insert

from src.domains.evidence.job_state import JobStateRepository
from src.domains.promises.models import PromiseCheck


class PromiseCheckRepository(JobStateRepository[PromiseCheck]):
    """All database operations for the PromiseCheck entity."""

    model = PromiseCheck

    async def save_app(self, competitor_id: str, app_store_url: str) -> None:
        """Stores the app's address. Results that belong to another app are cleared."""
        cleared = {
            "app_name": None,
            "checked_at": None,
            "rating": None,
            "reviews_read": 0,
            "reviews_from": None,
            "reviews_to": None,
            "promises": None,
            "status": "idle",
            "error": None,
        }
        await self.db.execute(
            insert(PromiseCheck)
            .values(competitor_id=competitor_id, app_store_url=app_store_url)
            .on_conflict_do_update(
                index_elements=["competitor_id"],
                set_={"app_store_url": app_store_url, **cleared},
                where=PromiseCheck.app_store_url.is_distinct_from(app_store_url),
            )
        )
        await self.db.commit()
