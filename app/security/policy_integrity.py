"""Ed25519 signatures for canonical policy snapshots."""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from typing import Any, Mapping

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)


POLICY_SIGNATURE_ALGORITHM = "Ed25519"


class PolicyIntegrityError(ValueError):
    """Policy signature, trusted key, or signed envelope is invalid."""


def _utc_timestamp(value: datetime | None, *, required: bool) -> str | None:
    if value is None:
        if required:
            raise PolicyIntegrityError("issued_at_required")
        return None
    # SQLite returns DateTime(timezone=True) values as naive after reload. The
    # policy service writes these timestamps in UTC, so interpret that storage
    # representation as UTC before canonicalizing it.
    if value.tzinfo is None or value.utcoffset() is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds")


def _canonical_json_object(payload: Mapping[str, Any]) -> str:
    if not isinstance(payload, Mapping):
        raise PolicyIntegrityError("policy_payload_must_be_object")

    def check(value: Any) -> None:
        if value is None or isinstance(value, (str, bool, int)):
            return
        if isinstance(value, float):
            if math.isfinite(value):
                return
            raise PolicyIntegrityError("policy_payload_invalid")
        if isinstance(value, list):
            for item in value:
                check(item)
            return
        if isinstance(value, dict) and all(isinstance(key, str) for key in value):
            for item in value.values():
                check(item)
            return
        raise PolicyIntegrityError("policy_payload_invalid")

    value = dict(payload)
    check(value)
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def policy_signed_bytes(
    *,
    policy_id: str,
    child_id: str,
    version: int,
    issued_at: datetime,
    expires_at: datetime | None,
    payload: Mapping[str, Any],
    key_id: str,
) -> bytes:
    """Return canonical bytes binding identity, version, timestamps, and content."""
    if not policy_id or not child_id or not key_id or len(key_id) > 64:
        raise PolicyIntegrityError("policy_identity_invalid")
    if isinstance(version, bool) or not isinstance(version, int) or version < 1:
        raise PolicyIntegrityError("policy_version_invalid")
    envelope = {
        "algorithm": POLICY_SIGNATURE_ALGORITHM,
        "child_id": child_id,
        "expires_at": _utc_timestamp(expires_at, required=False),
        "issued_at": _utc_timestamp(issued_at, required=True),
        "key_id": key_id,
        "payload": json.loads(_canonical_json_object(payload)),
        "policy_id": policy_id,
        "version": version,
    }
    return json.dumps(envelope, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def sign_policy(
    *,
    policy_id: str,
    child_id: str,
    version: int,
    issued_at: datetime,
    expires_at: datetime | None,
    payload: Mapping[str, Any],
    key_id: str,
    private_key: Ed25519PrivateKey,
) -> bytes:
    return private_key.sign(
        policy_signed_bytes(
            policy_id=policy_id,
            child_id=child_id,
            version=version,
            issued_at=issued_at,
            expires_at=expires_at,
            payload=payload,
            key_id=key_id,
        )
    )


def verify_policy(
    *,
    algorithm: str,
    key_id: str,
    signature: bytes,
    policy_id: str,
    child_id: str,
    version: int,
    issued_at: datetime,
    expires_at: datetime | None,
    payload: Mapping[str, Any],
    trusted_public_keys: Mapping[str, Ed25519PublicKey],
) -> None:
    """Verify an agent-received policy using a pinned key-id to public-key map."""
    if algorithm != POLICY_SIGNATURE_ALGORITHM:
        raise PolicyIntegrityError("unsupported_policy_signature_algorithm")
    public_key = trusted_public_keys.get(key_id)
    if public_key is None:
        raise PolicyIntegrityError("untrusted_policy_signing_key")
    try:
        public_key.verify(
            signature,
            policy_signed_bytes(
                policy_id=policy_id,
                child_id=child_id,
                version=version,
                issued_at=issued_at,
                expires_at=expires_at,
                payload=payload,
                key_id=key_id,
            ),
        )
    except InvalidSignature as exc:
        raise PolicyIntegrityError("policy_signature_invalid") from exc
