"""In-process sliding-window throttle for failed login attempts.

Stdlib only (``time`` + ``threading``) — no Redis, no extra dependencies.
State lives in this process, which matches the single-uvicorn-process setup
the project ships with; a multi-worker deployment would need shared storage.
"""

import threading
import time

from app.config import settings


class SlidingWindowRateLimiter:
    """Counts attempts per key inside a sliding window."""

    def __init__(self, attempts: int, window_seconds: int, clock=time.time):
        self.attempts = attempts
        self.window_seconds = window_seconds
        self._clock = clock
        self._failures: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def _pruned(self, key: str, now: float) -> list[float]:
        """Drop expired timestamps for ``key`` and return the live ones."""
        alive = [t for t in self._failures.get(key, ()) if t > now - self.window_seconds]
        if alive:
            self._failures[key] = alive
        else:
            self._failures.pop(key, None)
        return alive

    def retry_after(self, key: str) -> int | None:
        """Seconds until ``key`` may try again, or ``None`` when under the limit."""
        with self._lock:
            now = self._clock()
            hits = self._pruned(key, now)
            if len(hits) < self.attempts:
                return None
            return max(1, int(hits[0] + self.window_seconds - now))

    def record_attempt(self, key: str) -> None:
        with self._lock:
            now = self._clock()
            self._pruned(key, now)
            self._failures.setdefault(key, []).append(now)

    def record_failure(self, key: str) -> None:
        self.record_attempt(key)

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._failures.clear()


LoginRateLimiter = SlidingWindowRateLimiter

login_rate_limiter = SlidingWindowRateLimiter(
    attempts=settings.login_rate_limit_attempts,
    window_seconds=settings.login_rate_limit_window_seconds,
)

ai_coach_rate_limiter = SlidingWindowRateLimiter(attempts=10, window_seconds=60)

upload_rate_limiter = SlidingWindowRateLimiter(
    attempts=settings.upload_rate_limit_attempts,
    window_seconds=settings.upload_rate_limit_window_seconds,
)
