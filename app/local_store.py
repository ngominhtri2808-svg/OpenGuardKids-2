"""Protected ProgramData store for the Windows learning agent."""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator, Mapping
from uuid import uuid4

from app.schemas.events import UsageEventPayload


APP_DIRECTORY_NAME = "OpenGuardKids"
DATABASE_NAME = "agent-state.sqlite3"


def data_directory() -> Path:
    """Return the machine-wide data directory, with an explicit test override."""
    override = os.environ.get("OPENGUARD_DATA_DIR")
    if override:
        return Path(override).expanduser().resolve()
    program_data = os.environ.get("PROGRAMDATA", r"C:\ProgramData")
    return Path(program_data) / APP_DIRECTORY_NAME


class LocalStateStore:
    """SQLite cache for the newest policy and privacy-minimal event outbox."""

    def __init__(self, database_path: str | Path | None = None) -> None:
        self.database_path = Path(database_path or data_directory() / DATABASE_NAME).resolve()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=5)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout=5000")
        connection.execute("PRAGMA foreign_keys=ON")
        return connection

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        """Commit/rollback a unit of work and always close its SQLite handle."""
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._connection() as connection:
            mode = connection.execute("PRAGMA journal_mode=WAL").fetchone()[0]
            if str(mode).lower() != "wal":
                raise RuntimeError(f"Local store could not enable WAL (got {mode!r})")
            connection.execute(
                """CREATE TABLE IF NOT EXISTS latest_policy (
                    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
                    revision INTEGER NOT NULL CHECK (revision >= 0),
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS remote_policy (
                    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
                    server_version INTEGER NOT NULL CHECK (server_version >= 1),
                    policy_id TEXT NOT NULL,
                    child_id TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    verified_at TEXT NOT NULL
                )"""
            )
            remote_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(remote_policy)")
            }
            if "verified_at" not in remote_columns:
                connection.execute("ALTER TABLE remote_policy ADD COLUMN verified_at TEXT")
                connection.execute("UPDATE remote_policy SET verified_at = updated_at WHERE verified_at IS NULL")
            if "expires_at" not in remote_columns:
                connection.execute("ALTER TABLE remote_policy ADD COLUMN expires_at TEXT")
            connection.execute(
                """CREATE TABLE IF NOT EXISTS server_sync_state (
                    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
                    connectivity TEXT NOT NULL CHECK (connectivity IN ('unknown','online','offline')),
                    checked_at TEXT NOT NULL
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS pending_events (
                    event_id TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    queued_at TEXT NOT NULL
                )"""
            )
            event_columns = {row["name"] for row in connection.execute("PRAGMA table_info(pending_events)")}
            if "batch_id" not in event_columns:
                connection.execute("ALTER TABLE pending_events ADD COLUMN batch_id TEXT")
            if "batch_size" not in event_columns:
                connection.execute("ALTER TABLE pending_events ADD COLUMN batch_size INTEGER")
            connection.execute(
                """CREATE TABLE IF NOT EXISTS pending_notes (
                    event_id TEXT PRIMARY KEY,
                    event_ts TEXT NOT NULL,
                    note TEXT NOT NULL
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS daily_quota_state (
                    local_day TEXT PRIMARY KEY,
                    used_seconds INTEGER NOT NULL CHECK (used_seconds >= 0),
                    locked INTEGER NOT NULL CHECK (locked IN (0, 1)),
                    updated_at TEXT NOT NULL
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS application_group_quota_state (
                    local_day TEXT NOT NULL,
                    group_id TEXT NOT NULL CHECK (group_id IN ('study','games')),
                    used_seconds INTEGER NOT NULL CHECK (used_seconds >= 0),
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (local_day, group_id)
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS reward_grants (
                    task_id TEXT PRIMARY KEY,
                    child_id TEXT NOT NULL,
                    local_day TEXT NOT NULL,
                    reward_seconds INTEGER NOT NULL CHECK (reward_seconds BETWEEN 60 AND 7200),
                    applied_at TEXT NOT NULL
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS parent_lock_state (
                    child_id TEXT PRIMARY KEY,
                    locked INTEGER NOT NULL CHECK (locked IN (0, 1)),
                    issued_at TEXT NOT NULL,
                    command_id TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS parent_exit_code (
                    child_id TEXT PRIMARY KEY,
                    code_hash TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS clock_guard_state (
                    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
                    logical_wall_utc TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS clock_rollback_events (
                    event_id TEXT PRIMARY KEY,
                    detected_at_utc TEXT NOT NULL,
                    previous_logical_utc TEXT NOT NULL,
                    observed_wall_utc TEXT NOT NULL,
                    rollback_seconds REAL NOT NULL CHECK (rollback_seconds > 0)
                )"""
            )

    def initialize_demo_policy(self) -> None:
        """Seed a visible demo countdown only if no policy has been cached."""
        with self._connection() as connection:
            exists = connection.execute(
                "SELECT 1 FROM latest_policy WHERE singleton = 1"
            ).fetchone()
            if exists is None:
                payload = {
                    "mode": "demo",
                    "remaining_seconds": 3600,
                    "notice": "Demo countdown only; no monitoring or enforcement.",
                }
                connection.execute(
                    "INSERT INTO latest_policy(singleton, revision, payload_json, updated_at) "
                    "VALUES(1, 1, ?, ?)",
                    (json.dumps(payload, separators=(",", ":")), _utc_now()),
                )

    def save_policy(self, revision: int, payload: Mapping[str, object]) -> None:
        if isinstance(revision, bool) or not isinstance(revision, int) or revision < 1:
            raise ValueError("revision must be a positive integer")
        if not isinstance(payload, Mapping):
            raise ValueError("policy payload must be an object")
        remaining = payload.get("remaining_seconds")
        if remaining is not None and (
            isinstance(remaining, bool) or not isinstance(remaining, int) or remaining < 0
        ):
            raise ValueError("remaining_seconds must be a nonnegative integer")
        encoded = json.dumps(dict(payload), separators=(",", ":"), sort_keys=True)
        with self._connection() as connection:
            current = connection.execute(
                "SELECT revision FROM latest_policy WHERE singleton = 1"
            ).fetchone()
            if current is not None and revision <= current["revision"]:
                raise ValueError("policy revision must increase")
            connection.execute(
                """INSERT INTO latest_policy(singleton, revision, payload_json, updated_at)
                   VALUES(1, ?, ?, ?)
                   ON CONFLICT(singleton) DO UPDATE SET
                     revision=excluded.revision,
                     payload_json=excluded.payload_json,
                     updated_at=excluded.updated_at""",
                (revision, encoded, _utc_now()),
            )

    def save_remote_policy(
        self,
        server_version: int,
        *,
        policy_id: str,
        child_id: str,
        payload: Mapping[str, object],
        verified_at: datetime | None = None,
        expires_at: datetime | None = None,
    ) -> None:
        """Atomically cache a verified remote policy, requiring a newer version."""
        if isinstance(server_version, bool) or not isinstance(server_version, int) or server_version < 1:
            raise ValueError("server_version must be a positive integer")
        if not policy_id or not child_id:
            raise ValueError("policy_id and child_id are required")
        if not isinstance(payload, Mapping):
            raise ValueError("policy payload must be an object")
        verified_time = verified_at or datetime.now(timezone.utc)
        if verified_time.tzinfo is None or verified_time.utcoffset() is None:
            raise ValueError("verified_at must include a timezone")
        verified_text = verified_time.astimezone(timezone.utc).isoformat()
        if expires_at is not None and (expires_at.tzinfo is None or expires_at.utcoffset() is None):
            raise ValueError("expires_at must include a timezone")
        expiry_text = expires_at.astimezone(timezone.utc).isoformat() if expires_at else None
        remaining = payload.get("remaining_seconds")
        if remaining is not None and (
            isinstance(remaining, bool) or not isinstance(remaining, int) or remaining < 0
        ):
            raise ValueError("remaining_seconds must be a nonnegative integer")
        encoded = json.dumps(dict(payload), separators=(",", ":"), sort_keys=True, allow_nan=False)
        with self._connection() as connection:
            current = connection.execute(
                "SELECT server_version FROM remote_policy WHERE singleton = 1"
            ).fetchone()
            if current is not None and server_version <= current["server_version"]:
                raise ValueError("remote policy version must increase")
            connection.execute(
                """INSERT INTO remote_policy(
                       singleton, server_version, policy_id, child_id, payload_json, updated_at, verified_at, expires_at
                   ) VALUES(1, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(singleton) DO UPDATE SET
                     server_version=excluded.server_version,
                     policy_id=excluded.policy_id,
                     child_id=excluded.child_id,
                     payload_json=excluded.payload_json,
                     updated_at=excluded.updated_at,
                     verified_at=excluded.verified_at,
                     expires_at=excluded.expires_at
                   WHERE remote_policy.server_version < excluded.server_version""",
                (server_version, policy_id, child_id, encoded, verified_text, verified_text, expiry_text),
            )

    def mark_remote_policy_verified(self, verified_at: datetime | None = None) -> bool:
        """Refresh the server-verification time after a successful unchanged-policy response."""
        verified_time = verified_at or datetime.now(timezone.utc)
        if verified_time.tzinfo is None or verified_time.utcoffset() is None:
            raise ValueError("verified_at must include a timezone")
        verified_text = verified_time.astimezone(timezone.utc).isoformat()
        with self._connection() as connection:
            cursor = connection.execute(
                "UPDATE remote_policy SET verified_at = ? WHERE singleton = 1",
                (verified_text,),
            )
            return cursor.rowcount == 1

    def mark_server_connectivity(self, connectivity: str, checked_at: datetime | None = None) -> None:
        """Persist whether the last policy-server check succeeded or hit a network error."""
        if connectivity not in {"online", "offline", "unknown"}:
            raise ValueError("connectivity must be online, offline, or unknown")
        checked_time = checked_at or datetime.now(timezone.utc)
        if checked_time.tzinfo is None or checked_time.utcoffset() is None:
            raise ValueError("checked_at must include a timezone")
        checked_text = checked_time.astimezone(timezone.utc).isoformat()
        with self._connection() as connection:
            connection.execute(
                """INSERT INTO server_sync_state(singleton, connectivity, checked_at)
                   VALUES(1, ?, ?)
                   ON CONFLICT(singleton) DO UPDATE SET
                     connectivity=excluded.connectivity,
                     checked_at=excluded.checked_at""",
                (connectivity, checked_text),
            )

    def server_connectivity(self) -> dict[str, str] | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT connectivity, checked_at FROM server_sync_state WHERE singleton = 1"
            ).fetchone()
        if row is None:
            return None
        return {"connectivity": row["connectivity"], "checked_at": row["checked_at"]}

    def latest_remote_policy(self) -> dict[str, object] | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT server_version, policy_id, child_id, payload_json, updated_at, verified_at, expires_at "
                "FROM remote_policy WHERE singleton = 1"
            ).fetchone()
        if row is None:
            return None
        return {
            "revision": row["server_version"],
            "policy_id": row["policy_id"],
            "child_id": row["child_id"],
            "payload": json.loads(row["payload_json"]),
            "updated_at": row["updated_at"],
            "verified_at": row["verified_at"],
            "expires_at": row["expires_at"],
            "source": "remote",
        }

    def latest_policy(self) -> dict[str, object] | None:
        remote_policy = self.latest_remote_policy()
        if remote_policy is not None:
            return remote_policy
        with self._connection() as connection:
            row = connection.execute(
                "SELECT revision, payload_json, updated_at FROM latest_policy WHERE singleton = 1"
            ).fetchone()
        if row is None:
            return None
        return {
            "revision": row["revision"],
            "payload": json.loads(row["payload_json"]),
            "updated_at": row["updated_at"],
        }

    def enqueue_event(self, raw_payload: Mapping[str, object]) -> str:
        payload = UsageEventPayload.model_validate(raw_payload)
        event_id = str(uuid4())
        encoded = payload.model_dump_json()
        with self._connection() as connection:
            connection.execute(
                "INSERT INTO pending_events(event_id, payload_json, queued_at) VALUES(?, ?, ?)",
                (event_id, encoded, _utc_now()),
            )
        return event_id

    def save_request_note(self, event_id: str, event_ts: str, note: str) -> None:
        """Keep the child's optional words until the matching request reaches the server."""
        with self._connection() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO pending_notes(event_id, event_ts, note) VALUES(?, ?, ?)",
                (event_id, event_ts, note),
            )

    def sendable_notes(self) -> list[dict[str, str]]:
        """Notes whose request already left the outbox."""
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT event_id, event_ts, note FROM pending_notes "
                "WHERE event_id NOT IN (SELECT event_id FROM pending_events) LIMIT 20"
            ).fetchall()
        return [dict(row) for row in rows]

    def remove_request_note(self, event_id: str) -> None:
        with self._connection() as connection:
            connection.execute("DELETE FROM pending_notes WHERE event_id = ?", (event_id,))

    def pending_events(self, limit: int = 100) -> list[dict[str, object]]:
        if not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500")
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT event_id, payload_json, queued_at FROM pending_events "
                "ORDER BY queued_at, event_id LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            {
                "event_id": row["event_id"],
                "payload": json.loads(row["payload_json"]),
                "queued_at": row["queued_at"],
            }
            for row in rows
        ]

    def claim_event_batch(self) -> tuple[str, int, list[dict[str, object]]] | None:
        """Keep the payload and key stable across retry, restart, and new enqueues."""
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            batch = connection.execute(
                "SELECT batch_id, batch_size FROM pending_events WHERE batch_id IS NOT NULL LIMIT 1"
            ).fetchone()
            if batch is None:
                rows = connection.execute(
                    "SELECT event_id, payload_json FROM pending_events ORDER BY queued_at, event_id LIMIT 100"
                ).fetchall()
                if not rows:
                    return None
                batch_id = str(uuid4())
                size = len(rows)
                connection.executemany(
                    "UPDATE pending_events SET batch_id = ?, batch_size = ? WHERE event_id = ?",
                    ((batch_id, size, row["event_id"]) for row in rows),
                )
            else:
                batch_id = batch["batch_id"]
                rows = connection.execute(
                    "SELECT event_id, payload_json FROM pending_events WHERE batch_id = ? "
                    "ORDER BY queued_at, event_id",
                    (batch_id,),
                ).fetchall()
                size = batch["batch_size"] or len(rows)
            return batch_id, size, [
                {"event_id": row["event_id"], "payload": json.loads(row["payload_json"])}
                for row in rows
            ]

    def remove_events(self, event_ids: list[str]) -> int:
        if not event_ids:
            return 0
        with self._connection() as connection:
            cursor = connection.executemany(
                "DELETE FROM pending_events WHERE event_id = ?",
                ((event_id,) for event_id in event_ids),
            )
            return cursor.rowcount

    def purge_expired_data(self, *, now: datetime | None = None) -> dict[str, int]:
        """Purge local history older than 90 days, retaining current guard state."""
        current = now or datetime.now(timezone.utc)
        if current.tzinfo is None or current.utcoffset() is None:
            raise ValueError("now must include a timezone")
        cutoff = current.astimezone(timezone.utc) - timedelta(days=90)
        local_cutoff_day = (current.astimezone().date() - timedelta(days=90)).isoformat()
        cutoff_text = cutoff.isoformat()
        counts = {
            "pending_events": 0,
            "daily_quota_state": 0,
            "application_group_quota_state": 0,
            "reward_grants": 0,
            "clock_rollback_events": 0,
            "remote_policy": 0,
        }

        with self._connection() as connection:
            stale_event_ids: list[str] = []
            for row in connection.execute("SELECT event_id, payload_json FROM pending_events").fetchall():
                try:
                    raw_ts = json.loads(row["payload_json"]).get("ts")
                    event_time = datetime.fromisoformat(raw_ts) if isinstance(raw_ts, str) else None
                except (json.JSONDecodeError, TypeError, ValueError):
                    event_time = None
                if (
                    event_time is not None
                    and event_time.tzinfo is not None
                    and event_time.utcoffset() is not None
                    and event_time.astimezone(timezone.utc) < cutoff
                ):
                    stale_event_ids.append(row["event_id"])
            if stale_event_ids:
                connection.executemany(
                    "DELETE FROM pending_events WHERE event_id = ?",
                    ((event_id,) for event_id in stale_event_ids),
                )
                counts["pending_events"] = len(stale_event_ids)

            quota_result = connection.execute(
                "DELETE FROM daily_quota_state WHERE local_day < ?", (local_cutoff_day,)
            )
            counts["daily_quota_state"] = max(0, quota_result.rowcount)
            group_quota_result = connection.execute(
                "DELETE FROM application_group_quota_state WHERE local_day < ?", (local_cutoff_day,)
            )
            counts["application_group_quota_state"] = max(0, group_quota_result.rowcount)
            reward_result = connection.execute(
                "DELETE FROM reward_grants WHERE local_day < ?", (local_cutoff_day,)
            )
            counts["reward_grants"] = max(0, reward_result.rowcount)
            rollback_result = connection.execute(
                "DELETE FROM clock_rollback_events WHERE detected_at_utc < ?", (cutoff_text,)
            )
            counts["clock_rollback_events"] = max(0, rollback_result.rowcount)

            cached_policy = connection.execute(
                "SELECT verified_at FROM remote_policy WHERE singleton = 1"
            ).fetchone()
            if cached_policy is not None:
                try:
                    verified_at = datetime.fromisoformat(cached_policy["verified_at"])
                except (TypeError, ValueError):
                    verified_at = None
                if (
                    verified_at is not None
                    and verified_at.tzinfo is not None
                    and verified_at.utcoffset() is not None
                    and verified_at.astimezone(timezone.utc) < cutoff
                ):
                    result = connection.execute("DELETE FROM remote_policy WHERE singleton = 1")
                    counts["remote_policy"] = max(0, result.rowcount)
        return counts

    def erase_child_data(self, child_id: str, *, dedicated_store: bool = False) -> dict[str, int]:
        """Erase this child's cached policy, quota and outbox after a server ticket."""
        if not isinstance(child_id, str) or not child_id:
            raise ValueError("child_id is required")
        counts = {
            "pending_events": 0,
            "remote_policy": 0,
            "daily_quota_state": 0,
            "application_group_quota_state": 0,
            "reward_grants": 0,
            "parent_lock_state": 0,
            "parent_exit_code": 0,
        }
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            stale_ids: list[str] = []
            for row in connection.execute("SELECT event_id, payload_json FROM pending_events").fetchall():
                try:
                    payload = json.loads(row["payload_json"])
                except (json.JSONDecodeError, TypeError):
                    continue
                if isinstance(payload, dict) and payload.get("child_id") == child_id:
                    stale_ids.append(row["event_id"])
            if stale_ids:
                connection.executemany(
                    "DELETE FROM pending_events WHERE event_id = ?",
                    ((event_id,) for event_id in stale_ids),
                )
                counts["pending_events"] = len(stale_ids)
            connection.execute("DELETE FROM pending_notes")  # Only ever holds this paired child's words.

            cached = connection.execute(
                "SELECT child_id FROM remote_policy WHERE singleton = 1"
            ).fetchone()
            if dedicated_store and cached is not None and cached["child_id"] != child_id:
                raise ValueError("Cached policy belongs to another child")
            if dedicated_store or (cached is not None and cached["child_id"] == child_id):
                result = connection.execute("DELETE FROM remote_policy WHERE child_id = ?", (child_id,))
                counts["remote_policy"] = max(0, result.rowcount)
                quota_result = connection.execute("DELETE FROM daily_quota_state")
                counts["daily_quota_state"] = max(0, quota_result.rowcount)
                group_quota_result = connection.execute("DELETE FROM application_group_quota_state")
                counts["application_group_quota_state"] = max(0, group_quota_result.rowcount)
                reward_result = connection.execute("DELETE FROM reward_grants WHERE child_id = ?", (child_id,))
                counts["reward_grants"] = max(0, reward_result.rowcount)
                lock_result = connection.execute("DELETE FROM parent_lock_state WHERE child_id = ?", (child_id,))
                counts["parent_lock_state"] = max(0, lock_result.rowcount)
                code_result = connection.execute("DELETE FROM parent_exit_code WHERE child_id = ?", (child_id,))
                counts["parent_exit_code"] = max(0, code_result.rowcount)
                if dedicated_store:
                    for table in ("clock_guard_state", "clock_rollback_events", "server_sync_state"):
                        result = connection.execute(f"DELETE FROM {table}")
                        counts[table] = max(0, result.rowcount)
        return counts

    def add_daily_quota_usage(
        self,
        local_day: str,
        additional_seconds: int,
        *,
        lock_at_seconds: int,
    ) -> dict[str, object]:
        """Atomically add usage for one local calendar day and persist lock state."""
        if not isinstance(local_day, str) or len(local_day) != 10:
            raise ValueError("local_day must use YYYY-MM-DD")
        if isinstance(additional_seconds, bool) or not isinstance(additional_seconds, int) or additional_seconds < 0:
            raise ValueError("additional_seconds must be a nonnegative integer")
        if isinstance(lock_at_seconds, bool) or not isinstance(lock_at_seconds, int) or lock_at_seconds < 0:
            raise ValueError("lock_at_seconds must be a nonnegative integer")
        datetime.strptime(local_day, "%Y-%m-%d")
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT used_seconds FROM daily_quota_state WHERE local_day = ?",
                (local_day,),
            ).fetchone()
            current_used = int(row["used_seconds"]) if row else 0
            # A lowered limit may block future usage, but cannot erase time already used.
            credited = min(additional_seconds, max(0, lock_at_seconds - current_used))
            used_seconds = current_used + credited
            locked = used_seconds >= lock_at_seconds
            connection.execute(
                """INSERT INTO daily_quota_state(local_day, used_seconds, locked, updated_at)
                   VALUES(?, ?, ?, ?)
                   ON CONFLICT(local_day) DO UPDATE SET
                     used_seconds=excluded.used_seconds,
                     locked=excluded.locked,
                     updated_at=excluded.updated_at""",
                (local_day, used_seconds, int(locked), _utc_now()),
            )
        return {"local_day": local_day, "used_seconds": used_seconds, "locked": locked}

    def apply_reward_grant(
        self, *, task_id: str, child_id: str, local_day: str, reward_minutes: int,
        reuse_recorded_day: bool = False,
    ) -> bool:
        """Apply an approved reward once; duplicate delivery leaves quota unchanged."""
        if not task_id or not child_id:
            raise ValueError("task_id and child_id are required")
        datetime.strptime(local_day, "%Y-%m-%d")
        if isinstance(reward_minutes, bool) or not isinstance(reward_minutes, int) or not 1 <= reward_minutes <= 120:
            raise ValueError("reward_minutes must be 1 to 120")
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT child_id, local_day, reward_seconds FROM reward_grants WHERE task_id = ?", (task_id,)
            ).fetchone()
            if existing is not None:
                if (
                    existing["child_id"] != child_id
                    or existing["reward_seconds"] != reward_minutes * 60
                    or (not reuse_recorded_day and existing["local_day"] != local_day)
                ):
                    raise ValueError("reward_grant_conflict")
                return False
            connection.execute(
                "INSERT INTO reward_grants(task_id, child_id, local_day, reward_seconds, applied_at) VALUES(?, ?, ?, ?, ?)",
                (task_id, child_id, local_day, reward_minutes * 60, _utc_now()),
            )
            connection.execute("UPDATE daily_quota_state SET locked = 0 WHERE local_day = ?", (local_day,))
        return True

    def apply_parent_lock(self, *, child_id: str, locked: bool, issued_at: datetime, command_id: str) -> bool:
        """Record the parent's "Khoá ngay"/"Mở khoá" command; an older command never wins."""
        if not child_id or not command_id:
            raise ValueError("child_id and command_id are required")
        if issued_at.tzinfo is None or issued_at.utcoffset() is None:
            raise ValueError("issued_at must be timezone-aware")
        issued = issued_at.astimezone(timezone.utc).isoformat()
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            current = connection.execute(
                "SELECT issued_at, command_id FROM parent_lock_state WHERE child_id = ?", (child_id,)
            ).fetchone()
            if current is not None and (current["issued_at"], current["command_id"]) >= (issued, command_id):
                return False
            connection.execute(
                """INSERT INTO parent_lock_state(child_id, locked, issued_at, command_id, updated_at)
                   VALUES(?, ?, ?, ?, ?)
                   ON CONFLICT(child_id) DO UPDATE SET locked = excluded.locked,
                       issued_at = excluded.issued_at, command_id = excluded.command_id,
                       updated_at = excluded.updated_at""",
                (child_id, int(bool(locked)), issued, command_id, _utc_now()),
            )
        return True

    def parent_locked(self, child_id: str) -> bool:
        """Whether the parent's latest command for this child locks games now."""
        with self._connection() as connection:
            row = connection.execute(
                "SELECT locked FROM parent_lock_state WHERE child_id = ?", (child_id,)
            ).fetchone()
        return bool(row is not None and row["locked"])

    def save_exit_code(self, child_id: str, code_hash: str | None) -> bool:
        """Keep the parent's latest exit-code hash for offline use. True when it changed."""
        if not child_id:
            raise ValueError("child_id is required")
        if self.exit_code_hash(child_id) == code_hash:
            return False
        with self._connection() as connection:
            if code_hash is None:
                connection.execute("DELETE FROM parent_exit_code WHERE child_id = ?", (child_id,))
            else:
                connection.execute(
                    """INSERT INTO parent_exit_code(child_id, code_hash, updated_at) VALUES(?, ?, ?)
                       ON CONFLICT(child_id) DO UPDATE SET code_hash = excluded.code_hash,
                           updated_at = excluded.updated_at""",
                    (child_id, code_hash, _utc_now()),
                )
        return True

    def exit_code_hash(self, child_id: str) -> str | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT code_hash FROM parent_exit_code WHERE child_id = ?", (child_id,)
            ).fetchone()
        return None if row is None else str(row["code_hash"])

    def reward_seconds(self, *, child_id: str, local_day: str) -> int:
        datetime.strptime(local_day, "%Y-%m-%d")
        with self._connection() as connection:
            row = connection.execute(
                "SELECT COALESCE(SUM(reward_seconds), 0) AS total FROM reward_grants WHERE child_id = ? AND local_day = ?",
                (child_id, local_day),
            ).fetchone()
        return int(row["total"])

    def daily_quota_usage(self, local_day: str) -> dict[str, object] | None:
        """Read the persistent quota counter for a local calendar day."""
        with self._connection() as connection:
            row = connection.execute(
                "SELECT local_day, used_seconds, locked, updated_at "
                "FROM daily_quota_state WHERE local_day = ?",
                (local_day,),
            ).fetchone()
        if row is None:
            return None
        return {
            "local_day": row["local_day"],
            "used_seconds": row["used_seconds"],
            "locked": bool(row["locked"]),
            "updated_at": row["updated_at"],
        }

    def add_application_group_usage(
        self, local_day: str, group_id: str, additional_seconds: int, *, cap_seconds: int | None = None
    ) -> dict[str, object]:
        """Atomically increment one group's independent daily usage counter."""
        if not isinstance(local_day, str) or len(local_day) != 10:
            raise ValueError("local_day must use YYYY-MM-DD")
        datetime.strptime(local_day, "%Y-%m-%d")
        if group_id not in {"study", "games"}:
            raise ValueError("group_id must be study or games")
        if isinstance(additional_seconds, bool) or not isinstance(additional_seconds, int) or additional_seconds < 0:
            raise ValueError("additional_seconds must be a nonnegative integer")
        if cap_seconds is not None and (
            isinstance(cap_seconds, bool) or not isinstance(cap_seconds, int) or cap_seconds < 0
        ):
            raise ValueError("cap_seconds must be a nonnegative integer or None")
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            if cap_seconds is None:
                connection.execute(
                    """INSERT INTO application_group_quota_state(local_day, group_id, used_seconds, updated_at)
                       VALUES(?, ?, ?, ?)
                       ON CONFLICT(local_day, group_id) DO UPDATE SET
                         used_seconds=application_group_quota_state.used_seconds + excluded.used_seconds,
                         updated_at=excluded.updated_at""",
                    (local_day, group_id, additional_seconds, _utc_now()),
                )
            else:
                connection.execute(
                    """INSERT INTO application_group_quota_state(local_day, group_id, used_seconds, updated_at)
                       VALUES(?, ?, ?, ?)
                       ON CONFLICT(local_day, group_id) DO UPDATE SET
                         used_seconds=min(?, application_group_quota_state.used_seconds + excluded.used_seconds),
                         updated_at=excluded.updated_at""",
                    (local_day, group_id, min(cap_seconds, additional_seconds), _utc_now(), cap_seconds),
                )
            row = connection.execute(
                "SELECT used_seconds, updated_at FROM application_group_quota_state "
                "WHERE local_day = ? AND group_id = ?",
                (local_day, group_id),
            ).fetchone()
        return {"local_day": local_day, "group_id": group_id,
                "used_seconds": int(row["used_seconds"]), "updated_at": row["updated_at"]}

    def application_group_usage(self, local_day: str, group_id: str) -> dict[str, object] | None:
        if not isinstance(local_day, str) or len(local_day) != 10:
            raise ValueError("local_day must use YYYY-MM-DD")
        datetime.strptime(local_day, "%Y-%m-%d")
        if group_id not in {"study", "games"}:
            raise ValueError("group_id must be study or games")
        with self._connection() as connection:
            row = connection.execute(
                "SELECT used_seconds, updated_at FROM application_group_quota_state "
                "WHERE local_day = ? AND group_id = ?",
                (local_day, group_id),
            ).fetchone()
        if row is None:
            return None
        return {"local_day": local_day, "used_seconds": int(row["used_seconds"]),
                "updated_at": row["updated_at"]}

    def clock_guard_logical_time(self) -> datetime | None:
        """Return the persisted high-water mark used to prevent date rollback."""
        with self._connection() as connection:
            row = connection.execute(
                "SELECT logical_wall_utc FROM clock_guard_state WHERE singleton = 1"
            ).fetchone()
        if row is None:
            return None
        value = datetime.fromisoformat(row["logical_wall_utc"])
        if value.tzinfo is None or value.utcoffset() is None:
            raise RuntimeError("stored clock guard time is missing timezone")
        return value.astimezone(timezone.utc)

    def persist_clock_guard_observation(
        self,
        logical_time: datetime,
        *,
        rollback_event: Mapping[str, object] | None = None,
    ) -> datetime:
        """Persist a nondecreasing logical clock and a separate rollback audit row."""
        if logical_time.tzinfo is None or logical_time.utcoffset() is None:
            raise ValueError("logical_time must include a timezone")
        proposed = logical_time.astimezone(timezone.utc)
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT logical_wall_utc FROM clock_guard_state WHERE singleton = 1"
            ).fetchone()
            previous = None
            if row is not None:
                previous = datetime.fromisoformat(row["logical_wall_utc"])
                if previous.tzinfo is None or previous.utcoffset() is None:
                    raise RuntimeError("stored clock guard time is missing timezone")
                previous = previous.astimezone(timezone.utc)
            effective = max(previous, proposed) if previous is not None else proposed
            effective_text = effective.isoformat()
            connection.execute(
                """INSERT INTO clock_guard_state(singleton, logical_wall_utc, updated_at)
                   VALUES(1, ?, ?)
                   ON CONFLICT(singleton) DO UPDATE SET
                     logical_wall_utc=excluded.logical_wall_utc,
                     updated_at=excluded.updated_at""",
                (effective_text, _utc_now()),
            )
            if rollback_event is not None:
                observed = rollback_event.get("observed_wall_utc")
                prior = rollback_event.get("previous_logical_utc")
                seconds = rollback_event.get("rollback_seconds")
                if (
                    not isinstance(observed, datetime)
                    or observed.tzinfo is None
                    or observed.utcoffset() is None
                    or not isinstance(prior, datetime)
                    or prior.tzinfo is None
                    or prior.utcoffset() is None
                    or isinstance(seconds, bool)
                    or not isinstance(seconds, (int, float))
                    or seconds <= 0
                ):
                    raise ValueError("rollback_event fields are invalid")
                connection.execute(
                    """INSERT INTO clock_rollback_events(
                           event_id, detected_at_utc, previous_logical_utc,
                           observed_wall_utc, rollback_seconds
                       ) VALUES(?, ?, ?, ?, ?)""",
                    (
                        str(uuid4()),
                        effective_text,
                        prior.astimezone(timezone.utc).isoformat(),
                        observed.astimezone(timezone.utc).isoformat(),
                        float(seconds),
                    ),
                )
        return effective

    def clock_rollback_events(self) -> list[dict[str, object]]:
        """Read clock-integrity audit records without changing the event wire schema."""
        with self._connection() as connection:
            rows = connection.execute(
                """SELECT event_id, detected_at_utc, previous_logical_utc,
                          observed_wall_utc, rollback_seconds
                   FROM clock_rollback_events ORDER BY detected_at_utc, event_id"""
            ).fetchall()
        return [
            {
                "event_id": row["event_id"],
                "detected_at_utc": row["detected_at_utc"],
                "previous_logical_utc": row["previous_logical_utc"],
                "observed_wall_utc": row["observed_wall_utc"],
                "rollback_seconds": row["rollback_seconds"],
            }
            for row in rows
        ]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize the local OpenGuard Kids demo store")
    parser.add_argument("init", choices=["init"])
    parser.add_argument("--data-dir", type=Path, default=data_directory())
    args = parser.parse_args()
    store = LocalStateStore(args.data_dir / DATABASE_NAME)
    store.initialize_demo_policy()
    print(f"Initialized local SQLite store: {args.data_dir / DATABASE_NAME}")


if __name__ == "__main__":
    main()
