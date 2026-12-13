"""Standalone, mock-data parent dashboard for responsive UI review.

Run with ``uvicorn app.dashboard_demo:app --host 0.0.0.0 --port 8765``.
This app deliberately does not mount the API or read the real store.
"""

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pathlib import Path
from app.exit_code import is_valid_code
from app.deployment import install_template_globals, render_static_page
from app.schemas.category_filter import CATEGORY_FIELDS, CategoryFilterPolicy
from app.schemas.safety import SafetyExceptionPolicy


app = FastAPI(
    title="OpenGuard Kids — Dashboard demo",
    description="Responsive UI preview using sample data only; no real child data or controls.",
    docs_url=None,
    redoc_url=None,
)
app.mount(
    "/static",
    StaticFiles(directory=str(Path(__file__).resolve().parent.parent / "static")),
    name="static",
)
class _DemoTemplates(Jinja2Templates):
    """``?child=demo-child-2`` shows the same sample page for the second child."""

    def TemplateResponse(self, *args, **kwargs):
        context = kwargs.get("context") or {}
        if "child_id" in context and kwargs["request"].query_params.get("child") == "demo-child-2":
            kwargs["context"] = {**context, "child_id": "demo-child-2", "child_name": "Gia Bảo (demo)"}
        return super().TemplateResponse(*args, **kwargs)


templates = _DemoTemplates(directory=str(Path(__file__).resolve().parent.parent / "templates"))
install_template_globals(templates)


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def parent_dashboard(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name="parent_dashboard.html",
        context={
            "child_name": "Minh Anh (demo)",
            "device_name": "Máy tính học tập (demo)",
            "device_status": "Đang kết nối · cập nhật 1 phút trước",
            "used_minutes": 85,
            "daily_limit_minutes": 180,
            "today_label": "Hôm nay",
            "activities": [
                {"name": "Học tập", "detail": "hoclieu.example · 42 phút", "tone": "green"},
                {"name": "Giải trí", "detail": "video.example · 28 phút", "tone": "blue"},
                {"name": "Đã chặn", "detail": "game.example · theo lịch học", "tone": "orange"},
            ],
        },
    )


@app.get("/quota", response_class=HTMLResponse, include_in_schema=False)
def quota_settings(request: Request) -> HTMLResponse:
    """Render a safe UI preview; edits are saved only in this browser demo."""
    return templates.TemplateResponse(
        request=request,
        name="quota_settings.html",
        context={"child_name": "Minh Anh (demo)"},
    )


@app.get("/parent-preview", response_class=HTMLResponse, include_in_schema=False)
def parent_dashboard_preview(request: Request) -> HTMLResponse:
    """Render the redesigned parent dashboard with isolated demo data."""
    return templates.TemplateResponse(
        request=request,
        name="parent_dashboard_real.html",
        context={
            # Same per-device shape as the real /parent/dashboard route so the
            # device list agrees with device_count.
            "children": [
                {"id": "demo-child-1", "name": "Minh Anh", "device_count": 2,
                 "manual_lock": {"locked": False, "status": None, "status_text": None},
                 "has_games": True,
                 "exit_code_set": True,
                 "pending": {"extra_time": 1, "false_block": 1, "reward": 1, "total": 3},
                 "pending_items": [
                    {"kind": "extra_time", "id": 101, "minutes": 15, "when": "14:30 06/12/2026"},
                    {"kind": "reward", "id": "demo-task-104", "title": "Hoàn thành bài tập Toán", "minutes": 15,
                     "when": "14:10 06/12/2026"},
                    {"kind": "false_block", "id": "205", "domain": "study.example", "when": "14:42 06/12/2026"},
                 ],
                 "today": {"used_minutes": 85, "limit_minutes": 120, "percent": 71, "online": 1},
                 "devices": [
                    {"id": "demo-device-1", "label": "a1b2c3d4", "name": "Laptop của Minh Anh",
                     "custom_name": "Laptop của Minh Anh", "enrolled_on": "02/12/2026", "revoked": False,
                     "recent": True, "quota_seconds": 5100, "policy_version": 7, "settings_current": True,
                     "received": True},
                    {"id": "demo-device-2", "label": "e5f6a7b8", "name": "Máy tính 2", "custom_name": None,
                     "enrolled_on": "05/12/2026", "revoked": False, "recent": False, "quota_seconds": None,
                     "policy_version": None, "settings_current": None, "received": True},
                 ]},
                {"id": "demo-child-2", "name": "Gia Bảo", "device_count": 1,
                 "manual_lock": {"locked": True, "status": "applied", "status_text": "máy của trẻ đã áp dụng"},
                 "has_games": False,
                 "pending": {"extra_time": 0, "false_block": 0, "reward": 0, "total": 0},
                 "today": {"used_minutes": 21, "limit_minutes": 90, "percent": 23, "online": 1},
                 "devices": [
                    {"id": "demo-device-3", "label": "c9d0e1f2", "name": "Máy tính 1", "custom_name": None,
                     "enrolled_on": "06/12/2026", "revoked": False, "recent": True, "quota_seconds": 1260,
                     "policy_version": 3, "settings_current": False, "received": True},
                 ]},
            ],
            "overview": {"children": 2, "devices": 3, "online": 2, "pending": 3, "locked": 1},
            "pending_deletions": [],
            "csrf_token": "demo-only-token",
        },
    )


@app.get("/quota-preview", response_class=HTMLResponse, include_in_schema=False)
def quota_preview(request: Request) -> HTMLResponse:
    """Render the redesigned quota page with demo policy data."""
    return templates.TemplateResponse(
        request=request,
        name="parent_quota.html",
        context={
            "child_id": "demo-child-1",
            "child_name": "Minh Anh (demo)",
            "quota": {"weekday_minutes": 180, "weekend_minutes": 240},
            "csrf_token": "demo-only-token",
        },
    )


@app.get("/install-preview", response_class=HTMLResponse, include_in_schema=False)
def install_preview(request: Request) -> HTMLResponse:
    """Render the install guide with a made-up address and codes."""
    return templates.TemplateResponse(
        request=request,
        name="parent_install.html",
        context={
            "child_id": "demo-child-1", "child_name": "Minh Anh (demo)", "csrf_token": "demo-only-token",
            "origin": "https://openguard.example",
            "details": {"pin": " ".join(["0123abcd"] * 8), "sha256": "0" * 64},
        },
    )


@app.get("/install-download-preview", response_class=HTMLResponse, include_in_schema=False)
def install_download_preview(request: Request) -> HTMLResponse:
    """The page opened on the child's computer; the demo has no file to download."""
    return templates.TemplateResponse(request=request, name="install_download.html", context={"available": True})


@app.get("/schedule-preview", response_class=HTMLResponse, include_in_schema=False)
def schedule_preview(request: Request) -> HTMLResponse:
    """Render the redesigned schedule page with demo 7x48 data."""
    day_names = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]
    time_slots = [
        {"index": index, "label": f"{index // 2:02d}:{(index % 2) * 30:02d}"}
        for index in range(48)
    ]
    schedule_days = [
        [True if index >= 32 and index <= 43 else False for index in range(48)]
        for _ in range(7)
    ]
    return templates.TemplateResponse(
        request=request,
        name="parent_schedule.html",
        context={
            "child_id": "demo-child-1",
            "child_name": "Minh Anh (demo)",
            "csrf_token": "demo-only-token",
            "policy_version": 7,
            "day_names": day_names,
            "time_slots": time_slots,
            "schedule_days": schedule_days,
        },
    )


@app.get("/applications-preview", response_class=HTMLResponse, include_in_schema=False)
def applications_preview(request: Request) -> HTMLResponse:
    """Render the redesigned applications page with demo policy data."""
    return templates.TemplateResponse(
        request=request,
        name="parent_applications.html",
        context={
            "child_id": "demo-child-1",
            "child_name": "Minh Anh (demo)",
            "csrf_token": "demo-only-token",
            "policy_version": 12,
            "study_limit_minutes": None,
            "games_limit_minutes": 45,
            "rules": [
                {
                    "app_id": "kid-study",
                    "process_name": "learning-app.exe",
                    "sha256": "a" * 64,
                    "action": "allow",
                    "group_id": "study",
                },
                {
                    "app_id": "block-game",
                    "process_name": "game-demo.exe",
                    "sha256": "b" * 64,
                    "action": "block",
                    "group_id": "games",
                },
            ],
        },
    )


@app.get("/domains-preview", response_class=HTMLResponse, include_in_schema=False)
def domains_preview(request: Request) -> HTMLResponse:
    """Render the redesigned domains page with demo policy data."""
    return templates.TemplateResponse(
        request=request,
        name="parent_domains.html",
        context={
            "child_id": "demo-child-1",
            "child_name": "Minh Anh (demo)",
            "csrf_token": "demo-only-token",
            "policy_version": 15,
            "category_enabled": True,
            "categories": [
                {"code": code, "label": label, "help": note, "access": getattr(CategoryFilterPolicy(), code)}
                for code, label, note in CATEGORY_FIELDS
            ],
            "safety": SafetyExceptionPolicy(
                school_portal_domains=["school.example"], rescue_service_domains=["tongdai111.vn"],
            ),
            "blocked_domains": ["blocked.example", "games.example"],
            "allowed_domains": ["study.example", "allowed.example"],
        },
    )


@app.get("/usage-preview", response_class=HTMLResponse, include_in_schema=False)
def usage_preview(request: Request) -> HTMLResponse:
    """Render the redesigned usage report with demo chart data."""
    daily = [
        {"label": "06/12", "duration": "1g 25p", "width_percent": 58},
        {"label": "07/12", "duration": "2g 10p", "width_percent": 88},
        {"label": "08/12", "duration": "1g 05p", "width_percent": 45},
        {"label": "09/12", "duration": "1g 40p", "width_percent": 68},
        {"label": "10/12", "duration": "2g 25p", "width_percent": 100},
        {"label": "11/12", "duration": "1g 15p", "width_percent": 52},
        {"label": "Hôm nay", "duration": "55p", "width_percent": 38},
    ]
    # Demo columns: Sun 06/12 … Sat 12/12, 90 min on weekdays, 150 min at weekends.
    from app.services.usage_reports import daily_columns, format_duration

    demo_days = [("CN", "06/12", 85, 150), ("T2", "07/12", 130, 90), ("T3", "08/12", 65, 90),
                 ("T4", "09/12", 100, 90), ("T5", "10/12", 145, 90), ("T6", "11/12", 75, 90), ("T7", "12/12", 55, 150)]
    columns = daily_columns(
        [{"label": f"{w} {d}", "date": d, "seconds": m * 60, "duration": format_duration(m * 60)} for w, d, m, _ in demo_days],
        {d: limit * 60 for _, d, _, limit in demo_days},
    )
    weekly = [
        {"label": "Tuần 43", "week_start": "19/10", "duration": "8g 30p", "width_percent": 70},
        {"label": "Tuần 44", "week_start": "26/10", "duration": "10g 05p", "width_percent": 84},
        {"label": "Tuần 45", "week_start": "02/11", "duration": "9g 15p", "width_percent": 78},
        {"label": "Tuần 46", "week_start": "09/11", "duration": "11g 20p", "width_percent": 94},
        {"label": "Tuần 47", "week_start": "16/11", "duration": "7g 40p", "width_percent": 64},
        {"label": "Tuần 48", "week_start": "23/11", "duration": "12g 10p", "width_percent": 100},
    ]
    return templates.TemplateResponse(
        request=request,
        name="parent_usage_report.html",
        context={
            "child_id": "demo-child-1",
            "child_name": "Minh Anh (demo)",
            "daily_columns": columns,
            "has_limits": True,
            "report_timezone": "Giờ Việt Nam (UTC+7)",
            "has_usage": True,
            "daily": daily,
            "weekly": weekly,
            "daily_total": "10g 55p",
            "weekly_total": "59g 00p",
        },
    )


@app.get("/top-apps-preview", response_class=HTMLResponse, include_in_schema=False)
def top_apps_preview(request: Request) -> HTMLResponse:
    """Render the top-apps report with isolated example data."""
    apps = [
        {"rank": 1, "name": "Ứng dụng học tập", "duration": "8g 20p", "width_percent": 100},
        {"rank": 2, "name": "Trình duyệt", "duration": "5g 45p", "width_percent": 69},
        {"rank": 3, "name": "Trò chơi xếp hình", "duration": "3g 10p", "width_percent": 38},
        {"rank": 4, "name": "Ứng dụng vẽ", "duration": "2g 35p", "width_percent": 31},
        {"rank": 5, "name": "Trình phát nhạc", "duration": "1g 50p", "width_percent": 22},
    ]
    return templates.TemplateResponse(
        request=request,
        name="parent_top_apps_report.html",
        context={
            "child_id": "demo-child-1",
            "child_name": "Minh Anh (demo)",
            "window_start": "01/11/2026",
            "window_end": "06/12/2026",
            "has_usage": True,
            "apps": apps,
            "total_apps": 12,
            "top_total": "21g 40p",
        },
    )


@app.get("/top-domains-preview", response_class=HTMLResponse, include_in_schema=False)
def top_domains_preview(request: Request) -> HTMLResponse:
    """Render the top-domains report with isolated example data."""
    domains = [
        {"rank": 1, "domain": "study.example", "count": 248, "width_percent": 100},
        {"rank": 2, "domain": "library.example", "count": 176, "width_percent": 71},
        {"rank": 3, "domain": "video.example", "count": 132, "width_percent": 53},
        {"rank": 4, "domain": "games.example", "count": 87, "width_percent": 35},
        {"rank": 5, "domain": "science.example", "count": 54, "width_percent": 22},
    ]
    return templates.TemplateResponse(
        request=request,
        name="parent_top_domains_report.html",
        context={
            "child_id": "demo-child-1",
            "child_name": "Minh Anh (demo)",
            "window_start": "01/11/2026",
            "window_end": "06/12/2026",
            "has_usage": True,
            "domains": domains,
            "total_domains": 23,
            "total_queries": 1240,
            "top_queries": 697,
        },
    )


@app.get("/blocks-requests-preview", response_class=HTMLResponse, include_in_schema=False)
def blocks_requests_preview(request: Request) -> HTMLResponse:
    """Render the blocks and requests report with isolated example data."""
    blocks = [
        {
            "subject": "game-demo.example",
            "kind": "Tên miền",
            "occurred_at": "06/12/2026 14:25:10",
            "device_id": "demo-device-01",
        },
        {
            "subject": "game-launcher.exe",
            "kind": "Ứng dụng",
            "occurred_at": "06/12/2026 13:02:44",
            "device_id": "demo-device-01",
        },
    ]
    requests = [
        {
            "kind": "Xin thêm 15 phút",
            "subject": "15 phút",
            "status": "pending",
            "requested_at": "06/12/2026 14:30:00",
            "device_id": "demo-device-01",
        },
        {
            "kind": "Xin thêm 15 phút",
            "subject": "15 phút",
            "status": "approved",
            "requested_at": "05/12/2026 18:12:00",
            "device_id": "demo-device-01",
        },
        {
            "kind": "Xin thêm 15 phút",
            "subject": "15 phút",
            "status": "rejected",
            "requested_at": "04/12/2026 19:03:00",
            "device_id": "demo-device-01",
        },
    ]
    return templates.TemplateResponse(
        request=request,
        name="parent_block_request_report.html",
        context={
            "child_id": "demo-child-1",
            "child_name": "Minh Anh (demo)",
            "window_start": "13/10/2026",
            "window_end": "06/12/2026",
            "blocked_total": 8,
            "blocked_app_count": 3,
            "blocked_domain_count": 5,
            "blocks": blocks,
            "time_events": [{"title": "Bắt đầu khoá", "detail": "Hạn mức trong ngày", "occurred_at": "12/12/2026 19:00:00"}],
            "requests": requests,
            "has_blocks": True,
            "has_requests": True,
        },
    )


@app.get("/extra-time-preview", response_class=HTMLResponse, include_in_schema=False)
def extra_time_preview(request: Request) -> HTMLResponse:
    """Render the extra-time requests page with isolated example data."""
    return templates.TemplateResponse(
        request=request,
        name="parent_requests.html",
        context={
            "child_id": "demo-child-1",
            "child_name": "Minh Anh (demo)",
            "csrf_token": "demo-only-token",
            "reports": [
                {
                    "report_id": 205,
                    "domain": "study.example",
                    "status": "pending",
                    "created_at": "2026-12-06T14:42:00+07:00",
                    "device_id": "demo-device-01",
                    "platform": "Windows 11 x64 (demo)",
                    "agent_version": "0.1.0-lab",
                },
                {
                    "report_id": 198,
                    "domain": "library.example",
                    "status": "approved",
                    "created_at": "2026-12-05T16:20:00+07:00",
                    "device_id": "demo-device-01",
                    "platform": "Windows 11 x64 (demo)",
                    "agent_version": "0.1.0-lab",
                },
                {
                    "report_id": 173,
                    "domain": "video.example",
                    "status": "rejected",
                    "created_at": "2026-12-03T19:05:00+07:00",
                    "device_id": "demo-device-02",
                    "platform": "Windows 10 x64 (demo)",
                    "agent_version": "0.1.0-lab",
                },
            ],
            "tasks": [
                {"id": "demo-task-1", "title": "Hoàn thành bài tập Toán", "reward_minutes": 15, "status": "submitted",
                 "submitted_at": "2026-12-06T14:10:00+07:00"},
                {"id": "demo-task-2", "title": "Dọn phòng", "reward_minutes": 10, "status": "approved",
                 "submitted_at": "2026-12-05T10:00:00+07:00"},
            ],
            "requests": [
                {
                    "event_id": 101,
                    "subject": "extra_time",
                    "minutes": 15,
                    "requested_at": "2026-12-06T14:30:00+07:00",
                    "device_id": "demo-device-01",
                    "platform": "Windows 11 x64 (demo)",
                    "agent_version": "0.1.0-lab",
                    "decision": None,
                },
                {
                    "event_id": 98,
                    "subject": "extra_time",
                    "minutes": 15,
                    "requested_at": "2026-12-05T18:12:00+07:00",
                    "device_id": "demo-device-01",
                    "platform": "Windows 11 x64 (demo)",
                    "agent_version": "0.1.0-lab",
                    "decision": "approved",
                },
                {
                    "event_id": 87,
                    "subject": "extra_time",
                    "minutes": 15,
                    "requested_at": "2026-12-04T19:03:00+07:00",
                    "device_id": "demo-device-01",
                    "platform": "Windows 11 x64 (demo)",
                    "agent_version": "0.1.0-lab",
                    "decision": "rejected",
                },
            ],
        },
    )


@app.get("/false-block-preview", response_class=HTMLResponse, include_in_schema=False)
def false_block_preview(request: Request) -> HTMLResponse:
    """Render the false-block review page with isolated example data."""
    return templates.TemplateResponse(
        request=request,
        name="parent_false_block_reports.html",
        context={
            "child_id": "demo-child-1",
            "child_name": "Minh Anh (demo)",
            "csrf_token": "demo-only-token",
            "reports": [
                {
                    "report_id": 205,
                    "domain": "study.example",
                    "status": "pending",
                    "created_at": "2026-12-06T14:42:00+07:00",
                    "device_id": "demo-device-01",
                    "platform": "Windows 11 x64 (demo)",
                    "agent_version": "0.1.0-lab",
                },
                {
                    "report_id": 198,
                    "domain": "library.example",
                    "status": "approved",
                    "created_at": "2026-12-05T16:20:00+07:00",
                    "device_id": "demo-device-01",
                    "platform": "Windows 11 x64 (demo)",
                    "agent_version": "0.1.0-lab",
                },
                {
                    "report_id": 173,
                    "domain": "video.example",
                    "status": "rejected",
                    "created_at": "2026-12-03T19:05:00+07:00",
                    "device_id": "demo-device-02",
                    "platform": "Windows 10 x64 (demo)",
                    "agent_version": "0.1.0-lab",
                },
            ],
        },
    )


@app.get("/audit-preview", response_class=HTMLResponse, include_in_schema=False)
def audit_preview(request: Request) -> HTMLResponse:
    """Render the parent audit page with isolated example data."""
    return templates.TemplateResponse(
        request=request,
        name="parent_audit.html",
        context={
            "child_id": "demo-child-1",
            "child_name": "Minh Anh",
            "report_timezone": "Giờ Việt Nam (UTC+7)",
            "has_entries": True,
            "entries": [
                {
                    "action": "Thay đổi hạn mức",
                    "actor": "Phụ huynh",
                    "actor_id": "demo-parent",
                    "action_code": "policy.quota.update",
                    "object_type": "child",
                    "object_id": "demo-child-1",
                    "ip": "127.0.0.1",
                    "created_at": "06/12/2026 14:42:00",
                    "before": '{\n  "weekday_minutes": 150,\n  "weekend_minutes": 210\n}',
                    "after": '{\n  "weekday_minutes": 180,\n  "weekend_minutes": 240\n}',
                },
                {
                    "action": "Thay đổi lịch tuần",
                    "actor": "Phụ huynh",
                    "actor_id": "demo-parent",
                    "action_code": "policy.weekly_schedule.update",
                    "object_type": "child",
                    "object_id": "demo-child-1",
                    "ip": "127.0.0.1",
                    "created_at": "05/12/2026 18:20:00",
                    "before": '{"days": "previous schedule"}',
                    "after": '{"days": "updated schedule"}',
                },
            ],
        },
    )


@app.get("/child-history-preview", response_class=HTMLResponse, include_in_schema=False)
def child_history_preview(request: Request) -> HTMLResponse:
    """Render the child-facing policy history with isolated example data."""
    return templates.TemplateResponse(
        request=request,
        name="child_policy_history.html",
        context={
            "has_entries": True,
            "entries": [
                {
                    "change": "Khoá / mở khoá trò chơi",
                    "created_at": "07/12/2026 19:05",
                    "before": "Trò chơi mở theo hạn mức và lịch.",
                    "after": "Trò chơi bị khoá. Ứng dụng học tập vẫn dùng được.",
                },
                {
                    "change": "Đổi hạn mức hằng ngày",
                    "created_at": "06/12/2026 14:42",
                    "before": "Ngày thường 150 phút; cuối tuần 210 phút.",
                    "after": "Ngày thường 180 phút; cuối tuần 240 phút.",
                },
                {
                    "change": "Cập nhật lịch sử dụng",
                    "created_at": "05/12/2026 18:20",
                    "before": "Thứ Hai: 08:00–20:00",
                    "after": "Thứ Hai: 08:00–21:00",
                },
            ],
        },
    )


@app.get("/child-report-preview", response_class=HTMLResponse, include_in_schema=False)
def child_report_preview(request: Request) -> HTMLResponse:
    """Render the child-facing report with isolated example data."""
    return templates.TemplateResponse(
        request=request,
        name="child_friendly_report.html",
        context={
            "viewer_mode": "child",
            "child_name": "Minh Anh (demo)",
            "today_label": "Chủ nhật",
            "today_date": "06/12/2026",
            "today_duration": "1 giờ 25 phút",
            "has_today_usage": True,
            "window_start": "01/11/2026",
            "window_end": "06/12/2026",
            "has_apps": True,
            "apps": [
                {"name": "Ứng dụng học tập", "duration": "8 giờ 20 phút"},
                {"name": "Trình duyệt", "duration": "5 giờ 45 phút"},
                {"name": "Trò chơi xếp hình", "duration": "3 giờ 10 phút"},
            ],
            "has_domains": True,
            "domains": [
                {"domain": "study.example", "count": 248},
                {"domain": "library.example", "count": 176},
                {"domain": "video.example", "count": 132},
            ],
            "blocked_total": 8,
            "blocked_app_count": 3,
            "blocked_domain_count": 5,
            "has_blocks": True,
            "blocks": [
                {
                    "subject": "game-demo.example",
                    "kind": "Tên miền bị chặn",
                    "occurred_at": "06/12/2026 14:25",
                },
                {
                    "subject": "game-launcher.exe",
                    "kind": "Ứng dụng bị chặn",
                    "occurred_at": "06/12/2026 13:02",
                },
            ],
            "has_requests": True,
            "requests": [
                {
                    "kind": "Xin thêm 15 phút",
                    "subject": "15 phút",
                    "requested_at": "06/12/2026 14:30",
                    "status": "pending",
                },
                {
                    "kind": "Xin thêm 15 phút",
                    "subject": "15 phút",
                    "requested_at": "05/12/2026 18:12",
                    "status": "approved",
                },
                {
                    "kind": "Xin thêm 15 phút",
                    "subject": "15 phút",
                    "requested_at": "04/12/2026 19:03",
                    "status": "rejected",
                },
            ],
        },
    )


@app.get(
    "/parent/children/{child_id}/reward-tasks/page",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def reward_tasks_preview(child_id: str, request: Request) -> HTMLResponse:
    """Render task assignment with isolated demo data."""
    child_names = {
        "demo-child-1": "Minh Anh (demo)",
        "demo-child-2": "Gia Bảo (demo)",
    }
    child_name = child_names.get(child_id)
    if child_name is None:
        raise HTTPException(status_code=404, detail="demo_child_not_found")
    return templates.TemplateResponse(
        request=request,
        name="parent_reward_tasks.html",
        context={
            "child_id": child_id,
            "child_name": child_name,
            "csrf_token": "demo-only-token",
            "demo_mode": True,
            "tasks": [
                {
                    "id": "demo-task-104",
                    "title": "Hoàn thành bài tập Toán",
                    "reward_minutes": 15,
                    "status": "submitted",
                },
                {
                    "id": "demo-task-103",
                    "title": "Đọc sách 20 phút",
                    "reward_minutes": 10,
                    "status": "assigned",
                },
                {
                    "id": "demo-task-102",
                    "title": "Dọn góc học tập",
                    "reward_minutes": 20,
                    "status": "approved",
                },
                {
                    "id": "demo-task-101",
                    "title": "Luyện đàn 15 phút",
                    "reward_minutes": 15,
                    "status": "rejected",
                },
            ],
        },
    )


@app.get("/totp-preview", response_class=HTMLResponse, include_in_schema=False)
def totp_preview(request: Request) -> HTMLResponse:
    """Render the TOTP setup screen without contacting authentication APIs."""
    return templates.TemplateResponse(
        request=request,
        name="parent_totp.html",
        context={},
    )


@app.get("/login-preview", response_class=HTMLResponse, include_in_schema=False)
def login_preview(request: Request) -> HTMLResponse:
    """Render the parent sign-in screen; submitting it does nothing in the demo."""
    return templates.TemplateResponse(request=request, name="parent_login.html", context={})


@app.get("/register-preview", response_class=HTMLResponse, include_in_schema=False)
def register_preview(request: Request) -> HTMLResponse:
    """Render the parent sign-up screen; submitting it does nothing in the demo."""
    page = templates.get_template("parent_register.html").render(request=request)
    return HTMLResponse(render_static_page(page))


# The templates link to the real backend paths. In the demo those paths
# redirect to the matching preview page, so every menu item and button that
# only navigates works. Actions that change data still need the real backend.
_DEMO_REDIRECTS = {
    "/parent/dashboard": "/parent-preview",
    "/auth/login": "/login-preview",
    "/auth/register": "/register-preview",
    "/auth/totp": "/totp-preview",
    "/child-view/report": "/child-report-preview",
    "/child-view/changes": "/child-history-preview",
}
_DEMO_CHILD_PAGES = {
    "quota": "/quota-preview",
    "schedule": "/schedule-preview",
    "applications": "/applications-preview",
    "domains": "/domains-preview",
    "usage": "/usage-preview",
    "usage/apps": "/top-apps-preview",
    "usage/domains": "/top-domains-preview",
    "reports/blocks": "/blocks-requests-preview",
    "requests": "/extra-time-preview",
    "false-block-reports": "/false-block-preview",
    "audit": "/audit-preview",
    "child-report": "/child-report-preview",
}


def _add_demo_redirect(path: str, target: str) -> None:
    async def redirect() -> RedirectResponse:
        return RedirectResponse(target, status_code=307)

    app.add_api_route(path, redirect, methods=["GET"], include_in_schema=False)


for _path, _target in _DEMO_REDIRECTS.items():
    _add_demo_redirect(_path, _target)


# Sign-in endpoints the login and sign-up pages call. The demo has no accounts:
# no session is ever open (200 with "authenticated": false, which the login
# page reads as signed out without a console error),
# the CSRF token is a fixed placeholder, and "signing in" simply opens the
# demo dashboard. Nothing typed into the forms is stored.
@app.get("/auth/session", include_in_schema=False)
def demo_auth_session() -> JSONResponse:
    return JSONResponse({"authenticated": False}, headers={"Cache-Control": "no-store"})


@app.get("/auth/csrf", include_in_schema=False)
def demo_auth_csrf() -> JSONResponse:
    return JSONResponse({"csrf_token": "demo"}, headers={"Cache-Control": "no-store"})


@app.post("/auth/login", include_in_schema=False)
def demo_auth_login() -> JSONResponse:
    return JSONResponse({"demo": True}, headers={"Cache-Control": "no-store"})


@app.post("/auth/logout", include_in_schema=False)
def demo_auth_logout() -> JSONResponse:
    return JSONResponse({"demo": True}, headers={"Cache-Control": "no-store"})


@app.post("/auth/register", include_in_schema=False)
def demo_auth_register() -> JSONResponse:
    return JSONResponse(
        {"message": "Bản demo không tạo tài khoản. Bản thật sẽ tạo tài khoản và chuyển sang bước đăng nhập."},
        headers={"Cache-Control": "no-store"},
    )


@app.get("/parent/pending-summary", include_in_schema=False)
def demo_pending_summary() -> JSONResponse:
    """Fixed counts for the opt-in notice; the demo never reports a new request."""
    return JSONResponse({"extra_time": 1, "false_block": 1, "reward": 1, "total": 3}, headers={"Cache-Control": "no-store"})


@app.get("/parent/child-names", include_in_schema=False)
def demo_child_names() -> JSONResponse:
    return JSONResponse({"children": [
        {"id": "demo-child-1", "name": "Minh Anh", "pending": 3}, {"id": "demo-child-2", "name": "Gia Bảo", "pending": 0},
    ]}, headers={"Cache-Control": "no-store"})


@app.get("/parent/children/{child_id}/{page:path}", include_in_schema=False)
def demo_child_page(child_id: str, page: str) -> RedirectResponse:
    """Send a child-profile link to its preview page."""
    target = _DEMO_CHILD_PAGES.get(page)
    if target is None:
        raise HTTPException(status_code=404)
    query = "?child=demo-child-2" if child_id == "demo-child-2" else ""
    return RedirectResponse(target + query, status_code=307)


@app.post("/parent/children/{child_id}/child-view", include_in_schema=False)
def demo_child_view(child_id: str) -> RedirectResponse:
    """Hand-off button: open the child report preview instead of a child session."""
    return RedirectResponse("/child-report-preview", status_code=303)


@app.post("/parent/children/{child_id}/requests/{request_type}/{request_id}/{decision}", include_in_schema=False)
@app.post("/parent/children/{child_id}/reward-tasks/{request_id}/{decision}", include_in_schema=False)
def demo_decide_request(child_id: str, request_id: str, decision: str, request_type: str = "reward") -> dict[str, str]:
    """Answer a review button; the demo stores no decision."""
    if decision not in {"approved", "rejected"}:
        raise HTTPException(status_code=404)
    return {"decision": decision, "message": "Bản demo: quyết định không được lưu."}


@app.post("/parent/children/{child_id}/manual-lock/{action}", include_in_schema=False)
def demo_manual_lock(child_id: str, action: str) -> dict[str, object]:
    """Pretend the lock command was queued; nothing reaches a device in the demo."""
    if action not in {"lock", "unlock"}:
        raise HTTPException(status_code=404)
    locked = action == "lock"
    return {
        "locked": locked,
        "status": "pending",
        "status_text": "đang chờ máy của trẻ nhận lệnh (demo)",
        "devices": 1,
        "message": "Bản demo: lệnh không gửi tới máy thật.",
    }


@app.put("/parent/children/{child_id}/exit-code", include_in_schema=False)
async def demo_set_exit_code(child_id: str, request: Request) -> dict[str, object]:
    """Check the format only; the demo stores nothing."""
    body = await request.json()
    if not is_valid_code(body.get("code")):
        raise HTTPException(status_code=422, detail="exit_code_invalid")
    return {"set": True}


@app.delete("/parent/children/{child_id}/exit-code", include_in_schema=False)
def demo_remove_exit_code(child_id: str) -> dict[str, object]:
    return {"set": False}


@app.post("/parent/devices/{device_id}/remove", include_in_schema=False)
def demo_remove_device(device_id: str) -> dict[str, object]:
    return {"device_id": device_id, "removed": True}


@app.put("/parent/devices/{device_id}/name", include_in_schema=False)
async def demo_rename_device(device_id: str, request: Request) -> dict[str, str]:
    """Echo the new name; the demo stores nothing."""
    body = await request.json()
    name = " ".join(str(body.get("name", "")).split())
    if not name:
        raise HTTPException(status_code=422, detail="device_name_required")
    if len(name) > 40:
        raise HTTPException(status_code=422, detail="device_name_too_long")
    return {"device_id": device_id, "name": name}
