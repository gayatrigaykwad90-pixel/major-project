"""Small shared helpers for normalization and safe numeric handling."""
from __future__ import annotations

from typing import Any


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    if low > high:
        raise ValueError("low must not exceed high")
    return max(low, min(high, float(value)))

def normalize_proficiency(value: Any) -> float:
    """Normalize a 0..1 or 0..100 proficiency value to 0..1."""
    number = float(value or 0)
    return clamp(number / 100 if number > 1 else number)

def safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default
