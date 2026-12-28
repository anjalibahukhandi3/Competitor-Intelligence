"""User domain Pydantic v2 schemas for request validation and response serialization."""

from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


def _fits_bcrypt_limit(value: str) -> str:
    if len(value.encode("utf-8")) > 72:
        raise ValueError("Password must be at most 72 UTF-8 bytes")
    return value


class UserCreate(BaseModel):
    """Schema for user registration requests."""

    email: EmailStr
    password: str = Field(..., min_length=8, description="User password (min 8 characters)")

    _password_length = field_validator("password")(_fits_bcrypt_limit)


class UserLogin(BaseModel):
    """Schema for user authentication/login requests."""

    email: EmailStr
    password: str

    _password_length = field_validator("password")(_fits_bcrypt_limit)


class UserResponse(BaseModel):
    """Schema for returning user data (sensitive fields omitted)."""

    id: str
    email: EmailStr
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    """Schema for JWT access token responses."""

    access_token: str
    token_type: str = "bearer"
