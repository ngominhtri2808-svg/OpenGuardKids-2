"""Verify hash-based app identity and allow/block rules using temporary files."""

from __future__ import annotations

import hashlib
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.application_identity import identify_executable  # noqa: E402
from app.schemas.applications import ApplicationPolicy  # noqa: E402


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def main() -> None:
    # Synthetic executable bytes keep this verifier independent of installed apps.
    notepad_copy_bytes = b"TASK-049 synthetic executable fixture; not a runnable program"
    blocked_fixture_bytes = b"another synthetic executable"
    digest = hashlib.sha256(notepad_copy_bytes).hexdigest()
    blocked_digest = hashlib.sha256(blocked_fixture_bytes).hexdigest()
    policy = ApplicationPolicy(
        rules=[
            {
                "app_id": "notepad-lab",
                "process_name": "notepad.exe",
                "sha256": digest,
                "action": "allow",
            },
            {
                "app_id": "blocked-game-lab",
                "process_name": "game.exe",
                "sha256": blocked_digest,
                "action": "block",
            },
        ]
    )

    with tempfile.TemporaryDirectory(prefix="ogk-task049-") as temp:
        root = Path(temp)
        original = root / "notepad.exe"
        renamed = root / "game.exe"
        same_name_different_content = root / "notepad.exe.copy"
        blocked_fixture = root / "blocked-sample.exe"
        original.write_bytes(notepad_copy_bytes)
        renamed.write_bytes(notepad_copy_bytes)
        same_name_different_content.write_bytes(b"different content")
        blocked_fixture.write_bytes(blocked_fixture_bytes)

        original_result = identify_executable(original, policy)
        renamed_result = identify_executable(renamed, policy)
        require(original_result["recognized"] and original_result["app_id"] == "notepad-lab",
                "original executable was not identified")
        require(renamed_result["recognized"] and renamed_result["app_id"] == "notepad-lab",
                "renamed copy was not identified by its hash")
        require(renamed_result["renamed"] and renamed_result["action"] == "allow",
                "rename status or policy action is incorrect")
        print("Executable copy renamed from notepad.exe to game.exe keeps its hash identity: PASS")

        blocked_result = identify_executable(blocked_fixture, policy)
        require(blocked_result["recognized"] and blocked_result["action"] == "block",
                "block action was not returned for the matching hash")
        print("Matching application hash returns its configured block action: PASS")

        mismatch = identify_executable(same_name_different_content, policy)
        require(not mismatch["recognized"] and mismatch["reason"] == "no_matching_rule",
                "an unrelated filename was incorrectly recognized")
        print("Unknown executable content is not mistaken for a known app: PASS")

        impostor = root / "notepad.exe"
        impostor.write_bytes(b"different bytes, same process name")
        impostor_result = identify_executable(impostor, policy)
        require(not impostor_result["recognized"] and impostor_result["action"] == "unknown",
                "matching process name bypassed the SHA-256 identity")
        require(impostor_result["reason"] == "sha256_mismatch", "hash mismatch reason is missing")
        print("Matching process name with different SHA-256 is rejected as unknown: PASS")

    print("TASK-049 application identity verification: PASS (synthetic files; no real app launched)")


if __name__ == "__main__":
    main()
