"""API endpoints for registration, login, the user's profile and passwords."""

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from redis.exceptions import RedisError
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from src.api.dependencies import get_current_user
from src.core.security import PASSWORD_RESET_MINUTES
from src.core.utils.email import is_email_configured
from src.database import get_db
from src.domains.users.models import User
from src.domains.users.repositories import UserRepository
from src.domains.users.schemas import (
    MessageResponse,
    PasswordChange,
    PasswordReset,
    PasswordResetRequest,
    TokenResponse,
    UserCreate,
    UserLogin,
    UserProfile,
    UserResponse,
)
from src.domains.users.services import UserService, send_password_reset_email
from src.redis import redis_manager

router = APIRouter(prefix="/auth", tags=["Authentication"])
logger = structlog.get_logger(__name__)

#: One reset email per address in this many seconds.
RESET_EMAIL_INTERVAL = 60


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
)
async def register(
    data: UserCreate,
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    """Registers a new user given an email, a password and optional profile details."""
    logger.info("Register endpoint called")
    repository = UserRepository(db)
    service = UserService(repository)
    try:
        user = await service.register(data)
        logger.info("User registered successfully", user_id=user.id)
        return user
    except ValueError as e:
        if str(e) != "Email already registered":
            logger.error("Unexpected value error in registration", error_type=type(e).__name__)
            raise
        logger.warning("Registration failed", reason="account_conflict")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except Exception as e:
        logger.error("Unexpected error in register", error_type=type(e).__name__)
        raise


@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate user and return access token",
)
async def login(
    data: UserLogin,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Authenticates user credentials and returns a JWT access token."""
    logger.info("Login endpoint called")
    repository = UserRepository(db)
    service = UserService(repository)
    try:
        token = await service.login(data)
        logger.info("Login successful")
        return TokenResponse(access_token=token, token_type="bearer")
    except ValueError as e:
        logger.warning("Login failed", reason="invalid_credentials_or_inactive_account")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except Exception as e:
        logger.error("Unexpected error in login", error_type=type(e).__name__)
        raise


@router.get("/me", response_model=UserResponse, summary="Return the signed-in user")
async def get_me(current_user: User = Depends(get_current_user)) -> User:
    """Returns the account and profile of the caller."""
    return current_user


@router.patch("/me", response_model=UserResponse, summary="Update the signed-in user's profile")
async def update_me(
    data: UserProfile,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> User:
    """Changes only the supplied fields. An empty value removes one."""
    return await UserService(UserRepository(db)).update_profile(current_user, data)


@router.post("/change-password", response_model=TokenResponse, summary="Change the password")
async def change_password(
    data: PasswordChange,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TokenResponse:
    """Signs out all other devices. The returned token replaces the caller's own."""
    try:
        token = await UserService(UserRepository(db)).change_password(
            current_user, data.current_password, data.new_password
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return TokenResponse(access_token=token)


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Email a link to reset the password",
)
async def forgot_password(
    data: PasswordResetRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Answers the same whether or not the address has an account."""
    if not is_email_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Passwords cannot be reset by email yet, because email is not set up on the server.",
        )
    user = await UserRepository(db).get_by_email(data.email)
    if user and user.is_active and await _may_send_reset_email(user.id):
        background_tasks.add_task(
            send_password_reset_email, user.email, user.id, user.hashed_password
        )
    return MessageResponse(
        message=(
            "If this address has an account, a reset link is on its way. "
            f"It works for {PASSWORD_RESET_MINUTES} minutes."
        )
    )


async def _may_send_reset_email(user_id: str) -> bool:
    """Keeps anyone from flooding a mailbox. Sends anyway when Redis cannot be asked."""
    if redis_manager.client is None:
        return True
    try:
        return bool(
            await redis_manager.client.set(
                f"password-reset:{user_id}", "sent", nx=True, ex=RESET_EMAIL_INTERVAL
            )
        )
    except RedisError:
        return True


@router.post("/reset-password", response_model=MessageResponse, summary="Set a new password")
async def reset_password(
    data: PasswordReset,
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Uses the token from the emailed link."""
    try:
        await UserService(UserRepository(db)).reset_password(data.token, data.new_password)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return MessageResponse(message="Your password was changed. You can sign in now.")
