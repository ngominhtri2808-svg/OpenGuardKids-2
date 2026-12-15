"""Authenticated task assignment, child submission, and one-time reward approval."""

from __future__ import annotations

from ipaddress import ip_address
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import device_token_signing_key_from_environment
from app.database_dependencies import get_db
from app.models import AuthSession, Device, RewardTask
from app.repositories import get_child_for_parent
from app.security.csrf import require_csrf
from app.security.data_cipher import DataCipher, EncryptedValue
from app.security.device_tokens import DeviceTokenError, validate_access_token
from app.security.sessions import SESSION_COOKIE_NAME, get_active_session, issue_csrf_token
from app.services.audit_log import record_change
from app.services.child_voice import PARENT_NOTE_CHOICES, NotePayload, request_notes, save_note
from app.services.reward_tasks import (
    RewardTaskError, create_reward_task, decide_reward_task, device_reward_tasks, submit_reward_task, task_view,
)
from app.deployment import install_template_globals

router = APIRouter(tags=["reward tasks"])
_parent_csrf = require_csrf(get_db)
_bearer = HTTPBearer(auto_error=False)
_templates = Jinja2Templates(directory=str(Path(__file__).resolve().parents[2] / "templates"))
install_template_globals(_templates)


class NewRewardTask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=120)
    reward_minutes: int = Field(strict=True, ge=1, le=120)


def _audit_view(view: dict[str, object]) -> dict[str, object]:
    return {key: view[key] for key in ("title", "reward_minutes", "status")}


def _parent_transport(request: Request) -> None:
    if request.url.scheme == "https":
        return
    try:
        if request.client and ip_address(request.client.host).is_loopback:
            return
    except ValueError:
        pass
    raise HTTPException(status_code=400, detail="https_required_for_parent_tasks")


def _same_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if not origin:
        raise HTTPException(status_code=403, detail="origin_required")
    source, target = urlsplit(origin), urlsplit(str(request.base_url))
    if source.scheme != target.scheme or source.netloc.lower() != target.netloc.lower():
        raise HTTPException(status_code=403, detail="cross_origin_request_rejected")


def _parent_read(request: Request, db: Session) -> AuthSession:
    _parent_transport(request)
    session = get_active_session(db, request.cookies.get(SESSION_COOKIE_NAME, ""))
    if session is None:
        raise HTTPException(status_code=401, detail="authentication_required")
    return session


def _device(credentials: HTTPAuthorizationCredentials | None, db: Session) -> Device:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="device_authentication_required")
    try:
        key = device_token_signing_key_from_environment()
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="device_security_unavailable") from exc
    try:
        device_id = validate_access_token(db, credentials.credentials, key)
    except DeviceTokenError as exc:
        raise HTTPException(status_code=401, detail="invalid_device_token") from exc
    device = db.get(Device, device_id)
    if device is None or device.revoked_at is not None:
        raise HTTPException(status_code=401, detail="device_unavailable")
    return device


@router.get("/parent/children/{child_id}/reward-tasks/page", response_class=HTMLResponse, include_in_schema=False)
def parent_reward_tasks_page(child_id: str, request: Request, db: Session = Depends(get_db)) -> Response:
    _parent_transport(request)
    session = get_active_session(db, request.cookies.get(SESSION_COOKIE_NAME, ""))
    if session is None:
        return RedirectResponse("/auth/login", status_code=303)
    child = get_child_for_parent(db, session.parent_id, child_id)
    if child is None:
        raise HTTPException(status_code=404, detail="child_not_found")
    cipher = DataCipher.from_environment()
    name = cipher.decrypt_text(
        EncryptedValue(child.display_name_ciphertext, child.display_name_nonce, child.display_name_key_id),
        purpose="children.display_name",
    )
    tasks = db.scalars(select(RewardTask).where(RewardTask.child_id == child_id).order_by(RewardTask.created_at.desc())).all()
    notes = request_notes(db, cipher, child_id, "reward", [task.id for task in tasks])
    token = issue_csrf_token(db, session)
    db.commit()
    response = _templates.TemplateResponse(
        request=request, name="parent_reward_tasks.html",
        context={"child_id": child_id, "child_name": name, "tasks": [{**task_view(task, cipher), **notes[task.id]} for task in tasks],
                 "note_choices": PARENT_NOTE_CHOICES, "csrf_token": token},
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@router.get("/parent/children/{child_id}/reward-tasks")
def list_parent_reward_tasks(child_id: str, request: Request, db: Session = Depends(get_db)) -> list[dict[str, object]]:
    session = _parent_read(request, db)
    if get_child_for_parent(db, session.parent_id, child_id) is None:
        raise HTTPException(status_code=404, detail="child_not_found")
    cipher = DataCipher.from_environment()
    tasks = db.scalars(select(RewardTask).where(RewardTask.child_id == child_id).order_by(RewardTask.created_at.desc())).all()
    return [task_view(task, cipher) for task in tasks]


@router.post("/parent/children/{child_id}/reward-tasks", status_code=201)
def assign_parent_reward_task(
    child_id: str, payload: NewRewardTask, request: Request,
    session: AuthSession = Depends(_parent_csrf), db: Session = Depends(get_db),
) -> dict[str, object]:
    _parent_transport(request)
    _same_origin(request)
    try:
        cipher = DataCipher.from_environment()
        task = create_reward_task(
            db, parent_id=session.parent_id, child_id=child_id,
            title=payload.title, reward_minutes=payload.reward_minutes, cipher=cipher,
        )
        view = task_view(task, cipher)
        record_change(
            db, cipher=cipher, request=request, parent_id=session.parent_id, action="reward.assign",
            object_type="child", object_id=child_id, before=None, after=_audit_view(view),
        )
        db.commit()
        return view
    except RewardTaskError as exc:
        db.rollback()
        raise HTTPException(status_code=404 if str(exc) == "child_not_found" else 422, detail=str(exc)) from exc


@router.post("/device/reward-tasks/{task_id}/submit")
def submit_device_reward_task(
    task_id: str, payload: NotePayload | None = None,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    device = _device(credentials, db)
    try:
        task = submit_reward_task(db, task_id=task_id, child_id=device.child_id)
        if payload is not None and payload.note:
            save_note(db, DataCipher.from_environment(), child_id=device.child_id, kind="reward", ref_id=task.id,
                      author="child", text=payload.note)
        db.commit()
        return {"task_id": task.id, "status": task.status}
    except RewardTaskError as exc:
        db.rollback()
        raise HTTPException(status_code=404 if str(exc) == "task_not_found" else 409, detail=str(exc)) from exc


@router.post("/parent/children/{child_id}/reward-tasks/{task_id}/{decision}")
def decide_parent_reward_task(
    child_id: str, task_id: str, decision: Literal["approved", "rejected"], request: Request,
    payload: NotePayload | None = None,
    session: AuthSession = Depends(_parent_csrf), db: Session = Depends(get_db),
) -> dict[str, object]:
    _parent_transport(request)
    _same_origin(request)
    try:
        cipher = DataCipher.from_environment()
        previous = db.scalar(select(RewardTask.status).where(RewardTask.id == task_id, RewardTask.child_id == child_id))
        task = decide_reward_task(
            db, task_id=task_id, parent_id=session.parent_id, child_id=child_id, decision=decision,
        )
        view = task_view(task, cipher)
        if previous != decision:  # A repeated click returns the same decision and changes nothing.
            if payload is not None:
                save_note(db, cipher, child_id=child_id, kind="reward", ref_id=task.id, author="parent",
                          text=payload.note)
            record_change(
                db, cipher=cipher, request=request, parent_id=session.parent_id, action="reward.decision",
                object_type="child", object_id=child_id,
                before={**_audit_view(view), "status": previous}, after=_audit_view(view),
            )
        db.commit()
        return view
    except RewardTaskError as exc:
        db.rollback()
        raise HTTPException(status_code=404 if str(exc) in {"child_not_found", "task_not_found"} else 409, detail=str(exc)) from exc


@router.get("/device/reward-tasks")
def list_device_reward_tasks(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer), db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    device = _device(credentials, db)
    cipher = DataCipher.from_environment()
    tasks = device_reward_tasks(db, device)
    notes = request_notes(db, cipher, device.child_id, "reward", [task.id for task in tasks])
    return [{**task_view(task, cipher), "parent_note": notes[task.id]["parent_note"]} for task in tasks]
