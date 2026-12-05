"""Monotonic usage counter that excludes locked and long-idle intervals."""

from __future__ import annotations

import math
from typing import Any


IDLE_TIMEOUT_SECONDS = 5 * 60
USAGE_SAMPLE_INTERVAL_SECONDS = 1


class UsageCounter:
    """Count wall-independent active time from periodic workstation samples.

    The first sample establishes a baseline. A sampling gap which spans a lock
    transition is excluded conservatively; otherwise idle-age data is used to
    credit at most the first five minutes after the last input.
    """

    def __init__(self, *, initial_total_seconds: float = 0.0) -> None:
        if not math.isfinite(initial_total_seconds) or initial_total_seconds < 0:
            raise ValueError("initial_total_seconds must be finite and nonnegative")
        self.total_active_seconds = float(initial_total_seconds)
        self._last_monotonic: float | None = None
        self._last_idle_seconds: float | None = None
        self._last_locked: bool | None = None

    def sample(
        self,
        *,
        monotonic_now: float,
        workstation_locked: bool,
        idle_seconds: float,
    ) -> dict[str, Any]:
        """Consume one OS/activity sample and return the credited time delta."""
        if not math.isfinite(monotonic_now):
            raise ValueError("monotonic_now must be finite")
        if not isinstance(workstation_locked, bool):
            raise ValueError("workstation_locked must be bool")
        if not math.isfinite(idle_seconds) or idle_seconds < 0:
            raise ValueError("idle_seconds must be finite and nonnegative")

        if self._last_monotonic is None:
            self._remember(monotonic_now, workstation_locked, idle_seconds)
            return self._snapshot(0.0, workstation_locked, idle_seconds)

        elapsed = monotonic_now - self._last_monotonic
        if elapsed < 0:
            raise ValueError("monotonic clock moved backwards")
        previous_idle = self._last_idle_seconds
        previous_locked = self._last_locked
        assert previous_idle is not None and previous_locked is not None

        credited = 0.0
        if elapsed > 0 and not previous_locked and not workstation_locked:
            if idle_seconds >= previous_idle + elapsed - 0.05:
                # No new input was observed; credit only through the 5-minute idle boundary.
                credited = min(elapsed, max(0.0, IDLE_TIMEOUT_SECONDS - previous_idle))
            else:
                # Input occurred during the sample interval. The idle age marks
                # the tail after that input; conservatively bound its position.
                since_input = min(elapsed, idle_seconds)
                before_input = max(0.0, elapsed - since_input)
                before_credit = min(
                    before_input,
                    max(0.0, IDLE_TIMEOUT_SECONDS - previous_idle),
                )
                after_credit = min(since_input, float(IDLE_TIMEOUT_SECONDS))
                credited = before_credit + after_credit

        self.total_active_seconds += credited
        self._remember(monotonic_now, workstation_locked, idle_seconds)
        return self._snapshot(credited, workstation_locked, idle_seconds)

    def _remember(self, now: float, locked: bool, idle_seconds: float) -> None:
        self._last_monotonic = now
        self._last_locked = locked
        self._last_idle_seconds = idle_seconds

    def _snapshot(self, delta: float, locked: bool, idle_seconds: float) -> dict[str, Any]:
        is_idle = idle_seconds > IDLE_TIMEOUT_SECONDS
        return {
            "counted_delta_seconds": delta,
            "total_active_seconds": self.total_active_seconds,
            "counting": not locked and not is_idle,
            "workstation_locked": locked,
            "idle_seconds": idle_seconds,
        }
