"""Scoped read-only handoff routes for the child-facing report and rule history."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from ipaddress import ip_address
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.templating import Jinja2Templates
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.database_dependencies import get_db
from app.models import AuditRecord, AuthSession, Child, ChildViewSession, RewardTask
from app.repositories import get_child_for_parent
from app.routes.parent_usage_reports import build_child_report_context
from app.services.child_voice import request_notes
from app.services.parent_overview import child_policy_summary
from app.routes.reward_tasks import _device
from app.security.child_view_sessions import (
    CHILD_VIEW_COOKIE_NAME,
    CHILD_VIEW_TTL,
    get_active_child_view_session,
    issue_child_view_session,
    revoke_child_view_session,
)
from app.security.csrf import require_csrf
from app.security.data_cipher import CiphertextIntegrityError, DataCipher, EncryptedValue
from app.security.sessions import SESSION_COOKIE_NAME
from app.services.audit_log import child_audit_scope, decrypt_audit_value
from app.services.reward_tasks import task_view
from app.services.rule_changes import change_rows
from app.services.usage_reports import REPORT_TZ
from app.deployment import install_template_globals


router = APIRouter(tags=["child view"])
_templates = Jinja2Templates(directory=str(Path(__file__).resolve().parents[2] / "templates"))
install_template_globals(_templates)
_require_parent_csrf = require_csrf(get_db)
_bearer = HTTPBearer(auto_error=False)
_POLICY_ACTIONS = {
    "policy.quota.update": "Giờ dùng máy mỗi ngày",
    "policy.weekly_schedule.update": "Khung giờ được dùng máy",
    "policy.applications.update": "Ứng dụng",
    "policy.domains.update": "Trang web",
    "policy.protection.update": "Các nhóm trang web",
    "child.manual_lock": "Khoá trò chơi",
    "child.exit_code": "Mã thoát ứng dụng",
    "device.enroll": "Ghép máy tính",
    "device.rename": "Tên máy tính",
    "device.remove": "Gỡ máy tính",
    "request.extra_time.decision": "Yêu cầu xin thêm giờ",
    "request.false_block.decision": "Báo chặn nhầm",
    "reward.assign": "Nhiệm vụ thưởng giờ",
    "reward.decision": "Duyệt nhiệm vụ thưởng giờ",
}
_CATEGORY_LABELS = {
    "education": "Giáo dục", "entertainment": "Giải trí", "social": "Mạng xã hội",
    "games": "Trò chơi", "age_inappropriate": "Không phù hợp lứa tuổi",
}
_ACCESS_LABELS = {"ALLOW": "cho phép", "LIMIT": "theo hạn mức và lịch", "BLOCK": "chặn"}
_STATUS_LABELS = {
    "pending": "đang chờ", "assigned": "đã giao", "submitted": "em đã báo xong",
    "approved": "đồng ý", "rejected": "chưa đồng ý",
}
_DAY_NAMES = ("Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật")


def _require_loopback_or_https(request: Request) -> None:
    if request.url.scheme == "https":
        return
    peer = request.client.host if request.client else ""
    try:
        loopback = ip_address(peer).is_loopback
    except ValueError:
        loopback = False
    if not loopback:
        raise HTTPException(status_code=400, detail="https_required_for_child_view")


def _require_same_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if not origin:
        raise HTTPException(status_code=403, detail="origin_required")
    parts = origin.split("://", maxsplit=1)
    base = str(request.base_url).rstrip("/")
    if len(parts) != 2 or f"{parts[0]}://{parts[1]}".lower() != base.lower():
        raise HTTPException(status_code=403, detail="cross_origin_request_rejected")


def _set_child_cookie(response: Response, token: str, request: Request) -> None:
    response.set_cookie(
        key=CHILD_VIEW_COOKIE_NAME,
        value=token,
        max_age=int(CHILD_VIEW_TTL.total_seconds()),
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="strict",
        path="/child-view",
    )


def _delete_child_cookie(response: Response, request: Request) -> None:
    response.delete_cookie(
        key=CHILD_VIEW_COOKIE_NAME,
        path="/child-view",
        secure=request.url.scheme == "https",
        httponly=True,
        samesite="strict",
    )


def _child_session_or_redirect(request: Request, db: Session) -> ChildViewSession | Response:
    token = request.cookies.get(CHILD_VIEW_COOKIE_NAME, "")
    child_session = get_active_child_view_session(db, token)
    if child_session is None:
        response = RedirectResponse("/auth/login", status_code=status.HTTP_303_SEE_OTHER)
        _delete_child_cookie(response, request)
        return response
    if get_child_for_parent(db, child_session.parent_id, child_session.child_id) is None:
        revoke_child_view_session(db, token)
        db.commit()
        response = RedirectResponse("/auth/login", status_code=status.HTTP_303_SEE_OTHER)
        _delete_child_cookie(response, request)
        return response
    return child_session


@router.post(
    "/parent/children/{child_id}/child-view",
    include_in_schema=False,
)
def start_child_view(
    child_id: str,
    request: Request,
    auth_session: AuthSession = Depends(_require_parent_csrf),
    db: Session = Depends(get_db),
) -> Response:
    """Hand this browser to one read-only child view for at most 30 minutes."""
    _require_loopback_or_https(request)
    _require_same_origin(request)
    if get_child_for_parent(db, auth_session.parent_id, child_id) is None:
        raise HTTPException(status_code=404, detail="child_not_found")
    token, _ = issue_child_view_session(db, parent_id=auth_session.parent_id, child_id=child_id)
    db.commit()
    response = RedirectResponse("/child-view/report", status_code=status.HTTP_303_SEE_OTHER)
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        secure=request.url.scheme == "https",
        httponly=True,
        samesite="lax",
    )
    _set_child_cookie(response, token, request)
    response.headers["Cache-Control"] = "no-store"
    return response


@router.get("/child-view/report", response_class=HTMLResponse, include_in_schema=False)
def get_child_view_report(request: Request, db: Session = Depends(get_db)) -> Response:
    _require_loopback_or_https(request)
    child_session = _child_session_or_redirect(request, db)
    if isinstance(child_session, Response):
        return child_session
    child = get_child_for_parent(db, child_session.parent_id, child_session.child_id)
    if child is None:
        revoke_child_view_session(db, request.cookies.get(CHILD_VIEW_COOKIE_NAME, ""))
        db.commit()
        response = RedirectResponse("/auth/login", status_code=status.HTTP_303_SEE_OTHER)
        _delete_child_cookie(response, request)
        return response
    try:
        cipher = DataCipher.from_environment()
        child_name = cipher.decrypt_text(
            EncryptedValue(child.display_name_ciphertext, child.display_name_nonce, child.display_name_key_id),
            purpose="children.display_name",
        )
        context = build_child_report_context(db, child.id, child_name, cipher)
        context["saved_rules"] = child_policy_summary(db, cipher, child.id)
    except (RuntimeError, ValueError, CiphertextIntegrityError) as exc:
        raise HTTPException(status_code=503, detail="child_report_unavailable") from exc
    response = _templates.TemplateResponse(
        request=request,
        name="child_friendly_report.html",
        context={**context, "viewer_mode": "child"},
    )
    response.headers["Cache-Control"] = "no-store"
    return response


def _summarize_policy(action: str, snapshot_text: str) -> str:
    snapshot = json.loads(snapshot_text)
    if snapshot is None:
        return "Chưa có luật trước đó." if action.startswith("policy.") else "Chưa có."
    if action == "child.exit_code":
        return "Đã đặt mã." if snapshot.get("exit_code_set") else "Không có mã."
    if action == "device.enroll":
        return "Máy tính được ghép với hồ sơ của em."
    if action == "device.remove":
        name = snapshot.get("name") or "Máy tính"
        return f"{name}: {'đang ghép' if snapshot.get('paired') else 'đã gỡ khỏi hồ sơ của em'}."
    if action == "device.rename":
        return snapshot.get("name") or "Chưa đặt tên."
    if action.startswith("request."):
        return f"Trạng thái: {_STATUS_LABELS.get(snapshot.get('status'), 'đang chờ')}."
    if action.startswith("reward."):
        return (
            f"{snapshot.get('title')}: thưởng {snapshot.get('reward_minutes')} phút, "
            f"{_STATUS_LABELS.get(snapshot.get('status'), 'đang chờ')}."
        )
    if action == "child.manual_lock":
        return (
            "Trò chơi bị khoá. Ứng dụng học tập vẫn dùng được." if snapshot.get("locked")
            else "Trò chơi mở theo hạn mức và lịch."
        )
    value = snapshot.get("value")
    version = snapshot.get("policy_version")
    if value is None:
        return "Chưa có luật trước đó." if version is None else f"Phiên bản {version}: không có luật loại này."
    prefix = f"Phiên bản {version}: " if version is not None else ""
    if action == "policy.quota.update":
        return (
            f"{prefix}Ngày thường {value.get('weekday_minutes', 0)} phút; "
            f"cuối tuần {value.get('weekend_minutes', 0)} phút."
        )
    if action == "policy.weekly_schedule.update":
        days = value.get("days", [])
        daily_summary = []
        for day_index, row in enumerate(days[:7]):
            ranges = []
            start = None
            for slot_index in range(len(row) + 1):
                allowed = slot_index < len(row) and bool(row[slot_index])
                if allowed and start is None:
                    start = slot_index
                elif not allowed and start is not None:
                    ranges.append(f"{start // 2:02d}:{(start % 2) * 30:02d}–{slot_index // 2:02d}:{(slot_index % 2) * 30:02d}")
                    start = None
            daily_summary.append(f"{_DAY_NAMES[day_index]}: {', '.join(ranges) if ranges else 'không có giờ được phép'}")
        return prefix + "\n".join(daily_summary)
    if action == "policy.applications.update":
        rules = value.get("rules", [])
        details = [
            f"{rule.get('process_name', 'Ứng dụng')}: "
            f"{'cho phép' if rule.get('action') == 'allow' else 'chặn'}"
            + (f", nhóm {'Học tập' if rule.get('group_id') == 'study' else 'Trò chơi'}"
               if rule.get("group_id") in {"study", "games"} else "")
            for rule in rules
        ]
        study_limit = value.get("study_limit_minutes")
        games_limit = value.get("games_limit_minutes", 45)
        study_label = "không giới hạn" if study_limit is None else f"{study_limit} phút/ngày"
        summary = details or ["Không có luật ứng dụng."]
        summary.append(f"Ngân sách nhóm: Học tập {study_label}; Trò chơi {games_limit} phút/ngày.")
        return prefix + "\n".join(summary)
    if action == "policy.protection.update":
        categories = value.get("category_filter")
        lines = [
            f"{_CATEGORY_LABELS[code]}: {_ACCESS_LABELS[access]}"
            for code, access in categories.items() if code in _CATEGORY_LABELS
        ] if categories else ["Không lọc theo nhóm."]
        safety = value.get("safety_exception_policy") or {}
        always = [*safety.get("school_portal_domains", []), *safety.get("rescue_service_domains", [])]
        lines.append(f"Trang luôn mở: {', '.join(always) or 'chưa có'}.")
        return prefix + "\n".join(lines)
    if action == "policy.domains.update":
        blocked = ", ".join(value.get("blocked_domains", [])) or "không có"
        allowed = ", ".join(value.get("allowed_domains", [])) or "không có"
        return f"{prefix}Chặn: {blocked}. Cho phép: {allowed}."
    return prefix + "Có cập nhật luật."


def child_policy_entries(db: Session, parent_id: str, child_id: str, cipher: DataCipher) -> list[dict[str, str]]:
    """Describe, in the child's words, the latest 100 changes an adult made to this profile."""
    rows = db.scalars(
        select(AuditRecord)
        .where(child_audit_scope(parent_id, child_id), AuditRecord.action.in_(tuple(_POLICY_ACTIONS)))
        .order_by(desc(AuditRecord.created_at), desc(AuditRecord.id))
        .limit(100)
    ).all()
    entries = []
    for row in rows:
        created_at = row.created_at
        if created_at.tzinfo is None or created_at.utcoffset() is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        before = decrypt_audit_value(
            cipher, row.before_ciphertext, row.before_nonce, row.value_key_id, field="before"
        ) if row.before_ciphertext is not None and row.before_nonce is not None else "null"
        after = decrypt_audit_value(
            cipher, row.after_ciphertext, row.after_nonce, row.value_key_id, field="after"
        ) if row.after_ciphertext is not None and row.after_nonce is not None else "null"
        entries.append(
            {
                "change": _POLICY_ACTIONS[row.action],
                "created_at": created_at.astimezone(REPORT_TZ).strftime("%d/%m/%Y %H:%M:%S"),
                "before": _summarize_policy(row.action, before),
                "after": _summarize_policy(row.action, after),
                "action": row.action,
                "rows": change_rows(row.action, json.loads(before), json.loads(after)),
            }
        )
    return entries


@router.get("/child-view/changes", response_class=HTMLResponse, include_in_schema=False)
def get_child_view_policy_history(request: Request, db: Session = Depends(get_db)) -> Response:
    """Show a child-safe projection of policy changes for the bound child only."""
    _require_loopback_or_https(request)
    child_session = _child_session_or_redirect(request, db)
    if isinstance(child_session, Response):
        return child_session
    try:
        cipher = DataCipher.from_environment()
        entries = child_policy_entries(db, child_session.parent_id, child_session.child_id, cipher)
    except (RuntimeError, ValueError, CiphertextIntegrityError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=503, detail="child_policy_history_unavailable") from exc
    response = _templates.TemplateResponse(
        request=request,
        name="child_policy_history.html",
        context={"entries": entries, "has_entries": bool(entries)},
    )
    response.headers["Cache-Control"] = "no-store"
    return response


def _child_requests(db: Session, cipher: DataCipher, child_id: str, rows: list[dict[str, object]]) -> list[dict[str, object]]:
    """The child's latest requests of all three kinds with the words both sides wrote."""
    requests = [dict(row) for row in rows[:20]]
    for task in db.scalars(
        select(RewardTask)
        .where(RewardTask.child_id == child_id, RewardTask.submitted_at.is_not(None))
        .order_by(desc(RewardTask.submitted_at), desc(RewardTask.id))
        .limit(10)
    ):
        view = task_view(task, cipher)
        submitted = task.submitted_at if task.submitted_at.tzinfo else task.submitted_at.replace(tzinfo=timezone.utc)
        requests.append({
            "kind": "Nhiệm vụ", "subject": view["title"], "note_kind": "reward", "ref_id": task.id,
            "status": "pending" if task.status == "submitted" else task.status,
            "requested_at": submitted.astimezone(REPORT_TZ).strftime("%d/%m/%Y %H:%M:%S"),
        })
    for kind in ("extra_time", "false_block", "reward"):
        same = [item for item in requests if item["note_kind"] == kind]
        notes = request_notes(db, cipher, child_id, kind, [item["ref_id"] for item in same])
        for item in same:
            item.update(notes[item["ref_id"]])
    requests.sort(key=lambda item: datetime.strptime(item["requested_at"], "%d/%m/%Y %H:%M:%S"), reverse=True)
    keys = ("kind", "subject", "status", "requested_at", "child_note", "parent_note")
    return [{key: item[key] for key in keys} for item in requests[:20]]


@router.get("/device/child-report")
def get_device_child_report(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Give the child's own tray the figures its parent sees, without a parent session."""
    _require_loopback_or_https(request)
    device = _device(credentials, db)
    child = db.get(Child, device.child_id)
    try:
        cipher = DataCipher.from_environment()
        report = build_child_report_context(db, child.id, "", cipher)
        changes = child_policy_entries(db, child.parent_id, child.id, cipher)
        requests = _child_requests(db, cipher, child.id, report["requests"])
    except (RuntimeError, ValueError, CiphertextIntegrityError) as exc:
        raise HTTPException(status_code=503, detail="child_report_unavailable") from exc
    return {
        "date": report["today_date"],
        "today": report["today_duration"],
        "since": report["window_start"],
        "apps": [{"name": item["name"], "duration": item["duration"]} for item in report["apps"]],
        "domains": [{"name": item["domain"], "count": item["count"]} for item in report["domains"]],
        "blocked_apps": report["blocked_app_count"],
        "blocked_domains": report["blocked_domain_count"],
        "blocks": [{key: item[key] for key in ("kind", "subject", "occurred_at")} for item in report["blocks"][:20]],
        "requests": requests,
        # Decisions on requests and tasks already appear, with both notes, in ``requests``.
        "changes": [
            {**{key: str(item[key])[:600] for key in ("change", "created_at", "before", "after", "action")},
             "rows": item["rows"]}
            for item in changes if not item["action"].startswith(("request.", "reward."))
        ][:20],
    }


@router.post("/child-view/exit", include_in_schema=False)
def exit_child_view(request: Request, db: Session = Depends(get_db)) -> Response:
    """Revoke the active scoped view and clear its browser cookie."""
    token = request.cookies.get(CHILD_VIEW_COOKIE_NAME, "")
    if token:
        revoke_child_view_session(db, token)
        db.commit()
    response = RedirectResponse("/auth/login", status_code=status.HTTP_303_SEE_OTHER)
    _delete_child_cookie(response, request)
    response.headers["Cache-Control"] = "no-store"
    return response
