"""Promise check endpoints: a company's claims next to its app reviews."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.dependencies import get_current_user
from src.api.errors import service_errors_as_http
from src.database import get_db
from src.domains.competitors.repositories import CompetitorRepository
from src.domains.evidence.job_state import JobStarted
from src.domains.promises.repositories import PromiseCheckRepository
from src.domains.promises.schemas import PromiseCheckRequest, PromisesResponse
from src.domains.promises.services import PromiseService
from src.domains.users.models import User

router = APIRouter()


def _get_service(db: AsyncSession) -> PromiseService:
    return PromiseService(PromiseCheckRepository(db), CompetitorRepository(db))


@router.get("", response_model=PromisesResponse, summary="Promises of each company")
async def get_promises(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PromisesResponse:
    """Returns the latest promise check of every company."""
    return await _get_service(db).get_promises(current_user.id)


@router.post(
    "/{competitor_id}/check",
    response_model=JobStarted,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Check a company's promises",
)
async def check_promises(
    competitor_id: str,
    data: PromiseCheckRequest | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> JobStarted:
    """Compares the homepage with the app's reviews in the background.

    Answers 409 when no App Store address is saved and none is sent.
    """
    with service_errors_as_http():
        await _get_service(db).start_check(
            current_user.id, competitor_id, data.app_store_url if data else None
        )
    return JobStarted()
