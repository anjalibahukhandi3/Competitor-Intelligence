"""User service layer containing core authentication and domain business logic."""

from __future__ import annotations

import html
from datetime import datetime, timezone

import structlog

from src.config import settings
from src.core.security import (
    PASSWORD_RESET_MINUTES,
    create_access_token,
    create_password_reset_token,
    hash_password,
    matches_password_fingerprint,
    read_password_reset_token,
    verify_password,
)
from src.core.utils.email import EmailException, send_email
from src.domains.users.models import User
from src.domains.users.repositories import UserRepository
from src.domains.users.schemas import UserCreate, UserLogin, UserProfile

logger = structlog.get_logger(__name__)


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
            email=data.email,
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
            raise ValueError("Invalid email or password")

        if not verify_password(data.password, user.hashed_password):
            raise ValueError("Invalid email or password")

        if not user.is_active:
            raise ValueError("User account is inactive")

        return create_access_token(user.id, email=user.email)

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
        return create_access_token(user.id, email=user.email)

    async def reset_password(self, token: str, new_password: str) -> None:
        """Sets a new password with the token from a reset link, which works once."""
        contents = read_password_reset_token(token)
        user = await self.repository.get_by_id(contents[0]) if contents else None
        if (
            user is None
            or not user.is_active
            or not matches_password_fingerprint(contents[1], user.hashed_password)
        ):
            raise ValueError("This link has expired or was already used. Ask for a new one.")
        await self._set_password(user, new_password)

    async def _set_password(self, user: User, password: str) -> None:
        user.hashed_password = hash_password(password)
        user.password_changed_at = datetime.now(timezone.utc)
        await self.repository.update(user)


async def send_password_reset_email(email: str, user_id: str, hashed_password: str) -> None:
    """Emails the reset link. Runs after the response, so a failure is only logged."""
    token = create_password_reset_token(user_id, hashed_password)
    link = f"{settings.app_url.rstrip('/')}/auth/reset-password?token={token}"
    note = (
        f"The link works once, for {PASSWORD_RESET_MINUTES} minutes. "
        "If you did not ask for this, ignore this email; your password stays the same."
    )
    try:
        await send_email(
            to_email=email,
            subject="Reset your password",
            text=f"Choose a new password here:\n{link}\n\n{note}",
            html_body=(
                f'<p><a href="{html.escape(link)}">Choose a new password</a></p><p>{html.escape(note)}</p>'
            ),
        )
    except EmailException as exc:
        logger.error("Password reset email could not be sent", user_id=user_id, error=exc.message)
