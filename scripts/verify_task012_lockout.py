"""Verify account lockout timing with a synthetic parent in a temp database."""

from __future__ import annotations

import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.database import create_store  # noqa: E402
from app.models import Parent  # noqa: E402
from app.security.login_attempts import authenticate_parent  # noqa: E402
from app.security.passwords import hash_parent_password  # noqa: E402


def main() -> int:
    correct_password = "longerpass"  # synthetic 10-character test value
    start = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)

    with tempfile.TemporaryDirectory(prefix="ogk-task012-") as temp_dir:
        engine, sessions = create_store(Path(temp_dir) / "task012-check.db")
        try:
            with sessions.begin() as session:
                parent = Parent(
                    email_lookup_hash=b"a" * 32,
                    email_ciphertext=b"synthetic-email-ciphertext",
                    email_nonce=b"n" * 12,
                    email_key_id="test-key",
                    password_hash=hash_parent_password(correct_password),
                )
                session.add(parent)
                session.flush()
                parent_id = parent.id

            for attempt in range(1, 5):
                with sessions.begin() as session:
                    result = authenticate_parent(
                        session,
                        parent_id,
                        "incorrect-password",
                        now=start + timedelta(seconds=attempt),
                    )
                if result.authenticated or result.locked:
                    raise RuntimeError(f"Account unexpectedly locked on failure {attempt}")
            print("Failures 1–4: PASS (account remains available)")

            fifth_time = start + timedelta(seconds=5)
            with sessions.begin() as session:
                fifth = authenticate_parent(
                    session,
                    parent_id,
                    "incorrect-password",
                    now=fifth_time,
                )
            if fifth.authenticated or not fifth.locked or fifth.retry_after_seconds != 900:
                raise RuntimeError("Fifth failure did not start an exact 15-minute lock")
            print("Failure 5: PASS (account locked for 900 seconds)")

            with sessions.begin() as session:
                during_lock = authenticate_parent(
                    session,
                    parent_id,
                    correct_password,
                    now=fifth_time + timedelta(minutes=5),
                )
            if during_lock.authenticated or not during_lock.locked:
                raise RuntimeError("Correct password bypassed the active lock")
            print("Correct password during lock: PASS (still denied)")

            with sessions.begin() as session:
                before_expiry = authenticate_parent(
                    session,
                    parent_id,
                    correct_password,
                    now=fifth_time + timedelta(minutes=15, seconds=-1),
                )
            if before_expiry.authenticated or not before_expiry.locked:
                raise RuntimeError("Account unlocked before the 15-minute window elapsed")
            print("At 14:59: PASS (still locked)")

            with sessions.begin() as session:
                after_expiry = authenticate_parent(
                    session,
                    parent_id,
                    correct_password,
                    now=fifth_time + timedelta(minutes=15),
                )
            if not after_expiry.authenticated or after_expiry.locked:
                raise RuntimeError("Correct password was not accepted after lock expiry")

            with sessions() as session:
                stored_parent = session.get(Parent, parent_id)
                if stored_parent is None or stored_parent.failed_login_attempts != 0:
                    raise RuntimeError("Successful login did not reset failure counter")
                if stored_parent.locked_until is not None:
                    raise RuntimeError("Expired lock was not cleared")
            print("At 15:00: PASS (correct password accepted; counter reset)")
            print("Temporary database: removed automatically")
            print("TASK-012 lockout verification: PASS")
            return 0
        finally:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
