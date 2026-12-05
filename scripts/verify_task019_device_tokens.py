"""Verify device token expiry, device binding, and refresh-token rotation."""

from __future__ import annotations

import hashlib
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.database import create_store  # noqa: E402
from app.models import Child, Device, Parent  # noqa: E402
from app.security.device_tokens import (  # noqa: E402
    ACCESS_TTL,
    DeviceTokenError,
    issue_device_tokens,
    refresh_device_tokens,
    validate_access_token,
)


def expect_error(call, code: str) -> None:
    try:
        call()
    except DeviceTokenError as exc:
        if str(exc) != code:
            raise RuntimeError(f"Expected {code}, got {exc}") from exc
    else:
        raise RuntimeError(f"Expected DeviceTokenError({code})")


def main() -> None:
    now = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)
    signing_key = b"task019-test-signing-key-32-bytes!!"
    with tempfile.TemporaryDirectory(prefix="openguard-task019-") as temp_dir:
        engine, sessions = create_store(Path(temp_dir) / "task019-check.db")
        try:
            with sessions.begin() as db:
                parent = Parent(
                    email_lookup_hash=hashlib.sha256(b"task019@example.invalid").digest(),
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
                device_a = Device(
                    child_id=child.id,
                    fingerprint_minimal={"os": "test"},
                    device_secret_hash=b"a" * 32,
                )
                device_b = Device(
                    child_id=child.id,
                    fingerprint_minimal={"os": "test"},
                    device_secret_hash=b"b" * 32,
                )
                db.add_all([device_a, device_b])
                db.flush()
                device_a_id, device_b_id = device_a.id, device_b.id
                tokens = issue_device_tokens(db, device_a_id, signing_key, now=now)

            if tokens.access_expires_at - now != ACCESS_TTL:
                raise RuntimeError("Access token lifetime is not 15 minutes")
            with sessions() as db:
                if validate_access_token(db, tokens.access_token, signing_key, expected_device_id=device_a_id, now=now) != device_a_id:
                    raise RuntimeError("Valid access token did not return bound device")
            print("Access token issue/device binding: PASS")

            def validate_for(device_id: str, when: datetime) -> None:
                with sessions() as db:
                    validate_access_token(
                        db,
                        tokens.access_token,
                        signing_key,
                        expected_device_id=device_id,
                        now=when,
                    )

            expect_error(
                lambda: validate_for(device_b_id, now),
                "device_mismatch",
            )
            expect_error(
                lambda: validate_for(device_a_id, now + ACCESS_TTL),
                "token_expired",
            )
            print("Wrong-device and 15-minute expiry: PASS")

            refresh_now = now + timedelta(minutes=5)
            with sessions.begin() as db:
                rotated = refresh_device_tokens(
                    db,
                    tokens.refresh_token,
                    signing_key,
                    expected_device_id=device_a_id,
                    now=refresh_now,
                )
            with sessions() as db:
                if validate_access_token(db, rotated.access_token, signing_key, expected_device_id=device_a_id, now=refresh_now) != device_a_id:
                    raise RuntimeError("Refreshed access token did not validate")

            def replay_old_refresh() -> None:
                with sessions.begin() as db:
                    refresh_device_tokens(
                        db,
                        tokens.refresh_token,
                        signing_key,
                        now=refresh_now,
                    )

            expect_error(
                replay_old_refresh,
                "refresh_token_rejected",
            )
            print("Valid refresh and old-token replay rejection: PASS")

            with sessions() as db:
                device = db.get(Device, device_a_id)
                if device is None or device.refresh_token_hash != hashlib.sha256(rotated.refresh_token.encode("ascii")).digest():
                    raise RuntimeError("Refresh hash was not rotated/persisted")
            print("Refresh token storage: PASS (hash only, rotated)")
        finally:
            engine.dispose()

    print("Temporary database: removed automatically")
    print("TASK-019 device-token verification: PASS")


if __name__ == "__main__":
    main()
