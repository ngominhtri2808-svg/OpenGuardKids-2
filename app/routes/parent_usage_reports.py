"""Parent-facing daily and weekly usage summaries."""

from __future__ import annotations

from datetime import date, datetime
from ipaddress import ip_address
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database_dependencies import get_db
from app.models import AuthSession
from app.repositories import get_child_for_parent
from app.security.data_cipher import CiphertextIntegrityError, DataCipher, EncryptedValue
from app.security.sessions import SESSION_COOKIE_NAME, get_active_session
from app.services.parent_overview import child_policy_summary, latest_policy_figures
from app.services.usage_reports import (
    build_block_request_report,
    build_top_apps_report,
    build_top_domains_report,
    build_usage_report,
    daily_columns,
    REPORT_TZ,
)
from app.deployment import install_template_globals


router = APIRouter(tags=["parent usage reports"])
_templates = Jinja2Templates(directory=str(Path(__file__).resolve().parents[2] / "templates"))
install_template_globals(_templates)


def build_child_report_context(db: Session, child_id: str, child_name: str, cipher: DataCipher) -> dict[str, object]:
    """Build the shared report context used by parent and child-view pages."""
    today = datetime.now(REPORT_TZ).date()
    usage = build_usage_report(db, child_id, today=today)
    apps = build_top_apps_report(
        db,
        child_id,
        decode_subject=lambda c, n, k: cipher.decrypt_text(
            EncryptedValue(c, n, k), purpose="usage_events.subject"
        ),
        today=today,
    )
    domains = build_top_domains_report(
        db,
        child_id,
        decode_subject=lambda c, n, k: cipher.decrypt_text(
            EncryptedValue(c, n, k), purpose="usage_events.subject"
        ),
        today=today,
    )

    def decode_activity_subject(ciphertext: bytes, nonce: bytes, key_id: str, purpose: str) -> str:
        return cipher.decrypt_text(EncryptedValue(ciphertext, nonce, key_id), purpose=purpose)

    activity = build_block_request_report(db, child_id, decode_subject=decode_activity_subject, today=today)
    today_record = next((item for item in usage["daily"] if item["date"] == today.isoformat()), None)
    return {
        "child_id": child_id,
        "child_name": child_name,
        "today_label": f"Thứ {today.weekday() + 2}" if today.weekday() < 6 else "Chủ nhật",
        "today_date": today.strftime("%d/%m/%Y"),
        "today_duration": today_record["duration"] if today_record else "0 giây",
        "has_today_usage": bool(today_record and today_record["seconds"]),
        "apps": apps["apps"],
        "domains": domains["domains"],
        "blocked_total": activity["blocked_total"],
        "requests": activity["requests"],
        "blocks": activity["blocks"],
        "blocked_app_count": activity["blocked_app_count"],
        "blocked_domain_count": activity["blocked_domain_count"],
        "has_blocks": activity["has_blocks"],
        "has_requests": activity["has_requests"],
        "has_apps": apps["has_usage"],
        "has_domains": domains["has_usage"],
        "window_start": apps["window_start"].strftime("%d/%m/%Y"),
        "window_end": apps["window_end"].strftime("%d/%m/%Y"),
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
    "/parent/children/{child_id}/usage",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def get_child_usage_report(
    child_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> Response:
    """Show the owning parent seven daily and eight weekly usage buckets."""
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
            EncryptedValue(
                child.display_name_ciphertext,
                child.display_name_nonce,
                child.display_name_key_id,
            ),
            purpose="children.display_name",
        )

        report = build_usage_report(db, child_id)
        limits = {
            str(item["date"]): latest_policy_figures(db, cipher, child_id, date.fromisoformat(str(item["date"])))["limit_seconds"]
            for item in report["daily"]
        }
        columns = daily_columns(report["daily"], limits)
    except (RuntimeError, ValueError, CiphertextIntegrityError) as exc:
        raise HTTPException(status_code=503, detail="usage_report_unavailable") from exc

    response = _templates.TemplateResponse(
        request=request,
        name="parent_usage_report.html",
        context={
            "child_id": child_id,
            "child_name": child_name,
            "daily": report["daily"],
            "daily_columns": columns,
            "has_limits": any(value for value in limits.values()),
            "weekly": report["weekly"],
            "daily_total": report["daily_total"],
            "weekly_total": report["weekly_total"],
            "report_timezone": "Giờ Việt Nam (UTC+7)",
            "has_usage": report["has_usage"],
        },
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@router.get(
    "/parent/children/{child_id}/usage/apps",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def get_child_top_apps_report(
    child_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> Response:
    """Show the ten apps with the most completed-session duration."""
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
            EncryptedValue(
                child.display_name_ciphertext,
                child.display_name_nonce,
                child.display_name_key_id,
            ),
            purpose="children.display_name",
        )

        def decode_subject(ciphertext: bytes, nonce: bytes, key_id: str) -> str:
            return cipher.decrypt_text(
                EncryptedValue(ciphertext, nonce, key_id),
                purpose="usage_events.subject",
            )

        report = build_top_apps_report(db, child_id, decode_subject=decode_subject)
    except (RuntimeError, ValueError, CiphertextIntegrityError) as exc:
        raise HTTPException(status_code=503, detail="usage_report_unavailable") from exc

    response = _templates.TemplateResponse(
        request=request,
        name="parent_top_apps_report.html",
        context={
            "child_id": child_id,
            "child_name": child_name,
            "apps": report["apps"],
            "has_usage": report["has_usage"],
            "total_apps": report["total_apps"],
            "top_total": report["top_total"],
            "window_start": report["window_start"].strftime("%d/%m/%Y"),
            "window_end": report["window_end"].strftime("%d/%m/%Y"),
        },
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@router.get(
    "/parent/children/{child_id}/usage/domains",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def get_child_top_domains_report(
    child_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> Response:
    """Show the ten most frequently queried canonical domains."""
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
            EncryptedValue(
                child.display_name_ciphertext,
                child.display_name_nonce,
                child.display_name_key_id,
            ),
            purpose="children.display_name",
        )

        def decode_subject(ciphertext: bytes, nonce: bytes, key_id: str) -> str:
            return cipher.decrypt_text(
                EncryptedValue(ciphertext, nonce, key_id),
                purpose="usage_events.subject",
            )

        report = build_top_domains_report(db, child_id, decode_subject=decode_subject)
    except (RuntimeError, ValueError, CiphertextIntegrityError) as exc:
        raise HTTPException(status_code=503, detail="usage_report_unavailable") from exc

    response = _templates.TemplateResponse(
        request=request,
        name="parent_top_domains_report.html",
        context={
            "child_id": child_id,
            "child_name": child_name,
            "domains": report["domains"],
            "has_usage": report["has_usage"],
            "total_domains": report["total_domains"],
            "total_queries": report["total_queries"],
            "top_queries": report["top_queries"],
            "window_start": report["window_start"].strftime("%d/%m/%Y"),
            "window_end": report["window_end"].strftime("%d/%m/%Y"),
        },
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@router.get(
    "/parent/children/{child_id}/reports/blocks",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def get_child_block_request_report(
    child_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> Response:
    """Show recent block counts/events and child requests for the owning parent."""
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
            EncryptedValue(
                child.display_name_ciphertext,
                child.display_name_nonce,
                child.display_name_key_id,
            ),
            purpose="children.display_name",
        )

        def decode_subject(ciphertext: bytes, nonce: bytes, key_id: str, purpose: str) -> str:
            return cipher.decrypt_text(EncryptedValue(ciphertext, nonce, key_id), purpose=purpose)

        report = build_block_request_report(db, child_id, decode_subject=decode_subject)
    except (RuntimeError, ValueError, CiphertextIntegrityError) as exc:
        raise HTTPException(status_code=503, detail="block_request_report_unavailable") from exc

    response = _templates.TemplateResponse(
        request=request,
        name="parent_block_request_report.html",
        context={
            "child_id": child_id,
            "child_name": child_name,
            "blocked_app_count": report["blocked_app_count"],
            "blocked_domain_count": report["blocked_domain_count"],
            "blocked_total": report["blocked_total"],
            "blocks": report["blocks"],
            "time_events": report["time_events"],
            "requests": report["requests"],
            "has_blocks": report["has_blocks"],
            "has_requests": report["has_requests"],
            "window_start": report["window_start"].strftime("%d/%m/%Y"),
            "window_end": report["window_end"].strftime("%d/%m/%Y"),
        },
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@router.get(
    "/parent/children/{child_id}/child-report",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def get_child_friendly_report(
    child_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> Response:
    """Render a child-friendly, read-only view of the owning parent's reports."""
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
            EncryptedValue(
                child.display_name_ciphertext,
                child.display_name_nonce,
                child.display_name_key_id,
            ),
            purpose="children.display_name",
        )

        context = build_child_report_context(db, child_id, child_name, cipher)
        context["saved_rules"] = child_policy_summary(db, cipher, child_id)
    except (RuntimeError, ValueError, CiphertextIntegrityError) as exc:
        raise HTTPException(status_code=503, detail="child_report_unavailable") from exc

    response = _templates.TemplateResponse(
        request=request,
        name="child_friendly_report.html",
        context={**context, "viewer_mode": "parent"},
    )
    response.headers["Cache-Control"] = "no-store"
    return response
