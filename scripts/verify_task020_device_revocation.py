"""Verify device revocation rejects existing access and refresh tokens."""

from __future__ import annotations

import hashlib
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.database import create_store  # noqa: E402
from app.models import Child, Device, Parent  # noqa: E402
from app.security.device_tokens import (  # noqa: E402
    DeviceTokenError,
    issue_device_tokens,
    refresh_device_tokens,
    revoke_device,
    validate_access_token,
)


def expect_code(call, code: str) -> None:
    try:
        call()
    except DeviceTokenError as exc:
        if str(exc) != code:
            raise RuntimeError(f"Expected {code}, got {exc}") from exc
    else:
        raise RuntimeError(f"Expected DeviceTokenError({code})")


def main() -> None:
    now = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)
    signing_key = b"task020-test-signing-key-has-32bytes"
    with tempfile.TemporaryDirectory(prefix="openguard-task020-") as temp_dir:
        engine, sessions = create_store(Path(temp_dir) / "task020-check.db")
        try:
            with sessions.begin() as db:
                parent = Parent(
                    email_lookup_hash=hashlib.sha256(b"task020@example.invalid").digest(),
                    email_ciphertext=b"synthetic-email",
                    email_nonce=b"0" * 12,
                    email_key_id="test-key",
                    password_hash="test-hash",
                )
                db.add(parent)
                db.flush()
                child = Child(
                    parent_id=parent.id,
                    display_name_ciphertext=b"synthetic-child",
                    display_name_nonce=b"1" * 12,
                    display_name_key_id="test-key",
                )
                db.add(child)
                db.flush()
                device = Device(
                    child_id=child.id,
                    fingerprint_minimal={"os": "test"},
                    device_secret_hash=b"d" * 32,
                )
                db.add(device)
                db.flush()
                device_id = device.id
                tokens = issue_device_tokens(db, device_id, signing_key, now=now)

            with sessions.begin() as db:
                if not revoke_device(db, device_id, now=now):
                    raise RuntimeError("First revoke did not mark device revoked")

            def check_old_access() -> None:
                with sessions() as db:
                    validate_access_token(db, tokens.access_token, signing_key, expected_device_id=device_id, now=now)

            def check_old_refresh() -> None:
                with sessions.begin() as db:
                    refresh_device_tokens(db, tokens.refresh_token, signing_key, expected_device_id=device_id, now=now)

            expect_code(check_old_access, "device_unavailable")
            expect_code(check_old_refresh, "refresh_token_rejected")
            print("Existing access and refresh tokens after revoke: PASS (both rejected)")

            with sessions() as db:
                device = db.get(Device, device_id)
                if device is None or device.revoked_at is None or device.refresh_token_hash is not None:
                    raise RuntimeError("Revocation state or refresh-token clearing was not persisted")
            with sessions.begin() as db:
                if revoke_device(db, device_id, now=now):
                    raise RuntimeError("Repeated revoke should be idempotent")
            print("Revocation persistence/idempotency: PASS")
        finally:
            engine.dispose()

    print("Temporary database: removed automatically")
    print("TASK-020 device-revocation verification: PASS")


if __name__ == "__main__":
    main()
