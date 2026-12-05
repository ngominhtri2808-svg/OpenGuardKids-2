"""Reusable 60-second, non-overlapping heartbeat scheduler for the agent."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable


HEARTBEAT_INTERVAL_SECONDS = 60


def heartbeat_delay(*, next_deadline: float, now: float) -> float:
    """Return remaining delay, clamped to zero after a missed deadline."""
    return max(0.0, next_deadline - now)


async def run_heartbeat_loop(
    send_heartbeat: Callable[[], Awaitable[object]],
    stop_event: asyncio.Event,
    *,
    interval_seconds: float = HEARTBEAT_INTERVAL_SECONDS,
    monotonic: Callable[[], float] = time.monotonic,
) -> None:
    """Send immediately, then on monotonic 60-second deadlines until stopped.

    Deadlines are anchored to a monotonic clock to avoid wall-clock changes and
    drift from request duration. A slow request never overlaps another one.
    """
    if interval_seconds <= 0:
        raise ValueError("heartbeat interval must be positive")

    next_deadline = monotonic()
    while not stop_event.is_set():
        await send_heartbeat()
        next_deadline += interval_seconds
        delay = heartbeat_delay(next_deadline=next_deadline, now=monotonic())
        if delay <= 0:
            continue
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=delay)
        except TimeoutError:
            pass
