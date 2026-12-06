"""Authenticated idempotent batch ingestion for agent usage events."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database_dependencies import get_db
from app.schemas.event_batches import EventBatchRequest, EventBatchResponse
from app.security.data_cipher import DataCipher
from app.security.device_tokens import DeviceTokenError, validate_access_token
from app.config import device_token_signing_key_from_environment
from app.models import Device
from app.services.retention import retention_cutoff
from app.services.event_batches import (
    EventBatchScopeError,
    IdempotencyKeyError,
    ingest_event_batch,
)


router = APIRouter(tags=["agent events"])
_bearer = HTTPBearer(auto_error=False)


@router.post("/events", response_model=EventBatchResponse, status_code=status.HTTP_202_ACCEPTED)
def post_event_batch(
    payload: EventBatchRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> EventBatchResponse:
    """Persist one device-owned batch once; exact retries are acknowledged as duplicates."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="device_authentication_required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if idempotency_key is None:
        raise HTTPException(status_code=400, detail="idempotency_key_required")
    if any(event.ts < retention_cutoff() for event in payload.events):
        raise HTTPException(status_code=422, detail="event_exceeds_90_day_retention")

    try:
        token_key = device_token_signing_key_from_environment()
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="event_security_configuration_unavailable") from exc
    try:
        device_id = validate_access_token(db, credentials.credentials, token_key)
    except DeviceTokenError as exc:
        raise HTTPException(
            status_code=401,
            detail="invalid_device_token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    device = db.get(Device, device_id)
    if device is None or device.revoked_at is not None:
        raise HTTPException(status_code=401, detail="device_unavailable")
    try:
        data_cipher = DataCipher.from_environment()
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="event_encryption_configuration_unavailable") from exc

    try:
        result = ingest_event_batch(
            db,
            payload.events,
            device_id=device.id,
            child_id=device.child_id,
            idempotency_key=idempotency_key,
            encode_subject=data_cipher.encode_usage_subject,
        )
        db.commit()
    except IdempotencyKeyError as exc:
        db.rollback()
        status_code = 400 if str(exc) == "invalid_idempotency_key" else 409
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc
    except EventBatchScopeError as exc:
        db.rollback()
        raise HTTPException(status_code=403, detail="event_device_or_child_mismatch") from exc
    except Exception:
        db.rollback()
        raise

    return result.response()
