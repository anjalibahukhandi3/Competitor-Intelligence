"""User service layer containing core authentication and domain business logic."""

from __future__ import annotations

import asyncio
import html
from datetime import datetime, timedelta, timezone

import structlog

from src.config import settings
from src.core.security import (
    EMAIL_VERIFICATION_HOURS,
    PASSWORD_RESET_MINUTES,
    create_access_token,
    create_email_verification_token,
    create_password_reset_token,
    hash_password,
    matches_password_fingerprint,
    read_email_verification_token,
    read_password_reset_token,
    spend_password_check_time,
    verify_password,
)
from src.core.utils.email import EmailException, send_email
from src.domains.competitors.files import delete_competitor_files
from src.domains.competitors.repositories import CompetitorRepository
from src.domains.reports.repositories import ReportRepository
from src.domains.users.models import User
from src.domains.users.repositories import UserRepository
from src.domains.users.schemas import UserCreate, UserLogin, UserProfile
from src.exceptions import AppException

logger = structlog.get_logger(__name__)


class EmailNotVerifiedException(AppException):
    """Raised at sign-in, after the right password, when the email address is not confirmed."""

    def __init__(self) -> None:
        super().__init__(
            "Confirm your email address first, with the link we sent you.",
            status_code=403,
            code="email_not_verified",
        )


class UserService:
    """Service handling business rules, user registration, and authentication."""

    def __init__(self, repository: UserRepository) -> None:
        self.repository = repository

    async def register(self, data: UserCreate) -> User:
        """Registers a new user account if the email is not already registered."""
        if await self.repository.exists_by_email(data.email):
            raise ValueError("Email already registered")

        hashed_pwd = hash_password(data.password)
        user = User(
            email=data.email.lower(),
            hashed_password=hashed_pwd,
            first_name=data.first_name,
            last_name=data.last_name,
            company=data.company,
        )
        return await self.repository.create(user)

    async def login(self, data: UserLogin) -> str:
        """Authenticates user credentials and returns a JWT access token."""
        user = await self.repository.get_by_email(data.email)
        if not user:
            spend_password_check_time()
            raise ValueError("Invalid email or password")

        if not verify_password(data.password, user.hashed_password):
            raise ValueError("Invalid email or password")

        if not user.is_active:
            raise ValueError("User account is inactive")

        if settings.email_verification_required and not user.email_verified_at:
            raise EmailNotVerifiedException()

        return await self._start_session(user)

    async def logout(self, session_id: str) -> None:
        """Ends one sign-in, so its token stops working at once."""
        await self.repository.end_session(session_id)

    async def _start_session(self, user: User) -> str:
        expires_at = datetime.now(timezone.utc) + timedelta(
            minutes=settings.security.access_token_expire_minutes
        )
        session_id = await self.repository.start_session(user.id, expires_at)
        return create_access_token(user.id, email=user.email, session_id=session_id)

    async def verify_email(self, token: str, password: str) -> str:
        """Confirms an email address and signs its owner in.

        The password proves that the person who opened the email also made the
        account. Otherwise someone could sign up with another person's address
        and wait for them to confirm it.
        """
        user_id = read_email_verification_token(token)
        user = await self.repository.get_by_id(user_id) if user_id else None
        if user is None or not user.is_active:
            raise ValueError("This link has expired. Ask for a new one.")
        if not verify_password(password, user.hashed_password):
            raise ValueError("This is not the password of the new account")
        if not user.email_verified_at:
            user.email_verified_at = datetime.now(timezone.utc)
            await self.repository.update(user)
        return await self._start_session(user)

    async def update_profile(self, user: User, data: UserProfile) -> User:
        """Saves the supplied details. An empty value removes the old one."""
        for key, value in data.model_dump(exclude_unset=True).items():
            setattr(user, key, value)
        return await self.repository.update(user)

    async def change_password(self, user: User, current_password: str, new_password: str) -> str:
        """Replaces the password, signs out every device, and returns a token for this one."""
        if not verify_password(current_password, user.hashed_password):
            raise ValueError("Your current password is not correct")
        await self._set_password(user, new_password)
        return await self._start_session(user)

    async def delete_account(self, user: User, password: str) -> None:
        """Deletes the account with its competitors, checks, reports, pictures and sign-ins."""
        if not verify_password(password, user.hashed_password):
            raise ValueError("Your password is not correct")
        db = self.repository.db
        competitor_ids = [c.id for c in await CompetitorRepository(db).get_by_user(user.id)]
        pdf_paths = await ReportRepository(db).get_pdf_paths(competitor_ids)
        await self.repository.delete(user.id)
        await asyncio.to_thread(delete_competitor_files, competitor_ids, pdf_paths)

    async def reset_password(self, token: str, new_password: str) -> User:
        """Sets a new password with the token from a reset link, which works once."""
        contents = read_password_reset_token(token)
        user = await self.repository.get_by_id(contents[0]) if contents else None
        if (
            user is None
            or not user.is_active
            or not matches_password_fingerprint(contents[1], user.hashed_password)
        ):
            raise ValueError("This link has expired or was already used. Ask for a new one.")
        # The link was opened from their mailbox, which confirms the address too.
        user.email_verified_at = user.email_verified_at or datetime.now(timezone.utc)
        await self._set_password(user, new_password)
        return user

    async def _set_password(self, user: User, password: str) -> None:
        user.hashed_password = hash_password(password)
        user.password_changed_at = datetime.now(timezone.utc)
        await self.repository.end_all_sessions(user.id)
        await self.repository.update(user)


async def send_password_reset_email(email: str, user_id: str, hashed_password: str) -> None:
    """Emails the link for setting a new password."""
    token = create_password_reset_token(user_id, hashed_password)
    await _send_link(
        email,
        user_id,
        subject="Reset your password",
        action="Choose a new password",
        path=f"/auth/reset-password?token={token}",
        note=(
            f"The link works once, for {PASSWORD_RESET_MINUTES} minutes. "
            "If you did not ask for this, ignore this email; your password stays the same."
        ),
    )


async def send_verification_email(email: str, user_id: str) -> None:
    """Emails the link that confirms the address of a new account."""
    await _send_link(
        email,
        user_id,
        subject="Confirm your email address",
        action="Confirm your email address",
        path=f"/auth/verify-email?token={create_email_verification_token(user_id)}",
        note=(
            f"The link works for {EMAIL_VERIFICATION_HOURS} hours. "
            "If you did not create an account, ignore this email."
        ),
    )


async def _send_link(email: str, user_id: str, *, subject: str, action: str, path: str, note: str) -> None:
    """Emails one link. Runs after the response, so a failure is only logged."""
    link = f"{settings.app_url.rstrip('/')}{path}"
    try:
        await send_email(
            to_email=email,
            subject=subject,
            text=f"{action} here:\n{link}\n\n{note}",
            html_body=f'<p><a href="{html.escape(link)}">{action}</a></p><p>{html.escape(note)}</p>',
        )
    except EmailException as exc:
        logger.error("Account email could not be sent", subject=subject, user_id=user_id, error=exc.message)
