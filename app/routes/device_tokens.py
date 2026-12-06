"""Device credential refresh endpoint for connected agents."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import device_token_signing_key_from_environment
from app.database_dependencies import get_db
from app.schemas.device_tokens import DeviceRefreshRequest, DeviceRefreshResponse
from app.security.device_tokens import DeviceTokenError, refresh_device_tokens


router = APIRouter(tags=["device credentials"])


@router.post("/device/refresh", response_model=DeviceRefreshResponse)
def refresh_device_credentials(
    payload: DeviceRefreshRequest,
    db: Session = Depends(get_db),
) -> DeviceRefreshResponse:
    """Rotate one device refresh token and return fresh credentials once."""
    try:
        signing_key = device_token_signing_key_from_environment()
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="device_security_configuration_unavailable") from exc
    try:
        tokens = refresh_device_tokens(db, payload.refresh_token, signing_key)
        db.commit()
    except DeviceTokenError as exc:
        db.rollback()
        raise HTTPException(status_code=401, detail="device_refresh_rejected") from exc
    except Exception:
        db.rollback()
        raise
    return DeviceRefreshResponse(
        device_id=tokens.device_id,
        access_token=tokens.access_token,
        refresh_token=tokens.refresh_token,
        access_expires_at=tokens.access_expires_at,
        refresh_expires_at=tokens.refresh_expires_at,
    )
