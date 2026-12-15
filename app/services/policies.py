"""Create immutable, monotonically versioned policy snapshots per child."""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from typing import Any, Mapping

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Child, Policy, new_id
from app.repositories import get_child_for_parent
from app.security.data_cipher import DataCipher, EncryptedValue
from app.security.policy_integrity import POLICY_SIGNATURE_ALGORITHM, sign_policy
from app.schemas.quota import DailyQuotaPolicy
from app.schemas.schedule import WeeklySchedule
from app.schemas.safety import SafetyExceptionPolicy
from app.schemas.domains import DomainFilterPolicy
from app.schemas.applications import ApplicationPolicy, CatalogApplicationHash
from app.category_filter import CATALOG_HASHES
from app.dns_filter import REVIEW_UNKNOWN_DOMAINS
from app.schemas.category_filter import CategoryFilterPolicy


class PolicyChildNotFound(LookupError):
    """The requested child is absent or does not belong to this parent."""


class InvalidPolicyPayload(ValueError):
    """Policy payload must be a JSON object with finite JSON values."""


def _canonical_payload(payload: Mapping[str, Any]) -> str:
    if not isinstance(payload, Mapping):
        raise InvalidPolicyPayload("policy_payload_must_be_object")

    def validate_json_value(value: Any) -> None:
        if value is None or isinstance(value, (str, bool, int)):
            return
        if isinstance(value, float):
            if math.isfinite(value):
                return
            raise InvalidPolicyPayload("policy_payload_must_be_json")
        if isinstance(value, list):
            for item in value:
                validate_json_value(item)
            return
        if isinstance(value, dict) and all(isinstance(key, str) for key in value):
            for item in value.values():
                validate_json_value(item)
            return
        raise InvalidPolicyPayload("policy_payload_must_be_json")

    validate_json_value(dict(payload))
    try:
        decoded = json.loads(
            json.dumps(
                dict(payload),
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            )
        )
    except (TypeError, ValueError) as exc:
        raise InvalidPolicyPayload("policy_payload_must_be_json") from exc
    if not isinstance(decoded, dict):
        raise InvalidPolicyPayload("policy_payload_must_be_object")
    return json.dumps(
        decoded,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def save_policy_version(
    session: Session,
    *,
    parent_id: str,
    child_id: str,
    payload: Mapping[str, Any],
    data_cipher: DataCipher,
    signing_key: Ed25519PrivateKey,
    signing_key_id: str,
    now: datetime | None = None,
    expires_at: datetime | None = None,
) -> Policy:
    """Store a new encrypted snapshot, incrementing version for this child.

    Each call records a new immutable version, even if its payload matches the
    previous snapshot. Caller owns commit/rollback. Each new row is signed over
    its canonical plaintext payload and identifying metadata before it is
    returned. The private key must remain on the server.
    """
    child: Child | None = get_child_for_parent(session, parent_id, child_id)
    if child is None:
        raise PolicyChildNotFound("child_not_found")

    if "safety_exception_policy" in payload:
        try:
            SafetyExceptionPolicy.model_validate(payload["safety_exception_policy"])
        except ValidationError as exc:
            raise InvalidPolicyPayload("invalid_safety_exception_policy") from exc
    if "domain_filter_policy" in payload:
        try:
            DomainFilterPolicy.model_validate(payload["domain_filter_policy"])
        except ValidationError as exc:
            raise InvalidPolicyPayload("invalid_domain_filter_policy") from exc
    if "daily_quota" in payload:
        try:
            DailyQuotaPolicy.model_validate(payload["daily_quota"])
        except ValidationError as exc:
            raise InvalidPolicyPayload("invalid_daily_quota") from exc
    if "weekly_schedule" in payload:
        try:
            WeeklySchedule.model_validate(payload["weekly_schedule"])
        except ValidationError as exc:
            raise InvalidPolicyPayload("invalid_weekly_schedule") from exc
    if "application_policy" in payload:
        try:
            ApplicationPolicy.model_validate(payload["application_policy"])
        except ValidationError as exc:
            raise InvalidPolicyPayload("invalid_application_policy") from exc

    if "category_filter" in payload:
        try:
            CategoryFilterPolicy.model_validate(payload["category_filter"])
        except ValidationError as exc:
            raise InvalidPolicyPayload("invalid_category_filter") from exc

    canonical = _canonical_payload(payload)
    latest_version = session.scalar(
        select(func.max(Policy.version)).where(Policy.child_id == child_id)
    )
    next_version = (latest_version or 0) + 1

    issued_at = now or datetime.now(timezone.utc)
    if issued_at.tzinfo is None or issued_at.utcoffset() is None:
        raise ValueError("now must include a timezone")
    issued_at = issued_at.astimezone(timezone.utc)
    if expires_at is not None:
        if expires_at.tzinfo is None or expires_at.utcoffset() is None:
            raise ValueError("expires_at must include a timezone")
        expires_at = expires_at.astimezone(timezone.utc)
        if expires_at <= issued_at:
            raise ValueError("expires_at must be later than issued_at")

    encrypted: EncryptedValue = data_cipher.encrypt_text(canonical, purpose="policies.payload")
    policy = Policy(
        id=new_id(),
        child_id=child.id,
        version=next_version,
        payload_ciphertext=encrypted.ciphertext,
        payload_nonce=encrypted.nonce,
        payload_key_id=encrypted.key_id,
        signature_algorithm=POLICY_SIGNATURE_ALGORITHM,
        signature_key_id=signing_key_id,
        signature=b"",
        issued_at=issued_at,
        expires_at=expires_at,
    )
    policy.signature = sign_policy(
        policy_id=policy.id,
        child_id=policy.child_id,
        version=policy.version,
        issued_at=policy.issued_at,
        expires_at=policy.expires_at,
        payload=json.loads(canonical),
        key_id=policy.signature_key_id,
        private_key=signing_key,
    )
    session.add(policy)
    session.flush()
    return policy


def decode_policy_payload(policy: Policy, *, data_cipher: DataCipher) -> dict[str, Any]:
    """Decrypt a stored snapshot for trusted server-side use."""
    plaintext = data_cipher.decrypt_text(
        EncryptedValue(policy.payload_ciphertext, policy.payload_nonce, policy.payload_key_id),
        purpose="policies.payload",
    )
    try:
        payload = json.loads(plaintext)
    except json.JSONDecodeError as exc:
        raise InvalidPolicyPayload("stored_policy_is_not_json") from exc
    if not isinstance(payload, dict):
        raise InvalidPolicyPayload("stored_policy_is_not_object")
    return payload


def save_daily_quota_version(
    session: Session,
    *,
    parent_id: str,
    child_id: str,
    weekday_minutes: int,
    weekend_minutes: int,
    data_cipher: DataCipher,
    signing_key: Ed25519PrivateKey,
    signing_key_id: str,
    lock_windows_on_quota: bool | None = None,
) -> Policy:
    """Create a signed policy version with updated quota and other fields preserved."""
    if get_child_for_parent(session, parent_id, child_id) is None:
        raise PolicyChildNotFound("child_not_found")
    latest = session.scalar(
        select(Policy)
        .where(Policy.child_id == child_id)
        .order_by(Policy.version.desc())
        .limit(1)
    )
    payload = decode_policy_payload(latest, data_cipher=data_cipher) if latest is not None else {}
    payload["daily_quota"] = DailyQuotaPolicy(
        weekday_minutes=weekday_minutes,
        weekend_minutes=weekend_minutes,
    ).model_dump()
    if lock_windows_on_quota is True:
        payload["lock_windows_on_quota"] = True
    elif lock_windows_on_quota is False:
        payload.pop("lock_windows_on_quota", None)
    return save_policy_version(
        session,
        parent_id=parent_id,
        child_id=child_id,
        payload=payload,
        data_cipher=data_cipher,
        signing_key=signing_key,
        signing_key_id=signing_key_id,
    )


def save_weekly_schedule_version(
    session: Session,
    *,
    parent_id: str,
    child_id: str,
    schedule: WeeklySchedule,
    data_cipher: DataCipher,
    signing_key: Ed25519PrivateKey,
    signing_key_id: str,
) -> Policy:
    """Create a signed schedule revision while preserving every other policy field."""
    if get_child_for_parent(session, parent_id, child_id) is None:
        raise PolicyChildNotFound("child_not_found")
    latest = session.scalar(
        select(Policy)
        .where(Policy.child_id == child_id)
        .order_by(Policy.version.desc())
        .limit(1)
    )
    payload = decode_policy_payload(latest, data_cipher=data_cipher) if latest is not None else {}
    payload["weekly_schedule"] = WeeklySchedule.model_validate(schedule).model_dump()
    return save_policy_version(
        session,
        parent_id=parent_id,
        child_id=child_id,
        payload=payload,
        data_cipher=data_cipher,
        signing_key=signing_key,
        signing_key_id=signing_key_id,
    )


def save_application_policy_version(
    session: Session,
    *,
    parent_id: str,
    child_id: str,
    application_policy: ApplicationPolicy,
    data_cipher: DataCipher,
    signing_key: Ed25519PrivateKey,
    signing_key_id: str,
    catalog_hashes: list[CatalogApplicationHash] | None = None,
) -> Policy:
    """Create a signed application-list revision, preserving other policy fields."""
    if get_child_for_parent(session, parent_id, child_id) is None:
        raise PolicyChildNotFound("child_not_found")
    latest = session.scalar(
        select(Policy)
        .where(Policy.child_id == child_id)
        .order_by(Policy.version.desc())
        .limit(1)
    )
    payload = decode_policy_payload(latest, data_cipher=data_cipher) if latest is not None else {}
    payload["application_policy"] = ApplicationPolicy.model_validate(application_policy).model_dump()
    if catalog_hashes is not None:
        payload[CATALOG_HASHES] = [entry.model_dump(mode="json") for entry in catalog_hashes]
    return save_policy_version(
        session,
        parent_id=parent_id,
        child_id=child_id,
        payload=payload,
        data_cipher=data_cipher,
        signing_key=signing_key,
        signing_key_id=signing_key_id,
    )


def save_domain_filter_policy_version(
    session: Session,
    *,
    parent_id: str,
    child_id: str,
    domain_policy: DomainFilterPolicy,
    data_cipher: DataCipher,
    signing_key: Ed25519PrivateKey,
    signing_key_id: str,
) -> Policy:
    """Create a signed domain-list revision while preserving other policy fields."""
    if get_child_for_parent(session, parent_id, child_id) is None:
        raise PolicyChildNotFound("child_not_found")
    latest = session.scalar(
        select(Policy)
        .where(Policy.child_id == child_id)
        .order_by(Policy.version.desc())
        .limit(1)
    )
    payload = decode_policy_payload(latest, data_cipher=data_cipher) if latest is not None else {}
    payload["domain_filter_policy"] = DomainFilterPolicy.model_validate(domain_policy).model_dump()
    return save_policy_version(
        session,
        parent_id=parent_id,
        child_id=child_id,
        payload=payload,
        data_cipher=data_cipher,
        signing_key=signing_key,
        signing_key_id=signing_key_id,
    )


def default_child_policy() -> dict[str, Any]:
    """Starting policy of a new profile: the approved age 6–11 categories and the 111 child helpline site."""
    return {
        "category_filter": CategoryFilterPolicy().model_dump(),
        "safety_exception_policy": SafetyExceptionPolicy(rescue_service_domains=["tongdai111.vn"]).model_dump(),
    }


def save_protection_version(
    session: Session,
    *,
    parent_id: str,
    child_id: str,
    category_filter: CategoryFilterPolicy | None,
    safety_exceptions: SafetyExceptionPolicy,
    data_cipher: DataCipher,
    signing_key: Ed25519PrivateKey,
    signing_key_id: str,
    review_unknown_domains: bool | None = None,
) -> Policy:
    """Create a signed revision of category rules and protected sites, preserving other policy fields."""
    if get_child_for_parent(session, parent_id, child_id) is None:
        raise PolicyChildNotFound("child_not_found")
    latest = session.scalar(
        select(Policy).where(Policy.child_id == child_id).order_by(Policy.version.desc()).limit(1)
    )
    payload = decode_policy_payload(latest, data_cipher=data_cipher) if latest is not None else {}
    payload.pop("category_filter", None)
    if category_filter is not None:
        payload["category_filter"] = category_filter.model_dump()
    payload["safety_exception_policy"] = safety_exceptions.model_dump()
    if review_unknown_domains is not None:
        payload[REVIEW_UNKNOWN_DOMAINS] = review_unknown_domains
    return save_policy_version(
        session, parent_id=parent_id, child_id=child_id, payload=payload,
        data_cipher=data_cipher, signing_key=signing_key, signing_key_id=signing_key_id,
    )
