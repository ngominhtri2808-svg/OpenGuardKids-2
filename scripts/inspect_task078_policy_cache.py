"""Read the lab agent's cached policy summary without modifying its database."""

from __future__ import annotations

import argparse
import json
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
    parser.add_argument("--expect-version", type=int)
    args = parser.parse_args()
    database = (args.database or default_database()).resolve()
    if not database.is_file():
        raise RuntimeError(f"Lab agent database not found: {database}")
    connection = sqlite3.connect(database.as_uri() + "?mode=ro", uri=True, timeout=5)
    try:
        row = connection.execute(
            "SELECT server_version, payload_json, verified_at FROM remote_policy WHERE singleton=1"
        ).fetchone()
    finally:
        connection.close()
    if row is None:
        raise RuntimeError("No verified remote policy in the lab agent cache")
    version, payload_json, verified_at = row
    if args.expect_version is not None and version != args.expect_version:
        raise RuntimeError(f"Expected version {args.expect_version}, cache has version {version}")
    quota = json.loads(payload_json).get("daily_quota", {})
    print(f"Cached policy version: {version}")
    print(f"Weekday minutes: {quota.get('weekday_minutes')}; weekend minutes: {quota.get('weekend_minutes')}")
    print(f"Verified at: {verified_at}")
    print("TASK-078 local policy cache read: PASS (read-only)")


if __name__ == "__main__":
    main()
