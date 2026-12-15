"""Parent-facing audit history scoped to one owned child profile."""

from __future__ import annotations

import json
from datetime import timezone
from ipaddress import ip_address
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.database_dependencies import get_db
from app.models import AuditRecord, AuthSession
from app.repositories import get_child_for_parent
from app.security.data_cipher import CiphertextIntegrityError, DataCipher, EncryptedValue
from app.security.sessions import SESSION_COOKIE_NAME, get_active_session
from app.services.audit_log import child_audit_scope, decrypt_audit_value
from app.services.usage_reports import REPORT_TZ
from app.deployment import install_template_globals


router = APIRouter(tags=["parent audit history"])
_templates = Jinja2Templates(directory=str(Path(__file__).resolve().parents[2] / "templates"))
install_template_globals(_templates)
_ACTION_LABELS = {
    "device.enroll": "Ghép thiết bị",
    "policy.quota.update": "Thay đổi hạn mức",
    "policy.time_pause.update": "Tạm dừng hoặc áp dụng lại giới hạn thời gian",
    "policy.weekly_schedule.update": "Thay đổi lịch tuần",
    "policy.applications.update": "Thay đổi luật ứng dụng",
    "policy.domains.update": "Thay đổi danh sách trang web",
    "request.extra_time.decision": "Quyết định yêu cầu thêm giờ",
    "request.false_block.decision": "Quyết định báo chặn nhầm",
    "child.manual_lock": "Khoá ngay / mở khoá trò chơi",
    "device.rename": "Đổi tên thiết bị",
    "device.remove": "Gỡ thiết bị",
    "child.exit_code": "Đặt / đổi / xoá mã thoát agent",
    "child.profile.create": "Tạo hồ sơ",
    "policy.protection.update": "Thay đổi lọc theo nhóm và trang luôn mở",
    "reward.assign": "Giao nhiệm vụ thưởng giờ",
    "reward.decision": "Duyệt / từ chối nhiệm vụ thưởng giờ",
}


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


@router.get(
    "/parent/children/{child_id}/audit",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def get_child_audit_page(
    child_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> Response:
    """Show the latest 100 encrypted audit records for an owned child and devices."""
    _require_parent_transport(request)
    token = request.cookies.get(SESSION_COOKIE_NAME, "")
    auth_session: AuthSession | None = get_active_session(db, token)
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
        rows = db.scalars(
            select(AuditRecord)
            .where(child_audit_scope(auth_session.parent_id, child_id))
            .order_by(desc(AuditRecord.created_at), desc(AuditRecord.id))
            .limit(100)
        ).all()
        entries = []
        for row in rows:
            created_at = row.created_at
            if created_at.tzinfo is None or created_at.utcoffset() is None:
                created_at = created_at.replace(tzinfo=timezone.utc)
            ip_text = decrypt_audit_value(
                cipher, row.ip_ciphertext, row.ip_nonce, row.value_key_id, field="ip"
            )
            before_text = (
                decrypt_audit_value(
                    cipher, row.before_ciphertext, row.before_nonce, row.value_key_id, field="before"
                )
                if row.before_ciphertext is not None and row.before_nonce is not None
                else "null"
            )
            after_text = (
                decrypt_audit_value(
                    cipher, row.after_ciphertext, row.after_nonce, row.value_key_id, field="after"
                )
                if row.after_ciphertext is not None and row.after_nonce is not None
                else "null"
            )
            before_value = json.loads(before_text)
            after_value = json.loads(after_text)
            entries.append(
                {
                    "actor": "Phụ huynh" if row.actor_type == "parent" else row.actor_type,
                    "actor_id": row.actor_id,
                    "action": _ACTION_LABELS.get(row.action, row.action),
                    "action_code": row.action,
                    "object_type": row.object_type,
                    "object_id": row.object_id,
                    "ip": ip_text,
                    "before": json.dumps(before_value, ensure_ascii=False, indent=2, sort_keys=True),
                    "after": json.dumps(after_value, ensure_ascii=False, indent=2, sort_keys=True),
                    "created_at": created_at.astimezone(REPORT_TZ).strftime("%d/%m/%Y %H:%M:%S"),
                }
            )
    except (RuntimeError, ValueError, CiphertextIntegrityError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=503, detail="audit_log_unavailable") from exc

    response = _templates.TemplateResponse(
        request=request,
        name="parent_audit.html",
        context={
            "child_id": child_id,
            "child_name": child_name,
            "entries": entries,
            "has_entries": bool(entries),
            "report_timezone": "Giờ Việt Nam (UTC+7)",
        },
    )
    response.headers["Cache-Control"] = "no-store"
    return response
