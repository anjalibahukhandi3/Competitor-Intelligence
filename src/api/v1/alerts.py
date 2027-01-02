"""Alert settings endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.dependencies import get_current_user
from src.core.usage import spend_allowance
from src.database import get_db
from src.domains.alerts.repositories import AlertRepository
from src.domains.alerts.schemas import AlertSettingsResponse, AlertSettingsUpdate, AlertTestRequest
from src.domains.alerts.services import AlertService
from src.domains.users.models import User

router = APIRouter()


@router.get("", response_model=AlertSettingsResponse, summary="Alert settings and latest messages")
async def get_alert_settings(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AlertSettingsResponse:
    """Returns what is switched on and what each channel still needs."""
    return await AlertService(AlertRepository(db)).get_settings(current_user)


@router.patch("", response_model=AlertSettingsResponse, summary="Change alert settings")
async def update_alert_settings(
    data: AlertSettingsUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AlertSettingsResponse:
    """Changes the supplied settings. Answers 400 when a channel is not set up yet."""
    return await AlertService(AlertRepository(db)).update_settings(current_user, data)


@router.post("/test", summary="Send a test message")
async def send_test_alert(
    data: AlertTestRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Sends a sample message through one channel and reports a failure as a 400."""
    await spend_allowance("test alerts", current_user.id)
    await AlertService(AlertRepository(db)).send_test(current_user, data.channel)
    return {"message": "Test message sent"}
