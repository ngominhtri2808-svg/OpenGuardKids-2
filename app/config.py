"""Runtime secret loading for server-side cryptographic operations."""

from __future__ import annotations

import base64
import binascii
import os

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

DEVICE_TOKEN_SIGNING_KEY_ENV = "OPENGUARD_DEVICE_TOKEN_SIGNING_KEY_B64"
POLICY_SIGNING_PRIVATE_KEY_ENV = "OPENGUARD_POLICY_SIGNING_PRIVATE_KEY_B64"
POLICY_SIGNING_KEY_ID_ENV = "OPENGUARD_POLICY_SIGNING_KEY_ID"


def device_token_signing_key_from_environment() -> bytes:
    """Load a 256-bit-or-stronger device token key; never provide a default."""
    encoded = os.environ.get(DEVICE_TOKEN_SIGNING_KEY_ENV, "")
    if not encoded:
        raise RuntimeError(f"Set {DEVICE_TOKEN_SIGNING_KEY_ENV} outside source control")
    try:
        key = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError(f"{DEVICE_TOKEN_SIGNING_KEY_ENV} must be valid base64") from exc
    if len(key) < 32:
        raise ValueError(f"{DEVICE_TOKEN_SIGNING_KEY_ENV} must contain at least 32 bytes")
    return key


def policy_signing_key_from_environment() -> tuple[Ed25519PrivateKey, str]:
    """Load the server-only Ed25519 private key and its public key identifier."""
    encoded = os.environ.get(POLICY_SIGNING_PRIVATE_KEY_ENV, "")
    key_id = os.environ.get(POLICY_SIGNING_KEY_ID_ENV, "")
    if not encoded or not key_id:
        raise RuntimeError(
            f"Set {POLICY_SIGNING_PRIVATE_KEY_ENV} and {POLICY_SIGNING_KEY_ID_ENV} outside source control"
        )
    if len(key_id) > 64:
        raise ValueError(f"{POLICY_SIGNING_KEY_ID_ENV} must contain at most 64 characters")
    try:
        raw_key = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError(f"{POLICY_SIGNING_PRIVATE_KEY_ENV} must be valid base64") from exc
    if len(raw_key) != 32:
        raise ValueError(f"{POLICY_SIGNING_PRIVATE_KEY_ENV} must decode to exactly 32 bytes")
    return Ed25519PrivateKey.from_private_bytes(raw_key), key_id
