"""Platform overview for explicitly provisioned operators."""

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database_dependencies import get_db
from app.models import Device, DeviceHeartbeat, Parent, ParentTotp
from app.routes.auth import _require_secure_transport
from app.security.authorization import Action, Principal, Role, require_action
from app.security.sessions import SESSION_COOKIE_NAME, get_active_session
from app.services.heartbeats import HEARTBEAT_INTERVAL_SECONDS

router = APIRouter(tags=["platform administration"])
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parents[2] / "templates"))


def platform_principal(request: Request, db: Session = Depends(get_db)) -> Principal:
    _require_secure_transport(request)
    session = get_active_session(db, request.cookies.get(SESSION_COOKIE_NAME, ""))
    if session is None:
        raise HTTPException(401, "authentication_required")
    operators = {value.strip() for value in os.getenv("OGK_PLATFORM_ADMIN_IDS", "").split(",")}
    factor = db.get(ParentTotp, session.parent_id)
    role = (Role.ADMIN if session.parent_id in operators and factor is not None
            and factor.enabled_at is not None else Role.PARENT)
    return Principal(subject_id=session.parent_id, role=role)


platform_manage = require_action(Action.PLATFORM_MANAGE, platform_principal, target_child_param=None)


@router.get("/admin", response_class=HTMLResponse, include_in_schema=False)
def platform_overview(
    request: Request, _operator: Principal = Depends(platform_manage), db: Session = Depends(get_db),
) -> HTMLResponse:
    recent = datetime.now(timezone.utc) - timedelta(seconds=2 * HEARTBEAT_INTERVAL_SECONDS)
    counts = {
        "accounts": db.scalar(select(func.count()).select_from(Parent)),
        "devices": db.scalar(select(func.count()).select_from(Device).where(Device.revoked_at.is_(None))),
        "recent": db.scalar(select(func.count()).select_from(DeviceHeartbeat)
                            .join(Device, Device.id == DeviceHeartbeat.device_id)
                            .where(Device.revoked_at.is_(None), DeviceHeartbeat.received_at >= recent)),
    }
    return templates.TemplateResponse(request=request, name="admin_overview.html", context={"counts": counts},
                                      headers={"Cache-Control": "no-store"})
