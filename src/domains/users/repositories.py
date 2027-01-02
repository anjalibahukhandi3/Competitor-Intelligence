"""User repository layer responsible for database interaction."""

from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.domains.users.models import User, UserSession


class UserRepository:
    """Repository handling database operations for the User entity."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, user: User) -> User:
        """Persists a new user record in the database."""
        self.db.add(user)
        await self.db.commit()
        await self.db.refresh(user)
        return user

    async def update(self, user: User) -> User:
        """Saves the changes made to a loaded user."""
        await self.db.commit()
        await self.db.refresh(user)
        return user

    async def get_by_email(self, email: str) -> User | None:
        """Retrieves a user by their email address, whatever its capitals.

        Older versions could keep two accounts that differ only in capitals, so
        the address exactly as given comes first.
        """
        statement = (
            select(User)
            .where(func.lower(User.email) == email.lower())
            .order_by((User.email == email).desc(), User.created_at)
            .limit(1)
        )
        result = await self.db.execute(statement)
        return result.scalar_one_or_none()

    async def get_by_id(self, user_id: str) -> User | None:
        """Retrieves a user by their unique primary key ID."""
        statement = select(User).where(User.id == user_id)
        result = await self.db.execute(statement)
        return result.scalar_one_or_none()

    async def exists_by_email(self, email: str) -> bool:
        """Checks if a user with the given email already exists."""
        user = await self.get_by_email(email)
        return user is not None

    async def delete(self, user_id: str) -> None:
        """Deletes a user. The database deletes everything that belongs to them."""
        await self.db.execute(delete(User).where(User.id == user_id))
        await self.db.commit()

    async def get_by_session(self, session_id: str, user_id: str) -> User | None:
        """Retrieves a user while this sign-in of theirs has not ended."""
        statement = (
            select(User)
            .join(UserSession, UserSession.user_id == User.id)
            .where(
                UserSession.id == session_id,
                User.id == user_id,
                UserSession.expires_at > func.now(),
            )
        )
        result = await self.db.execute(statement)
        return result.scalar_one_or_none()

    async def start_session(self, user_id: str, expires_at: datetime) -> str:
        """Records a sign-in, clears the user's expired ones, and returns its ID."""
        await self.db.execute(
            delete(UserSession).where(
                UserSession.user_id == user_id, UserSession.expires_at <= func.now()
            )
        )
        session = UserSession(user_id=user_id, expires_at=expires_at)
        self.db.add(session)
        await self.db.commit()
        return session.id

    async def end_session(self, session_id: str) -> None:
        """Signs one device out."""
        await self.db.execute(delete(UserSession).where(UserSession.id == session_id))
        await self.db.commit()

    async def end_all_sessions(self, user_id: str) -> None:
        """Signs every device out. Saved together with the caller's next change."""
        await self.db.execute(delete(UserSession).where(UserSession.user_id == user_id))
