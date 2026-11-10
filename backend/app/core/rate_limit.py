"""Bounded, in-process sliding-window rate limiter.

Stdlib only (``time`` + ``threading``) — no Redis, no extra dependencies.
State lives in this process, which matches the single-uvicorn-process setup
the project ships with; a multi-worker deployment would need shared storage.

### Deployment behavior

- Limits are atomic within one application process. The
  ``check_and_record()`` method acquires ``self._lock`` and either admits a
  request and records it, or returns the retry delay — a single atomic step.
- In-memory state is not shared between workers or instances. Two uvicorn
  workers (or separate deployment replicas) each keep their own counters, so
  the combined load can exceed the configured per-key limit.
- Multi-worker deployments need shared rate-limit storage (for example Redis
  or a database table) before the per-worker in-process limits are meaningful
  across a fleet.
- The resend-verification flow deliberately avoids allocating or updating
  account keys after the IP limit is exhausted: when
  ``verification_ip_limiter.check_and_record()`` returns a retry delay, the
  route skips ``verification_account_limiter.check_and_record(account_key)``
  so an attacker-controlled account key is never created for a throttled IP.
  This keeps the account budget from being inflated by requests that never
  reach the business logic.
"""

import threading
import time
from collections import OrderedDict

from app.config import settings


class SlidingWindowRateLimiter:
    """Counts attempts per key inside a sliding window."""

    def __init__(self, attempts: int, window_seconds: int, clock=time.monotonic, max_keys: int = 4096):
        if attempts < 1 or window_seconds < 1 or max_keys < 1:
            raise ValueError("attempts, window_seconds, and max_keys must be positive")
        self.attempts = attempts
        self.window_seconds = window_seconds
        self._clock = clock
        self.max_keys = max_keys
        self._failures: OrderedDict[str, list[float]] = OrderedDict()
        self._lock = threading.Lock()

    def _pruned(self, key: str, now: float) -> list[float]:
        """Drop expired timestamps for ``key`` and return the live ones."""
        alive = [t for t in self._failures.get(key, ()) if t > now - self.window_seconds]
        if alive:
            self._failures[key] = alive
        else:
            self._failures.pop(key, None)
        return alive

    def _cleanup_stale_keys(self, now: float) -> None:
        """Prune expired entries from oldest to newest without scanning live keys."""
        while self._failures:
            key = next(iter(self._failures))
            if self._pruned(key, now):
                # Keys are ordered by their most recent recorded attempt. If
                # the oldest one is live, every later key is live as well.
                break

    def _capacity_retry_after(self, now: float) -> int:
        earliest_expiry = min(
            max(timestamps) + self.window_seconds
            for timestamps in self._failures.values()
            if timestamps
        )
        return max(1, int(earliest_expiry - now + 0.999999))

    def check_and_record(self, key: str) -> int | None:
        """Atomically admit and record a request, or return its retry delay.

        Unknown keys fail closed if the bounded in-process store is full. A
        rejected request never creates a new per-key entry.
        """
        with self._lock:
            now = self._clock()
            self._cleanup_stale_keys(now)
            hits = self._pruned(key, now)
            if len(hits) >= self.attempts:
                return max(1, int(hits[0] + self.window_seconds - now))
            if key not in self._failures and len(self._failures) >= self.max_keys:
                return self._capacity_retry_after(now)
            self._failures.pop(key, None)
            self._failures[key] = [*hits, now]
            return None

    def retry_after(self, key: str) -> int | None:
        """Seconds until ``key`` may try again, or ``None`` when under the limit."""
        with self._lock:
            now = self._clock()
            self._cleanup_stale_keys(now)
            hits = self._pruned(key, now)
            if len(hits) < self.attempts:
                return None
            return max(1, int(hits[0] + self.window_seconds - now))

    def record_attempt(self, key: str) -> None:
        with self._lock:
            now = self._clock()
            self._cleanup_stale_keys(now)
            hits = self._pruned(key, now)
            if len(hits) >= self.attempts:
                return
            if key not in self._failures and len(self._failures) >= self.max_keys:
                return
            self._failures.pop(key, None)
            self._failures[key] = [*hits, now]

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
