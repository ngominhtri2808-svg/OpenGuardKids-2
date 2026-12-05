"""Verify generated device secrets are stored only as hashes."""

from __future__ import annotations

import hashlib
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.database import create_store  # noqa: E402
from app.models import Child, Device, Parent  # noqa: E402
from app.security.device_secrets import (  # noqa: E402
    hash_device_secret,
    issue_device_secret,
    verify_device_secret,
)


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="openguard-task022-") as temp_dir:
        engine, sessions = create_store(Path(temp_dir) / "task022-check.db")
        try:
            with sessions.begin() as db:
                parent = Parent(
                    email_lookup_hash=hashlib.sha256(b"task022@example.invalid").digest(),
                    email_ciphertext=b"synthetic-email",
                    email_nonce=b"0" * 12,
                    email_key_id="test-key",
                    password_hash="synthetic-password-hash",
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
                    device_secret_hash=b"0" * 32,
                )
                raw_secret = issue_device_secret(device)
                db.add(device)
                db.flush()
                device_id = device.id
                expected_hash = hash_device_secret(raw_secret)
                if device.device_secret_hash != expected_hash:
                    raise RuntimeError("Device secret hash was not assigned")

            with sessions() as db:
                stored_device = db.get(Device, device_id)
                stored_hash = stored_device.device_secret_hash
                if not verify_device_secret(raw_secret, stored_hash):
                    raise RuntimeError("Correct device secret did not verify")
                if verify_device_secret("wrong-secret-value-which-is-long-enough", stored_hash):
                    raise RuntimeError("Wrong device secret was accepted")
                if verify_device_secret("short", stored_hash):
                    raise RuntimeError("Short malformed device secret was accepted")

            with engine.connect() as connection:
                rows = connection.exec_driver_sql("SELECT device_secret_hash FROM devices").all()
            if raw_secret.encode("ascii") in repr(rows).encode("utf-8"):
                raise RuntimeError("Plaintext device secret found in database")
            if stored_hash != hashlib.sha256(raw_secret.encode("ascii")).digest():
                raise RuntimeError("Stored value is not the SHA-256 digest")
            print("Database stores only the SHA-256 digest: PASS")
            print("Correct/wrong/malformed secret verification: PASS")
        finally:
            engine.dispose()

    print("Temporary database: removed automatically")
    print("TASK-022 device-secret verification: PASS")


if __name__ == "__main__":
    main()
