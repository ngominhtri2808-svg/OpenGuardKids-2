"""Authenticated parent dashboard and policy editing routes."""

from __future__ import annotations

from datetime import datetime, time, timedelta, timezone
from ipaddress import ip_address
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError
from sqlalchemy import desc, func, select, update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import policy_signing_key_from_environment
from app.database_dependencies import get_db
from app.models import AuthSession, Child, ChildDeletionDevice, ChildDeletionRequest, ChildExitCode, Command, Device, DeviceHeartbeat, DeviceWebFilter, DeviceLabel, FalseBlockReport, Parent, ParentProfile, ParentTotp, Policy, RequestDecision, RewardTask, UsageEvent
from app.repositories import get_child_for_parent, list_children_for_parent, list_devices_for_parent
from app.schemas.request_decisions import RequestDecisionResponse
from app.schemas.parent_policies import (
    ApplicationPolicyWriteResponse,
    DailyQuotaWriteRequest,
    DailyQuotaWriteResponse,
    DomainFilterPolicyWriteResponse,
    DomainPreviewResponse,
    ParentChildSummary,
    ProtectionWriteRequest,
    ProtectionPauseRequest,
    ParentChildCreateRequest,
    ParentChildCreateResponse,
    WeeklyScheduleWriteResponse,
)
from app.schemas.applications import ApplicationPolicy, ApplicationPolicyWriteRequest, ApplicationRule
from app.schemas.category_filter import CATEGORY_FIELDS, CategoryFilterPolicy
from app.schemas.domains import DomainFilterPolicy
from app.schemas.quota import DailyQuotaPolicy
from app.schemas.schedule import WeeklySchedule
from app.schemas.safety import SafetyExceptionPolicy
from app.category_filter import CATEGORY_NAMES, catalog_applications, catalog_hashes, effective_domain_policy
from app.protection_pause import PAUSE_KEY, pause_seconds_remaining
from app.dns_filter import REVIEW_UNKNOWN_DOMAINS, DnsQueryError, decide_domain
from app.security.csrf import require_csrf
from app.security.device_tokens import revoke_device
from app.security.data_cipher import CiphertextIntegrityError, DataCipher, EncryptedValue
from app.security.login_attempts import authenticate_parent
from app.security.totp import TotpError, verify_and_consume
from app.security.sessions import (
    SESSION_COOKIE_NAME,
    get_active_session,
    issue_csrf_token,
    verify_csrf_token,
)
from app.services.commands import MANUAL_LOCK_COMMAND_TTL, latest_manual_lock
from app.services.policies import (
    InvalidPolicyPayload,
    PolicyChildNotFound,
    decode_policy_payload,
    default_child_policy,
    save_daily_quota_version,
    save_weekly_schedule_version,
    save_application_policy_version,
    save_domain_filter_policy_version,
    save_policy_version,
    save_protection_version,
)
from app.services.audit_log import latest_policy_snapshot, record_change
from app.services.heartbeats import HEARTBEAT_INTERVAL_SECONDS
from app.services.parent_overview import clean_device_name, dashboard_activity, device_names, granted_seconds_today, latest_policy_figures, pending_request_counts, pending_request_items
from app.services.parent_profile import ParentProfileNames, read_profile
from app.services.child_voice import (
    OPINION_TOPICS, PARENT_NOTE_CHOICES, NotePayload, new_opinion_count, opinion_views, request_notes, save_note,
)
from app.services.reward_tasks import task_view
from app.services.usage_reports import REPORT_TZ
from app.deployment import install_template_globals


router = APIRouter(tags=["parent dashboard and policies"])
_require_parent_csrf = require_csrf(get_db)
_templates = Jinja2Templates(directory=str(Path(__file__).resolve().parents[2] / "templates"))
install_template_globals(_templates)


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


@router.get("/parent/pending-summary", include_in_schema=False)
def parent_pending_summary(request: Request, db: Session = Depends(get_db)) -> JSONResponse:
    """How many child requests wait for this parent, for the opt-in browser notice.

    Counts only: no child names, domains or app names, so the browser
    notification cannot show anything private. Reading it does not extend the
    sign-in session.
    """
    _require_parent_transport(request)
    auth_session = _parent_session(request, db)
    if auth_session is None:
        return JSONResponse({"detail": "not_authenticated"}, status_code=401, headers={"Cache-Control": "no-store"})
    totals = {"extra_time": 0, "false_block": 0, "reward": 0, "total": 0}
    for child in list_children_for_parent(db, auth_session.parent_id):
        for key, value in pending_request_counts(db, child.id).items():
            totals[key] = totals.get(key, 0) + value
    return JSONResponse(totals, headers={"Cache-Control": "no-store"})


@router.get("/parent/child-names", include_in_schema=False)
def parent_child_names(request: Request, db: Session = Depends(get_db)) -> JSONResponse:
    """The signed-in parent's own children, for the child switcher in the menu."""
    _require_parent_transport(request)
    auth_session = _parent_session(request, db)
    if auth_session is None:
        return JSONResponse({"detail": "not_authenticated"}, status_code=401, headers={"Cache-Control": "no-store"})
    try:
        cipher = DataCipher.from_environment()
        children = [
            {
                "id": child.id,
                "name": cipher.decrypt_text(
                    EncryptedValue(child.display_name_ciphertext, child.display_name_nonce, child.display_name_key_id),
                    purpose="children.display_name",
                ),
                "pending": pending_request_counts(db, child.id)["total"],
            }
            for child in list_children_for_parent(db, auth_session.parent_id)
        ]
    except (RuntimeError, ValueError, CiphertextIntegrityError) as exc:
        raise HTTPException(status_code=503, detail="child_names_unavailable") from exc
    return JSONResponse({"children": children}, headers={"Cache-Control": "no-store"})


@router.get("/parent/dashboard", response_class=HTMLResponse, include_in_schema=False)
def parent_dashboard(request: Request, db: Session = Depends(get_db)) -> Response:
    _require_parent_transport(request)
    auth_session = _parent_session(request, db)
    if auth_session is None:
        return RedirectResponse("/auth/login", status_code=status.HTTP_303_SEE_OTHER)
    try:
        cipher = DataCipher.from_environment()
        children = []
        now = datetime.now(timezone.utc)
        recent_heartbeat = now - timedelta(seconds=2 * HEARTBEAT_INTERVAL_SECONDS)
        factor = db.get(ParentTotp, auth_session.parent_id)
        today = now.astimezone(REPORT_TZ).date()
        day_start = datetime.combine(today, time.min, tzinfo=REPORT_TZ).astimezone(timezone.utc)
        for child in list_children_for_parent(db, auth_session.parent_id):
            name = cipher.decrypt_text(
                EncryptedValue(
                    child.display_name_ciphertext,
                    child.display_name_nonce,
                    child.display_name_key_id,
                ),
                purpose="children.display_name",
            )
            devices = sorted(
                list_devices_for_parent(db, auth_session.parent_id, child_id=child.id),
                key=lambda device: (_aware(device.enrolled_at), device.id),
            )
            heartbeats = {
                beat.device_id: beat for beat in db.scalars(
                    select(DeviceHeartbeat).where(DeviceHeartbeat.device_id.in_([device.id for device in devices]))
                )
            }
            web_filters = dict(db.execute(
                select(DeviceWebFilter.device_id, DeviceWebFilter.state)
                .where(DeviceWebFilter.device_id.in_([device.id for device in devices]))
            ).tuples().all())
            names = device_names(db, cipher, devices)
            policy = latest_policy_figures(db, cipher, child.id, today)
            limit = policy["limit_seconds"]
            granted = granted_seconds_today(db, cipher, child.id, today)
            device_states = []
            for index, device in enumerate(devices, start=1):
                beat = heartbeats.get(device.id)
                received_at = _aware(beat.received_at) if beat else None
                recent = device.revoked_at is None and received_at is not None and received_at >= recent_heartbeat
                reported = beat.reported_policy_version if recent else None
                if device.revoked_at is not None:
                    continue  # Removed by the parent; the history page keeps the record.
                device_states.append({
                    "id": device.id,
                    "label": device.id[:8],
                    "name": names.get(device.id) or f"Máy tính {index}",
                    "custom_name": names.get(device.id),
                    "enrolled_on": _aware(device.enrolled_at).astimezone(REPORT_TZ).strftime("%d/%m/%Y"),
                    "revoked": device.revoked_at is not None,
                    "recent": recent,
                    "agent_status": beat.agent_status if recent else None,
                    "web_filter": web_filters.get(device.id) if recent else None,
                    "quota_seconds": beat.quota_used_seconds if recent else None,
                    "remaining_minutes": (
                        (max(0, limit + sum(granted.get(device.id, {}).values()) - beat.quota_used_seconds) + 59) // 60
                        if recent and limit is not None else None
                    ),
                    "policy_version": reported,
                    "settings_current": (
                        None if reported is None or policy["version"] is None
                        else reported >= policy["version"]
                    ),
                    "received": received_at is not None,
                })
            # One machine's figures stay together: the one with the most time used today.
            busiest = max(
                (state for state in device_states if state["quota_seconds"] is not None),
                key=lambda state: state["quota_seconds"], default=None,
            )
            used_seconds = busiest["quota_seconds"] if busiest else None
            added = {"extra_time": 0, "reward": 0} | (granted.get(busiest["id"], {}) if busiest else {})
            granted_seconds = sum(added.values())
            total_seconds = limit + granted_seconds if limit is not None else None
            approved_requests = db.scalar(select(func.count()).select_from(RequestDecision).where(
                RequestDecision.child_id == child.id,
                RequestDecision.request_type == "extra_time",
                RequestDecision.decision == "approved",
                RequestDecision.created_at >= day_start,
                RequestDecision.created_at <= now,
                RequestDecision.device_id == (busiest["id"] if busiest else None),
            )) or 0
            approved_rewards = db.scalar(select(func.sum(RewardTask.reward_minutes)).where(
                RewardTask.child_id == child.id,
                RewardTask.status == "approved",
                RewardTask.decided_at >= day_start,
                RewardTask.decided_at <= now,
            )) or 0
            approved = {"extra_time": approved_requests * 15, "reward": approved_rewards}
            rules = _application_rules(db, child.id, cipher)
            pause_ends_at = policy["pause_ends_at"]
            children.append({
                "id": child.id, "name": name, "device_count": len(device_states), "devices": device_states,
                "manual_lock": _manual_lock_state(db, child.id),
                "pause_until": datetime.fromtimestamp(pause_ends_at, REPORT_TZ).strftime("%H:%M %d/%m") if pause_ends_at else None,
                "has_games": any(rule.group_id == "games" for rule in rules),
                "app_rule_count": len(rules),
                "exit_code_set": db.get(ChildExitCode, child.id) is not None,
                "pending": pending_request_counts(db, child.id),
                "pending_items": pending_request_items(db, cipher, child.id),
                "opinions": opinion_views(db, cipher, child.id, only_new=True),
                "new_opinions": new_opinion_count(db, child.id),
                "today": {
                    "used_minutes": used_seconds // 60 if used_seconds is not None else None,
                    "limit_minutes": total_seconds // 60 if total_seconds is not None else None,
                    "base_limit_minutes": limit // 60 if limit is not None else None,
                    # ``waiting``: approved today, but this machine has not reported adding it yet.
                    "added": {
                        kind: {
                            "minutes": seconds // 60,
                            "waiting": max(0, approved[kind] - seconds // 60) if busiest else 0,
                        }
                        for kind, seconds in added.items()
                    },
                    "remaining_minutes": busiest["remaining_minutes"] if busiest else None,
                    "percent": (
                        min(100, round(100 * used_seconds / total_seconds))
                        if used_seconds is not None and total_seconds else None
                    ),
                    "online": sum(1 for state in device_states if state["recent"]),
                },
            })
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
        activity = dashboard_activity(db, [child["id"] for child in children], today)
    except (RuntimeError, ValueError, CiphertextIntegrityError) as exc:
        raise HTTPException(status_code=503, detail="parent_dashboard_unavailable") from exc
    response = _templates.TemplateResponse(
        request=request,
        name="parent_dashboard_real.html",
        context={
            "children": children,
            "note_choices": PARENT_NOTE_CHOICES,
            "opinion_topics": OPINION_TOPICS,
            "pending_deletions": pending_deletions,
            "activity": activity,
            "pause_totp_required": factor is not None and factor.enabled_at is not None,
            "overview": {
                "children": len(children),
                "devices": sum(1 for child in children for device in child["devices"] if not device["revoked"]),
                "online": sum(child["today"]["online"] for child in children),
                "current": sum(
                    1 for child in children for device in child["devices"] if device["settings_current"] is True
                ),
                "degraded": sum(
                    1 for child in children for device in child["devices"] if device["agent_status"] == "degraded"
                ),
                "web_filter_off": sum(
                    1 for child in children for device in child["devices"]
                    if device["web_filter"] in {"other_account", "unavailable"}
                ),
                "pending": sum(child["pending"]["total"] for child in children),
                "locked": sum(1 for child in children if child["manual_lock"]["locked"]),
                "app_rules": sum(child["app_rule_count"] for child in children),
            },
            "csrf_token": issue_csrf_token(db, auth_session),
        },
    )
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return response


@router.get("/parent/profile", response_class=HTMLResponse, include_in_schema=False)
def parent_profile_page(request: Request, db: Session = Depends(get_db)) -> Response:
    _require_parent_transport(request)
    auth = _parent_session(request, db)
    if auth is None:
        return RedirectResponse("/auth/login", status_code=303)
    parent = db.get(Parent, auth.parent_id)
    if parent is None:
        return RedirectResponse("/auth/login", status_code=303)
    try:
        cipher = DataCipher.from_environment()
        email = cipher.decrypt_text(
            EncryptedValue(parent.email_ciphertext, parent.email_nonce, parent.email_key_id), purpose="parents.email",
        )
        profile = read_profile(db, parent.id, cipher)
    except (RuntimeError, ValueError, CiphertextIntegrityError) as exc:
        raise HTTPException(status_code=503, detail="parent_profile_unavailable") from exc
    factor = db.get(ParentTotp, parent.id)
    response = _templates.TemplateResponse(
        request=request, name="parent_profile.html",
        context={"profile": profile, "email": email, "csrf_token": issue_csrf_token(db, auth),
                 "totp_enabled": factor is not None and factor.enabled_at is not None},
        headers={"Cache-Control": "no-store"},
    )
    db.commit()
    return response


@router.put("/parent/profile", response_model=ParentProfileNames, include_in_schema=False)
def save_parent_profile(
    profile: ParentProfileNames,
    request: Request,
    response: Response,
    auth: AuthSession = Depends(_require_parent_csrf),
    db: Session = Depends(get_db),
) -> ParentProfileNames:
    _require_parent_transport(request)
    _require_same_origin(request)
    try:
        cipher = DataCipher.from_environment()
        value = cipher.encrypt_text(profile.model_dump_json(), purpose="parent_profiles.names")
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="parent_profile_unavailable") from exc
    values = {"ciphertext": value.ciphertext, "nonce": value.nonce, "key_id": value.key_id}
    db.execute(insert(ParentProfile).values(parent_id=auth.parent_id, **values).on_conflict_do_update(
        index_elements=[ParentProfile.parent_id], set_=values,
    ))
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return profile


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
                    device_count=sum(
                        device.revoked_at is None
                        for device in list_devices_for_parent(db, auth_session.parent_id, child_id=child.id)
                    ),
                )
            )
        return result
    except (RuntimeError, ValueError, CiphertextIntegrityError) as exc:
        raise HTTPException(status_code=503, detail="parent_children_unavailable") from exc


@router.post("/parent/children", response_model=ParentChildCreateResponse, status_code=status.HTTP_201_CREATED)
def create_parent_child(
    payload: ParentChildCreateRequest,
    request: Request,
    auth_session: AuthSession = Depends(_require_parent_csrf),
    db: Session = Depends(get_db),
) -> ParentChildCreateResponse:
    _require_parent_transport(request)
    _require_same_origin(request)
    display_name = payload.display_name.strip()
    if not display_name or len(display_name) > 80:
        raise HTTPException(status_code=422, detail="display_name_must_be_1_to_80_characters")
    try:
        cipher = DataCipher.from_environment()
        encrypted_name = cipher.encrypt_text(display_name, purpose="children.display_name")
        child = Child(
            parent_id=auth_session.parent_id,
            display_name_ciphertext=encrypted_name.ciphertext,
            display_name_nonce=encrypted_name.nonce,
            display_name_key_id=encrypted_name.key_id,
        )
        db.add(child)
        db.flush()
        record_change(
            db,
            cipher=cipher,
            request=request,
            parent_id=auth_session.parent_id,
            action="child.profile.create",
            object_type="child",
            object_id=child.id,
            before=None,
            after={"display_name": display_name},
        )
        signing_key, signing_key_id = policy_signing_key_from_environment()
        save_policy_version(
            db, parent_id=auth_session.parent_id, child_id=child.id, payload=default_child_policy(),
            data_cipher=cipher, signing_key=signing_key, signing_key_id=signing_key_id,
        )
        db.commit()
        return ParentChildCreateResponse(child_id=child.id, display_name=display_name)
    except (RuntimeError, ValueError, CiphertextIntegrityError) as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail="child_profile_create_unavailable") from exc
    except Exception:
        db.rollback()
        raise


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
        lock_windows = False
        if policy is not None:
            payload = decode_policy_payload(policy, data_cipher=cipher)
            lock_windows = payload.get("lock_windows_on_quota") is True
            if "daily_quota" in payload:
                quota = DailyQuotaPolicy.model_validate(payload["daily_quota"]).model_dump()
    except (RuntimeError, ValueError, CiphertextIntegrityError, InvalidPolicyPayload, ValidationError) as exc:
        raise HTTPException(status_code=503, detail="quota_policy_unavailable") from exc
    csrf_token = issue_csrf_token(db, auth_session)
    db.commit()
    response = _templates.TemplateResponse(
        request=request,
        name="parent_quota.html",
        context={"child_id": child_id, "child_name": child_name, "quota": quota, "csrf_token": csrf_token,
                 "lock_windows": lock_windows},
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
            lock_windows_on_quota=payload.lock_windows_on_quota,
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
            after={"value": payload.model_dump(mode="json", exclude_none=True), "policy_version": policy.version},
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
        application_hashes = []
        policy_version = None
        if policy is not None:
            decoded = decode_policy_payload(policy, data_cipher=cipher)
            application_hashes = catalog_hashes(decoded)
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
            "catalog_apps": [(name, CATEGORY_NAMES[group]) for name, group in sorted(catalog_applications().items())],
            "catalog_hashes": application_hashes,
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
    payload: ApplicationPolicyWriteRequest,
    request: Request,
    auth_session: AuthSession = Depends(_require_parent_csrf),
    db: Session = Depends(get_db),
) -> ApplicationPolicyWriteResponse:
    _require_parent_transport(request)
    _require_same_origin(request)
    if get_child_for_parent(db, auth_session.parent_id, child_id) is None:
        raise HTTPException(status_code=404, detail="child_not_found")
    catalogue = catalog_applications()
    bindings = getattr(payload, "catalog_hashes", None)
    if any(entry.process_name not in catalogue for entry in bindings or []):
        raise HTTPException(422, "unknown_catalog_application")
    try:
        cipher = DataCipher.from_environment()
        signing_key, signing_key_id = policy_signing_key_from_environment()
        before_value, before_version = latest_policy_snapshot(db, child_id, "applications", cipher)
        before_hashes = {}
        after_hashes = {}
        if bindings is not None:
            saved_hashes, _ = latest_policy_snapshot(db, child_id, "catalog_application_hashes", cipher)
            before_hashes["catalog_hashes"] = saved_hashes or []
            after_hashes["catalog_hashes"] = [entry.model_dump(mode="json") for entry in bindings]
        application_policy = ApplicationPolicy.model_validate(payload.model_dump(exclude={"catalog_hashes"}))
        policy = save_application_policy_version(
            db,
            parent_id=auth_session.parent_id,
            child_id=child_id,
            application_policy=application_policy,
            catalog_hashes=bindings,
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
            before={"value": before_value, "policy_version": before_version, **before_hashes},
            after={"value": application_policy.model_dump(mode="json"), "policy_version": policy.version, **after_hashes},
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
        category_filter = None
        safety_policy = SafetyExceptionPolicy()
        review_unknown_domains = False
        policy_version = None
        if policy is not None:
            decoded = decode_policy_payload(policy, data_cipher=cipher)
            policy_version = policy.version
            if "domain_filter_policy" in decoded:
                domain_policy = DomainFilterPolicy.model_validate(decoded["domain_filter_policy"])
            if "category_filter" in decoded:
                category_filter = CategoryFilterPolicy.model_validate(decoded["category_filter"])
            safety_policy = SafetyExceptionPolicy.model_validate(decoded.get("safety_exception_policy", {}))
            review_unknown_domains = decoded.get(REVIEW_UNKNOWN_DOMAINS) is True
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
            "category_enabled": category_filter is not None,
            "categories": [
                {"code": code, "label": label, "help": note, "access": getattr(category_filter or CategoryFilterPolicy(), code)}
                for code, label, note in CATEGORY_FIELDS
            ],
            "safety": safety_policy,
            "review_unknown_domains": review_unknown_domains,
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


@router.put(
    "/parent/children/{child_id}/protection",
    response_model=DomainFilterPolicyWriteResponse,
)
def put_child_protection(
    child_id: str,
    payload: ProtectionWriteRequest,
    request: Request,
    auth_session: AuthSession = Depends(_require_parent_csrf),
    db: Session = Depends(get_db),
) -> DomainFilterPolicyWriteResponse:
    """Save the default category rules and the school and rescue sites that always stay open."""
    _require_parent_transport(request)
    _require_same_origin(request)
    if get_child_for_parent(db, auth_session.parent_id, child_id) is None:
        raise HTTPException(status_code=404, detail="child_not_found")
    try:
        cipher = DataCipher.from_environment()
        signing_key, signing_key_id = policy_signing_key_from_environment()
        before_category, before_version = latest_policy_snapshot(db, child_id, "categories", cipher)
        before_safety, _ = latest_policy_snapshot(db, child_id, "safety", cipher)
        before_review, _ = latest_policy_snapshot(db, child_id, REVIEW_UNKNOWN_DOMAINS, cipher)
        # Numbers have no form field, so a value stored earlier is kept.
        stored = SafetyExceptionPolicy.model_validate(before_safety or {})
        safety = SafetyExceptionPolicy(
            school_portal_domains=payload.school_portal_domains,
            rescue_service_domains=payload.rescue_service_domains,
            rescue_service_numbers=stored.rescue_service_numbers,
        )
        policy = save_protection_version(
            db, parent_id=auth_session.parent_id, child_id=child_id,
            category_filter=payload.category_filter, safety_exceptions=safety,
            data_cipher=cipher, signing_key=signing_key, signing_key_id=signing_key_id,
            review_unknown_domains=payload.review_unknown_domains,
        )
        record_change(
            db, cipher=cipher, request=request, parent_id=auth_session.parent_id,
            action="policy.protection.update", object_type="child_policy", object_id=child_id,
            before={
                "value": {"category_filter": before_category, "safety_exception_policy": before_safety,
                          REVIEW_UNKNOWN_DOMAINS: before_review is True},
                "policy_version": before_version,
            },
            after={
                "value": {
                    "category_filter": payload.category_filter.model_dump() if payload.category_filter else None,
                    "safety_exception_policy": safety.model_dump(),
                    REVIEW_UNKNOWN_DOMAINS: before_review is True if payload.review_unknown_domains is None
                    else payload.review_unknown_domains,
                },
                "policy_version": policy.version,
            },
        )
        db.commit()
    except PolicyChildNotFound as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail="child_not_found") from exc
    except (RuntimeError, ValueError, CiphertextIntegrityError, InvalidPolicyPayload, ValidationError) as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail="protection_save_unavailable") from exc
    except Exception:
        db.rollback()
        raise
    return DomainFilterPolicyWriteResponse(
        policy_id=policy.id, policy_version=policy.version, issued_at=policy.issued_at,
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
        # Time limits live on the child's device; the preview shows the rules while time remains.
        domain_policy, category_reasons = effective_domain_policy(payload, None, control_host=request.url.hostname)
        safety_policy = SafetyExceptionPolicy.model_validate(payload.get("safety_exception_policy", {}))
        result = decide_domain(hostname, domain_policy, safety_policy=safety_policy)
        if result["matched_domain"] in category_reasons:
            result["reason"] = "category_rule"
    except DnsQueryError as exc:
        raise HTTPException(status_code=422, detail="invalid_hostname") from exc
    except (RuntimeError, ValueError, CiphertextIntegrityError, InvalidPolicyPayload, ValidationError) as exc:
        raise HTTPException(status_code=503, detail="domain_policy_unavailable") from exc
    return DomainPreviewResponse(**result)


def _false_block_rows(db: Session, cipher: DataCipher, child_id: str) -> list[dict[str, object]]:
    """Newest false-block reports of one (already owner-scoped) child."""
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
    notes = request_notes(db, cipher, child_id, "false_block", [item["report_id"] for item in reports])
    return [{**item, **notes[item["report_id"]]} for item in reports]


def _finished_task_rows(db: Session, cipher: DataCipher, child_id: str) -> list[dict[str, object]]:
    """Reward tasks the child reported as done, waiting or already decided."""
    tasks = db.scalars(
        select(RewardTask)
        .where(RewardTask.child_id == child_id, RewardTask.status.in_(("submitted", "approved", "rejected")))
        .order_by(desc(RewardTask.submitted_at), desc(RewardTask.id))
        .limit(100)
    ).all()
    notes = request_notes(db, cipher, child_id, "reward", [task.id for task in tasks])
    return [
        {**task_view(task, cipher), **notes[task.id], "submitted_at": _aware(task.submitted_at or task.created_at).isoformat()}
        for task in tasks
    ]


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
        notes = request_notes(db, cipher, child_id, "extra_time", [item["event_id"] for item in requests])
        requests = [{**item, **notes[str(item["event_id"])]} for item in requests]
        reports = _false_block_rows(db, cipher, child_id)
        tasks = _finished_task_rows(db, cipher, child_id)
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
            "reports": reports,
            "tasks": tasks,
            "note_choices": PARENT_NOTE_CHOICES,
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
        reports = _false_block_rows(db, cipher, child_id)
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


def _aware(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None or value.utcoffset() is None else value


@router.put("/parent/devices/{device_id}/name")
def rename_device(
    device_id: str,
    payload: dict[str, object],
    request: Request,
    auth_session: AuthSession = Depends(_require_parent_csrf),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Let the parent give a paired device a friendly, encrypted display name."""
    _require_parent_transport(request)
    _require_same_origin(request)
    device = next((d for d in list_devices_for_parent(db, auth_session.parent_id) if d.id == device_id), None)
    if device is None or device.revoked_at is not None:
        raise HTTPException(status_code=404, detail="device_not_found")
    if set(payload) != {"name"}:
        raise HTTPException(status_code=422, detail="device_name_required")
    try:
        name = clean_device_name(payload["name"])
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    try:
        cipher = DataCipher.from_environment()
        previous = device_names(db, cipher, [device]).get(device.id)
        encrypted = cipher.encrypt_text(name, purpose="device_labels.name")
        label = db.get(DeviceLabel, device.id)
        if label is None:
            label = DeviceLabel(device_id=device.id, name_ciphertext=b"", name_nonce=b"", name_key_id="")
            db.add(label)
        label.name_ciphertext = encrypted.ciphertext
        label.name_nonce = encrypted.nonce
        label.name_key_id = encrypted.key_id
        label.updated_at = datetime.now(timezone.utc)
        record_change(
            db, cipher=cipher, request=request, parent_id=auth_session.parent_id,
            action="device.rename", object_type="device", object_id=device.id,
            before={"name": previous}, after={"name": name},
        )
        db.commit()
    except (RuntimeError, ValueError, CiphertextIntegrityError) as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail="device_rename_unavailable") from exc
    return {"device_id": device.id, "name": name}


@router.post("/parent/devices/{device_id}/remove")
def remove_device(
    device_id: str,
    request: Request,
    auth_session: AuthSession = Depends(_require_parent_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Unpair one computer: its tokens stop working at once, its past reports stay."""
    _require_parent_transport(request)
    _require_same_origin(request)
    device = next((d for d in list_devices_for_parent(db, auth_session.parent_id) if d.id == device_id), None)
    if device is None or device.revoked_at is not None:
        raise HTTPException(status_code=404, detail="device_not_found")
    try:
        cipher = DataCipher.from_environment()
        name = device_names(db, cipher, [device]).get(device.id)
        revoke_device(db, device.id)
        db.execute(
            update(Command)
            .where(Command.device_id == device.id, Command.status.in_(("pending", "received")))
            .values(status="expired", acknowledged_at=datetime.now(timezone.utc))
        )
        record_change(
            db, cipher=cipher, request=request, parent_id=auth_session.parent_id,
            action="device.remove", object_type="device", object_id=device.id,
            before={"name": name, "paired": True}, after={"name": name, "paired": False},
        )
        db.commit()
    except (RuntimeError, ValueError, CiphertextIntegrityError) as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail="device_remove_unavailable") from exc
    return {"device_id": device.id, "removed": True}


_MANUAL_LOCK_STATUS_TEXT = {
    "pending": "đang chờ máy của trẻ nhận lệnh",
    "received": "máy của trẻ đã nhận lệnh",
    "applied": "máy của trẻ đã áp dụng",
    "failed": "máy của trẻ không áp dụng được",
    "expired": "lệnh đã hết hạn trước khi máy của trẻ kết nối",
}


_NO_GAMES_WARNING = (
    "Chưa có ứng dụng nào được xếp vào nhóm Trò chơi nên khoá chưa chặn gì."
)


def _application_rules(db: Session, child_id: str, cipher: DataCipher) -> list[ApplicationRule]:
    value, _ = latest_policy_snapshot(db, child_id, "applications", cipher)
    return ApplicationPolicy.model_validate(value).rules if value is not None else []


def _manual_lock_state(db: Session, child_id: str) -> dict[str, object]:
    """The parent's latest "Khoá ngay"/"Mở khoá" choice and its delivery state."""
    latest = latest_manual_lock(db, child_id)
    if latest is None:
        return {"locked": False, "status": None, "status_text": None}
    return {
        "locked": latest.command_type == "lock",
        "status": latest.status,
        "status_text": _MANUAL_LOCK_STATUS_TEXT.get(latest.status, latest.status),
    }


@router.post("/parent/children/{child_id}/time-limit-pause")
def set_time_limit_pause(
    child_id: str, payload: ProtectionPauseRequest, request: Request,
    auth_session: AuthSession = Depends(_require_parent_csrf), db: Session = Depends(get_db),
) -> dict[str, int]:
    _require_parent_transport(request)
    _require_same_origin(request)
    parent_id = auth_session.parent_id
    # Serialize policy edits before reading the version this update builds on.
    claimed = db.execute(update(Child).where(Child.id == child_id, Child.parent_id == parent_id,
                         Child.display_name_key_id != "deleted").values(id=Child.id))
    if claimed.rowcount != 1:
        raise HTTPException(404, "child_not_found")
    db.expire(auth_session)
    active = get_active_session(db, request.cookies.get(SESSION_COOKIE_NAME, ""))
    if active is None:
        raise HTTPException(401, "authentication_required")
    if not verify_csrf_token(active, request.headers.get("x-csrf-token")):
        raise HTTPException(403, "csrf_validation_failed")

    try:
        cipher = DataCipher.from_environment()
        latest = db.scalar(select(Policy).where(Policy.child_id == child_id).order_by(Policy.version.desc()).limit(1))
        now = datetime.now(timezone.utc)
        if latest is None or (latest.expires_at is not None and _aware(latest.expires_at) <= now):
            raise HTTPException(409, "no_valid_policy")
        settings = decode_policy_payload(latest, data_cipher=cipher)
        previous = settings.get(PAUSE_KEY)
        if payload.minutes:
            if pause_seconds_remaining(previous, now):
                raise HTTPException(409, "pause_already_active")
            result = authenticate_parent(db, parent_id, payload.password)
            if not result.authenticated:
                db.commit()
                raise HTTPException(423 if result.locked else 401, "invalid_or_locked_password")
            factor = db.get(ParentTotp, parent_id)
            if factor is not None and factor.enabled_at is not None:
                try:
                    verify_and_consume(db, row=factor, code=payload.totp_code, cipher=cipher,
                                       now=now, require_enabled=True)
                except TotpError as exc:
                    db.commit()
                    raise HTTPException(423 if exc.retry_after_seconds else 401, str(exc)) from exc
            start = int(now.timestamp())
            settings[PAUSE_KEY] = {"starts_at": start, "ends_at": start + 60 * payload.minutes}
        elif settings.pop(PAUSE_KEY, None) is None:
            db.rollback()
            return {"policy_version": latest.version, "pause_seconds_remaining": 0}

        signing_key, key_id = policy_signing_key_from_environment()
        policy = save_policy_version(
            db, parent_id=parent_id, child_id=child_id, payload=settings, data_cipher=cipher,
            signing_key=signing_key, signing_key_id=key_id, now=now,
            expires_at=_aware(latest.expires_at) if latest.expires_at is not None else None,
        )
        record_change(db, cipher=cipher, request=request, parent_id=parent_id, action="policy.time_pause.update",
                      object_type="child_policy", object_id=child_id, before={"value": previous},
                      after={"value": settings.get(PAUSE_KEY), "policy_version": policy.version})
        db.commit()
    except (RuntimeError, ValueError, IntegrityError, CiphertextIntegrityError) as exc:
        db.rollback()
        raise HTTPException(503, "time_pause_unavailable") from exc
    return {"policy_version": policy.version, "pause_seconds_remaining": pause_seconds_remaining(settings.get(PAUSE_KEY), now)}


@router.post("/parent/children/{child_id}/manual-lock/{action}")
def set_manual_lock(
    child_id: str,
    action: Literal["lock", "unlock"],
    request: Request,
    auth_session: AuthSession = Depends(_require_parent_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Queue an immediate games lock (or its release) for every paired device of the child.

    The agent applies it like an exhausted quota: games are closed and blocked,
    study apps, the desktop and the NT6 safety exceptions stay available.
    """
    _require_parent_transport(request)
    _require_same_origin(request)
    if get_child_for_parent(db, auth_session.parent_id, child_id) is None:
        raise HTTPException(status_code=404, detail="child_not_found")
    try:
        cipher = DataCipher.from_environment()
        has_games = any(rule.group_id == "games" for rule in _application_rules(db, child_id, cipher))
        before = _manual_lock_state(db, child_id)
        if before["locked"] == (action == "lock") and before["status"] in {"pending", "received", "applied"}:
            return {**before, "devices": None, "message": (
                ("Trò chơi đang được khoá." if has_games else _NO_GAMES_WARNING)
                if action == "lock" else "Trò chơi đang mở theo chính sách."
            )}
        devices = [
            device for device in list_devices_for_parent(db, auth_session.parent_id, child_id=child_id)
            if device.revoked_at is None
        ]
        if not devices:
            raise HTTPException(status_code=409, detail="no_paired_device")
        current = datetime.now(timezone.utc)
        for device in devices:
            db.add(Command(
                child_id=child_id,
                device_id=device.id,
                command_type=action,
                payload={},
                status="pending",
                created_at=current,
                expires_at=current + MANUAL_LOCK_COMMAND_TTL,
            ))
        record_change(
            db,
            cipher=cipher,
            request=request,
            parent_id=auth_session.parent_id,
            action="child.manual_lock",
            object_type="child",
            object_id=child_id,
            before={"locked": bool(before["locked"])},
            after={"locked": action == "lock", "devices": len(devices)},
            created_at=current,
        )
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except (RuntimeError, ValueError, CiphertextIntegrityError) as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail="manual_lock_unavailable") from exc
    state = _manual_lock_state(db, child_id)
    message = (
        "Đã gửi lệnh khoá trò chơi. Máy của trẻ đóng trò chơi trong vài giây khi đang kết nối; "
        "ứng dụng học tập và đường cứu hộ vẫn dùng được."
        if action == "lock"
        else "Đã gửi lệnh mở khoá. Trò chơi dùng lại được theo hạn mức và lịch tuần."
    )
    if action == "lock" and not has_games:
        message = f"Đã gửi lệnh khoá. {_NO_GAMES_WARNING}"
    return {**state, "devices": len(devices), "message": message}


def _open_reported_domain(
    db: Session, *, cipher: DataCipher, request: Request, parent_id: str, child_id: str, domain: str,
) -> None:
    """Move a wrongly blocked site to the always-allowed list as a new signed, audited policy."""
    value, version = latest_policy_snapshot(db, child_id, "domains", cipher)
    current = DomainFilterPolicy.model_validate(value or {})
    if domain in current.allowed_domains:
        return
    updated = DomainFilterPolicy(
        blocked_domains=[item for item in current.blocked_domains if item != domain],
        allowed_domains=[*current.allowed_domains, domain],
    )
    signing_key, signing_key_id = policy_signing_key_from_environment()
    policy = save_domain_filter_policy_version(
        db, parent_id=parent_id, child_id=child_id, domain_policy=updated,
        data_cipher=cipher, signing_key=signing_key, signing_key_id=signing_key_id,
    )
    record_change(
        db, cipher=cipher, request=request, parent_id=parent_id,
        action="policy.domains.update", object_type="child_policy", object_id=child_id,
        before={"value": value, "policy_version": version},
        after={"value": updated.model_dump(mode="json"), "policy_version": policy.version},
    )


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
    payload: NotePayload | None = None,
    auth_session: AuthSession = Depends(_require_parent_csrf),
    db: Session = Depends(get_db),
) -> RequestDecisionResponse:
    """Record one parent decision; approving a false-block report also opens that site."""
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
                    message = "Quyết định này đã được lưu trước đó."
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
        if payload is not None:
            save_note(db, cipher, child_id=child_id, kind=internal_type, ref_id=source_event_id or source_report_id,
                      author="parent", text=payload.note)
        if internal_type == "false_block":
            report.status = decision
            if decision == "approved":
                domain = cipher.decrypt_text(
                    EncryptedValue(report.domain_ciphertext, report.domain_nonce, report.domain_key_id),
                    purpose="false_block_reports.domain",
                )
                _open_reported_domain(
                    db, cipher=cipher, request=request, parent_id=auth_session.parent_id,
                    child_id=child_id, domain=domain,
                )
                message = f"Đã cho phép {domain}. Máy của trẻ mở được trang này khi nhận cài đặt mới."
            else:
                message = "Đã từ chối. Trang web vẫn bị chặn."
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
    except (RuntimeError, ValueError, CiphertextIntegrityError, InvalidPolicyPayload) as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail="request_decision_unavailable") from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="request_already_decided") from exc

    return RequestDecisionResponse(decision_id=review.id, decision=decision, message=message)
