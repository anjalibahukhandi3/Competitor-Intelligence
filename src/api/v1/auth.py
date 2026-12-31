"""API endpoints for registration, login, the user's profile and passwords."""

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from jose import JWTError
from redis.exceptions import RedisError
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from src.api.dependencies import (
    clear_session_cookie,
    get_access_token,
    get_current_user,
    set_session_cookie,
)
from src.config import settings
from src.core.attempts import count_attempt, forget_attempts
from src.core.security import PASSWORD_RESET_MINUTES, decode_access_token
from src.core.utils.email import is_email_configured
from src.database import get_db
from src.domains.users.models import User
from src.domains.users.repositories import UserRepository
from src.domains.users.schemas import (
    EmailVerification,
    MessageResponse,
    PasswordChange,
    PasswordReset,
    PasswordResetRequest,
    RegistrationResponse,
    TokenResponse,
    UserCreate,
    UserLogin,
    UserProfile,
    UserResponse,
    VerificationRequest,
)
from src.domains.users.services import (
    UserService,
    send_password_reset_email,
    send_verification_email,
)
from src.exceptions import AppException
from src.redis import redis_manager

router = APIRouter(prefix="/auth", tags=["Authentication"])
logger = structlog.get_logger(__name__)

#: One reset or confirmation email per account in this many seconds.
ACCOUNT_EMAIL_INTERVAL = 60

MINUTE, HOUR = 60, 60 * 60


def _caller_address(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _login_key(request: Request, email: str) -> str:
    """Counts wrong passwords per visitor and account, so nobody can lock someone else out."""
    return f"{_caller_address(request)} {email}"


def _token_response(response: Response, token: str) -> TokenResponse:
    """Signs the browser in with a cookie, and returns the token for scripts."""
    set_session_cookie(response, token)
    return TokenResponse(
        access_token=token, expires_in=settings.security.access_token_expire_minutes * 60
    )


@router.post(
    "/register",
    response_model=RegistrationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
)
async def register(
    data: UserCreate,
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
) -> RegistrationResponse:
    """Registers a new user given an email, a password and optional profile details."""
    logger.info("Register endpoint called")
    await count_attempt("register", _caller_address(request), limit=20, seconds=HOUR)
    confirm_email = settings.email_verification_required
    if confirm_email and not is_email_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="New accounts cannot be confirmed yet, because email is not set up on the server.",
        )
    repository = UserRepository(db)
    service = UserService(repository)
    try:
        user = await service.register(data)
        logger.info("User registered successfully", user_id=user.id)
        if confirm_email and await _may_email(user.id, "email-verification"):
            background_tasks.add_task(send_verification_email, user.email, user.id)
        return RegistrationResponse(
            **UserResponse.model_validate(user).model_dump(), confirm_email=confirm_email
        )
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
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Signs in with an email address and password. Too many wrong passwords mean a wait."""
    logger.info("Login endpoint called")
    address = _caller_address(request)
    person = _login_key(request, data.email)
    await count_attempt("login-address", address, limit=100, seconds=15 * MINUTE)
    await count_attempt("login", person, limit=10, seconds=15 * MINUTE)
    await count_attempt("login-email", data.email, limit=100, seconds=HOUR)
    repository = UserRepository(db)
    service = UserService(repository)
    try:
        token = await service.login(data)
        await forget_attempts("login", person)
        await forget_attempts("login-email", data.email)
        logger.info("Login successful")
        return _token_response(response, token)
    except ValueError as e:
        logger.warning("Login failed", reason="invalid_credentials_or_inactive_account")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except AppException:
        raise
    except Exception as e:
        logger.error("Unexpected error in login", error_type=type(e).__name__)
        raise


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="Sign out")
async def logout(
    response: Response,
    token: str | None = Depends(get_access_token),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Ends the sign-in on the server, so a copy of its token is of no use either."""
    clear_session_cookie(response)
    if not token:
        return
    try:
        session_id = decode_access_token(token).get("sid")
    except JWTError:
        return
    if session_id:
        await UserService(UserRepository(db)).logout(session_id)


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
    response: Response,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TokenResponse:
    """Signs out all other devices. The returned token replaces the caller's own."""
    await count_attempt("change-password", current_user.id, limit=10, seconds=15 * MINUTE)
    try:
        token = await UserService(UserRepository(db)).change_password(
            current_user, data.current_password, data.new_password
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    await forget_attempts("change-password", current_user.id)
    return _token_response(response, token)


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Email a link to reset the password",
)
async def forgot_password(
    data: PasswordResetRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Answers the same whether or not the address has an account."""
    if not is_email_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Passwords cannot be reset by email yet, because email is not set up on the server.",
        )
    await count_attempt("account-email", _caller_address(request), limit=20, seconds=HOUR)
    user = await UserRepository(db).get_by_email(data.email)
    if user and user.is_active and await _may_email(user.id, "password-reset"):
        background_tasks.add_task(
            send_password_reset_email, user.email, user.id, user.hashed_password
        )
    return MessageResponse(
        message=(
            "If this address has an account, a reset link is on its way. "
            f"It works for {PASSWORD_RESET_MINUTES} minutes."
        )
    )


@router.post(
    "/resend-verification",
    response_model=MessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Email a new link to confirm the address",
)
async def resend_verification(
    data: VerificationRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Answers the same whether or not the address has an account that needs one."""
    await count_attempt("account-email", _caller_address(request), limit=20, seconds=HOUR)
    user = await UserRepository(db).get_by_email(data.email)
    if (
        user
        and user.is_active
        and not user.email_verified_at
        and await _may_email(user.id, "email-verification")
    ):
        background_tasks.add_task(send_verification_email, user.email, user.id)
    return MessageResponse(
        message="If this address still needs confirming, a new link is on its way."
    )


@router.post("/verify-email", response_model=MessageResponse, summary="Confirm an email address")
async def verify_email(
    data: EmailVerification,
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Uses the token from the emailed link."""
    try:
        await UserService(UserRepository(db)).verify_email(data.token)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return MessageResponse(message="Your email address is confirmed. You can sign in now.")


async def _may_email(user_id: str, purpose: str) -> bool:
    """Keeps anyone from flooding a mailbox. Sends anyway when Redis cannot be asked."""
    if redis_manager.client is None:
        return True
    try:
        return bool(
            await redis_manager.client.set(
                f"{purpose}:{user_id}", "sent", nx=True, ex=ACCOUNT_EMAIL_INTERVAL
            )
        )
    except RedisError:
        return True


@router.post("/reset-password", response_model=MessageResponse, summary="Set a new password")
async def reset_password(
    data: PasswordReset,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Uses the token from the emailed link."""
    try:
        user = await UserService(UserRepository(db)).reset_password(data.token, data.new_password)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    # Whoever forgot the password has often used up the attempts.
    await forget_attempts("login", _login_key(request, user.email))
    await forget_attempts("login-email", user.email)
    return MessageResponse(message="Your password was changed. You can sign in now.")
