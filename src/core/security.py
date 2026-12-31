"""Security layer providing password hashing and JWT token management."""

import hashlib
import hmac
from datetime import datetime, timedelta, timezone
import bcrypt
from jose import JWTError, jwt
from passlib.context import CryptContext

from src.config import settings

# bcrypt 4.x removed ``__about__``; Passlib 1.7 still reads it during backend setup.
if not hasattr(bcrypt, "__about__"):
    bcrypt.__about__ = type("about", (), {"__version__": getattr(bcrypt, "__version__", "4.1.2")})()

PASSWORD_RESET_AUDIENCE = "password-reset"
PASSWORD_RESET_MINUTES = 30
EMAIL_VERIFICATION_AUDIENCE = "email-verification"
EMAIL_VERIFICATION_HOURS = 24

# Passlib Crypt Context configured for bcrypt
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """Hashes a plain-text password using bcrypt."""
    if len(password.encode("utf-8")) > 72:
        raise ValueError("Password must be at most 72 UTF-8 bytes")
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies a plain-text password against a hashed password."""
    if len(plain_password.encode("utf-8")) > 72:
        return False
    return pwd_context.verify(plain_password, hashed_password)


def spend_password_check_time() -> None:
    """Takes as long as checking a password, so an unknown email address cannot be told by the wait."""
    pwd_context.dummy_verify()


def create_access_token(subject: str, email: str | None = None, session_id: str | None = None) -> str:
    """Creates the signed token of one sign-in. Without a session ID the API does not accept it."""
    now = datetime.now(timezone.utc)
    expire = now + timedelta(
        minutes=settings.security.access_token_expire_minutes
    )
    payload = {
        "sub": str(subject),
        "iat": now,
        "exp": expire,
    }
    if email:
        payload["email"] = email
    if session_id:
        payload["sid"] = session_id
    return jwt.encode(
        payload,
        settings.security.secret_key,
        algorithm=settings.security.algorithm,
    )


def decode_access_token(token: str) -> dict:
    """Decodes and validates a JWT access token, returning its payload dictionary.

    Raises JWTError if the token signature is invalid or expired.
    """
    return jwt.decode(
        token,
        settings.security.secret_key,
        algorithms=[settings.security.algorithm],
    )


def _read_link_token(token: str, audience: str) -> dict | None:
    """Returns the contents of the token from an emailed link, or None when it is invalid or expired."""
    try:
        payload = jwt.decode(
            token,
            settings.security.secret_key,
            algorithms=[settings.security.algorithm],
            audience=audience,
        )
    except JWTError:
        return None
    # The library accepts tokens without an audience, such as access tokens.
    return payload if payload.get("aud") == audience else None


def create_email_verification_token(user_id: str) -> str:
    """Creates the token for the link that confirms an email address."""
    return jwt.encode(
        {
            "sub": user_id,
            "aud": EMAIL_VERIFICATION_AUDIENCE,
            "exp": datetime.now(timezone.utc) + timedelta(hours=EMAIL_VERIFICATION_HOURS),
        },
        settings.security.secret_key,
        algorithm=settings.security.algorithm,
    )


def read_email_verification_token(token: str) -> str | None:
    """Returns the user ID, or None for an invalid or expired token."""
    payload = _read_link_token(token, EMAIL_VERIFICATION_AUDIENCE)
    return payload["sub"] if payload else None


def _password_fingerprint(hashed_password: str) -> str:
    return hashlib.sha256(hashed_password.encode()).hexdigest()


def create_password_reset_token(user_id: str, hashed_password: str) -> str:
    """Creates the token for a reset link.

    It carries a fingerprint of the current password, so it stops working as
    soon as the password changes. Its audience keeps it from being accepted as
    an access token.
    """
    return jwt.encode(
        {
            "sub": user_id,
            "aud": PASSWORD_RESET_AUDIENCE,
            "exp": datetime.now(timezone.utc) + timedelta(minutes=PASSWORD_RESET_MINUTES),
            "password": _password_fingerprint(hashed_password),
        },
        settings.security.secret_key,
        algorithm=settings.security.algorithm,
    )


def read_password_reset_token(token: str) -> tuple[str, str] | None:
    """Returns the user ID and password fingerprint, or None for an invalid or expired token."""
    payload = _read_link_token(token, PASSWORD_RESET_AUDIENCE)
    return (payload["sub"], payload["password"]) if payload else None


def matches_password_fingerprint(fingerprint: str, hashed_password: str) -> bool:
    """True while the password is still the one the reset token was made for."""
    return hmac.compare_digest(fingerprint, _password_fingerprint(hashed_password))
