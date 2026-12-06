"""Authenticated parent dashboard and policy editing routes."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from ipaddress import ip_address
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError
from sqlalchemy import desc, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import policy_signing_key_from_environment
from app.database_dependencies import get_db
from app.models import AuthSession, ChildDeletionDevice, ChildDeletionRequest, Command, Device, FalseBlockReport, Policy, RequestDecision, UsageEvent
from app.repositories import get_child_for_parent, list_children_for_parent, list_devices_for_parent
from app.schemas.request_decisions import RequestDecisionResponse
from app.schemas.parent_policies import (
    ApplicationPolicyWriteResponse,
    DailyQuotaWriteRequest,
    DailyQuotaWriteResponse,
    DomainFilterPolicyWriteResponse,
    DomainPreviewResponse,
    ParentChildSummary,
    WeeklyScheduleWriteResponse,
)
from app.schemas.applications import ApplicationPolicy
from app.schemas.domains import DomainFilterPolicy
from app.schemas.quota import DailyQuotaPolicy
from app.schemas.schedule import WeeklySchedule
from app.schemas.safety import SafetyExceptionPolicy
from app.dns_filter import DnsQueryError, decide_domain
from app.security.csrf import require_csrf
from app.security.data_cipher import CiphertextIntegrityError, DataCipher, EncryptedValue
from app.security.sessions import (
    SESSION_COOKIE_NAME,
    get_active_session,
    issue_csrf_token,
)
from app.services.policies import (
    InvalidPolicyPayload,
    PolicyChildNotFound,
    decode_policy_payload,
    save_daily_quota_version,
    save_weekly_schedule_version,
    save_application_policy_version,
    save_domain_filter_policy_version,
)
from app.services.audit_log import latest_policy_snapshot, record_change


router = APIRouter(tags=["parent dashboard and policies"])
_require_parent_csrf = require_csrf(get_db)
_templates = Jinja2Templates(directory=str(Path(__file__).resolve().parents[2] / "templates"))


def _require_parent_transport(request: Request) -> None:
    if request.url.scheme == "https":
        return
    peer = request.client.host if request.client else ""
    try:
        loopback = ip_address(peer).is_loopback
    except ValueError:
        loopback = False
    if not loopback:
        raise HTTPException(status_code=400, detail="https_required_for_parent_dashboard")


def _require_same_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if not origin:
        raise HTTPException(status_code=403, detail="origin_required")
    origin_parts = urlsplit(origin)
    base_parts = urlsplit(str(request.base_url))
    if origin_parts.scheme != base_parts.scheme or origin_parts.netloc.lower() != base_parts.netloc.lower():
        raise HTTPException(status_code=403, detail="cross_origin_request_rejected")


def _parent_session(request: Request, db: Session) -> AuthSession | None:
    token = request.cookies.get(SESSION_COOKIE_NAME, "")
    return get_active_session(db, token)


@router.get("/parent/dashboard", response_class=HTMLResponse, include_in_schema=False)
def parent_dashboard(request: Request, db: Session = Depends(get_db)) -> Response:
    _require_parent_transport(request)
    auth_session = _parent_session(request, db)
    if auth_session is None:
        return RedirectResponse("/auth/login", status_code=status.HTTP_303_SEE_OTHER)
    try:
        cipher = DataCipher.from_environment()
        children = []
        for child in list_children_for_parent(db, auth_session.parent_id):
            name = cipher.decrypt_text(
                EncryptedValue(
                    child.display_name_ciphertext,
                    child.display_name_nonce,
                    child.display_name_key_id,
                ),
                purpose="children.display_name",
            )
            devices = list_devices_for_parent(db, auth_session.parent_id, child_id=child.id)
            children.append({"id": child.id, "name": name, "device_count": len(devices)})
        pending_deletions = []
        for deletion in db.scalars(
            select(ChildDeletionRequest).where(
                ChildDeletionRequest.parent_id == auth_session.parent_id,
                ChildDeletionRequest.completed_at.is_(None),
            )
        ):
            waiting = db.scalar(
                select(func.count()).select_from(ChildDeletionDevice).where(
                    ChildDeletionDevice.deletion_id == deletion.id,
                    ChildDeletionDevice.acknowledged_at.is_(None),
                )
            ) or 0
            pending_deletions.append({"pending_devices": int(waiting)})
    except (RuntimeError, ValueError, CiphertextIntegrityError) as exc:
        raise HTTPException(status_code=503, detail="parent_dashboard_unavailable") from exc
    response = _templates.TemplateResponse(
        request=request,
        name="parent_dashboard_real.html",
        context={"children": children, "pending_deletions": pending_deletions, "csrf_token": issue_csrf_token(db, auth_session)},
    )
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return response


@router.get("/parent/children", response_model=list[ParentChildSummary])
def list_parent_children(request: Request, db: Session = Depends(get_db)) -> list[ParentChildSummary]:
    _require_parent_transport(request)
    auth_session = _parent_session(request, db)
    if auth_session is None:
        raise HTTPException(status_code=401, detail="authentication_required")
    try:
        cipher = DataCipher.from_environment()
        result = []
        for child in list_children_for_parent(db, auth_session.parent_id):
            name = cipher.decrypt_text(
                EncryptedValue(
                    child.display_name_ciphertext,
                    child.display_name_nonce,
                    child.display_name_key_id,
                ),
                purpose="children.display_name",
            )
            result.append(
                ParentChildSummary(
                    child_id=child.id,
                    display_name=name,
                    device_count=len(list_devices_for_parent(db, auth_session.parent_id, child_id=child.id)),
                )
            )
        return result
    except (RuntimeError, ValueError, CiphertextIntegrityError) as exc:
        raise HTTPException(status_code=503, detail="parent_children_unavailable") from exc


@router.get(
    "/parent/children/{child_id}/quota",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def get_child_quota_page(
    child_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> Response:
    _require_parent_transport(request)
    auth_session = _parent_session(request, db)
    if auth_session is None:
        return RedirectResponse("/auth/login", status_code=status.HTTP_303_SEE_OTHER)
    child = get_child_for_parent(db, auth_session.parent_id, child_id)
    if child is None:
        raise HTTPException(status_code=404, detail="child_not_found")
    try:
        cipher = DataCipher.from_environment()
        child_name = cipher.decrypt_text(
            EncryptedValue(
                child.display_name_ciphertext,
                child.display_name_nonce,
                child.display_name_key_id,
            ),
            purpose="children.display_name",
        )
        policy = db.scalar(
            select(Policy).where(Policy.child_id == child_id).order_by(Policy.version.desc()).limit(1)
        )
        quota = {"weekday_minutes": 180, "weekend_minutes": 240}
        if policy is not None:
            payload = decode_policy_payload(policy, data_cipher=cipher)
            if "daily_quota" in payload:
                quota = DailyQuotaPolicy.model_validate(payload["daily_quota"]).model_dump()
    except (RuntimeError, ValueError, CiphertextIntegrityError, InvalidPolicyPayload, ValidationError) as exc:
        raise HTTPException(status_code=503, detail="quota_policy_unavailable") from exc
    csrf_token = issue_csrf_token(db, auth_session)
    db.commit()
    response = _templates.TemplateResponse(
        request=request,
        name="parent_quota.html",
        context={"child_id": child_id, "child_name": child_name, "quota": quota, "csrf_token": csrf_token},
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@router.put(
    "/parent/children/{child_id}/quota",
    response_model=DailyQuotaWriteResponse,
)
def put_child_quota(
    child_id: str,
    payload: DailyQuotaWriteRequest,
    request: Request,
    auth_session: AuthSession = Depends(_require_parent_csrf),
    db: Session = Depends(get_db),
) -> DailyQuotaWriteResponse:
    _require_parent_transport(request)
    _require_same_origin(request)
    if get_child_for_parent(db, auth_session.parent_id, child_id) is None:
        raise HTTPException(status_code=404, detail="child_not_found")
    try:
        cipher = DataCipher.from_environment()
        signing_key, signing_key_id = policy_signing_key_from_environment()
        before_value, before_version = latest_policy_snapshot(db, child_id, "quota", cipher)
        policy = save_daily_quota_version(
            db,
            parent_id=auth_session.parent_id,
            child_id=child_id,
            weekday_minutes=payload.weekday_minutes,
            weekend_minutes=payload.weekend_minutes,
            data_cipher=cipher,
            signing_key=signing_key,
            signing_key_id=signing_key_id,
        )
        record_change(
            db,
            cipher=cipher,
            request=request,
            parent_id=auth_session.parent_id,
            action="policy.quota.update",
            object_type="child_policy",
            object_id=child_id,
            before={"value": before_value, "policy_version": before_version},
            after={"value": payload.model_dump(mode="json"), "policy_version": policy.version},
        )
        db.commit()
    except PolicyChildNotFound as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail="child_not_found") from exc
    except (RuntimeError, ValueError, CiphertextIntegrityError, InvalidPolicyPayload, ValidationError) as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail="quota_policy_save_unavailable") from exc
    except Exception:
        db.rollback()
        raise
    return DailyQuotaWriteResponse(
        policy_id=policy.id,
        policy_version=policy.version,
        issued_at=policy.issued_at,
    )


@router.get(
    "/parent/children/{child_id}/schedule",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def get_child_schedule_page(
    child_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> Response:
    _require_parent_transport(request)
    auth_session = _parent_session(request, db)
    if auth_session is None:
        return RedirectResponse("/auth/login", status_code=status.HTTP_303_SEE_OTHER)
    child = get_child_for_parent(db, auth_session.parent_id, child_id)
    if child is None:
        raise HTTPException(status_code=404, detail="child_not_found")
    try:
        cipher = DataCipher.from_environment()
        child_name = cipher.decrypt_text(
            EncryptedValue(
                child.display_name_ciphertext,
                child.display_name_nonce,
                child.display_name_key_id,
            ),
            purpose="children.display_name",
        )
        policy = db.scalar(
            select(Policy).where(Policy.child_id == child_id).order_by(Policy.version.desc()).limit(1)
        )
        schedule_days = [[True] * 48 for _ in range(7)]
        policy_version = None
        if policy is not None:
            payload = decode_policy_payload(policy, data_cipher=cipher)
            policy_version = policy.version
            if "weekly_schedule" in payload:
                schedule_days = WeeklySchedule.model_validate(payload["weekly_schedule"]).days
    except (RuntimeError, ValueError, CiphertextIntegrityError, InvalidPolicyPayload, ValidationError) as exc:
        raise HTTPException(status_code=503, detail="weekly_schedule_unavailable") from exc

    csrf_token = issue_csrf_token(db, auth_session)
    db.commit()
    day_names = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ nhật"]
    time_slots = [
        {"index": index, "label": f"{index // 2:02d}:00" if index % 2 == 0 else ""}
        for index in range(48)
    ]
    response = _templates.TemplateResponse(
        request=request,
        name="parent_schedule.html",
        context={
            "child_id": child_id,
            "child_name": child_name,
            "csrf_token": csrf_token,
            "schedule_days": schedule_days,
            "day_names": day_names,
            "time_slots": time_slots,
            "policy_version": policy_version,
        },
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@router.put(
    "/parent/children/{child_id}/schedule",
    response_model=WeeklyScheduleWriteResponse,
)
def put_child_schedule(
    child_id: str,
    payload: WeeklySchedule,
    request: Request,
    auth_session: AuthSession = Depends(_require_parent_csrf),
    db: Session = Depends(get_db),
) -> WeeklyScheduleWriteResponse:
    _require_parent_transport(request)
    _require_same_origin(request)
    if get_child_for_parent(db, auth_session.parent_id, child_id) is None:
        raise HTTPException(status_code=404, detail="child_not_found")
    try:
        cipher = DataCipher.from_environment()
        signing_key, signing_key_id = policy_signing_key_from_environment()
        before_value, before_version = latest_policy_snapshot(db, child_id, "schedule", cipher)
        policy = save_weekly_schedule_version(
            db,
            parent_id=auth_session.parent_id,
            child_id=child_id,
            schedule=payload,
            data_cipher=cipher,
            signing_key=signing_key,
            signing_key_id=signing_key_id,
        )
        record_change(
            db,
            cipher=cipher,
            request=request,
            parent_id=auth_session.parent_id,
            action="policy.weekly_schedule.update",
            object_type="child_policy",
            object_id=child_id,
            before={"value": before_value, "policy_version": before_version},
            after={"value": payload.model_dump(mode="json"), "policy_version": policy.version},
        )
        db.commit()
    except PolicyChildNotFound as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail="child_not_found") from exc
    except (RuntimeError, ValueError, CiphertextIntegrityError, InvalidPolicyPayload, ValidationError) as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail="weekly_schedule_save_unavailable") from exc
    except Exception:
        db.rollback()
        raise
    return WeeklyScheduleWriteResponse(
        policy_id=policy.id,
        policy_version=policy.version,
        issued_at=policy.issued_at,
    )


@router.get(
    "/parent/children/{child_id}/applications",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def get_child_applications_page(
    child_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> Response:
    _require_parent_transport(request)
    auth_session = _parent_session(request, db)
    if auth_session is None:
        return RedirectResponse("/auth/login", status_code=status.HTTP_303_SEE_OTHER)
    child = get_child_for_parent(db, auth_session.parent_id, child_id)
    if child is None:
        raise HTTPException(status_code=404, detail="child_not_found")
    try:
        cipher = DataCipher.from_environment()
        child_name = cipher.decrypt_text(
            EncryptedValue(child.display_name_ciphertext, child.display_name_nonce, child.display_name_key_id),
            purpose="children.display_name",
        )
        policy = db.scalar(
            select(Policy).where(Policy.child_id == child_id).order_by(Policy.version.desc()).limit(1)
        )
        application_policy = ApplicationPolicy()
        policy_version = None
        if policy is not None:
            decoded = decode_policy_payload(policy, data_cipher=cipher)
            policy_version = policy.version
            if "application_policy" in decoded:
                application_policy = ApplicationPolicy.model_validate(decoded["application_policy"])
    except (RuntimeError, ValueError, CiphertextIntegrityError, InvalidPolicyPayload, ValidationError) as exc:
        raise HTTPException(status_code=503, detail="application_policy_unavailable") from exc

    csrf_token = issue_csrf_token(db, auth_session)
    db.commit()
    response = _templates.TemplateResponse(
        request=request,
        name="parent_applications.html",
        context={
            "child_id": child_id,
            "child_name": child_name,
            "csrf_token": csrf_token,
            "rules": application_policy.rules,
            "study_limit_minutes": application_policy.study_limit_minutes,
            "games_limit_minutes": application_policy.games_limit_minutes,
            "policy_version": policy_version,
        },
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@router.put(
    "/parent/children/{child_id}/applications",
    response_model=ApplicationPolicyWriteResponse,
)
def put_child_applications(
    child_id: str,
    payload: ApplicationPolicy,
    request: Request,
    auth_session: AuthSession = Depends(_require_parent_csrf),
    db: Session = Depends(get_db),
) -> ApplicationPolicyWriteResponse:
    _require_parent_transport(request)
    _require_same_origin(request)
    if get_child_for_parent(db, auth_session.parent_id, child_id) is None:
        raise HTTPException(status_code=404, detail="child_not_found")
    try:
        cipher = DataCipher.from_environment()
        signing_key, signing_key_id = policy_signing_key_from_environment()
        before_value, before_version = latest_policy_snapshot(db, child_id, "applications", cipher)
        policy = save_application_policy_version(
            db,
            parent_id=auth_session.parent_id,
            child_id=child_id,
            application_policy=payload,
            data_cipher=cipher,
            signing_key=signing_key,
            signing_key_id=signing_key_id,
        )
        record_change(
            db,
            cipher=cipher,
            request=request,
            parent_id=auth_session.parent_id,
            action="policy.applications.update",
            object_type="child_policy",
            object_id=child_id,
            before={"value": before_value, "policy_version": before_version},
            after={"value": payload.model_dump(mode="json"), "policy_version": policy.version},
        )
        db.commit()
    except PolicyChildNotFound as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail="child_not_found") from exc
    except (RuntimeError, ValueError, CiphertextIntegrityError, InvalidPolicyPayload, ValidationError) as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail="application_policy_save_unavailable") from exc
    except Exception:
        db.rollback()
        raise
    return ApplicationPolicyWriteResponse(
        policy_id=policy.id,
        policy_version=policy.version,
        issued_at=policy.issued_at,
    )


@router.get(
    "/parent/children/{child_id}/domains",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def get_child_domains_page(
    child_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> Response:
    _require_parent_transport(request)
    auth_session = _parent_session(request, db)
    if auth_session is None:
        return RedirectResponse("/auth/login", status_code=status.HTTP_303_SEE_OTHER)
    child = get_child_for_parent(db, auth_session.parent_id, child_id)
    if child is None:
        raise HTTPException(status_code=404, detail="child_not_found")
    try:
        cipher = DataCipher.from_environment()
        child_name = cipher.decrypt_text(
            EncryptedValue(child.display_name_ciphertext, child.display_name_nonce, child.display_name_key_id),
            purpose="children.display_name",
        )
        policy = db.scalar(
            select(Policy).where(Policy.child_id == child_id).order_by(Policy.version.desc()).limit(1)
        )
        domain_policy = DomainFilterPolicy()
        policy_version = None
        if policy is not None:
            decoded = decode_policy_payload(policy, data_cipher=cipher)
            policy_version = policy.version
            if "domain_filter_policy" in decoded:
                domain_policy = DomainFilterPolicy.model_validate(decoded["domain_filter_policy"])
    except (RuntimeError, ValueError, CiphertextIntegrityError, InvalidPolicyPayload, ValidationError) as exc:
        raise HTTPException(status_code=503, detail="domain_policy_unavailable") from exc
    csrf_token = issue_csrf_token(db, auth_session)
    db.commit()
    response = _templates.TemplateResponse(
        request=request,
        name="parent_domains.html",
        context={
            "child_id": child_id,
            "child_name": child_name,
            "csrf_token": csrf_token,
            "blocked_domains": domain_policy.blocked_domains,
            "allowed_domains": domain_policy.allowed_domains,
            "policy_version": policy_version,
        },
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@router.put(
    "/parent/children/{child_id}/domains",
    response_model=DomainFilterPolicyWriteResponse,
)
def put_child_domains(
    child_id: str,
    payload: DomainFilterPolicy,
    request: Request,
    auth_session: AuthSession = Depends(_require_parent_csrf),
    db: Session = Depends(get_db),
) -> DomainFilterPolicyWriteResponse:
    _require_parent_transport(request)
    _require_same_origin(request)
    if get_child_for_parent(db, auth_session.parent_id, child_id) is None:
        raise HTTPException(status_code=404, detail="child_not_found")
    try:
        cipher = DataCipher.from_environment()
        signing_key, signing_key_id = policy_signing_key_from_environment()
        before_value, before_version = latest_policy_snapshot(db, child_id, "domains", cipher)
        policy = save_domain_filter_policy_version(
            db,
            parent_id=auth_session.parent_id,
            child_id=child_id,
            domain_policy=payload,
            data_cipher=cipher,
            signing_key=signing_key,
            signing_key_id=signing_key_id,
        )
        record_change(
            db,
            cipher=cipher,
            request=request,
            parent_id=auth_session.parent_id,
            action="policy.domains.update",
            object_type="child_policy",
            object_id=child_id,
            before={"value": before_value, "policy_version": before_version},
            after={"value": payload.model_dump(mode="json"), "policy_version": policy.version},
        )
        db.commit()
    except PolicyChildNotFound as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail="child_not_found") from exc
    except (RuntimeError, ValueError, CiphertextIntegrityError, InvalidPolicyPayload, ValidationError) as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail="domain_policy_save_unavailable") from exc
    except Exception:
        db.rollback()
        raise
    return DomainFilterPolicyWriteResponse(
        policy_id=policy.id,
        policy_version=policy.version,
        issued_at=policy.issued_at,
    )


@router.get(
    "/parent/children/{child_id}/domains/preview",
    response_model=DomainPreviewResponse,
)
def preview_child_domain(
    child_id: str,
    request: Request,
    hostname: str = Query(min_length=1, max_length=253),
    db: Session = Depends(get_db),
) -> DomainPreviewResponse:
    """Preview a stored rule match without sending a DNS query or changing policy."""
    _require_parent_transport(request)
    auth_session = _parent_session(request, db)
    if auth_session is None:
        raise HTTPException(status_code=401, detail="authentication_required")
    if get_child_for_parent(db, auth_session.parent_id, child_id) is None:
        raise HTTPException(status_code=404, detail="child_not_found")
    try:
        cipher = DataCipher.from_environment()
        policy = db.scalar(
            select(Policy).where(Policy.child_id == child_id).order_by(Policy.version.desc()).limit(1)
        )
        payload = decode_policy_payload(policy, data_cipher=cipher) if policy is not None else {}
        domain_policy = DomainFilterPolicy.model_validate(payload.get("domain_filter_policy", {}))
        safety_policy = SafetyExceptionPolicy.model_validate(payload.get("safety_exception_policy", {}))
        result = decide_domain(hostname, domain_policy, safety_policy=safety_policy)
    except DnsQueryError as exc:
        raise HTTPException(status_code=422, detail="invalid_hostname") from exc
    except (RuntimeError, ValueError, CiphertextIntegrityError, InvalidPolicyPayload, ValidationError) as exc:
        raise HTTPException(status_code=503, detail="domain_policy_unavailable") from exc
    return DomainPreviewResponse(**result)


@router.get(
    "/parent/children/{child_id}/requests",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def get_child_requests_page(
    child_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> Response:
    """Show durable device requests only to the owning authenticated parent."""
    _require_parent_transport(request)
    auth_session = _parent_session(request, db)
    if auth_session is None:
        return RedirectResponse("/auth/login", status_code=status.HTTP_303_SEE_OTHER)
    child = get_child_for_parent(db, auth_session.parent_id, child_id)
    if child is None:
        raise HTTPException(status_code=404, detail="child_not_found")
    try:
        cipher = DataCipher.from_environment()
        child_name = cipher.decrypt_text(
            EncryptedValue(child.display_name_ciphertext, child.display_name_nonce, child.display_name_key_id),
            purpose="children.display_name",
        )
        rows = db.execute(
            select(UsageEvent, Device.fingerprint_minimal, RequestDecision)
            .join(Device, (Device.id == UsageEvent.device_id) & (Device.child_id == UsageEvent.child_id))
            .outerjoin(RequestDecision, RequestDecision.unlock_request_event_id == UsageEvent.id)
            .where(
                UsageEvent.child_id == child_id,
                UsageEvent.event_type == "unlock_request",
            )
            .order_by(desc(UsageEvent.ts), desc(UsageEvent.id))
            .limit(100)
        ).all()
        requests = []
        for event, fingerprint, review in rows:
            subject = cipher.decrypt_text(
                EncryptedValue(event.subject_ciphertext, event.subject_nonce, event.subject_key_id),
                purpose="usage_events.subject",
            )
            requested_at = event.ts
            if requested_at.tzinfo is None or requested_at.utcoffset() is None:
                requested_at = requested_at.replace(tzinfo=timezone.utc)
            requests.append(
                {
                    "event_id": event.id,
                    "subject": subject,
                    "minutes": event.duration_sec // 60 if event.duration_sec is not None else None,
                    "requested_at": requested_at.isoformat(),
                    "device_id": event.device_id,
                    "platform": fingerprint.get("platform", "không rõ"),
                    "agent_version": fingerprint.get("agent_version", "không rõ"),
                    "decision": review.decision if review is not None else None,
                    "decision_id": review.id if review is not None else None,
                }
            )
    except (RuntimeError, ValueError, CiphertextIntegrityError) as exc:
        raise HTTPException(status_code=503, detail="parent_requests_unavailable") from exc
    csrf_token = issue_csrf_token(db, auth_session)
    db.commit()
    response = _templates.TemplateResponse(
        request=request,
        name="parent_requests.html",
        context={
            "child_id": child_id,
            "child_name": child_name,
            "requests": requests,
            "csrf_token": csrf_token,
        },
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@router.get(
    "/parent/children/{child_id}/false-block-reports",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def get_child_false_block_reports_page(
    child_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> Response:
    """Show only the owning parent's encrypted-domain review requests."""
    _require_parent_transport(request)
    auth_session = _parent_session(request, db)
    if auth_session is None:
        return RedirectResponse("/auth/login", status_code=status.HTTP_303_SEE_OTHER)
    child = get_child_for_parent(db, auth_session.parent_id, child_id)
    if child is None:
        raise HTTPException(status_code=404, detail="child_not_found")
    try:
        cipher = DataCipher.from_environment()
        child_name = cipher.decrypt_text(
            EncryptedValue(child.display_name_ciphertext, child.display_name_nonce, child.display_name_key_id),
            purpose="children.display_name",
        )
        rows = db.execute(
            select(FalseBlockReport, Device.fingerprint_minimal, RequestDecision)
            .join(Device, (Device.id == FalseBlockReport.device_id) & (Device.child_id == FalseBlockReport.child_id))
            .outerjoin(RequestDecision, RequestDecision.false_block_report_id == FalseBlockReport.id)
            .where(FalseBlockReport.child_id == child_id)
            .order_by(desc(FalseBlockReport.created_at), desc(FalseBlockReport.id))
            .limit(100)
        ).all()
        reports = []
        for report, fingerprint, review in rows:
            domain = cipher.decrypt_text(
                EncryptedValue(report.domain_ciphertext, report.domain_nonce, report.domain_key_id),
                purpose="false_block_reports.domain",
            )
            created_at = report.created_at
            if created_at.tzinfo is None or created_at.utcoffset() is None:
                created_at = created_at.replace(tzinfo=timezone.utc)
            reports.append(
                {
                    "report_id": report.id,
                    "domain": domain,
                    "status": report.status,
                    "created_at": created_at.isoformat(),
                    "device_id": report.device_id,
                    "platform": fingerprint.get("platform", "không rõ"),
                    "agent_version": fingerprint.get("agent_version", "không rõ"),
                    "decision_id": review.id if review is not None else None,
                }
            )
    except (RuntimeError, ValueError, CiphertextIntegrityError) as exc:
        raise HTTPException(status_code=503, detail="false_block_reports_unavailable") from exc
    csrf_token = issue_csrf_token(db, auth_session)
    db.commit()
    response = _templates.TemplateResponse(
        request=request,
        name="parent_false_block_reports.html",
        context={"child_id": child_id, "child_name": child_name, "reports": reports, "csrf_token": csrf_token},
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@router.post(
    "/parent/children/{child_id}/requests/{request_type}/{request_id}/{decision}",
    response_model=RequestDecisionResponse,
)
def decide_child_request(
    child_id: str,
    request_type: Literal["extra-time", "false-block"],
    request_id: str,
    decision: Literal["approved", "rejected"],
    request: Request,
    auth_session: AuthSession = Depends(_require_parent_csrf),
    db: Session = Depends(get_db),
) -> RequestDecisionResponse:
    """Record one parent decision; approvals never modify a false-block policy."""
    _require_parent_transport(request)
    _require_same_origin(request)
    if get_child_for_parent(db, auth_session.parent_id, child_id) is None:
        raise HTTPException(status_code=404, detail="child_not_found")

    internal_type = "extra_time" if request_type == "extra-time" else "false_block"
    source_event_id: int | None = None
    source_report_id: str | None = None
    device_id: str
    report: FalseBlockReport | None = None
    try:
        cipher = DataCipher.from_environment()
        if internal_type == "extra_time":
            try:
                source_event_id = int(request_id)
            except ValueError as exc:
                raise HTTPException(status_code=404, detail="request_not_found") from exc
            source_event = db.scalar(
                select(UsageEvent).where(
                    UsageEvent.id == source_event_id,
                    UsageEvent.child_id == child_id,
                    UsageEvent.event_type == "unlock_request",
                )
            )
            if source_event is None:
                raise HTTPException(status_code=404, detail="request_not_found")
            subject = cipher.decrypt_text(
                EncryptedValue(
                    source_event.subject_ciphertext,
                    source_event.subject_nonce,
                    source_event.subject_key_id,
                ),
                purpose="usage_events.subject",
            )
            if subject != "extra_time" or source_event.duration_sec != 900:
                raise HTTPException(status_code=422, detail="unsupported_extra_time_request")
            device_id = source_event.device_id
            event_id = source_event.id
            existing_filter = RequestDecision.unlock_request_event_id == event_id
        else:
            report = db.get(FalseBlockReport, request_id)
            if report is None or report.child_id != child_id:
                raise HTTPException(status_code=404, detail="request_not_found")
            source_report_id = report.id
            device_id = report.device_id
            existing_filter = RequestDecision.false_block_report_id == report.id

        existing = db.scalar(select(RequestDecision).where(existing_filter))
        if existing is not None:
            if existing.decision == decision:
                if internal_type == "extra_time":
                    message = (
                        "Phụ huynh đã duyệt thêm 15 phút. Lệnh cộng giờ đã được xếp hàng cho thiết bị."
                        if decision == "approved"
                        else "Phụ huynh chưa duyệt thêm 15 phút."
                    )
                else:
                    message = "Phụ huynh đã ghi nhận quyết định xem lại báo chặn nhầm. Chính sách không đổi."
                return RequestDecisionResponse(
                    decision_id=existing.id,
                    decision=existing.decision,
                    message=message,
                )
            raise HTTPException(status_code=409, detail="request_already_decided")
        if report is not None and report.status != "pending":
            raise HTTPException(status_code=409, detail="request_already_decided")

        current = datetime.now(timezone.utc)
        review = RequestDecision(
            parent_id=auth_session.parent_id,
            child_id=child_id,
            device_id=device_id,
            request_type=internal_type,
            unlock_request_event_id=source_event_id,
            false_block_report_id=source_report_id,
            decision=decision,
            created_at=current,
        )
        db.add(review)
        if internal_type == "false_block":
            report.status = decision
            domain_message = (
                "Phụ huynh đồng ý xem lại miền. Chính sách chưa thay đổi."
                if decision == "approved"
                else "Phụ huynh từ chối xem lại miền. Chính sách chưa thay đổi."
            )
            message = domain_message
        elif decision == "approved":
            command = Command(
                child_id=child_id,
                device_id=device_id,
                command_type="add_time_15m",
                payload={},
                status="pending",
                created_at=current,
                expires_at=current + timedelta(hours=1),
            )
            db.add(command)
            message = "Phụ huynh đã duyệt thêm 15 phút. Lệnh cộng giờ đã được xếp hàng cho thiết bị."
        else:
            message = "Phụ huynh chưa duyệt thêm 15 phút."
        record_change(
            db,
            cipher=cipher,
            request=request,
            parent_id=auth_session.parent_id,
            action=f"request.{internal_type}.decision",
            object_type="child_request",
            object_id=str(source_event_id if internal_type == "extra_time" else source_report_id),
            before={"status": "pending"},
            after={"status": decision, "request_type": internal_type},
            created_at=current,
        )
        db.commit()
        db.refresh(review)
    except HTTPException:
        db.rollback()
        raise
    except (RuntimeError, ValueError, CiphertextIntegrityError) as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail="request_decision_unavailable") from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="request_already_decided") from exc

    return RequestDecisionResponse(decision_id=review.id, decision=decision, message=message)
