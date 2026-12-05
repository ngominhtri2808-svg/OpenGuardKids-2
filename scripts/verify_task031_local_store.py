"""Verify TASK-031 SQLite/WAL policy and event persistence in a temp database."""

from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.local_store import LocalStateStore  # noqa: E402


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="ogk-task031-") as temp:
        database = Path(temp) / "task031.sqlite3"

        store = LocalStateStore(database)
        store.initialize_demo_policy()
        first_policy = store.latest_policy()
        if (
            first_policy is None
            or first_policy["revision"] != 1
            or first_policy["payload"].get("remaining_seconds") != 3600
        ):
            raise RuntimeError("Initial demo policy was not persisted")
        print("SQLite demo policy initialization: PASS")

        store.save_policy(
            2,
            {"mode": "demo", "remaining_seconds": 1800, "notice": "TASK-031 verification"},
        )
        event = {
            "ts": "2026-12-03T00:00:00Z",
            "device_id": "task031-device",
            "child_id": "task031-child",
            "type": "app_start",
            "subject": "Example App",
            "duration_sec": None,
            "policy_id": "task031-policy",
        }
        event_id = store.enqueue_event(event)

        reopened = LocalStateStore(database)
        reopened.initialize_demo_policy()
        policy = reopened.latest_policy()
        events = reopened.pending_events()
        if policy is None or policy["revision"] != 2:
            raise RuntimeError("Latest policy did not survive reopening the store")
        if policy["payload"].get("remaining_seconds") != 1800:
            raise RuntimeError("Updated policy payload did not survive reopening the store")
        if len(events) != 1 or events[0]["event_id"] != event_id:
            raise RuntimeError("Pending event did not survive reopening the store")
        print("Policy and pending event persistence after store reopen: PASS")

        connection = sqlite3.connect(database)
        try:
            journal_mode = connection.execute("PRAGMA journal_mode").fetchone()[0]
            if str(journal_mode).lower() != "wal":
                raise RuntimeError(f"SQLite journal mode is {journal_mode!r}, expected WAL")
            row = connection.execute(
                "SELECT payload_json FROM latest_policy WHERE singleton = 1"
            ).fetchone()
            if row is None or json.loads(row[0]).get("remaining_seconds") != 1800:
                raise RuntimeError("Persisted SQLite row did not contain the newest policy")
        finally:
            connection.close()
        print("SQLite WAL mode and persisted row: PASS")

    print("TASK-031 local-store verification: PASS (temporary database removed)")


if __name__ == "__main__":
    main()
