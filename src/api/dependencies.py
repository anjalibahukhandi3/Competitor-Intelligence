"""Shared FastAPI dependencies for authentication and authorization."""

from fastapi import Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordBearer
from jwt import InvalidTokenError
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import settings
from src.core.security import decode_access_token
from src.database import get_db
from src.domains.users.models import User
from src.domains.users.repositories import UserRepository

#: Scripts send the token in the Authorization header; browsers send it in this cookie.
SESSION_COOKIE = "competitor_session"

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)

_READ_ONLY_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def set_session_cookie(response: Response, token: str) -> None:
    """Hands the browser a token that scripts on the page cannot read."""
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=settings.security.access_token_expire_minutes * 60,
        httponly=True,
        secure=not settings.is_development,
        samesite="lax",
    )


def clear_session_cookie(response: Response) -> None:
    """Removes the cookie; the attributes must match the ones it was set with."""
    response.delete_cookie(
        SESSION_COOKIE, httponly=True, secure=not settings.is_development, samesite="lax"
    )


def is_from_own_website(request: Request) -> bool:
    """False when a browser says that another website sent the request."""
    origin = request.headers.get("origin")
    return not origin or origin in settings.allowed_origins


def get_access_token(request: Request, bearer: str | None = Depends(oauth2_scheme)) -> str | None:
    """Returns the caller's token from the header or, without one, from the cookie.

    A browser adds the cookie by itself, so a change is accepted with it only
    from the app's own website.
    """
    if bearer:
        return bearer
    if request.method not in _READ_ONLY_METHODS and not is_from_own_website(request):
        return None
    return request.cookies.get(SESSION_COOKIE)


async def get_current_user(
    token: str | None = Depends(get_access_token),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Returns the signed-in user, as long as the sign-in has not expired or been ended."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token:
        raise credentials_exception
    try:
        payload = decode_access_token(token)
    except InvalidTokenError:
        raise credentials_exception
    user_id, session_id = payload.get("sub"), payload.get("sid")
    if not user_id or not session_id:
        raise credentials_exception

    user = await UserRepository(db).get_by_session(session_id, user_id)
    if user is None or not user.is_active:
        raise credentials_exception
    # Token times are whole seconds, so compare whole seconds.
    if user.password_changed_at and payload.get("iat", 0) < int(user.password_changed_at.timestamp()):
        raise credentials_exception
    return user
