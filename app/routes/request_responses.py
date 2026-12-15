"""Authenticated delivery and acknowledgement of parent decisions to devices."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import device_token_signing_key_from_environment
from app.database_dependencies import get_db
from app.models import Child, ChildOpinion, Device, FalseBlockReport, RequestDecision
from app.schemas.request_decisions import DeviceRequestResponse, DeviceRequestResponses
from app.security.data_cipher import CiphertextIntegrityError, DataCipher, EncryptedValue
from app.security.device_tokens import DeviceTokenError, validate_access_token
from app.services.child_voice import opinion_reply, request_notes, with_parent_note
from app.services.parent_profile import child_recipient


router = APIRouter(tags=["request responses"])
_bearer = HTTPBearer(auto_error=False)


def _authenticated_device(
    credentials: HTTPAuthorizationCredentials | None,
    db: Session,
) -> Device:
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
    return device


def _decision_message(
    decision: RequestDecision,
    *,
    domain: str | None = None,
    recipient: str = "Bố mẹ",
) -> str:
    if decision.request_type == "extra_time":
        if decision.decision == "approved":
            return f"{recipient} đã đồng ý cho em thêm 15 phút. Máy sẽ cập nhật giờ sớm."
        return f"{recipient} chưa đồng ý cho em thêm 15 phút."
    if domain is None:
        raise HTTPException(status_code=503, detail="request_response_data_unavailable")
    if decision.decision == "approved":
        return f"{recipient} đã cho phép trang web {domain}. Em thử mở lại sau khoảng một phút nhé."
    return f"{recipient} chưa đồng ý mở trang web {domain}."


@router.get("/requests/responses", response_model=DeviceRequestResponses)
def get_device_request_responses(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> DeviceRequestResponses:
    """Return unacknowledged parent decisions scoped to the authenticated device."""
    device = _authenticated_device(credentials, db)
    child = db.get(Child, device.child_id)
    recipient = child_recipient(db, child.parent_id) if child else "Bố mẹ"
    decisions = db.scalars(
        select(RequestDecision)
        .where(
            RequestDecision.device_id == device.id,
            RequestDecision.child_id == device.child_id,
            RequestDecision.child_acknowledged_at.is_(None),
        )
        .order_by(RequestDecision.created_at, RequestDecision.id)
        .limit(50)
    ).all()
    opinions = db.scalars(
        select(ChildOpinion)
        .where(
            ChildOpinion.device_id == device.id,
            ChildOpinion.child_id == device.child_id,
            ChildOpinion.status == "replied",
            ChildOpinion.child_acknowledged_at.is_(None),
        )
        .order_by(ChildOpinion.replied_at, ChildOpinion.id)
        .limit(20)
    ).all()
    if not decisions and not opinions:
        return DeviceRequestResponses(responses=[], recipient=recipient)
    try:
        cipher = DataCipher.from_environment()
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="request_response_encryption_unavailable") from exc
    responses: list[DeviceRequestResponse] = []
    for decision in decisions:
        domain = None
        if decision.request_type == "false_block":
            report = db.get(FalseBlockReport, decision.false_block_report_id)
            if report is None or report.device_id != device.id or report.child_id != device.child_id:
                raise HTTPException(status_code=503, detail="request_response_data_unavailable")
            try:
                domain = cipher.decrypt_text(
                    EncryptedValue(report.domain_ciphertext, report.domain_nonce, report.domain_key_id),
                    purpose="false_block_reports.domain",
                )
            except CiphertextIntegrityError as exc:
                raise HTTPException(status_code=503, detail="request_response_integrity_failed") from exc
        ref = str(decision.unlock_request_event_id or decision.false_block_report_id)
        try:
            note = request_notes(db, cipher, device.child_id, decision.request_type, [ref])[ref]["parent_note"]
        except CiphertextIntegrityError as exc:
            raise HTTPException(status_code=503, detail="request_response_integrity_failed") from exc
        responses.append(
            DeviceRequestResponse(
                decision_id=decision.id,
                request_type=decision.request_type,
                decision=decision.decision,
                message=with_parent_note(
                    _decision_message(decision, domain=domain, recipient=recipient), note, recipient,
                    rejected=decision.decision == "rejected",
                ),
                created_at=decision.created_at,
            )
        )
    for opinion in opinions:
        try:
            reply = opinion_reply(opinion, cipher)
        except CiphertextIntegrityError as exc:
            raise HTTPException(status_code=503, detail="request_response_integrity_failed") from exc
        responses.append(DeviceRequestResponse(
            decision_id=opinion.id, request_type="opinion", decision="replied",
            message=f"{recipient} trả lời ý kiến của em: “{reply}”", created_at=opinion.replied_at,
        ))
    return DeviceRequestResponses(responses=responses, recipient=recipient)


@router.post("/requests/responses/{decision_id}/ack", status_code=204)
def acknowledge_device_request_response(
    decision_id: str,
    authorization: str | None = Header(default=None, alias="Authorization"),
    db: Session = Depends(get_db),
) -> Response:
    """Mark a decision as shown by the device; an exact repeat is harmless."""
    if not authorization:
        raise HTTPException(status_code=401, detail="device_authentication_required")
    scheme, separator, token = authorization.partition(" ")
    credentials = (
        HTTPAuthorizationCredentials(scheme=scheme, credentials=token.strip())
        if separator and scheme.lower() == "bearer" and token.strip()
        else None
    )
    device = _authenticated_device(credentials, db)
    decision = db.scalar(
        select(RequestDecision).where(
            RequestDecision.id == decision_id,
            RequestDecision.device_id == device.id,
            RequestDecision.child_id == device.child_id,
        )
    ) or db.scalar(
        select(ChildOpinion).where(
            ChildOpinion.id == decision_id,
            ChildOpinion.device_id == device.id,
            ChildOpinion.child_id == device.child_id,
            ChildOpinion.status == "replied",
        )
    )
    if decision is None:
        raise HTTPException(status_code=404, detail="request_response_not_found")
    if decision.child_acknowledged_at is None:
        decision.child_acknowledged_at = datetime.now(timezone.utc)
        db.commit()
    return Response(status_code=204)
