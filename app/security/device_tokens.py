"""Short-lived device access tokens and rotating refresh tokens."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Device


ACCESS_TTL = timedelta(minutes=15)
REFRESH_TTL = timedelta(days=30)
TOKEN_VERSION = 1
# Set by a database restore. No token hashes to it. The stored hash is then older than the one the
# computer holds, so its next correctly signed, unexpired refresh token is accepted once.
RESTORED_REFRESH_MARKER = b"\x00" * 32


class DeviceTokenError(ValueError):
    """Raised when a device token is malformed, expired, or not authorized."""


@dataclass(frozen=True)
class DeviceTokens:
    access_token: str
    refresh_token: str
    access_expires_at: datetime
    refresh_expires_at: datetime
    device_id: str


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _b64encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _b64decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _require_key(signing_key: bytes) -> None:
    if not isinstance(signing_key, bytes) or len(signing_key) < 32:
        raise ValueError("Device token signing key must contain at least 32 bytes")


def _sign(payload: dict, signing_key: bytes) -> str:
    body = _b64encode(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8"))
    signature = hmac.new(signing_key, body.encode("ascii"), hashlib.sha256).digest()
    return f"{body}.{_b64encode(signature)}"


def _read_signed(
    token: str,
    signing_key: bytes,
    *,
    token_type: str,
    now: datetime,
    allow_expired_for_deletion: bool = False,
) -> dict:
    _require_key(signing_key)
    try:
        body, encoded_signature = token.split(".", 1)
        signature = _b64decode(encoded_signature)
        expected = hmac.new(signing_key, body.encode("ascii"), hashlib.sha256).digest()
        if not hmac.compare_digest(signature, expected):
            raise DeviceTokenError("invalid_token")
        payload = json.loads(_b64decode(body))
        if not isinstance(payload, dict) or payload.get("v") != TOKEN_VERSION:
            raise DeviceTokenError("invalid_token")
        if payload.get("typ") != token_type or not isinstance(payload.get("device_id"), str):
            raise DeviceTokenError("invalid_token")
        if not isinstance(payload.get("exp"), int) or (
            payload["exp"] <= int(now.timestamp()) and not allow_expired_for_deletion
        ):
            raise DeviceTokenError("token_expired")
        return payload
    except DeviceTokenError:
        raise
    except (ValueError, TypeError, UnicodeError, json.JSONDecodeError) as exc:
        raise DeviceTokenError("invalid_token") from exc


def _new_token(device_id: str, token_type: str, ttl: timedelta, signing_key: bytes, now: datetime) -> tuple[str, datetime]:
    expires_at = now + ttl
    payload = {
        "device_id": device_id,
        "exp": int(expires_at.timestamp()),
        "iat": int(now.timestamp()),
        "jti": _b64encode(secrets.token_bytes(16)),
        "typ": token_type,
        "v": TOKEN_VERSION,
    }
    return _sign(payload, signing_key), expires_at


def _hash_token(token: str) -> bytes:
    return hashlib.sha256(token.encode("ascii")).digest()


def _get_active_device(session: Session, device_id: str) -> Device:
    device = session.get(Device, device_id)
    if device is None or device.revoked_at is not None:
        raise DeviceTokenError("device_unavailable")
    return device


def issue_device_tokens(
    session: Session,
    device_id: str,
    signing_key: bytes,
    *,
    now: datetime | None = None,
) -> DeviceTokens:
    """Issue tokens for an enrolled, active device and persist refresh hash."""
    _require_key(signing_key)
    current = now or _now()
    device = _get_active_device(session, device_id)
    access, access_expiry = _new_token(device.id, "access", ACCESS_TTL, signing_key, current)
    refresh, refresh_expiry = _new_token(device.id, "refresh", REFRESH_TTL, signing_key, current)
    device.refresh_token_hash = _hash_token(refresh)
    session.flush()
    return DeviceTokens(access, refresh, access_expiry, refresh_expiry, device.id)


def validate_access_token(
    session: Session,
    token: str,
    signing_key: bytes,
    *,
    expected_device_id: str | None = None,
    now: datetime | None = None,
) -> str:
    """Validate token claims and confirm the bound device is not revoked."""
    payload = _read_signed(token, signing_key, token_type="access", now=now or _now())
    device_id = payload["device_id"]
    if expected_device_id is not None and not hmac.compare_digest(device_id, expected_device_id):
        raise DeviceTokenError("device_mismatch")
    _get_active_device(session, device_id)
    return device_id


def validate_deletion_access_token(token: str, signing_key: bytes, *, now: datetime | None = None) -> str:
    """Validate a signed access token for the wipe-only recovery endpoint.

    Expired/revoked devices may use this token only to fetch/ack their pending
    deletion ticket; the route must verify that a ticket is still outstanding.
    """
    payload = _read_signed(
        token,
        signing_key,
        token_type="access",
        now=now or _now(),
        allow_expired_for_deletion=True,
    )
    return payload["device_id"]


def access_token_expires_at(
    token: str,
    signing_key: bytes,
    *,
    now: datetime | None = None,
) -> datetime:
    """Return the verified access-token expiry for bounded WebSocket sessions."""
    payload = _read_signed(token, signing_key, token_type="access", now=now or _now())
    return datetime.fromtimestamp(payload["exp"], tz=timezone.utc)


def revoke_device(
    session: Session,
    device_id: str,
    *,
    now: datetime | None = None,
) -> bool:
    """Revoke a device and clear its refresh credential; repeat calls are safe."""
    device = session.get(Device, device_id)
    if device is None or device.revoked_at is not None:
        return False
    device.revoked_at = now or _now()
    device.refresh_token_hash = None
    session.flush()
    return True


def refresh_device_tokens(
    session: Session,
    refresh_token: str,
    signing_key: bytes,
    *,
    expected_device_id: str | None = None,
    now: datetime | None = None,
) -> DeviceTokens:
    """Validate and rotate a refresh token; the previous one becomes unusable."""
    current = now or _now()
    payload = _read_signed(refresh_token, signing_key, token_type="refresh", now=current)
    device_id = payload["device_id"]
    if expected_device_id is not None and not hmac.compare_digest(device_id, expected_device_id):
        raise DeviceTokenError("device_mismatch")

    device = session.scalar(
        select(Device).where(
            Device.id == device_id,
            Device.refresh_token_hash.in_((_hash_token(refresh_token), RESTORED_REFRESH_MARKER)),
        )
    )
    if device is None or device.revoked_at is not None:
        raise DeviceTokenError("refresh_token_rejected")

    access, access_expiry = _new_token(device.id, "access", ACCESS_TTL, signing_key, current)
    new_refresh, refresh_expiry = _new_token(device.id, "refresh", REFRESH_TTL, signing_key, current)
    device.refresh_token_hash = _hash_token(new_refresh)
    session.flush()
    return DeviceTokens(access, new_refresh, access_expiry, refresh_expiry, device.id)
