"""Verify Ed25519 policy acceptance and rejection of altered envelopes."""

from __future__ import annotations

import hashlib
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
from app.security.policy_integrity import (  # noqa: E402
    POLICY_SIGNATURE_ALGORITHM,
    PolicyIntegrityError,
    verify_policy,
)
from app.services.policies import decode_policy_payload, save_policy_version  # noqa: E402


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def expect_rejected(label: str, **kwargs) -> None:
    try:
        verify_policy(**kwargs)
    except PolicyIntegrityError:
        print(f"{label}: PASS")
    else:
        raise RuntimeError(f"{label} was accepted")


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="ogk-task035-") as temp:
        engine, sessions = create_store(Path(temp) / "task035.sqlite3")
        cipher = DataCipher(b"i" * 32, "task035-test-encryption")
        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key()
        trusted_keys = {"task035-test-signing": public_key}
        now = datetime.now(timezone.utc).replace(microsecond=0)
        parent_id = "task035-parent"
        child_id = "task035-child"
        payload = {
            "daily_minutes": 60,
            "schedule": {"weekday": ["08:00", "20:00"]},
            "blocked_domains": ["example.test"],
        }
        try:
            with sessions() as session:
                session.add(
                    Parent(
                        id=parent_id,
                        email_lookup_hash=hashlib.sha256(b"task035-parent").digest(),
                        email_ciphertext=b"synthetic-email",
                        email_nonce=b"p" * 12,
                        email_key_id="task035-test-encryption",
                        password_hash="synthetic-password-hash",
                    )
                )
                session.flush()
                session.add(
                    Child(
                        id=child_id,
                        parent_id=parent_id,
                        display_name_ciphertext=b"synthetic-name",
                        display_name_nonce=b"c" * 12,
                        display_name_key_id="task035-test-encryption",
                    )
                )
                session.commit()

                policy = save_policy_version(
                    session,
                    parent_id=parent_id,
                    child_id=child_id,
                    payload=payload,
                    data_cipher=cipher,
                    signing_key=private_key,
                    signing_key_id="task035-test-signing",
                    now=now,
                )
                session.commit()
                policy_id = policy.id
                session.expire(policy)
                policy = session.get(Policy, policy_id)
                require(policy is not None, "Stored policy could not be reloaded")
                received_payload = decode_policy_payload(policy, data_cipher=cipher)

                valid_envelope = {
                    "algorithm": policy.signature_algorithm,
                    "key_id": policy.signature_key_id,
                    "signature": policy.signature,
                    "policy_id": policy.id,
                    "child_id": policy.child_id,
                    "version": policy.version,
                    "issued_at": policy.issued_at,
                    "expires_at": policy.expires_at,
                    "payload": received_payload,
                    "trusted_public_keys": trusted_keys,
                }
                require(policy.signature_algorithm == POLICY_SIGNATURE_ALGORITHM, "Unexpected signature algorithm")
                verify_policy(**valid_envelope)
                print("Untampered versioned policy is accepted with the trusted key: PASS")

                modified_payload = {**received_payload, "daily_minutes": 15}
                expect_rejected("Modified policy content is rejected", **{**valid_envelope, "payload": modified_payload})

                tampered_signature = bytes([policy.signature[0] ^ 1]) + policy.signature[1:]
                expect_rejected(
                    "Modified signature is rejected",
                    **{**valid_envelope, "signature": tampered_signature},
                )

                expect_rejected(
                    "Modified policy version is rejected",
                    **{**valid_envelope, "version": policy.version + 1},
                )
                expect_rejected(
                    "Unknown signing key is rejected",
                    **{**valid_envelope, "trusted_public_keys": {}},
                )
                expect_rejected(
                    "Unsupported signature algorithm is rejected",
                    **{**valid_envelope, "algorithm": "HMAC-SHA256"},
                )
        finally:
            engine.dispose()

    print("TASK-035 policy-integrity verification: PASS (temporary database removed; private key not printed)")


if __name__ == "__main__":
    main()
