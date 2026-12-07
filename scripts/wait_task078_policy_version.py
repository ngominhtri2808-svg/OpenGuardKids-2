"""Measure when a newer policy appears in the VM's read-only cache."""

from __future__ import annotations

import argparse
import json
import sqlite3
import time
from pathlib import Path

from inspect_task078_policy_cache import default_database


def read_policy(database: Path) -> tuple[int, dict] | None:
    connection = sqlite3.connect(database.as_uri() + "?mode=ro", uri=True, timeout=5)
    try:
        row = connection.execute(
            "SELECT server_version, payload_json FROM remote_policy WHERE singleton=1"
        ).fetchone()
    finally:
        connection.close()
    if row is None:
        return None
    return int(row[0]), json.loads(row[1])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--after-version", required=True, type=int)
    parser.add_argument("--expect-weekend", required=True, type=int)
    parser.add_argument("--timeout", type=float, default=60)
    parser.add_argument("--database", type=Path)
    args = parser.parse_args()
    database = (args.database or default_database()).resolve()
    if not database.is_file():
        raise RuntimeError(f"Lab agent database not found: {database}")
    initial = read_policy(database)
    if initial is None or initial[0] != args.after_version:
        raise RuntimeError(f"Expected current version {args.after_version}; found {initial[0] if initial else 'none'}")
    print(f"Waiting for policy newer than {args.after_version}. Save the change on the parent portal now.", flush=True)
    started = time.monotonic()
    while time.monotonic() - started <= args.timeout:
        current = read_policy(database)
        if current and current[0] > args.after_version:
            elapsed = time.monotonic() - started
            quota = current[1].get("daily_quota", {})
            weekend = quota.get("weekend_minutes")
            if weekend != args.expect_weekend:
                raise RuntimeError(
                    f"New version {current[0]} has weekend={weekend}; expected {args.expect_weekend}"
                )
            print(f"New cached policy version: {current[0]}; weekend minutes: {weekend}")
            print(f"Elapsed from monitor start: {elapsed:.2f} seconds (includes time before Save)")
            if elapsed > 60:
                raise RuntimeError("Update exceeded the 60-second acceptance bound")
            print("TASK-078 policy update within 60 seconds: PASS")
            return
        time.sleep(0.2)
    raise TimeoutError(f"No newer policy was cached within {args.timeout:.0f} seconds")


if __name__ == "__main__":
    main()
