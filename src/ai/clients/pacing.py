"""Keeps calls to Gemini within the number of requests allowed per minute."""

from __future__ import annotations

import time
from collections import deque

WINDOW_SECONDS = 60.0


class RequestPacer:
    """Hands out start times so that at most ``per_minute`` calls start in any minute.

    It covers one process. Several workers together can still go over the limit;
    Google then answers with a waiting time, which ``hold_off`` passes on to
    every later call of this process.
    """

    def __init__(self) -> None:
        self._starts: deque[float] = deque()
        self._held_until = 0.0

    def wait_needed(self, per_minute: int) -> float:
        """Returns how many seconds the next call has to wait."""
        now = time.monotonic()
        start = max(now, self._held_until)
        if per_minute and len(self._starts) >= per_minute:
            start = max(start, self._starts[-per_minute] + WINDOW_SECONDS)
        return start - now

    def reserve(self, per_minute: int) -> float:
        """Books the next start time and returns the seconds until then."""
        wait = self.wait_needed(per_minute)
        now = time.monotonic()
        self._starts.append(now + wait)
        while self._starts[0] < now - WINDOW_SECONDS:
            self._starts.popleft()
        return wait

    def held_for(self) -> float:
        """Returns the seconds left of the time Google asked to wait."""
        return max(0.0, self._held_until - time.monotonic())

    def hold_off(self, seconds: float) -> None:
        """Starts no call for this long."""
        self._held_until = max(self._held_until, time.monotonic() + seconds)


#: Models that did not answer, and until when other models are asked first.
_resting: dict[str, float] = {}


def rest(model: str, seconds: float) -> None:
    """Asks another model first for this long."""
    _resting[model] = time.monotonic() + seconds


def is_resting(model: str) -> bool:
    return _resting.get(model, 0.0) > time.monotonic()


_pacers: dict[str, RequestPacer] = {}


def pacer_for(model: str) -> RequestPacer:
    """Returns the pacer of a model. Google counts requests per model."""
    return _pacers.setdefault(model, RequestPacer())
