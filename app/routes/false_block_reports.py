"""Device-authenticated false-block review requests."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import device_token_signing_key_from_environment
from app.database_dependencies import get_db
from app.models import Device, FalseBlockReport
from app.schemas.false_block_reports import FalseBlockReportRequest, FalseBlockReportResponse
from app.security.data_cipher import DataCipher
from app.security.device_tokens import DeviceTokenError, validate_access_token
from app.services.child_voice import save_note


router = APIRouter(tags=["false-block reports"])
_bearer = HTTPBearer(auto_error=False)


@router.post("/reports/false-block", response_model=FalseBlockReportResponse, status_code=202)
def create_false_block_report(
    payload: FalseBlockReportRequest,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> FalseBlockReportResponse:
    """Store only a canonical domain, scoped to the authenticated device's child."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="device_authentication_required")
    try:
        signing_key = device_token_signing_key_from_environment()
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="device_security_configuration_unavailable") from exc
    try:
        device_id = validate_access_token(db, credentials.credentials, signing_key)
    except DeviceTokenError as exc:
        raise HTTPException(status_code=401, detail="invalid_device_token") from exc

    device = db.get(Device, device_id)
    if device is None or device.revoked_at is not None:
        raise HTTPException(status_code=401, detail="device_unavailable")
    try:
        cipher = DataCipher.from_environment()
        encrypted = cipher.encrypt_text(
            payload.domain,
            purpose="false_block_reports.domain",
        )
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="report_encryption_unavailable") from exc

    report = FalseBlockReport(
        child_id=device.child_id,
        device_id=device.id,
        domain_ciphertext=encrypted.ciphertext,
        domain_nonce=encrypted.nonce,
        domain_key_id=encrypted.key_id,
    )
    db.add(report)
    db.flush()
    save_note(db, cipher, child_id=device.child_id, kind="false_block", ref_id=report.id, author="child",
              text=payload.note)
    db.commit()
    db.refresh(report)
    return FalseBlockReportResponse(report_id=report.id, status=report.status, created_at=report.created_at)
