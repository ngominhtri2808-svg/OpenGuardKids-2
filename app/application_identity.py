"""Identify executable files by SHA-256, or by process name when a rule has no hash."""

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


class ExecutableHashes:
    """Remember hashes per file version so a repeated scan does not read files again."""

    def __init__(self, limit: int = 2000) -> None:
        self._limit = limit
        self._known: dict[tuple[str, int, int], str] = {}

    @staticmethod
    def _key(path: Path) -> tuple[str, int, int]:
        details = path.stat()
        return str(path).casefold(), details.st_size, details.st_mtime_ns

    def known(self, path: Path) -> str | None:
        """Return a hash only if this file version was read before."""
        return self._known.get(self._key(path))

    def sha256(self, path: Path) -> str:
        key = self._key(path)
        digest = self._known.get(key)
        if digest is None:
            digest = sha256_file(path)
            if len(self._known) >= self._limit:
                self._known = {}
            self._known[key] = digest
        return digest


def identify_executable(
    executable_path: str | Path,
    policy: ApplicationPolicy,
    *,
    digest: str | None = None,
) -> dict[str, Any]:
    """Match an executable by content hash, then by name for rules without a hash."""
    path = Path(executable_path)
    process_name = path.name.casefold()
    digest = digest or sha256_file(path)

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

    named = next(
        (rule for rule in policy.rules if rule.sha256 is None and process_name == rule.process_name), None,
    )
    if named is not None:
        return {
            "recognized": True,
            "app_id": named.app_id,
            "action": named.action,
            "process_name": process_name,
            "expected_process_name": named.process_name,
            "renamed": False,
            "sha256": digest,
            "reason": "process_name_match",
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
