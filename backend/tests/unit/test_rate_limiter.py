"""Unit tests for the stdlib login throttle (fake clock, no HTTP)."""
from app.core.rate_limit import LoginRateLimiter


class FakeClock:
    def __init__(self):
        self.now = 1_000.0

    def __call__(self):
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def make_limiter(attempts: int = 3, window: int = 60):
    clock = FakeClock()
    return LoginRateLimiter(attempts=attempts, window_seconds=window, clock=clock), clock


def test_under_limit_allows_attempts():
    limiter, _ = make_limiter()
    for _ in range(2):  # attempts - 1
        limiter.record_failure("ip")
        assert limiter.retry_after("ip") is None


def test_blocks_at_limit_with_retry_after():
    limiter, _ = make_limiter()
    for _ in range(3):
        limiter.record_failure("ip")
    retry_after = limiter.retry_after("ip")
    assert isinstance(retry_after, int)
    assert 1 <= retry_after <= 60


def test_window_slides_open_after_expiry():
    limiter, clock = make_limiter(attempts=3, window=60)
    for _ in range(3):
        limiter.record_failure("ip")
    assert limiter.retry_after("ip") is not None
    clock.advance(59)
    assert limiter.retry_after("ip") is not None, "still throttled inside the window"
    clock.advance(2)  # 61s total
    assert limiter.retry_after("ip") is None, "window slid open"


def test_success_reset_clears_the_key():
    limiter, _ = make_limiter()
    for _ in range(3):
        limiter.record_failure("ip")
    assert limiter.retry_after("ip") is not None
    limiter.reset("ip")
    assert limiter.retry_after("ip") is None


def test_keys_are_independent():
    limiter, _ = make_limiter()
    for _ in range(3):
        limiter.record_failure("ip-a")
    assert limiter.retry_after("ip-a") is not None
    assert limiter.retry_after("ip-b") is None


def test_clear_wipes_every_key():
    limiter, _ = make_limiter()
    limiter.record_failure("ip-a")
    limiter.record_failure("ip-b")
    limiter.clear()
    assert limiter.retry_after("ip-a") is None
    assert limiter.retry_after("ip-b") is None
