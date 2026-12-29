"""Side by side comparison endpoint."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.dependencies import get_current_user
from src.database import get_db
from src.domains.comparison.schemas import ComparisonResponse
from src.domains.comparison.services import ComparisonService
from src.domains.competitors.repositories import CompetitorRepository
from src.domains.prices.repositories import PriceReadingRepository
from src.domains.reports.repositories import ReportRepository
from src.domains.snapshots.repositories import ChangeEventRepository
from src.domains.users.models import User

router = APIRouter()


@router.get("", response_model=ComparisonResponse, summary="Compare your companies side by side")
async def compare_companies(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ComparisonResponse:
    """Returns the latest prices, plans, features and hiring of each company."""
    service = ComparisonService(
        competitor_repository=CompetitorRepository(db),
        report_repository=ReportRepository(db),
        reading_repository=PriceReadingRepository(db),
        change_event_repository=ChangeEventRepository(db),
    )
    return await service.compare(current_user.id)
