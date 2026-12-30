"""True cost endpoints: the fees found on each company's own pages."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.dependencies import get_current_user
from src.api.errors import service_errors_as_http
from src.database import get_db
from src.domains.competitors.repositories import CompetitorRepository
from src.domains.evidence.job_state import JobStarted
from src.domains.fees.repositories import FeeReadingRepository
from src.domains.fees.schemas import FeesResponse
from src.domains.fees.services import FeeService
from src.domains.users.models import User

router = APIRouter()


def _get_service(db: AsyncSession) -> FeeService:
    return FeeService(FeeReadingRepository(db), CompetitorRepository(db))


@router.get("", response_model=FeesResponse, summary="Fees of each company")
async def get_fees(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FeesResponse:
    """Returns the latest fees of every company, each with the words that prove it."""
    return await _get_service(db).get_fees(current_user.id)


@router.post(
    "/{competitor_id}/read",
    response_model=JobStarted,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Read a company's fees",
)
async def read_fees(
    competitor_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> JobStarted:
    """Reads the fee pages in the background. Answers 409 when none is watched."""
    with service_errors_as_http():
        await _get_service(db).start_reading(current_user.id, competitor_id)
    return JobStarted()
