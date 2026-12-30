"""Profile, password change and password reset, against the real test database."""

from contextlib import aclosing
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs, urlsplit

import pytest
from httpx import ASGITransport, AsyncClient

from src.core.security import create_access_token, create_password_reset_token
from src.main import app
from tests.helpers import signed_in_client

pytestmark = pytest.mark.usefixtures("test_database")

OLD, NEW = "SecurePass123!", "Another456Pass"


async def _can_sign_in(client: AsyncClient, email: str, password: str) -> bool:
    response = await client.post("/auth/login", json={"email": email, "password": password})
    return response.status_code == 200


async def test_sign_up_keeps_the_profile_and_settings_change_it() -> None:
    client, user_id = await signed_in_client()
    async with aclosing(client):
        me = (await client.get("/auth/me")).json()
        assert me["id"] == user_id and me["first_name"] is None

        account = {"email": f"named-{user_id[:8]}@example.com", "password": OLD}
        named = await client.post(
            "/auth/register", json={**account, "first_name": " Asha ", "last_name": "Rao", "company": ""}
        )
        assert named.json()["first_name"] == "Asha"
        assert named.json()["company"] is None

        updated = await client.patch("/auth/me", json={"first_name": "Mira", "company": "Orbitdesk"})
        assert updated.status_code == 200
        await client.patch("/auth/me", json={"company": ""})
        me = (await client.get("/auth/me")).json()
        assert (me["first_name"], me["company"]) == ("Mira", None)
        assert "hashed_password" not in me

        assert (await client.patch("/auth/me", json={"company": "x" * 201})).status_code == 422


async def test_profile_needs_a_sign_in() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        assert (await client.get("/auth/me")).status_code == 401
        assert (await client.patch("/auth/me", json={})).status_code == 401
        body = {"current_password": OLD, "new_password": NEW}
        assert (await client.post("/auth/change-password", json=body)).status_code == 401


async def test_changing_the_password_signs_out_other_devices() -> None:
    client, user_id = await signed_in_client()
    async with aclosing(client):
        email = (await client.get("/auth/me")).json()["email"]

        wrong = await client.post(
            "/auth/change-password", json={"current_password": "Wrong12345", "new_password": NEW}
        )
        assert wrong.status_code == 400

        with patch("src.core.security.datetime") as clock:
            clock.now.return_value = datetime.now(timezone.utc) - timedelta(minutes=5)
            other_device = create_access_token(user_id)

        changed = await client.post(
            "/auth/change-password", json={"current_password": OLD, "new_password": NEW}
        )
        assert changed.status_code == 200

        client.headers["Authorization"] = f"Bearer {other_device}"
        assert (await client.get("/auth/me")).status_code == 401
        client.headers["Authorization"] = f"Bearer {changed.json()['access_token']}"
        assert (await client.get("/auth/me")).status_code == 200

        assert await _can_sign_in(client, email, NEW)
        assert not await _can_sign_in(client, email, OLD)


async def test_reset_link_works_once() -> None:
    client, _ = await signed_in_client()
    async with aclosing(client):
        email = (await client.get("/auth/me")).json()["email"]
        send = AsyncMock()
        with (
            patch("src.api.v1.auth.is_email_configured", return_value=True),
            patch("src.domains.users.services.send_email", send),
        ):
            known = await client.post("/auth/forgot-password", json={"email": email})
            unknown = await client.post("/auth/forgot-password", json={"email": "nobody@example.com"})

        assert known.status_code == 202
        assert known.json() == unknown.json()
        send.assert_awaited_once()
        assert send.await_args.kwargs["to_email"] == email

        link = urlsplit(send.await_args.kwargs["text"].splitlines()[1])
        assert link.path == "/auth/reset-password"
        body = {"token": parse_qs(link.query)["token"][0], "new_password": NEW}
        assert (await client.post("/auth/reset-password", json=body)).status_code == 200
        assert await _can_sign_in(client, email, NEW)

        again = await client.post("/auth/reset-password", json={**body, "new_password": "Third789Pass"})
        assert again.status_code == 400
        assert await _can_sign_in(client, email, NEW)


async def test_tokens_cannot_stand_in_for_each_other() -> None:
    client, user_id = await signed_in_client()
    async with aclosing(client):
        access_token = client.headers["Authorization"].removeprefix("Bearer ")
        for token in (access_token, "nonsense"):
            body = {"token": token, "new_password": NEW}
            assert (await client.post("/auth/reset-password", json=body)).status_code == 400

        client.headers["Authorization"] = f"Bearer {create_password_reset_token(user_id, 'any')}"
        assert (await client.get("/auth/me")).status_code == 401


async def test_expired_reset_link_is_refused() -> None:
    client, user_id = await signed_in_client()
    async with aclosing(client):
        with patch("src.core.security.PASSWORD_RESET_MINUTES", -1):
            token = create_password_reset_token(user_id, "any")
        body = {"token": token, "new_password": NEW}
        assert (await client.post("/auth/reset-password", json=body)).status_code == 400


async def test_reset_says_so_when_email_is_not_set_up() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        with patch("src.api.v1.auth.is_email_configured", return_value=False):
            response = await client.post("/auth/forgot-password", json={"email": "a@example.com"})
    assert response.status_code == 503
    assert "not set up" in response.json()["detail"]
