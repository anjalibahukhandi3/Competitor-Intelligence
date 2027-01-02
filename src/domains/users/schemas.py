"""User domain Pydantic v2 schemas for request validation and response serialization."""

from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


def _fits_bcrypt_limit(value: str) -> str:
    if len(value.encode("utf-8")) > 72:
        raise ValueError("Password must be at most 72 UTF-8 bytes")
    return value


def _blank_to_none(value: str | None) -> str | None:
    return (value or "").strip() or None


class UserProfile(BaseModel):
    """Optional details about the person behind the account."""

    first_name: str | None = Field(default=None, max_length=100)
    last_name: str | None = Field(default=None, max_length=100)
    company: str | None = Field(default=None, max_length=200)

    _trimmed = field_validator("first_name", "last_name", "company")(_blank_to_none)


class UserCreate(UserProfile):
    """Schema for user registration requests."""

    email: EmailStr
    password: str = Field(..., min_length=8, description="User password (min 8 characters)")

    _password_length = field_validator("password")(_fits_bcrypt_limit)


class PasswordChange(BaseModel):
    """A signed-in user replacing their password."""

    current_password: str
    new_password: str = Field(..., min_length=8)

    _password_length = field_validator("new_password")(_fits_bcrypt_limit)


class AccountDeletion(BaseModel):
    """A signed-in user deleting their account. The password shows that it is really them."""

    password: str

    _password_length = field_validator("password")(_fits_bcrypt_limit)


class PasswordResetRequest(BaseModel):
    """Someone who cannot sign in asking for a reset link."""

    email: EmailStr


class PasswordReset(BaseModel):
    """A new password together with the token from the emailed link."""

    token: str
    new_password: str = Field(..., min_length=8)

    _password_length = field_validator("new_password")(_fits_bcrypt_limit)


class VerificationRequest(BaseModel):
    """Someone asking for a new link to confirm their email address."""

    email: EmailStr


class EmailVerification(BaseModel):
    """The token from the emailed link, and the password of the new account."""

    token: str
    password: str

    _password_length = field_validator("password")(_fits_bcrypt_limit)


class MessageResponse(BaseModel):
    """A plain confirmation to show to the user."""

    message: str


class UserLogin(BaseModel):
    """Schema for user authentication/login requests."""

    email: EmailStr
    password: str

    _password_length = field_validator("password")(_fits_bcrypt_limit)


class UserResponse(UserProfile):
    """Schema for returning user data (sensitive fields omitted)."""

    id: str
    email: EmailStr
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RegistrationResponse(UserResponse):
    """The new account, and what is left to do before the first sign-in."""

    confirm_email: bool = Field(description="True when a link was emailed that must be opened first")


class TokenResponse(BaseModel):
    """The token for scripts. Browsers use the cookie that comes with it instead."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="Seconds until the sign-in ends")
