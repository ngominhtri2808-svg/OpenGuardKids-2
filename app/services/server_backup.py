"""Encrypted copies of the server database, and a restore that paired computers can follow.

A backup is one file: the compressed database sealed with the server data key. It is useless
without ``server-keys.json``, so it may leave the server; the keys must be kept somewhere else.
"""

from __future__ import annotations

import os
import re
import sqlite3
import time
import zlib
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Mapping

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.database import create_store
from app.models import (
    AuthSession, ChildViewSession, Command, Device, PairingCode, ParentEmailToken, Policy, SignupInvite, new_id,
)
from app.security.data_cipher import CiphertextIntegrityError, DataCipher, EncryptedValue
from app.security.device_tokens import RESTORED_REFRESH_MARKER
from app.security.policy_integrity import POLICY_SIGNATURE_ALGORITHM, sign_policy
from app.services.policies import decode_policy_payload

BACKUP_INTERVAL = timedelta(hours=24)
BACKUPS_KEPT = 14
RELEASE_WAIT_SECONDS = 10
# Larger than the number of rule changes one child can get within the kept backups.
POLICY_VERSION_JUMP = 10_000
_MAGIC = b"OGK-BACKUP-1\n"
_PURPOSE = "server.backup"
_NAME = re.compile(r"openguard-(\d{8}-\d{6}-\d{6})\.ogkbackup")
_STAMP = "%Y%m%d-%H%M%S-%f"


class BackupError(RuntimeError):
    """The backup cannot be made, read, or restored; the current database was not changed."""


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def backups(folder: Path) -> list[Path]:
    """Backups in the folder, oldest first; other files are ignored."""
    return sorted(path for path in folder.glob("*.ogkbackup") if _NAME.fullmatch(path.name)) if folder.is_dir() else []


def backup_is_due(folder: Path, now: datetime | None = None) -> bool:
    found = backups(folder)
    if not found:
        return True
    made = datetime.strptime(_NAME.fullmatch(found[-1].name)[1], _STAMP).replace(tzinfo=timezone.utc)
    age = (now or datetime.now(timezone.utc)) - made
    return age >= BACKUP_INTERVAL or age < timedelta(0)


def _check(data: bytes) -> None:
    with closing(sqlite3.connect(":memory:")) as database:
        database.deserialize(data)
        healthy = database.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        if not healthy or database.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise BackupError("The database inside the backup is damaged")
        if database.execute("SELECT 1 FROM sqlite_master WHERE name='parents'").fetchone() is None:
            raise BackupError("The backup is not an OpenGuard Kids database")


def _write_private(path: Path, data: bytes) -> None:
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600), "wb") as output:
        output.write(data)
        output.flush()
        os.fsync(output.fileno())


def create_backup(database: Path, folder: Path, cipher: DataCipher, *, now: datetime | None = None) -> Path:
    """Copy the database while the server runs, prove the copy can be read back, drop the oldest ones."""
    if not database.is_file():
        raise BackupError(f"There is no database at {database}")
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    with closing(sqlite3.connect(database, timeout=30)) as source, closing(sqlite3.connect(":memory:")) as copy:
        source.backup(copy)
        data = bytearray(copy.serialize())
    data[18:20] = b"\x01\x01"  # one self-contained file: no write-ahead log next to it
    sealed = cipher.encrypt(zlib.compress(bytes(data)), purpose=_PURPOSE)
    key_id = sealed.key_id.encode("utf-8")
    stamp = (now or datetime.now(timezone.utc)).strftime(_STAMP)
    target, partial = folder / f"openguard-{stamp}.ogkbackup", folder / f"openguard-{stamp}.partial"
    try:
        _write_private(partial, _MAGIC + bytes([len(key_id)]) + key_id + sealed.nonce + sealed.ciphertext)
        read_backup(partial, cipher)
        os.replace(partial, target)
    finally:
        partial.unlink(missing_ok=True)
    for old in backups(folder)[:-BACKUPS_KEPT]:
        old.unlink(missing_ok=True)
    return target


def read_backup(path: Path, cipher: DataCipher) -> bytes:
    """Return the checked database bytes."""
    try:
        content = path.read_bytes()
    except OSError as exc:
        raise BackupError(f"Cannot read {path} ({type(exc).__name__})") from None
    start = len(_MAGIC) + 1
    if not content.startswith(_MAGIC) or len(content) < start + 1:
        raise BackupError(f"{path} is not an OpenGuard Kids backup")
    body = start + content[start - 1]
    key_id = content[start:body].decode("utf-8", "replace")
    if key_id != cipher.key_id:
        raise BackupError(f"{path} was made with other server keys; restore the matching server-keys.json first")
    try:
        data = zlib.decompress(cipher.decrypt(
            EncryptedValue(content[body + 12:], content[body:body + 12], key_id), purpose=_PURPOSE))
    except (CiphertextIntegrityError, zlib.error):
        raise BackupError(f"{path} is damaged or incomplete") from None
    try:
        _check(data)
    except sqlite3.DatabaseError:
        raise BackupError("The database inside the backup is damaged") from None
    return data


def _continue_after_restore(session: Session, cipher: DataCipher, signing_key: Ed25519PrivateKey,
                            signing_key_id: str, now: datetime) -> None:
    """Adjust what a plain copy of old data would break or bring back."""
    # Computers only take rules with a higher number than the one they hold.
    newest = select(Policy.child_id, func.max(Policy.version).label("version")).group_by(Policy.child_id).subquery()
    rows = session.scalars(select(Policy).join(
        newest, (Policy.child_id == newest.c.child_id) & (Policy.version == newest.c.version))).all()
    for old in rows:
        policy = Policy(
            id=new_id(), child_id=old.child_id, version=old.version + POLICY_VERSION_JUMP,
            payload_ciphertext=old.payload_ciphertext, payload_nonce=old.payload_nonce, payload_key_id=old.payload_key_id,
            signature_algorithm=POLICY_SIGNATURE_ALGORITHM, signature_key_id=signing_key_id,
            issued_at=now, expires_at=_utc(old.expires_at) if old.expires_at else None,
        )
        policy.signature = sign_policy(
            policy_id=policy.id, child_id=policy.child_id, version=policy.version, issued_at=now,
            expires_at=policy.expires_at, payload=decode_policy_payload(old, data_cipher=cipher),
            key_id=signing_key_id, private_key=signing_key,
        )
        session.add(policy)
    # Their connection credentials changed after the backup; each may continue once with its own.
    session.execute(update(Device).where(Device.revoked_at.is_(None), Device.refresh_token_hash.is_not(None))
                    .values(refresh_token_hash=RESTORED_REFRESH_MARKER))
    # One-time items may have been used or cancelled after the backup.
    for model in (AuthSession, ChildViewSession, ParentEmailToken, SignupInvite):
        session.execute(delete(model))
    session.execute(update(PairingCode).where(PairingCode.consumed_at.is_(None)).values(expires_at=now))
    session.execute(update(Command).where(Command.status.in_(("pending", "received"))).values(status="expired"))
    session.commit()


def _release_current(database: Path) -> None:
    """Fold the write-ahead log into the file; fails while a server still has it open."""
    deadline = time.monotonic() + RELEASE_WAIT_SECONDS
    while True:
        try:
            with closing(sqlite3.connect(database, timeout=2)) as connection:
                connection.execute("PRAGMA journal_mode=DELETE").fetchone()
            return
        except sqlite3.OperationalError as exc:
            # Windows may free the file locks of a server that has just stopped a little later.
            if time.monotonic() >= deadline:
                raise BackupError("The database is in use; stop the server first") from exc
            time.sleep(0.2)
        except sqlite3.DatabaseError:
            return  # damaged: that is a reason to restore; its files are kept as they are


def restore_backup(path: Path, database: Path, cipher: DataCipher, signing_key: Ed25519PrivateKey,
                   signing_key_id: str, *, now: datetime | None = None) -> Path | None:
    """Put a backup in place and return where the previous database was kept, if there was one."""
    data = read_backup(path, cipher)
    current = now or datetime.now(timezone.utc)
    stamp = current.strftime(_STAMP)
    if database.exists():
        _release_current(database)
    prepared = database.with_name(f"{database.name}.restoring-{stamp}")
    try:
        _write_private(prepared, data)
        engine, sessions = create_store(prepared)
        try:
            with sessions() as session:
                _continue_after_restore(session, cipher, signing_key, signing_key_id, current)
        finally:
            engine.dispose()
        _release_current(prepared)
        kept = database.with_name(f"{database.name}.before-restore-{stamp}") if database.exists() else None
        try:
            for suffix in ("-wal", "-shm", ""):
                part = Path(f"{database}{suffix}")
                if kept is not None and part.exists():
                    part.rename(f"{kept}{suffix}")
        except PermissionError:
            raise BackupError("The database is in use; stop the server first") from None
        os.replace(prepared, database)
    finally:
        for suffix in ("", "-wal", "-shm"):
            Path(f"{prepared}{suffix}").unlink(missing_ok=True)
    return kept


__all__ = ["BACKUPS_KEPT", "BackupError", "backup_is_due", "backups", "create_backup", "read_backup", "restore_backup"]
