"""An unanswered Gemini call must end, or it holds up every other background job."""

import asyncio
import time
from unittest.mock import AsyncMock, patch

import pytest
from pydantic import BaseModel

from src.ai.clients.gemini import GeminiClient
from src.ai.exceptions import GeminiException
from src.config import settings


class _Answer(BaseModel):
    text: str


async def _never_answers(**kwargs):
    await asyncio.sleep(30)


@pytest.mark.asyncio
@pytest.mark.parametrize("structured", [True, False])
async def test_unanswered_call_ends_at_the_deadline(structured: bool) -> None:
    client = GeminiClient(api_key="test-key", timeout=0.05)
    call = AsyncMock(side_effect=_never_answers)

    with patch("src.ai.clients.gemini.genai.Client") as sdk:
        sdk.return_value.aio.models.generate_content = call
        started = time.perf_counter()
        with pytest.raises(GeminiException, match="did not answer within 0.05 seconds"):
            if structured:
                await client.generate_structured("prompt", _Answer)
            else:
                await client.generate_text("prompt")

    assert time.perf_counter() - started < 5
    # Celery retries the whole job later, so the client does not retry a timeout.
    assert call.await_count == 1


def test_default_deadline_comes_from_settings() -> None:
    assert GeminiClient(api_key="test-key").timeout == settings.ai.gemini_timeout_seconds
