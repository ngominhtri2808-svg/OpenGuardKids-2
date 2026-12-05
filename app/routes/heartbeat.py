"""Authenticated agent heartbeat endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import device_token_signing_key_from_environment
from app.database_dependencies import get_db
from app.schemas.heartbeat import HeartbeatRequest, HeartbeatResponse
from app.security.device_tokens import DeviceTokenError, validate_access_token
from app.services.heartbeats import HeartbeatDeviceUnavailable, receive_heartbeat


router = APIRouter(tags=["agent heartbeat"])
_bearer = HTTPBearer(auto_error=False)


@router.post("/heartbeat", response_model=HeartbeatResponse)
def post_heartbeat(
    payload: HeartbeatRequest,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> HeartbeatResponse:
    """Accept one heartbeat and return the current policy version/commands."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="device_authentication_required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        signing_key = device_token_signing_key_from_environment()
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="heartbeat_security_configuration_unavailable",
        ) from exc

    try:
        device_id = validate_access_token(db, credentials.credentials, signing_key)
    except DeviceTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid_device_token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    try:
        response = receive_heartbeat(db, device_id=device_id, payload=payload)
        db.commit()
    except HeartbeatDeviceUnavailable as exc:
        db.rollback()
        raise HTTPException(status_code=401, detail="device_unavailable") from exc
    except Exception:
        db.rollback()
        raise
    return response
