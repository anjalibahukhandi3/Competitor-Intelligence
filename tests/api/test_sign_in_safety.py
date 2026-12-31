"""The session cookie, signing out, attempt limits and email confirmation."""

import uuid
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs, urlsplit

import pytest
from httpx import ASGITransport, AsyncClient

from src.api.dependencies import SESSION_COOKIE
from src.api.v1.auth import _caller_address
from src.config import Settings, settings
from src.core.security import (
    create_access_token,
    create_email_verification_token,
    create_password_reset_token,
)
from src.database import async_session_maker
from src.domains.users.repositories import UserRepository
from src.main import app
from src.redis import redis_manager

pytestmark = pytest.mark.usefixtures("test_database")

PASSWORD = "SecurePass123!"
WEBSITE = {"Origin": "http://localhost:3000"}


def _browser() -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


def _new_account() -> dict:
    return {"email": f"safe_{uuid.uuid4().hex[:10]}@example.com", "password": PASSWORD}


async def _sign_in(browser: AsyncClient) -> dict:
    account = _new_account()
    assert (await browser.post("/auth/register", json=account)).status_code == 201
    response = await browser.post("/auth/login", json=account)
    assert response.status_code == 200
    return response.json()


@asynccontextmanager
async def attempts_counted():
    """Redis, as the running app has it. The other tests run without."""
    redis_manager.init_pool(settings.redis.url)
    try:
        await redis_manager.client.flushdb()
        yield
        await redis_manager.client.flushdb()
    finally:
        await redis_manager.close()


@pytest.fixture
def emails():
    """Email confirmation switched on, with the emails caught."""
    send = AsyncMock()
    with (
        patch.object(settings, "require_email_verification", True),
        patch("src.api.v1.auth.is_email_configured", return_value=True),
        patch("src.domains.users.services.send_email", send),
    ):
        yield send


def _token_in(email) -> str:
    link = urlsplit(email.kwargs["text"].splitlines()[1])
    assert link.path == "/auth/verify-email"
    return parse_qs(link.query)["token"][0]


async def test_scripts_cannot_read_the_cookie_that_signs_a_browser_in() -> None:
    async with _browser() as browser:
        account = _new_account()
        await browser.post("/auth/register", json=account)
        response = await browser.post("/auth/login", json=account)
        cookie = response.headers["set-cookie"].lower()
        assert "httponly" in cookie and "samesite=lax" in cookie and "secure" not in cookie
        assert response.json()["expires_in"] == settings.security.access_token_expire_minutes * 60
        assert (await browser.get("/auth/me")).json()["email"] == account["email"]

        with patch.object(settings, "env", "production"), patch.object(
            settings, "require_email_verification", False
        ):
            response = await browser.post("/auth/login", json=account)
        assert "secure" in response.headers["set-cookie"].lower()


async def test_signing_out_ends_the_session_on_the_server() -> None:
    async with _browser() as browser, _browser() as other:
        token = (await _sign_in(browser))["access_token"]
        other.headers["Authorization"] = f"Bearer {token}"
        assert (await other.get("/auth/me")).status_code == 200

        response = await browser.post("/auth/logout", headers=WEBSITE)
        assert response.status_code == 204
        assert SESSION_COOKIE not in browser.cookies
        assert (await browser.get("/auth/me")).status_code == 401
        assert (await other.get("/auth/me")).status_code == 401
        # Signing out twice, or without a sign-in, is fine.
        assert (await browser.post("/auth/logout")).status_code == 204


async def test_signing_out_leaves_other_devices_signed_in() -> None:
    async with _browser() as phone, _browser() as laptop:
        account = _new_account()
        await phone.post("/auth/register", json=account)
        await phone.post("/auth/login", json=account)
        await laptop.post("/auth/login", json=account)
        await phone.post("/auth/logout")
        assert (await laptop.get("/auth/me")).status_code == 200


async def test_other_websites_cannot_make_changes_with_the_cookie() -> None:
    async with _browser() as browser:
        await _sign_in(browser)
        change = {"company": "Orbitdesk"}
        elsewhere = await browser.patch("/auth/me", json=change, headers={"Origin": "https://evil.example"})
        assert elsewhere.status_code == 401
        assert (await browser.patch("/auth/me", json=change, headers=WEBSITE)).status_code == 200


async def test_other_websites_cannot_sign_someone_out() -> None:
    async with _browser() as browser:
        await _sign_in(browser)
        response = await browser.post("/auth/logout", headers={"Origin": "https://evil.example"})
        assert response.status_code == 403
        assert (await browser.get("/auth/me")).status_code == 200


async def test_capitals_in_an_email_address_make_no_second_account() -> None:
    async with _browser() as browser:
        account = _new_account()
        capitals = {**account, "email": account["email"].replace("safe", "SAFE")}
        assert (await browser.post("/auth/register", json=capitals)).json()["email"] == account["email"]
        assert (await browser.post("/auth/register", json=account)).status_code == 400
        for form in (account, capitals):
            assert (await browser.post("/auth/login", json=form)).status_code == 200


def test_one_ipv6_connection_counts_as_one_visitor() -> None:
    def visitor(host: str) -> str:
        return _caller_address(SimpleNamespace(client=SimpleNamespace(host=host)))

    assert visitor("2001:db8:1:2::5") == visitor("2001:db8:1:2:ffff::9") != visitor("2001:db8:1:3::5")
    assert visitor("203.0.113.7") == "203.0.113.7"


async def test_a_token_without_a_session_is_refused() -> None:
    async with _browser() as browser:
        await _sign_in(browser)
        user_id = (await browser.get("/auth/me")).json()["id"]
        browser.cookies.clear()
        for token in (create_access_token(user_id), create_access_token(user_id, session_id="made-up")):
            headers = {"Authorization": f"Bearer {token}"}
            assert (await browser.get("/auth/me", headers=headers)).status_code == 401


async def test_password_guessing_is_stopped() -> None:
    async with attempts_counted(), _browser() as browser:
        account = _new_account()
        await browser.post("/auth/register", json=account)
        wrong = {**account, "password": "Wrong12345"}

        for _ in range(9):
            assert (await browser.post("/auth/login", json=wrong)).status_code == 400
        # The right password starts the count again.
        assert (await browser.post("/auth/login", json=account)).status_code == 200
        for _ in range(10):
            assert (await browser.post("/auth/login", json=wrong)).status_code == 400

        stopped = await browser.post("/auth/login", json=account)
        assert stopped.status_code == 429
        assert "15 minutes" in stopped.json()["detail"]
        # Someone else at the same address can still sign in.
        await _sign_in(browser)

        async with async_session_maker() as db:
            user = await UserRepository(db).get_by_email(account["email"])
        reset = {
            "token": create_password_reset_token(user.id, user.hashed_password),
            "new_password": "Another456Pass",
        }
        assert (await browser.post("/auth/reset-password", json=reset)).status_code == 200
        account["password"] = reset["new_password"]
        assert (await browser.post("/auth/login", json=account)).status_code == 200


async def test_mass_sign_ups_are_stopped() -> None:
    async with attempts_counted(), _browser() as browser:
        with patch("src.domains.users.services.hash_password", return_value="not-a-real-hash"):
            codes = [(await browser.post("/auth/register", json=_new_account())).status_code for _ in range(21)]
    assert codes == [201] * 20 + [429]


async def test_new_accounts_confirm_their_email_address(emails) -> None:
    async with _browser() as browser:
        account = _new_account()
        registered = await browser.post("/auth/register", json=account)
        assert registered.json()["confirm_email"] is True
        assert emails.await_args.kwargs["to_email"] == account["email"]

        refused = await browser.post("/auth/login", json=account)
        assert refused.status_code == 403
        assert refused.json()["code"] == "email_not_verified"
        assert SESSION_COOKIE not in browser.cookies
        # A wrong password gives nothing away about the account.
        wrong = await browser.post("/auth/login", json={**account, "password": "Wrong12345"})
        assert wrong.status_code == 400

        token = _token_in(emails.await_args)
        # Someone else's address: its owner opens the link, but never chose this password.
        stranger = await browser.post("/auth/verify-email", json={"token": token, "password": "TheirOwn123"})
        assert stranger.status_code == 400
        assert (await browser.post("/auth/login", json=account)).status_code == 403

        confirm = {"token": token, "password": PASSWORD}
        for _ in range(2):  # Opening the link again does no harm.
            assert (await browser.post("/auth/verify-email", json=confirm)).status_code == 200
        assert (await browser.get("/auth/me")).json()["email"] == account["email"]
        assert (await browser.post("/auth/login", json=account)).status_code == 200


async def test_a_new_confirmation_link_can_be_sent(emails) -> None:
    async with _browser() as browser:
        account = _new_account()
        await browser.post("/auth/register", json=account)
        known = await browser.post("/auth/resend-verification", json={"email": account["email"]})
        unknown = await browser.post("/auth/resend-verification", json={"email": "nobody@example.com"})
        assert known.status_code == 202 and known.json() == unknown.json()
        assert emails.await_count == 2

        await browser.post("/auth/verify-email", json={"token": _token_in(emails.await_args), "password": PASSWORD})
        await browser.post("/auth/resend-verification", json={"email": account["email"]})
        assert emails.await_count == 2


async def test_only_a_confirmation_token_confirms_an_address(emails) -> None:
    async with _browser() as browser:
        user_id = (await browser.post("/auth/register", json=_new_account())).json()["id"]
        with patch("src.core.security.EMAIL_VERIFICATION_HOURS", -1):
            expired = create_email_verification_token(user_id)
        for token in (expired, create_access_token(user_id), create_password_reset_token(user_id, "any"), "x"):
            assert (await browser.post("/auth/verify-email", json={"token": token, "password": PASSWORD})).status_code == 400


async def test_sign_up_says_so_when_confirmation_emails_cannot_be_sent(emails) -> None:
    async with _browser() as browser:
        with patch("src.api.v1.auth.is_email_configured", return_value=False):
            response = await browser.post("/auth/register", json=_new_account())
    assert response.status_code == 503
    assert "not set up" in response.json()["detail"]


def test_confirmation_is_on_by_default_outside_development() -> None:
    assert Settings(_env_file=None, ENV="development").email_verification_required is False
    live = Settings.model_construct(env="production", require_email_verification=None)
    assert live.email_verification_required is True
