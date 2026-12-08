"""Read only the pending-event count from the lab agent's SQLite outbox."""

from __future__ import annotations

import argparse
import os
import sqlite3
from pathlib import Path


def default_database() -> Path:
    override = os.environ.get("OPENGUARD_LAB_AGENT_DB", "").strip()
    if override:
        return Path(override).expanduser()
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        raise RuntimeError("LOCALAPPDATA is unavailable; pass --database")
    return Path(local_app_data) / "OpenGuardKids" / "lab-agent-state.sqlite3"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path)
    parser.add_argument("--expect-count", type=int)
    args = parser.parse_args()
    database = (args.database or default_database()).resolve()
    if not database.is_file():
        raise RuntimeError(f"Lab agent database not found: {database}")
    connection = sqlite3.connect(database.as_uri() + "?mode=ro", uri=True, timeout=5)
    try:
        count = int(connection.execute("SELECT COUNT(*) FROM pending_events").fetchone()[0])
    finally:
        connection.close()
    print(f"Pending lab outbox events: {count}")
    if args.expect_count is not None and count != args.expect_count:
        raise RuntimeError(f"Expected {args.expect_count} queued event(s), found {count}")
    print("TASK-078 outbox read: PASS (read-only)")


if __name__ == "__main__":
    main()
