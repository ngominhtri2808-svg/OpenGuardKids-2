"""Generation and verification of high-entropy device credentials."""

from __future__ import annotations

import hashlib
import hmac
import secrets

from app.models import Device


DEVICE_SECRET_BYTES = 32
DEVICE_SECRET_MIN_LENGTH = 32
DEVICE_SECRET_MAX_LENGTH = 128


def hash_device_secret(secret: str) -> bytes:
    """Hash a device secret for storage; callers should use generated secrets."""
    if not isinstance(secret, str) or not DEVICE_SECRET_MIN_LENGTH <= len(secret) <= DEVICE_SECRET_MAX_LENGTH:
        raise ValueError("Device secret must be 32 to 128 characters")
    try:
        encoded = secret.encode("ascii")
    except UnicodeEncodeError as exc:
        raise ValueError("Device secret must be ASCII") from exc
    return hashlib.sha256(encoded).digest()


def issue_device_secret(device: Device) -> str:
    """Generate a one-time high-entropy secret and keep only its hash on Device."""
    secret = secrets.token_urlsafe(DEVICE_SECRET_BYTES)
    device.device_secret_hash = hashlib.sha256(secret.encode("ascii")).digest()
    return secret


def verify_device_secret(secret: str, stored_hash: bytes) -> bool:
    """Constant-time verification of a presented secret against stored hash."""
    if not isinstance(stored_hash, bytes) or len(stored_hash) != hashlib.sha256().digest_size:
        return False
    try:
        candidate = hash_device_secret(secret)
    except (TypeError, ValueError):
        return False
    return hmac.compare_digest(candidate, stored_hash)
