"""Check SHA-256 identity using a temporary copy of the installed Notepad."""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.application_identity import identify_executable, sha256_file  # noqa: E402
from app.schemas.applications import ApplicationPolicy  # noqa: E402


def main() -> None:
    source = Path(os.environ.get("WINDIR", r"C:\Windows")) / "System32" / "notepad.exe"
    if not source.is_file():
        raise RuntimeError("Windows Notepad executable was not found")

    with tempfile.TemporaryDirectory(prefix="ogk-task049-real-") as temp:
        renamed = Path(temp) / "game.exe"
        shutil.copyfile(source, renamed)
        source_hash = sha256_file(source)
        if sha256_file(renamed) != source_hash:
            raise AssertionError("the copied executable differs from Notepad")
        policy = ApplicationPolicy(rules=[{
            "app_id": "notepad-lab", "process_name": "notepad.exe",
            "sha256": source_hash, "action": "allow",
        }])
        result = identify_executable(renamed, policy)
        if not (result["recognized"] and result["renamed"]
                and result["app_id"] == "notepad-lab"
                and result["action"] == "allow"
                and result["reason"] == "sha256_match"):
            raise AssertionError("renamed Notepad copy was not identified by content")

    print("Real Notepad copy renamed to game.exe retains its SHA-256 identity: PASS")
    print("TASK-049 Windows copy verification: PASS (original unchanged; copy removed)")


if __name__ == "__main__":
    main()
