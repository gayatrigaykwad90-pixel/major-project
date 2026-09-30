"""Time-based decay for evidence-derived skill freshness."""
from datetime import datetime, timezone
from math import exp, log


def score(observed_at: datetime | None, *, now: datetime | None = None,
          half_life_days: float = 365.0) -> float:
    """Return freshness in [0, 1], halving every ``half_life_days``."""
    if half_life_days <= 0:
        raise ValueError("half_life_days must be greater than zero")
    if observed_at is None:
        return 1.0
    now = now or datetime.now(timezone.utc)
    if observed_at.tzinfo is None:
        observed_at = observed_at.replace(tzinfo=timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    age_days = max(0.0, (now - observed_at).total_seconds() / 86400)
    return round(exp(-log(2) * age_days / half_life_days), 4)
