"""Price history endpoint."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.dependencies import get_current_user
from src.database import get_db
from src.domains.competitors.repositories import CompetitorRepository
from src.domains.prices.repositories import PriceReadingRepository
from src.domains.prices.schemas import PriceHistoryResponse
from src.domains.prices.services import PriceHistoryService
from src.domains.users.models import User

router = APIRouter()


@router.get("", response_model=PriceHistoryResponse, summary="Price history of all your companies")
async def get_price_history(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PriceHistoryResponse:
    """Returns every plan's price over time, with the differences found along the way."""
    service = PriceHistoryService(PriceReadingRepository(db), CompetitorRepository(db))
    return await service.get_history(current_user.id)
