"""Verify successive encrypted policy snapshots and per-child versioning."""

from __future__ import annotations

import hashlib
import math
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.database import create_store  # noqa: E402
from app.models import Child, Parent, Policy  # noqa: E402
from app.security.data_cipher import DataCipher  # noqa: E402
from app.services.policies import (  # noqa: E402
    InvalidPolicyPayload,
    PolicyChildNotFound,
    decode_policy_payload,
    save_policy_version,
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def make_parent(parent_id: str, marker: bytes) -> Parent:
    return Parent(
        id=parent_id,
        email_lookup_hash=hashlib.sha256(marker).digest(),
        email_ciphertext=b"synthetic-email",
        email_nonce=marker[:12].ljust(12, b"x"),
        email_key_id="task034-test",
        password_hash="synthetic-password-hash",
    )


def make_child(child_id: str, parent_id: str, marker: bytes) -> Child:
    return Child(
        id=child_id,
        parent_id=parent_id,
        display_name_ciphertext=b"synthetic-name",
        display_name_nonce=marker[:12].ljust(12, b"x"),
        display_name_key_id="task034-test",
    )


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="ogk-task034-") as temp:
        engine, sessions = create_store(Path(temp) / "task034.sqlite3")
        cipher = DataCipher(b"p" * 32, "task034-test")
        signing_key = Ed25519PrivateKey.generate()
        now = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)
        try:
            with sessions() as session:
                session.add_all(
                    [
                        make_parent("task034-parent-a", b"parent-a"),
                        make_parent("task034-parent-b", b"parent-b"),
                    ]
                )
                session.flush()
                session.add_all(
                    [
                        make_child("task034-child-a", "task034-parent-a", b"child-a"),
                        make_child("task034-child-b", "task034-parent-b", b"child-b"),
                    ]
                )
                session.commit()

                first_payload = {"daily_minutes": 60, "blocked_domains": ["example.test"]}
                first = save_policy_version(
                    session,
                    parent_id="task034-parent-a",
                    child_id="task034-child-a",
                    payload=first_payload,
                    data_cipher=cipher,
                    signing_key=signing_key,
                    signing_key_id="task034-test-signing",
                    now=now,
                )
                session.commit()

                second_payload = {"daily_minutes": 45, "blocked_domains": ["example.test", "sample.test"]}
                second = save_policy_version(
                    session,
                    parent_id="task034-parent-a",
                    child_id="task034-child-a",
                    payload=second_payload,
                    data_cipher=cipher,
                    signing_key=signing_key,
                    signing_key_id="task034-test-signing",
                    now=now,
                )
                session.commit()

                saved_versions = list(
                    session.query(Policy)
                    .filter(Policy.child_id == "task034-child-a")
                    .order_by(Policy.version)
                    .all()
                )
                require(first.version == 1 and second.version == 2, "Policy version did not increase from 1 to 2")
                require([row.version for row in saved_versions] == [1, 2], "Version history was not preserved")
                require(
                    decode_policy_payload(saved_versions[0], data_cipher=cipher) == first_payload,
                    "First policy version content did not match",
                )
                require(
                    decode_policy_payload(saved_versions[1], data_cipher=cipher) == second_payload,
                    "Second policy version content did not match",
                )
                require(
                    b"daily_minutes" not in saved_versions[0].payload_ciphertext,
                    "Policy payload appears to be stored as plaintext",
                )
                print("Two successive changes create versions 1 and 2: PASS")
                print("Both encrypted versions retain their correct payload: PASS")

                other_child = save_policy_version(
                    session,
                    parent_id="task034-parent-b",
                    child_id="task034-child-b",
                    payload={"daily_minutes": 20},
                    data_cipher=cipher,
                    signing_key=signing_key,
                    signing_key_id="task034-test-signing",
                    now=now,
                )
                session.commit()
                require(other_child.version == 1, "Version counter was not scoped to the child")
                print("Policy versions are scoped independently per child: PASS")

                try:
                    save_policy_version(
                        session,
                        parent_id="task034-parent-a",
                        child_id="task034-child-b",
                        payload={"daily_minutes": 5},
                        data_cipher=cipher,
                        signing_key=signing_key,
                        signing_key_id="task034-test-signing",
                        now=now,
                    )
                except PolicyChildNotFound:
                    session.rollback()
                else:
                    raise RuntimeError("A parent was allowed to change another parent's policy")
                print("Parent cannot write policy for another parent's child: PASS")

                try:
                    save_policy_version(
                        session,
                        parent_id="task034-parent-a",
                        child_id="task034-child-a",
                        payload={"invalid_number": math.nan},
                        data_cipher=cipher,
                        signing_key=signing_key,
                        signing_key_id="task034-test-signing",
                        now=now,
                    )
                except InvalidPolicyPayload:
                    session.rollback()
                else:
                    raise RuntimeError("Non-finite JSON payload was accepted")
                print("Invalid non-JSON numeric payload rejection: PASS")
        finally:
            engine.dispose()

    print("TASK-034 policy-version verification: PASS (temporary database removed)")


if __name__ == "__main__":
    main()
