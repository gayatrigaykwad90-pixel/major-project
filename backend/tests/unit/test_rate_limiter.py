"""Unit tests for the bounded stdlib throttles (fake clock, no HTTP)."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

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


def test_atomic_check_and_record_admits_only_the_configured_count():
    limiter, _ = make_limiter(attempts=3)
    assert [limiter.check_and_record("ip") for _ in range(3)] == [None, None, None]
    assert limiter.check_and_record("ip") is not None
    assert len(limiter._failures["ip"]) == 3


def test_concurrent_boundary_requests_cannot_all_pass():
    limiter, _ = make_limiter(attempts=7)
    barrier = Barrier(32)

    def attempt(_):
        barrier.wait(timeout=5)
        return limiter.check_and_record("shared-ip") is None

    with ThreadPoolExecutor(max_workers=32) as pool:
        results = list(pool.map(attempt, range(32)))
    assert sum(results) == 7
    assert len(limiter._failures["shared-ip"]) == 7


def test_account_keys_have_independent_windows():
    limiter, _ = make_limiter(attempts=2)
    assert limiter.check_and_record("email-hash-a") is None
    assert limiter.check_and_record("email-hash-a") is None
    assert limiter.check_and_record("email-hash-a") is not None
    assert limiter.check_and_record("email-hash-b") is None


def test_expired_keys_are_cleaned_and_store_has_a_hard_bound():
    clock = FakeClock()
    limiter = LoginRateLimiter(attempts=1, window_seconds=10, clock=clock, max_keys=12)
    for index in range(12):
        assert limiter.check_and_record(f"key-{index}") is None
    assert len(limiter._failures) == 12
    assert limiter.check_and_record("overflow") is not None
    assert len(limiter._failures) == 12

    clock.advance(11)
    assert limiter.check_and_record("after-expiry") is None
    assert list(limiter._failures) == ["after-expiry"]


def test_many_distinct_identifiers_never_exceed_capacity():
    clock = FakeClock()
    limiter = LoginRateLimiter(attempts=3, window_seconds=60, clock=clock, max_keys=24)
    for index in range(500):
        limiter.check_and_record(f"identifier-{index}")
    assert len(limiter._failures) == 24
