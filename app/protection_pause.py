"""Bounded pause for quota and weekly scheduling in a signed policy."""

from datetime import datetime
from math import ceil


PAUSE_MINUTES = (5, 15, 30)
PAUSE_KEY = "time_limit_pause"


def pause_seconds_remaining(value: object, now: datetime) -> int:
    """Treat invalid, future and expired pause windows as inactive."""
    if not isinstance(value, dict):
        return 0
    start, end = value.get("starts_at"), value.get("ends_at")
    if type(start) is not int or type(end) is not int or end - start not in {60 * m for m in PAUSE_MINUTES}:
        return 0
    timestamp = now.timestamp()
    return ceil(end - timestamp) if start <= timestamp < end else 0
