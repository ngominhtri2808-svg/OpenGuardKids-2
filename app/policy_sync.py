"""Verify a downloaded server policy before replacing the local cached policy."""

from __future__ import annotations

import base64
import binascii
from datetime import datetime, timezone
from collections.abc import Callable
from typing import Mapping
from urllib.error import HTTPError

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from pydantic import ValidationError

from app.local_store import LocalStateStore
from app.schemas.policies import PolicyDownloadResponse
from app.schemas.quota import DailyQuotaPolicy
from app.schemas.schedule import WeeklySchedule
from app.schemas.safety import SafetyExceptionPolicy
from app.schemas.domains import DomainFilterPolicy
from app.schemas.applications import ApplicationPolicy
from app.security.policy_integrity import PolicyIntegrityError, verify_policy


class PolicySyncError(ValueError):
    """Downloaded policy failed scope, freshness, or integrity checks."""


def apply_downloaded_policy(
    response: PolicyDownloadResponse | Mapping[str, object],
    *,
    expected_device_id: str,
    expected_child_id: str,
    trusted_public_keys: Mapping[str, Ed25519PublicKey],
    store: LocalStateStore,
    now: datetime | None = None,
) -> int:
    """Verify scope, expiry, key and signature, then atomically cache new policy.

    Returns the applied server version. The demo/local policy remains intact in
    its own row; a verified remote policy takes precedence in ``latest_policy``.
    """
    try:
        envelope = (
            response
            if isinstance(response, PolicyDownloadResponse)
            else PolicyDownloadResponse.model_validate(response)
        )
    except Exception as exc:
        raise PolicySyncError("invalid_policy_response") from exc

    if envelope.device_id != expected_device_id or envelope.child_id != expected_child_id:
        raise PolicySyncError("policy_device_or_child_mismatch")
    try:
        SafetyExceptionPolicy.model_validate(envelope.payload.get("safety_exception_policy", {}))
    except ValidationError as exc:
        raise PolicySyncError("invalid_safety_exception_policy") from exc
    if "daily_quota" in envelope.payload:
        try:
            DailyQuotaPolicy.model_validate(envelope.payload["daily_quota"])
        except ValidationError as exc:
            raise PolicySyncError("invalid_daily_quota") from exc
    if "weekly_schedule" in envelope.payload:
        try:
            WeeklySchedule.model_validate(envelope.payload["weekly_schedule"])
        except ValidationError as exc:
            raise PolicySyncError("invalid_weekly_schedule") from exc
    if "domain_filter_policy" in envelope.payload:
        try:
            DomainFilterPolicy.model_validate(envelope.payload["domain_filter_policy"])
        except ValidationError as exc:
            raise PolicySyncError("invalid_domain_filter_policy") from exc
    if "application_policy" in envelope.payload:
        try:
            ApplicationPolicy.model_validate(envelope.payload["application_policy"])
        except ValidationError as exc:
            raise PolicySyncError("invalid_application_policy") from exc
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None or current.utcoffset() is None:
        raise ValueError("now must include a timezone")
    current = current.astimezone(timezone.utc)
    if envelope.issued_at.tzinfo is None or envelope.issued_at.utcoffset() is None:
        raise PolicySyncError("policy_issue_time_missing_timezone")
    if envelope.issued_at.astimezone(timezone.utc) > current:
        raise PolicySyncError("policy_issue_time_is_in_future")
    if envelope.expires_at is not None:
        if envelope.expires_at.tzinfo is None or envelope.expires_at.utcoffset() is None:
            raise PolicySyncError("policy_expiry_missing_timezone")
        if envelope.expires_at.astimezone(timezone.utc) <= current:
            raise PolicySyncError("policy_expired")

    cached = store.latest_remote_policy()
    if cached is not None and envelope.policy_version <= cached["revision"]:
        raise PolicySyncError("policy_version_not_newer")

    try:
        signature = base64.b64decode(envelope.integrity.signature, validate=True)
        if base64.b64encode(signature).decode("ascii") != envelope.integrity.signature:
            raise PolicySyncError("policy_signature_encoding_invalid")
        verify_policy(
            algorithm=envelope.integrity.algorithm,
            key_id=envelope.integrity.key_id,
            signature=signature,
            policy_id=envelope.policy_id,
            child_id=envelope.child_id,
            version=envelope.policy_version,
            issued_at=envelope.issued_at,
            expires_at=envelope.expires_at,
            payload=envelope.payload,
            trusted_public_keys=trusted_public_keys,
        )
    except (binascii.Error, PolicyIntegrityError) as exc:
        raise PolicySyncError("policy_integrity_check_failed") from exc

    try:
        store.save_remote_policy(
            envelope.policy_version,
            policy_id=envelope.policy_id,
            child_id=envelope.child_id,
            payload=envelope.payload,
            verified_at=current,
            expires_at=envelope.expires_at,
        )
    except (TypeError, ValueError) as exc:
        raise PolicySyncError("policy_cache_rejected") from exc
    return envelope.policy_version


def synchronize_policy_once(
    fetch_policy: Callable[[int | None], PolicyDownloadResponse | Mapping[str, object] | None],
    *,
    expected_device_id: str,
    expected_child_id: str,
    trusted_public_keys: Mapping[str, Ed25519PublicKey],
    store: LocalStateStore,
    now: datetime | None = None,
) -> int:
    """Request only a newer policy and apply it after all checks pass.

    The fetch callback receives the last verified remote version; ``None`` means
    the server reported no change (HTTP 304). A network/transport failure is
    recorded as offline and propagated; the local policy cache remains intact.
    """
    cached = store.latest_remote_policy()
    known_version = int(cached["revision"]) if cached is not None else None
    try:
        downloaded = fetch_policy(known_version)
    except HTTPError:
        # The server responded, but its error response is not a successful
        # freshness check and should not be mislabeled as a network outage.
        store.mark_server_connectivity("unknown", now)
        raise
    except (OSError, TimeoutError):
        store.mark_server_connectivity("offline", now)
        raise
    if downloaded is None:
        if known_version is None:
            raise PolicySyncError("server_returned_not_modified_without_cached_policy")
        current = now or datetime.now(timezone.utc)
        if not store.mark_remote_policy_verified(current):
            raise PolicySyncError("cached_policy_missing_after_not_modified")
        store.mark_server_connectivity("online", current)
        return known_version
    try:
        applied_version = apply_downloaded_policy(
            downloaded,
            expected_device_id=expected_device_id,
            expected_child_id=expected_child_id,
            trusted_public_keys=trusted_public_keys,
            store=store,
            now=now,
        )
    except PolicySyncError:
        store.mark_server_connectivity("unknown", now)
        raise
    store.mark_server_connectivity("online", now)
    return applied_version
