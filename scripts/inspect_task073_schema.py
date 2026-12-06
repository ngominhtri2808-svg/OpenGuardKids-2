"""Read-only inventory of SQLite table/column names for TASK-073.

This tool never selects stored rows. Run from an elevated PowerShell only if
the ProgramData ACL denies the current account; output contains schema names.
"""

from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _database_paths() -> dict[str, Path]:
    server_path = os.environ.get("OPENGUARD_DB_PATH", "").strip()
    program_data = os.environ.get("PROGRAMDATA", r"C:\ProgramData")
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    paths = {
        "server": Path(server_path).expanduser() if server_path else ROOT / "data" / "openguard.sqlite3",
        "ProgramData_agent": Path(program_data) / "OpenGuardKids" / "agent-state.sqlite3",
    }
    if local_app_data:
        paths["lab_agent"] = Path(local_app_data) / "OpenGuardKids" / "lab-agent-state.sqlite3"
    return paths


def _print_schema(label: str, path: Path) -> bool:
    print(f"[{label}] {path}")
    try:
        path.stat()
    except FileNotFoundError:
        print("  not present")
        return True
    except OSError as exc:
        print(f"  cannot inspect file metadata ({type(exc).__name__})")
        return False

    uri = path.resolve().as_uri() + "?mode=ro"
    try:
        with sqlite3.connect(uri, uri=True, timeout=3) as connection:
            tables = connection.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
            for (table_name,) in tables:
                escaped_table = table_name.replace('"', '""')
                columns = connection.execute(f'PRAGMA table_info("{escaped_table}")').fetchall()
                print(f"  {table_name}: " + ", ".join(column[1] for column in columns))
        return True
    except (OSError, sqlite3.Error) as exc:
        print(f"  cannot inspect schema ({type(exc).__name__}); no database rows were read")
        return False


def main() -> int:
    ok = True
    for label, path in _database_paths().items():
        ok = _print_schema(label, path) and ok
    if not ok:
        print("Schema inspection incomplete. Use an account with read permission for the listed database.")
        return 2
    print("Schema-only inspection complete; no row data was queried.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
