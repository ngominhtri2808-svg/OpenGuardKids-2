"""Device enrollment endpoint; possession of a valid one-time code authorizes it."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import device_token_signing_key_from_environment
from app.database_dependencies import get_db
from app.schemas.enrollment import AgentEnrollmentRequest, AgentEnrollmentResponse
from app.security.data_cipher import DataCipher
from app.services.enrollment import (
    InvalidPairingCodeFormat,
    PairingCodeConsumed,
    PairingCodeExpired,
    PairingCodeNotFound,
    PairingConsentEvidenceMissing,
    enroll_device,
)

router = APIRouter(tags=["enrollment"])


@router.post("/enroll", status_code=status.HTTP_201_CREATED, response_model=AgentEnrollmentResponse)
def enroll_agent(
    payload: AgentEnrollmentRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> AgentEnrollmentResponse:
    """Enroll one Windows agent and return device credentials once."""
    try:
        signing_key = device_token_signing_key_from_environment()
        data_cipher = DataCipher.from_environment()
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="enrollment_security_configuration_unavailable",
        ) from exc

    try:
        enrolled = enroll_device(
            db,
            pairing_code=payload.code,
            fingerprint=payload.device_fingerprint.model_dump(),
            signing_key=signing_key,
            data_cipher=data_cipher,
            client_ip=request.client.host if request.client else "unknown",
        )
        db.commit()
    except InvalidPairingCodeFormat as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail="invalid_pairing_code_format") from exc
    except PairingCodeNotFound as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail="pairing_code_not_found") from exc
    except PairingCodeExpired as exc:
        db.rollback()
        raise HTTPException(status_code=410, detail="pairing_code_expired") from exc
    except PairingCodeConsumed as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="pairing_code_consumed") from exc
    except PairingConsentEvidenceMissing as exc:
        db.rollback()
        raise HTTPException(status_code=410, detail="pairing_code_unavailable") from exc
    except Exception:
        db.rollback()
        raise

    return AgentEnrollmentResponse(
        device_id=enrolled.device.id,
        child_id=enrolled.device.child_id,
        device_secret=enrolled.device_secret,
        access_token=enrolled.tokens.access_token,
        refresh_token=enrolled.tokens.refresh_token,
        access_expires_at=enrolled.tokens.access_expires_at,
        refresh_expires_at=enrolled.tokens.refresh_expires_at,
    )
