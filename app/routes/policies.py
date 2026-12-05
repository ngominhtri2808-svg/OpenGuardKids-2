"""Authenticated, version-aware policy download endpoint."""

from __future__ import annotations

import base64
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import device_token_signing_key_from_environment, policy_signing_key_from_environment
from app.database_dependencies import get_db
from app.models import Device, Policy
from app.schemas.policies import PolicyDownloadResponse, PolicyIntegrityEnvelope
from app.security.data_cipher import CiphertextIntegrityError, DataCipher
from app.security.device_tokens import DeviceTokenError, validate_access_token
from app.security.policy_integrity import PolicyIntegrityError, verify_policy
from app.services.policies import decode_policy_payload


router = APIRouter(tags=["agent policy"])
_bearer = HTTPBearer(auto_error=False)


@router.get("/policy", response_model=PolicyDownloadResponse, responses={304: {"description": "Policy unchanged"}})
def download_policy(
    known_version: int | None = Query(default=None, ge=0),
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> PolicyDownloadResponse | Response:
    """Return the newest valid signed policy scoped to the authenticated device."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="device_authentication_required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        device_token_key = device_token_signing_key_from_environment()
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="policy_security_configuration_unavailable") from exc

    try:
        device_id = validate_access_token(db, credentials.credentials, device_token_key)
    except DeviceTokenError as exc:
        raise HTTPException(
            status_code=401,
            detail="invalid_device_token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    device = db.get(Device, device_id)
    if device is None or device.revoked_at is not None:
        raise HTTPException(status_code=401, detail="device_unavailable")

    policy = db.scalar(
        select(Policy)
        .where(Policy.child_id == device.child_id)
        .order_by(Policy.version.desc())
        .limit(1)
    )
    if policy is None:
        raise HTTPException(status_code=404, detail="no_policy")

    try:
        data_cipher = DataCipher.from_environment()
        policy_signing_key, configured_key_id = policy_signing_key_from_environment()
        payload = decode_policy_payload(policy, data_cipher=data_cipher)
        verify_policy(
            algorithm=policy.signature_algorithm,
            key_id=policy.signature_key_id,
            signature=policy.signature,
            policy_id=policy.id,
            child_id=policy.child_id,
            version=policy.version,
            issued_at=policy.issued_at,
            expires_at=policy.expires_at,
            payload=payload,
            trusted_public_keys={configured_key_id: policy_signing_key.public_key()},
        )
    except (RuntimeError, ValueError, CiphertextIntegrityError, PolicyIntegrityError) as exc:
        # Never send unsigned, corrupt, or unverifiable policy data to an agent.
        raise HTTPException(status_code=503, detail="policy_unavailable") from exc

    now = datetime.now(timezone.utc)
    expires_at = policy.expires_at
    if expires_at is not None:
        if expires_at.tzinfo is None or expires_at.utcoffset() is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at.astimezone(timezone.utc) <= now:
            raise HTTPException(status_code=404, detail="no_valid_policy")

    if known_version is not None and known_version > policy.version:
        raise HTTPException(status_code=409, detail="client_policy_version_ahead")
    if known_version == policy.version:
        return Response(status_code=304, headers={"Cache-Control": "no-store"})

    return PolicyDownloadResponse(
        policy_id=policy.id,
        child_id=policy.child_id,
        device_id=device.id,
        policy_version=policy.version,
        issued_at=policy.issued_at.replace(tzinfo=timezone.utc)
        if policy.issued_at.tzinfo is None
        else policy.issued_at.astimezone(timezone.utc),
        expires_at=expires_at,
        payload=payload,
        integrity=PolicyIntegrityEnvelope(
            key_id=policy.signature_key_id,
            algorithm=policy.signature_algorithm,
            signature=base64.b64encode(policy.signature).decode("ascii"),
        ),
    )
