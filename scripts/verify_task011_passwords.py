"""Verify parent password length, Argon2id hashing, and hash-only storage."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from sqlalchemy import select

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.database import create_store  # noqa: E402
from app.models import Parent  # noqa: E402
from app.security.passwords import hash_parent_password, verify_parent_password  # noqa: E402


def main() -> int:
    short_password = "shortpass"  # synthetic 9-character fixture
    accepted_password = "longerpass"  # synthetic 10-character fixture

    try:
        hash_parent_password(short_password)
    except ValueError:
        print("Minimum length: PASS (9 characters rejected)")
    else:
        raise RuntimeError("A 9-character password was accepted")

    password_hash = hash_parent_password(accepted_password)
    if not password_hash.startswith("$argon2id$"):
        raise RuntimeError("Hash does not use Argon2id")
    if accepted_password in password_hash:
        raise RuntimeError("Hash output contains the plaintext password")
    if not verify_parent_password(accepted_password, password_hash):
        raise RuntimeError("Correct password did not verify")
    if verify_parent_password("wrong-password", password_hash):
        raise RuntimeError("Incorrect password verified")
    print("Argon2id hash/verify: PASS (correct matches; wrong password rejected)")

    with tempfile.TemporaryDirectory(prefix="ogk-task011-") as temp_dir:
        engine, sessions = create_store(Path(temp_dir) / "task011-check.db")
        try:
            with sessions.begin() as session:
                parent = Parent(
                    email_lookup_hash=b"e" * 32,
                    email_ciphertext=b"synthetic-email-ciphertext",
                    email_nonce=b"n" * 12,
                    email_key_id="test-key",
                    password_hash=password_hash,
                )
                session.add(parent)
                session.flush()
                parent_id = parent.id

            with sessions() as session:
                stored_hash = session.scalar(
                    select(Parent.password_hash).where(Parent.id == parent_id)
                )
                column_names = {column.name for column in Parent.__table__.columns}
            if stored_hash != password_hash or accepted_password in str(stored_hash):
                raise RuntimeError("Parent store did not keep only the encoded hash")
            if "password" in column_names or "raw_password" in column_names:
                raise RuntimeError("Parent table contains a plaintext password column")
            if not verify_parent_password(accepted_password, stored_hash):
                raise RuntimeError("Stored password hash did not verify")

            print("Database storage: PASS (password_hash only; no plaintext column/value)")
            print("Temporary database: removed automatically")
            print("TASK-011 password verification: PASS")
            return 0
        finally:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
