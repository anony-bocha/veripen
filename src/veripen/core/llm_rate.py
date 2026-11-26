"""Shared token- and request-aware pacing for cloud LLM calls.

Providers impose both token-per-minute and request-per-minute limits.  The
planner and the judge are separate objects but share the same provider quota,
so they must share one limiter.  A call reserves an estimate (prompt characters
/ 4 + max output tokens), then settles to the actual usage reported by the
provider.  When a window is full, the caller sleeps rather than provoking a 429.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Any


@dataclass
class _Reservation:
    at: float
    tokens: int


class TokenRateLimiter:
    def __init__(
        self,
        limit: int,
        window_s: float = 60.0,
        rpm_limit: int = 0,
    ) -> None:
        self.limit = int(limit)
        self.window_s = float(window_s)
        self.rpm_limit = max(0, int(rpm_limit))
        self._events: deque[_Reservation] = deque()
        self._requests: deque[float] = deque()
        self._lock = threading.Lock()

    def _prune(self, now: float) -> None:
        while self._events and now - self._events[0].at >= self.window_s:
            self._events.popleft()
        while self._requests and now - self._requests[0] >= self.window_s:
            self._requests.popleft()

    def _used(self) -> int:
        return sum(event.tokens for event in self._events)

    def acquire(self, estimated_tokens: int) -> _Reservation:
        estimated = max(1, int(estimated_tokens))
        with self._lock:
            while True:
                now = time.monotonic()
                self._prune(now)
                if self.rpm_limit and len(self._requests) >= self.rpm_limit:
                    wait = self.window_s - (now - self._requests[0]) + 0.25
                    time.sleep(max(0.25, wait))
                    continue
                if (
                    self.limit <= 0
                    or not self._events
                    or self._used() + estimated <= self.limit
                ):
                    reservation = _Reservation(now, estimated)
                    self._events.append(reservation)
                    self._requests.append(now)
                    return reservation
                wait = self.window_s - (now - self._events[0].at) + 0.25
                time.sleep(max(0.25, wait))

    def settle(self, reservation: _Reservation, actual_tokens: int) -> None:
        with self._lock:
            reservation.tokens = max(0, int(actual_tokens))


class _NullLimiter:
    def acquire(self, estimated_tokens: int) -> _Reservation:
        return _Reservation(time.monotonic(), 0)

    def settle(self, reservation: _Reservation, actual_tokens: int) -> None:
        return None


_NULL = _NullLimiter()
_LIMITERS: dict[tuple[str, int, int], TokenRateLimiter] = {}
_LIMITERS_LOCK = threading.Lock()


def get_limiter(
    model: str,
    tpm_limit: int,
    rpm_limit: int = 0,
) -> TokenRateLimiter | _NullLimiter:
    if tpm_limit <= 0 and rpm_limit <= 0:
        return _NULL
    key = (model, int(tpm_limit), int(rpm_limit))
    with _LIMITERS_LOCK:
        limiter = _LIMITERS.get(key)
        if limiter is None:
            limiter = TokenRateLimiter(tpm_limit, rpm_limit=rpm_limit)
            _LIMITERS[key] = limiter
        return limiter


def estimate_tokens(messages: list[dict[str, Any]], max_tokens: int) -> int:
    """Conservative prompt estimate; the caller settles to actual usage."""
    chars = sum(len(str(message.get("content", ""))) for message in messages)
    return max(1, chars // 4 + int(max_tokens) + 128)


__all__ = ["TokenRateLimiter", "estimate_tokens", "get_limiter"]
