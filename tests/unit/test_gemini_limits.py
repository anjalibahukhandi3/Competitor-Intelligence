"""Free Gemini keys allow a few requests a minute, and Google says how long to wait."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from google.genai.errors import APIError
from pydantic import BaseModel

from src.ai.clients import gemini, pacing
from src.ai.clients.gemini import GeminiClient
from src.ai.exceptions import GeminiException, GeminiQuotaException
from src.config import settings
from src.jobs.monitoring import run_competitor_monitoring_task
from src.jobs.reports import generate_report_task


class _Answer(BaseModel):
    text: str


GOOD = SimpleNamespace(text='{"text": "ok"}', usage_metadata=None)


def _error(code: int, *details: dict) -> APIError:
    return APIError(code, {"error": {"code": code, "message": "no", "details": list(details)}})


def _quota(period: str, delay: str) -> APIError:
    return _error(
        429,
        {"violations": [{"quotaId": f"GenerateRequestsPer{period}PerProjectPerModel-FreeTier"}]},
        {"retryDelay": delay},
    )


@pytest.fixture
def clock(monkeypatch):
    """Lets time pass only when something sleeps, and records each call's start."""
    clock = SimpleNamespace(now=1000.0, starts=[], models=[], answers=[])

    async def sleep(seconds: float) -> None:
        clock.now += seconds

    async def generate(**kwargs):
        clock.models.append(kwargs["model"])
        clock.starts.append(clock.now - 1000)
        answer = clock.answers.pop(0) if clock.answers else GOOD
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(pacing, "_pacers", {})
    monkeypatch.setattr(pacing, "_resting", {})
    monkeypatch.setattr(settings.ai, "gemini_model", "main")
    monkeypatch.setattr(settings.ai, "gemini_fallback_model", "")
    monkeypatch.setattr(pacing.time, "monotonic", lambda: clock.now)
    monkeypatch.setattr(gemini, "asyncio", SimpleNamespace(sleep=sleep, timeout=asyncio.timeout))
    monkeypatch.setattr(settings.ai, "gemini_requests_per_minute", 5)
    with patch("src.ai.clients.gemini.genai.Client") as sdk:
        sdk.return_value.aio.models.generate_content = AsyncMock(side_effect=generate)
        yield clock


async def _ask(**options) -> _Answer:
    return await GeminiClient(api_key="test-key", **options).generate_structured("prompt", _Answer)


async def test_one_report_does_not_wait_and_the_next_call_does(clock) -> None:
    for _ in range(7):
        await _ask()
    assert clock.starts == [0, 0, 0, 0, 0, 60, 60]


async def test_zero_means_no_limit(clock, monkeypatch) -> None:
    monkeypatch.setattr(settings.ai, "gemini_requests_per_minute", 0)
    for _ in range(12):
        await _ask()
    assert clock.starts == [0] * 12


async def test_waits_as_long_as_google_asks(clock) -> None:
    clock.answers = [_quota("Minute", "35.5s"), GOOD]
    assert (await _ask()).text == "ok"
    assert clock.starts == [0, 36.5]


async def test_busy_model_is_tried_again_with_growing_waits(clock) -> None:
    clock.answers = [_error(503)] * 4 + [GOOD]
    assert (await _ask()).text == "ok"
    assert clock.starts == [0, 10, 40, 100, 190]


async def test_used_up_day_ends_at_once(clock) -> None:
    clock.answers = [_quota("Day", "20s")]
    with pytest.raises(GeminiQuotaException):
        await _ask()
    assert clock.starts == [0]
    for task in (generate_report_task, run_competitor_monitoring_task):
        assert GeminiQuotaException in task.dont_autoretry_for


async def test_a_waiting_person_gets_an_answer_soon(clock) -> None:
    clock.answers = [_quota("Minute", "40s")]
    with pytest.raises(GeminiException, match="busy"):
        await _ask(max_wait=15)
    assert clock.now == 1000


async def test_request_mistakes_are_not_repeated(clock) -> None:
    clock.answers = [_error(400)]
    with pytest.raises(GeminiException):
        await _ask()
    assert clock.starts == [0]


@pytest.mark.parametrize("answers", [[_error(503)] * 2, [_quota("Day", "20s")]])
async def test_another_model_is_asked_when_the_first_does_not_answer(clock, monkeypatch, answers) -> None:
    monkeypatch.setattr(settings.ai, "gemini_fallback_model", "other")
    clock.answers = list(answers)
    assert (await _ask()).text == "ok"
    await _ask()
    assert clock.models == ["main"] * len(answers) + ["other"] * 2
    clock.now += gemini.REST_SECONDS
    await _ask()
    assert clock.models[-1] == "main"


async def test_request_mistakes_are_not_sent_to_another_model(clock, monkeypatch) -> None:
    monkeypatch.setattr(settings.ai, "gemini_fallback_model", "other")
    clock.answers = [_error(400)]
    with pytest.raises(GeminiException):
        await _ask()
    assert clock.models == ["main"]


async def test_the_models_used_without_settings_differ_and_are_asked_in_turn(clock, monkeypatch) -> None:
    fields = type(settings.ai).model_fields
    for name in ("gemini_model", "gemini_fallback_model"):
        monkeypatch.setattr(settings.ai, name, fields[name].default)
    clock.answers = [_quota("Day", "20s")]
    assert (await _ask()).text == "ok"
    assert clock.models == ["gemini-3.6-flash", "gemini-3.5-flash-lite"]
    monkeypatch.setattr(settings.ai, "gemini_model", "main")
    clock.models.clear()
    clock.answers = [_error(503)] * 2
    await _ask()
    # 3.6 is still passed over, as it was used up a moment ago.
    assert clock.models == ["main", "main", "gemini-3.5-flash-lite"]
