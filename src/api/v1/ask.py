"""Questions about the user's own data."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.dependencies import get_current_user
from src.database import get_db
from src.domains.ask.schemas import AskRequest, AskResponse
from src.domains.ask.services import AskService
from src.domains.competitors.repositories import CompetitorRepository
from src.domains.prices.repositories import PriceReadingRepository
from src.domains.reports.repositories import ReportRepository
from src.domains.snapshots.repositories import ChangeEventRepository
from src.domains.users.models import User

router = APIRouter()


@router.post("", response_model=AskResponse, summary="Ask a question about your saved data")
async def ask_question(
    data: AskRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AskResponse:
    """Answers from the caller's own prices, changes and reports, with the records used."""
    service = AskService(
        competitor_repository=CompetitorRepository(db),
        reading_repository=PriceReadingRepository(db),
        change_event_repository=ChangeEventRepository(db),
        report_repository=ReportRepository(db),
    )
    return await service.ask(current_user.id, data)
