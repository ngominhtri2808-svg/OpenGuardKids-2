"""Verify the 60-second save grace, exact lock boundary, and safety bypass."""

from __future__ import annotations

import sys
import tempfile
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.daily_quota import record_daily_usage, stored_daily_usage  # noqa: E402
from app.local_store import LocalStateStore  # noqa: E402
from app.save_grace import evaluate_quota_gate  # noqa: E402
from app.schemas.quota import DailyQuotaPolicy  # noqa: E402
from app.schemas.safety import SafetyExceptionPolicy  # noqa: E402
from app.tray_agent import TrayApplication  # noqa: E402


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def main() -> None:
    policy = DailyQuotaPolicy(weekday_minutes=3, weekend_minutes=5)
    local_day = date(2026, 12, 7)  # Monday; weekday quota is three minutes.
    safety = SafetyExceptionPolicy()

    before_quota = evaluate_quota_gate(
        policy,
        local_day=local_day,
        used_seconds=179,
        target_kind="ordinary",
        target_value="ordinary.example",
    )
    require(before_quota["state"] == "allowed" and before_quota["target_allowed"],
            "Ordinary target was blocked before quota expiry")

    at_limit = evaluate_quota_gate(
        policy,
        local_day=local_day,
        used_seconds=180,
        target_kind="ordinary",
        target_value="ordinary.example",
    )
    require(at_limit["state"] == "save_grace" and at_limit["grace_seconds"] == 60,
            "The full 60-second save grace did not start at quota expiry")

    for elapsed in range(60):
        result = evaluate_quota_gate(
            policy,
            local_day=local_day,
            used_seconds=180 + elapsed,
            target_kind="ordinary",
            target_value="ordinary.example",
        )
        require(result["state"] == "save_grace" and result["target_allowed"],
                f"Ordinary target was locked before second {elapsed} of grace")
        require(result["grace_seconds"] == 60 - elapsed,
                f"Grace countdown was wrong at second {elapsed}")

    at_deadline = evaluate_quota_gate(
        policy,
        local_day=local_day,
        used_seconds=240,
        target_kind="ordinary",
        target_value="ordinary.example",
    )
    require(at_deadline["state"] == "locked" and not at_deadline["target_allowed"],
            "Ordinary access was not locked at exactly 60 seconds after quota")
    print("The complete 60-second save window ends at the exact lock boundary: PASS")

    for kind, value in (("helpline_111", "111"), ("os_emergency_call", None)):
        exception = evaluate_quota_gate(
            policy,
            local_day=local_day,
            used_seconds=240,
            target_kind=kind,
            target_value=value,
            safety_policy=safety,
        )
        require(exception["state"] == "safety_exception" and exception["target_allowed"],
                f"Safety exception {kind} was blocked after quota expiry")
    print("Mandatory child helpline and OS emergency calls remain allowed: PASS")

    with tempfile.TemporaryDirectory(prefix="ogk-task047-") as temp:
        database = Path(temp) / "agent-state.sqlite3"
        store = LocalStateStore(database)
        record_daily_usage(store, policy, local_day=local_day, additional_seconds=180)
        reopened = LocalStateStore(database)
        saved = stored_daily_usage(reopened, local_day)
        require(saved is not None and saved["used_seconds"] == 180 and not saved["locked"],
                "The start of the grace period was not retained after store reopen")
        record_daily_usage(reopened, policy, local_day=local_day, additional_seconds=59)
        reopened_again = LocalStateStore(database)
        saved = stored_daily_usage(reopened_again, local_day)
        require(saved is not None and saved["used_seconds"] == 239 and not saved["locked"],
                "Grace countdown progress was not retained after store reopen")
        final = record_daily_usage(reopened_again, policy, local_day=local_day, additional_seconds=1)
        require(final["locked"] and final["used_seconds"] == 240,
                "Persisted usage did not transition to locked at the deadline")
    print("Grace progress and locked state persist across SQLite reopen: PASS")

    tray = TrayApplication.__new__(TrayApplication)
    tray._save_grace_visible = False
    notices = []
    tray._show_time_notice = lambda title, message: notices.append(message)
    for grace, schedule_locked in ((0, False), (60, False), (59, False), (1, False), (0, False),
                                   (60, True), (45, False), (44, False)):
        tray._update_save_grace_notice({
            "quota_warnings_enabled": True, "grace_seconds": grace, "schedule_lock_due": schedule_locked,
        })
    require(len(notices) == 2 and "60 giây" in notices[0] and "45 giây" in notices[1],
            "Tray should warn on entry to available grace without repeating each poll")
    print("Managed tray notifies once when usable grace starts: PASS")
    print("TASK-047 save-grace verification: PASS (simulated 60 seconds; no Windows lock performed)")


if __name__ == "__main__":
    main()
