"""Identify executable files by SHA-256, retaining process name as metadata."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from app.schemas.applications import ApplicationPolicy


def sha256_file(executable_path: str | Path) -> str:
    """Return the SHA-256 of a local executable without launching it."""
    path = Path(executable_path)
    if not path.is_file():
        raise FileNotFoundError("executable file does not exist")
    digest = hashlib.sha256()
    with path.open("rb") as executable:
        for chunk in iter(lambda: executable.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def identify_executable(
    executable_path: str | Path,
    policy: ApplicationPolicy,
) -> dict[str, Any]:
    """Match an executable to a rule by content hash; never trust name alone."""
    path = Path(executable_path)
    process_name = path.name.casefold()
    digest = sha256_file(path)

    for rule in policy.rules:
        if digest == rule.sha256:
            return {
                "recognized": True,
                "app_id": rule.app_id,
                "action": rule.action,
                "process_name": process_name,
                "expected_process_name": rule.process_name,
                "renamed": process_name != rule.process_name,
                "sha256": digest,
                "reason": "sha256_match",
            }

    same_name = next((rule for rule in policy.rules if process_name == rule.process_name), None)
    return {
        "recognized": False,
        "app_id": None,
        "action": "unknown",
        "process_name": process_name,
        "expected_process_name": same_name.process_name if same_name else None,
        "renamed": False,
        "sha256": digest,
        "reason": "sha256_mismatch" if same_name else "no_matching_rule",
    }
