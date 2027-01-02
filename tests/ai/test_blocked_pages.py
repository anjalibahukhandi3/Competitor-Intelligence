"""Telling a page from a site that turns the crawler away."""

import httpx
import pytest

from src.ai.clients.firecrawl import FirecrawlClient, is_robot_check
from src.ai.exceptions import CrawlerUnavailableException, FirecrawlException, PageBlockedException


def _answer(monkeypatch, status: int, body: dict) -> None:
    async def post(self, url, **kwargs):
        return httpx.Response(status, json=body, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.AsyncClient, "post", post)


def _page(markdown: str, status: int = 200) -> dict:
    return {"success": True, "data": {"markdown": markdown, "metadata": {"statusCode": status}}}


@pytest.mark.parametrize(
    ("status", "body", "expected"),
    [
        (200, _page("Access denied", 403), PageBlockedException),
        (200, _page("Just a moment...\n\nEnable JavaScript and cookies to continue"), PageBlockedException),
        (200, _page("Oops", 500), FirecrawlException),
        (402, {"error": "Insufficient credits"}, CrawlerUnavailableException),
        (500, {"error": "All engines failed"}, FirecrawlException),
    ],
)
async def test_the_reason_a_page_was_not_read_is_kept(monkeypatch, status, body, expected) -> None:
    _answer(monkeypatch, status, body)
    with pytest.raises(FirecrawlException) as caught:
        await FirecrawlClient(api_key="fc-test-key").scrape("https://example.com", retries=1)
    assert type(caught.value) is expected


@pytest.mark.parametrize(
    "text",
    [
        "# example.com\n\nVerifying you are human. This may take a few seconds.\n\nexample.com needs to review "
        "the security of your connection before proceeding.",
        "# Access Denied\n\nYou don't have permission to access \"http://example.com/pricing\" on this server.",
        "Just a moment...",
    ],
)
def test_robot_checks_are_recognised(text) -> None:
    assert is_robot_check(text)


@pytest.mark.parametrize(
    "text",
    [
        "# Pricing\n\nPro $49\n\nStart in just a moment." + "\n\nEverything a small team needs." * 15,
        "# Contact us\n\nVerify you are human" + "\n\nWe answer every message within a day." * 15,
        "# How to pass a Cloudflare check\n\nEnable JavaScript and cookies to continue" + "\n\nSome text." * 400,
        "Welcome",
    ],
)
def test_real_pages_are_not_robot_checks(text) -> None:
    assert not is_robot_check(text)
