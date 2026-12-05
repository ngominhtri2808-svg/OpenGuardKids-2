"""Verify 10/5/1-minute countdown warning thresholds and repeat suppression."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.time_warnings import QuotaWarningTracker, warning_text  # noqa: E402


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def main() -> None:
    tracker = QuotaWarningTracker()
    require(tracker.update(12 * 60, policy_revision=1) == [], "Warned before the 10-minute boundary")
    require(tracker.update(601, policy_revision=1) == [], "Warned before ten minutes remained")
    require(tracker.update(600, policy_revision=1) == [10], "10-minute warning did not fire at threshold")
    require(tracker.update(599, policy_revision=1) == [], "10-minute warning repeated")
    require(tracker.update(301, policy_revision=1) == [], "5-minute warning fired too early")
    require(tracker.update(300, policy_revision=1) == [5], "5-minute warning did not fire at threshold")
    require(tracker.update(60, policy_revision=1) == [1], "1-minute warning did not fire at threshold")
    require(tracker.update(59, policy_revision=1) == [], "1-minute warning repeated")
    print("10-, 5-, and 1-minute threshold transitions fire once each: PASS")

    missed = QuotaWarningTracker()
    require(missed.update(3600, policy_revision=7) == [], "Unexpected warning at one hour remaining")
    require(missed.update(59, policy_revision=7) == [10, 5, 1],
            "Missed thresholds were not reported after a long UI pause")
    print("Skipped polling interval reports all elapsed warning milestones: PASS")

    reset = QuotaWarningTracker()
    require(reset.update(600, policy_revision=1) == [10], "Initial threshold warning did not fire")
    require(reset.update(15 * 60, policy_revision=1) == [], "Time extension should reset the warning cycle")
    require(reset.update(600, policy_revision=1) == [10], "Warning did not re-arm after time extension")
    require(reset.update(600, policy_revision=2) == [10], "New policy version did not start a new warning cycle")
    print("New countdown or policy revision re-arms warnings: PASS")

    require(warning_text(10) == "Còn 10 phút trước khi hết thời gian sử dụng hôm nay.",
            "10-minute notice text is not clear")
    require(warning_text(5).startswith("Còn 5 phút"), "5-minute notice text is missing")
    require(warning_text(1).startswith("Còn 1 phút"), "1-minute notice text is missing")
    try:
        warning_text(2)
    except ValueError:
        pass
    else:
        raise RuntimeError("Unsupported warning milestone was accepted")
    print("Visible warning messages match all three milestones: PASS")
    print("TASK-046 time-warning verification: PASS (notification timing simulated; no Windows toast shown)")


if __name__ == "__main__":
    main()
