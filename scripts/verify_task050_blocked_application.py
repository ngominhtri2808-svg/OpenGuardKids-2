"""Verify safe block handling, explanation, and event logging with fake files/callbacks."""

from __future__ import annotations

import hashlib
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.application_enforcement import handle_application_decision  # noqa: E402
from app.application_identity import identify_executable  # noqa: E402
from app.local_store import LocalStateStore  # noqa: E402
from app.schemas.applications import ApplicationPolicy  # noqa: E402


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def main() -> None:
    blocked_bytes = b"TASK-050 blocked executable fixture"
    allowed_bytes = b"TASK-050 allowed executable fixture"
    policy = ApplicationPolicy(
        rules=[
            {
                "app_id": "lab-blocked",
                "process_name": "blocked-demo.exe",
                "sha256": hashlib.sha256(blocked_bytes).hexdigest(),
                "action": "block",
            },
            {
                "app_id": "lab-allowed",
                "process_name": "allowed-demo.exe",
                "sha256": hashlib.sha256(allowed_bytes).hexdigest(),
                "action": "allow",
            },
        ]
    )

    with tempfile.TemporaryDirectory(prefix="ogk-task050-") as temp:
        root = Path(temp)
        blocked_path = root / "blocked-demo.exe"
        allowed_path = root / "allowed-demo.exe"
        unknown_path = root / "unknown-demo.exe"
        blocked_path.write_bytes(blocked_bytes)
        allowed_path.write_bytes(allowed_bytes)
        unknown_path.write_bytes(b"unlisted synthetic application")
        blocked_identity = identify_executable(blocked_path, policy)
        allowed_identity = identify_executable(allowed_path, policy)
        unknown_identity = identify_executable(unknown_path, policy)
        store = LocalStateStore(root / "agent.sqlite3")
        terminated: list[int] = []
        notices: list[tuple[str, str]] = []
        fixed_now = datetime(2026, 12, 5, 12, 0, tzinfo=timezone.utc)

        allowed = handle_application_decision(
            allowed_identity,
            process_id=4201,
            terminate_process=terminated.append,
            show_notice=lambda title, message: notices.append((title, message)),
            store=store,
            device_id="lab-device",
            child_id="lab-child",
            policy_id="lab-policy",
            now=fixed_now,
        )
        require(allowed["status"] == "allowed", "allow rule was not honored")
        require(not terminated and not notices and not store.pending_events(),
                "allowed app was affected or generated a block event")
        print("Explicit allow rule leaves the application and user untouched: PASS")

        unknown = handle_application_decision(
            unknown_identity,
            process_id=4204,
            terminate_process=terminated.append,
            show_notice=lambda title, message: notices.append((title, message)),
            store=store,
            device_id="lab-device",
            child_id="lab-child",
            policy_id="lab-policy",
            now=fixed_now,
        )
        require(unknown["status"] == "unknown", "unlisted app did not remain unknown")
        require(not terminated and not notices and not store.pending_events(),
                "unknown app was affected or logged as blocked")
        print("Unknown application is not terminated or logged as blocked: PASS")

        blocked = handle_application_decision(
            blocked_identity,
            process_id=4202,
            terminate_process=terminated.append,
            show_notice=lambda title, message: notices.append((title, message)),
            store=store,
            device_id="lab-device",
            child_id="lab-child",
            policy_id="lab-policy",
            now=fixed_now,
        )
        require(blocked["status"] == "blocked" and terminated == [4202],
                "blocked app termination callback was not invoked")
        require(len(notices) == 1 and "blocked-demo" in notices[0][1],
                "plain-language explanation was not shown")
        events = store.pending_events()
        require(len(events) == 1, "block event was not queued")
        event = events[0]["payload"]
        require(event["type"] == "blocked_app" and event["subject"] == "blocked-demo.exe",
                "queued event does not describe the blocked application")
        require(len(event) == 7, "event payload no longer has exactly seven fields")
        print("Block decision invokes only the supplied process callback and shows an explanation: PASS")
        print("Blocked application is recorded using the approved seven-field event schema: PASS")

        def fail_termination(_pid: int) -> None:
            raise OSError("synthetic termination failure")

        failed_notices: list[tuple[str, str]] = []
        failed = handle_application_decision(
            blocked_identity,
            process_id=4203,
            terminate_process=fail_termination,
            show_notice=lambda title, message: failed_notices.append((title, message)),
            store=store,
            device_id="lab-device",
            child_id="lab-child",
            policy_id="lab-policy",
            now=fixed_now,
        )
        require(failed["status"] == "termination_failed", "termination failure was reported incorrectly")
        require("vẫn có thể đang chạy" in failed_notices[0][1], "failure notice hid that the app may still run")
        require(len(store.pending_events()) == 1, "failed termination was logged as a successful block")
        print("Termination failure is reported honestly and not logged as a successful block: PASS")

    print("TASK-050 blocked-application verification: PASS (synthetic callbacks; no process terminated)")


if __name__ == "__main__":
    main()
