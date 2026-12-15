"""Back up and restore a running internet server with temporary keys, then reconnect a paired computer."""

from __future__ import annotations

import json
import os
import sqlite3
import sys
import tempfile
import time
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from sqlalchemy import select  # noqa: E402

import run_production  # noqa: E402
import verify_production_mode as server  # noqa: E402
from app.config import device_token_signing_key_from_environment, policy_signing_key_from_environment  # noqa: E402
from app.database import create_store  # noqa: E402
from app.local_store import LocalStateStore  # noqa: E402
from app.models import AuthSession, Child, Device, Parent, Policy, UsageEvent  # noqa: E402
from app.policy_sync import apply_downloaded_policy  # noqa: E402
from app.security.data_cipher import DataCipher  # noqa: E402
from app.security.device_tokens import issue_device_tokens  # noqa: E402
from app.services import server_backup as backup  # noqa: E402
from app.services.policies import save_policy_version  # noqa: E402


def refused(action, text: str) -> None:
    try:
        action()
    except backup.BackupError as exc:
        assert text in str(exc), (text, str(exc))
    else:
        raise AssertionError(f"accepted although: {text}")


def save_rules(database: Path, child_id: str, minutes: int) -> None:
    engine, sessions = create_store(database)
    key, key_id = policy_signing_key_from_environment()
    with sessions() as db:
        parent_id = db.scalar(select(Parent.id))
        save_policy_version(db, parent_id=parent_id, child_id=child_id, payload={"test_minutes": minutes},
                            data_cipher=DataCipher.from_environment(), signing_key=key, signing_key_id=key_id)
        db.commit()
    engine.dispose()


def pair(database: Path) -> tuple[str, str, str]:
    """A parent, one child, and one paired computer holding its refresh token."""
    engine, sessions = create_store(database)
    with sessions() as db:
        name = DataCipher.from_environment().encrypt_text("Bé thử", purpose="children.display_name")
        child = Child(parent_id=db.scalar(select(Parent.id)), display_name_ciphertext=name.ciphertext,
                      display_name_nonce=name.nonce, display_name_key_id=name.key_id)
        db.add(child)
        db.flush()
        device = Device(child_id=child.id, fingerprint_minimal={"platform": "windows"}, device_secret_hash=b"s" * 32)
        db.add(device)
        db.flush()
        refresh = issue_device_tokens(db, device.id, device_token_signing_key_from_environment()).refresh_token
        db.commit()
        result = child.id, device.id, refresh
    engine.dispose()
    return result


def refresh(port: int, token: str) -> tuple[int, dict]:
    status, _, text = server.call(port, "/device/refresh", body={"refresh_token": token})
    return status, json.loads(text)


def take_rules(port: int, access: str, store: LocalStateStore, child_id: str, device_id: str) -> int:
    cached = store.latest_remote_policy()
    path = "/policy" + (f"?known_version={cached['revision']}" if cached else "")
    status, _, text = server.call(port, path, extra={"Authorization": f"Bearer {access}"})
    assert status == 200, (status, text)
    key, key_id = policy_signing_key_from_environment()
    return apply_downloaded_policy(json.loads(text), expected_device_id=device_id, expected_child_id=child_id,
                                   trusted_public_keys={key_id: key.public_key()}, store=store)


def wait_for_backup(folder: Path) -> Path:
    for _ in range(100):
        if found := backup.backups(folder):
            return found[-1]
        time.sleep(0.1)
    raise AssertionError("the server made no backup")


def verify_round_trip(root: Path) -> None:
    state, folder = root / "state", root / "state" / "backups"
    run_production.initialize(state)
    keys = run_production.load_keys(state)
    os.environ.update(keys)
    certificate = server.write_certificate(root / "server.pem")
    database = state / run_production.DATABASE_NAME
    server.add_parent(state)
    child_id, device_id, first_token = pair(database)
    save_rules(database, child_id, 1)
    agent = LocalStateStore(root / "agent.sqlite3")

    with server.running(state, certificate) as (port, _log):
        saved = wait_for_backup(folder)
        content = saved.read_bytes()
        assert b"SQLite format" not in content and not any(value.encode() in content for value in keys.values()
                                                           if value != keys["OPENGUARD_DATA_KEY_ID"])
        if os.name != "nt":
            assert saved.stat().st_mode & 0o077 == 0
        # Everything below happens after the backup.
        status, tokens = refresh(port, first_token)
        assert status == 200
        assert take_rules(port, tokens["access_token"], agent, child_id, device_id) == 1
        for minutes in (2, 3):
            save_rules(database, child_id, minutes)
        assert take_rules(port, tokens["access_token"], agent, child_id, device_id) == 3
        assert server.sign_in(port, "198.51.100.30") == 200
        run_production.restore(state, saved, check_only=True)
        before = database.read_bytes()
        try:
            run_production.restore(state, saved, check_only=False)
        except backup.BackupError as exc:
            assert "stop the server" in str(exc), exc
        else:
            raise AssertionError("restored under a running server")
        assert len(before) and not list(state.glob("*restor*"))
    with server.running(state, certificate):
        time.sleep(1)
        assert backup.backups(folder) == [saved], "a restart within a day made another backup"
    print("A running server saves one encrypted backup a day; restoring under it is refused: PASS")

    lost_policy = agent.latest_remote_policy()["policy_id"]
    run_production.restore(state, saved, check_only=False)
    kept = list(state.glob("*.before-restore-*"))
    assert len(kept) == 1 and not list(state.glob("*.restoring-*"))
    with closing(sqlite3.connect(kept[0])) as old:
        assert old.execute("SELECT max(version) FROM policies").fetchone() == (3,), "the previous database was not kept whole"

    with server.running(state, certificate) as (port, _log):
        # The computer still holds the credential and the rule number it got after the backup.
        status, again = refresh(port, tokens["refresh_token"])
        assert status == 200 and again["device_id"] == device_id, "a paired computer was cut off"
        assert refresh(port, tokens["refresh_token"])[0] == 401 and refresh(port, first_token)[0] == 401
        assert take_rules(port, again["access_token"], agent, child_id, device_id) == 1 + backup.POLICY_VERSION_JUMP
        assert agent.latest_remote_policy()["payload"] == {"test_minutes": 1}
        event = {"ts": datetime.now(timezone.utc).isoformat(), "device_id": device_id, "child_id": child_id,
                 "type": "app_start", "subject": "test.exe", "duration_sec": None, "policy_id": lost_policy}
        status, _, text = server.call(port, "/events", body={"events": [event]}, extra={
            "Authorization": f"Bearer {again['access_token']}", "Idempotency-Key": "ogk-outbox:test-1"})
        assert status == 202 and json.loads(text)["accepted"] == 1, (status, text)
        assert server.sign_in(port, "198.51.100.31") == 200
    engine, sessions = create_store(database)
    with sessions() as db:
        assert db.scalar(select(UsageEvent)).policy_id is None
        assert len(db.scalars(select(AuthSession)).all()) == 1, "old sign-ins came back"
    engine.dispose()
    print("After a restore the computer reconnects, takes the rules and sends its events without pairing again: PASS")

    # A damaged database is a reason to restore, not an obstacle.
    for suffix in ("-wal", "-shm"):
        Path(f"{database}{suffix}").unlink(missing_ok=True)
    database.write_bytes(b"damaged" * 1000)
    run_production.restore(state, saved, check_only=False)
    with closing(sqlite3.connect(database)) as restored:
        assert restored.execute("SELECT count(*) FROM parents").fetchone() == (1,)
    print("A damaged database can be replaced and is kept aside: PASS")


def verify_files(root: Path) -> None:
    cipher, database, folder = DataCipher(b"k" * 32, "one"), root / "small.sqlite3", root / "many"
    engine, _ = create_store(database)
    engine.dispose()
    refused(lambda: backup.create_backup(root / "none.sqlite3", folder, cipher), "no database")
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    folder.mkdir()
    (folder / "note.ogkbackup").write_text("not ours")
    made = [backup.create_backup(database, folder, cipher, now=start + timedelta(days=day)) for day in range(16)]
    assert backup.backups(folder) == made[-backup.BACKUPS_KEPT:] and (folder / "note.ogkbackup").exists()
    last = start + timedelta(days=15)
    assert not backup.backup_is_due(folder, last + timedelta(hours=23))
    assert backup.backup_is_due(folder, last + timedelta(hours=24)) and backup.backup_is_due(folder, last - timedelta(hours=1))
    good = made[-1].read_bytes()
    bad = root / "bad.ogkbackup"
    for content, text in ((good[:-1], "damaged"), (good[:200] + bytes([good[200] ^ 1]) + good[201:], "damaged"),
                          (b"anything", "not an OpenGuard"), (b"", "not an OpenGuard")):
        bad.write_bytes(content)
        refused(lambda: backup.read_backup(bad, cipher), text)
    refused(lambda: backup.read_backup(made[-1], DataCipher(b"k" * 32, "two")), "other server keys")
    refused(lambda: backup.read_backup(made[-1], DataCipher(b"z" * 32, "one")), "damaged")
    # A copy that cannot be read back never replaces the good ones.
    with patch.object(backup, "read_backup", side_effect=backup.BackupError("damaged")):
        refused(lambda: backup.create_backup(database, folder, cipher), "damaged")
    assert backup.backups(folder) == made[-backup.BACKUPS_KEPT:] and not list(folder.glob("*.partial"))
    print("Fourteen backups are kept; damaged files and other keys are refused: PASS")


def main() -> None:
    with patch.dict(os.environ, server.clean_environment(), clear=True), \
            tempfile.TemporaryDirectory(prefix="ogk-backup-", ignore_cleanup_errors=True) as temp:
        verify_files(Path(temp))
        verify_round_trip(Path(temp))
    print("Server backup verification: PASS (temporary keys and data removed)")


if __name__ == "__main__":
    main()
