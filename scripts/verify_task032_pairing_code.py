"""Verify TASK-032 pairing-code expiry, one-time lookup, ownership, and consent evidence."""

from __future__ import annotations

import hashlib
import re
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import func, select

from app.database import create_store
from app.models import Child, PairingCode, PairingConsent, Parent
from app.services.pairing_codes import (
    CONSENT_STATEMENT,
    CONSENT_STATEMENT_VERSION,
    PAIRING_CODE_ALPHABET,
    PAIRING_CODE_TTL,
    ChildNotOwnedByParent,
    PairingConsentRequired,
    find_active_pairing_code,
    issue_pairing_code,
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="ogk-task032-") as temp:
        engine, sessions = create_store(Path(temp) / "task032.sqlite3")
        try:
            parent_id = "task032-parent"
            other_parent_id = "task032-other"
            child_id = "task032-child"
            other_child_id = "task032-other-child"
            with sessions() as session:
                session.add_all(
                    [
                        Parent(
                            id=parent_id,
                            email_lookup_hash=hashlib.sha256(b"parent-a").digest(),
                            email_ciphertext=b"test",
                            email_nonce=b"0" * 12,
                            email_key_id="test-key",
                            password_hash="test-hash",
                        ),
                        Parent(
                            id=other_parent_id,
                            email_lookup_hash=hashlib.sha256(b"parent-b").digest(),
                            email_ciphertext=b"test",
                            email_nonce=b"1" * 12,
                            email_key_id="test-key",
                            password_hash="test-hash",
                        ),
                    ]
                )
                session.flush()
                session.add_all(
                    [
                        Child(
                            id=child_id,
                            parent_id=parent_id,
                            display_name_ciphertext=b"test",
                            display_name_nonce=b"2" * 12,
                            display_name_key_id="test-key",
                        ),
                        Child(
                            id=other_child_id,
                            parent_id=other_parent_id,
                            display_name_ciphertext=b"test",
                            display_name_nonce=b"3" * 12,
                            display_name_key_id="test-key",
                        ),
                    ]
                )
                session.commit()

                try:
                    issue_pairing_code(
                        session,
                        parent_id=parent_id,
                        child_id=child_id,
                        consent_confirmed=False,
                        consent_statement_version=CONSENT_STATEMENT_VERSION,
                    )
                except PairingConsentRequired:
                    pass
                else:
                    raise RuntimeError("Pairing code was issued without explicit consent")
                require(
                    session.scalar(select(func.count()).select_from(PairingCode)) == 0,
                    "A code row was created without consent",
                )
                print("Explicit consent required before code creation: PASS")

                try:
                    issue_pairing_code(
                        session,
                        parent_id=parent_id,
                        child_id=other_child_id,
                        consent_confirmed=True,
                        consent_statement_version=CONSENT_STATEMENT_VERSION,
                    )
                except ChildNotOwnedByParent:
                    pass
                else:
                    raise RuntimeError("Parent could issue a code for another parent's child")
                print("Child ownership scope: PASS")

                created_at = datetime(2026, 12, 3, 8, 0, tzinfo=timezone.utc)
                issued = issue_pairing_code(
                    session,
                    parent_id=parent_id,
                    child_id=child_id,
                    consent_confirmed=True,
                    consent_statement_version=CONSENT_STATEMENT_VERSION,
                    now=created_at,
                )
                session.commit()

                code = issued.code
                require(
                    len(code) == 8 and all(char in PAIRING_CODE_ALPHABET for char in code),
                    "Pairing code must contain exactly 8 characters from the approved alphabet",
                )
                require(
                    issued.record.expires_at - issued.record.created_at == PAIRING_CODE_TTL,
                    "Pairing code lifetime is not exactly 10 minutes",
                )
                require(
                    issued.record.code_hash == hashlib.sha256(code.encode("ascii")).digest(),
                    "Pairing code was not stored as a hash",
                )
                require(
                    find_active_pairing_code(session, code, now=created_at) is not None,
                    "A new code was not recognized as active",
                )
                require(
                    find_active_pairing_code(
                        session, code, now=created_at + PAIRING_CODE_TTL
                    ) is None,
                    "An expired pairing code was still recognized as active",
                )
                print("Eight-character code, ten-minute expiry, hash-only storage: PASS")
                print("Expired code rejection: PASS")

                evidence = session.scalar(
                    select(PairingConsent).where(PairingConsent.pairing_code_id == issued.record.id)
                )
                require(evidence is not None, "No consent evidence was persisted")
                require(evidence.parent_id == parent_id and evidence.child_id == child_id, "Consent scope mismatch")
                require(evidence.statement_version == CONSENT_STATEMENT_VERSION, "Consent version was not saved")
                require(
                    evidence.statement_sha256 == hashlib.sha256(CONSENT_STATEMENT.encode("utf-8")).digest(),
                    "Consent statement hash does not match the presented version",
                )
                recorded_at = evidence.consented_at
                if recorded_at.tzinfo is None:
                    recorded_at = recorded_at.replace(tzinfo=timezone.utc)
                require(recorded_at == created_at, "Consent timestamp was not saved")

                issued.record.consumed_at = created_at + timedelta(minutes=1)
                session.commit()
                require(
                    find_active_pairing_code(session, code, now=created_at + timedelta(minutes=2)) is None,
                    "A consumed pairing code was still recognized as active",
                )
                print("Versioned, timestamped consent evidence and consumed-code rejection: PASS")
        finally:
            engine.dispose()

    print("TASK-032 pairing-code verification: PASS (temporary database removed; code not printed)")


if __name__ == "__main__":
    main()
