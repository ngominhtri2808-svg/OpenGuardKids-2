"""Authenticated parent dashboard and policy editing routes."""

from __future__ import annotations

from ipaddress import ip_address
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import policy_signing_key_from_environment
from app.database_dependencies import get_db
from app.models import AuthSession, Policy
from app.repositories import get_child_for_parent, list_children_for_parent, list_devices_for_parent
from app.schemas.parent_policies import (
    DailyQuotaWriteRequest,
    DailyQuotaWriteResponse,
    ParentChildSummary,
)
from app.schemas.quota import DailyQuotaPolicy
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
)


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
    except (RuntimeError, ValueError, CiphertextIntegrityError) as exc:
        raise HTTPException(status_code=503, detail="parent_dashboard_unavailable") from exc
    response = _templates.TemplateResponse(
        request=request,
        name="parent_dashboard_real.html",
        context={"children": children, "csrf_token": issue_csrf_token(db, auth_session)},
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
