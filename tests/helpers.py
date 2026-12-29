"""Shared steps for tests that run against the real test database."""

import uuid

from httpx import ASGITransport, AsyncClient

from src.main import app


async def signed_in_client() -> tuple[AsyncClient, str]:
    """Registers a new user and returns a client that is signed in, and the user's ID."""
    client = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
    account = {"email": f"test_{uuid.uuid4().hex[:8]}@example.com", "password": "SecurePass123!"}
    user = (await client.post("/auth/register", json=account)).json()
    token = (await client.post("/auth/login", json=account)).json()["access_token"]
    client.headers["Authorization"] = f"Bearer {token}"
    return client, user["id"]


async def add_competitor(client: AsyncClient, name: str = "Orbitdesk", **fields) -> dict:
    """Adds a competitor through the API and returns it."""
    response = await client.post(
        "/competitors/", json={"company_name": name, "website": "https://example.com", **fields}
    )
    assert response.status_code == 201, response.text
    return response.json()
