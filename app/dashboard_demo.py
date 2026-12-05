"""Standalone, mock-data parent dashboard for responsive UI review.

Run with ``uvicorn app.dashboard_demo:app --host 0.0.0.0 --port 8765``.
This app deliberately does not mount the API or read the real store.
"""

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pathlib import Path


app = FastAPI(
    title="OpenGuard Kids — Dashboard demo",
    description="Responsive UI preview using sample data only; no real child data or controls.",
    docs_url=None,
    redoc_url=None,
)
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))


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
