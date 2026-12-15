"""Parent-authorized deletion and device wipe acknowledgements."""

from __future__ import annotations

from datetime import datetime, timezone
from ipaddress import ip_address
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import device_token_signing_key_from_environment
from app.database_dependencies import get_db
from app.models import AuthSession, ChildDeletionDevice, ChildDeletionRequest, ParentTotp
from app.security.child_view_sessions import CHILD_VIEW_COOKIE_NAME
from app.security.csrf import require_csrf
from app.security.data_cipher import DataCipher
from app.security.device_tokens import DeviceTokenError, validate_deletion_access_token
from app.security.login_attempts import authenticate_parent
from app.security.sessions import SESSION_COOKIE_NAME, clear_session_cookie, get_active_session, verify_csrf_token
from app.security.totp import TotpError, verify_and_consume
from app.services.child_data_deletion import (
    ChildDeletionError,
    acknowledge_child_data_deletion,
    detached_deletion_for_device,
    erase_parent_account,
    pending_deletion_for_device,
    pending_deletion_for_child,
    request_child_data_deletion,
)


router = APIRouter(tags=["child data deletion"])
_require_parent_csrf = require_csrf(get_db)


class DeleteChildConfirmation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmation: str = Field(min_length=3, max_length=16)


class DeleteParentConfirmation(DeleteChildConfirmation):
    password: str = Field(min_length=1, max_length=256)
    totp_code: str | None = Field(default=None, pattern=r"^[0-9]{6}$")


def _require_transport(request: Request) -> None:
    if request.url.scheme == "https":
        return
    peer = request.client.host if request.client else ""
    try:
        loopback = ip_address(peer).is_loopback
    except ValueError:
        loopback = False
    if not loopback:
        raise HTTPException(status_code=400, detail="https_required_for_data_deletion")


def _require_same_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if not origin:
        raise HTTPException(status_code=403, detail="origin_required")
    parts = urlsplit(origin)
    base = urlsplit(str(request.base_url))
    if parts.scheme != base.scheme or parts.netloc.lower() != base.netloc.lower():
        raise HTTPException(status_code=403, detail="cross_origin_request_rejected")


def _device_id_from_wipe_token(authorization: str | None) -> str:
    if not authorization:
        raise HTTPException(status_code=401, detail="device_authentication_required")
    scheme, separator, token = authorization.partition(" ")
    if not separator or scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(status_code=401, detail="device_authentication_required")
    try:
        return validate_deletion_access_token(
            token.strip(), device_token_signing_key_from_environment()
        )
    except (RuntimeError, ValueError, DeviceTokenError) as exc:
        raise HTTPException(status_code=401, detail="invalid_deletion_credential") from exc


@router.post("/parent/account/delete")
def delete_parent_account(
    payload: DeleteParentConfirmation, request: Request, response: Response,
    auth_session: AuthSession = Depends(_require_parent_csrf), db: Session = Depends(get_db),
) -> dict[str, int]:
    _require_transport(request)
    _require_same_origin(request)
    if payload.confirmation != "XOA TAI KHOAN":
        raise HTTPException(400, "explicit_deletion_confirmation_required")

    parent_id = auth_session.parent_id
    result = authenticate_parent(db, parent_id, payload.password)
    if not result.authenticated:
        db.commit()
        raise HTTPException(423 if result.locked else 401, "invalid_or_locked_password")

    # The password check acquires SQLite's write lock. Re-read the session
    # under that lock in case another request revoked or rotated it first.
    db.expire_all()
    active = get_active_session(db, request.cookies.get(SESSION_COOKIE_NAME, ""))
    if active is None or active.parent_id != parent_id:
        db.rollback()
        raise HTTPException(401, "authentication_required")
    if not verify_csrf_token(active, request.headers.get("x-csrf-token")):
        db.rollback()
        raise HTTPException(403, "csrf_validation_failed")

    factor = db.get(ParentTotp, parent_id)
    if factor is not None and factor.enabled_at is not None:
        try:
            verify_and_consume(db, row=factor, code=payload.totp_code, cipher=DataCipher.from_environment(),
                               now=datetime.now(timezone.utc), require_enabled=True)
        except TotpError as exc:
            db.commit()
            raise HTTPException(423 if exc.retry_after_seconds else 401, str(exc)) from exc

    pending = erase_parent_account(db, parent_id)
    db.commit()
    secure = request.url.scheme == "https"
    clear_session_cookie(response, secure=secure)
    response.delete_cookie(CHILD_VIEW_COOKIE_NAME, path="/child-view", httponly=True, secure=secure, samesite="strict")
    response.headers["Cache-Control"] = "no-store"
    return {"pending_devices": pending}


@router.post("/parent/children/{child_id}/delete-data", status_code=202)
def delete_child_data(
    child_id: str,
    payload: DeleteChildConfirmation,
    request: Request,
    auth_session: AuthSession = Depends(_require_parent_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    _require_transport(request)
    _require_same_origin(request)
    if payload.confirmation != "XOA":
        raise HTTPException(status_code=400, detail="explicit_deletion_confirmation_required")

    try:
        pending = pending_deletion_for_child(db, child_id)
        if pending is not None:
            if pending.parent_id != auth_session.parent_id:
                raise HTTPException(status_code=404, detail="child_not_found")
            deletion_id = pending.id
            completed = False
        else:
            progress = request_child_data_deletion(
                db,
                parent_id=auth_session.parent_id,
                child_id=child_id,
            )
            deletion_id = progress.deletion_id
            completed = progress.completed
        db.commit()
    except ChildDeletionError as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail="child_not_found") from exc
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise

    request_row = db.get(ChildDeletionRequest, deletion_id)
    pending_devices = db.scalar(
        select(func.count()).select_from(ChildDeletionDevice).where(
            ChildDeletionDevice.deletion_id == deletion_id,
            ChildDeletionDevice.acknowledged_at.is_(None),
        )
    ) or 0
    return {
        "deletion_id": deletion_id,
        "status": "completed" if completed or (request_row and request_row.completed_at) else "waiting_for_devices",
        "pending_devices": int(pending_devices),
        "detail": "server_data_deleted; local_wipe_pending" if pending_devices else "deletion_complete",
    }


@router.get("/parent/deletions")
def list_parent_deletions(
    request: Request,
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    _require_transport(request)
    auth_session = get_active_session(db, request.cookies.get(SESSION_COOKIE_NAME, ""))
    if auth_session is None:
        raise HTTPException(status_code=401, detail="authentication_required")
    rows = db.scalars(
        select(ChildDeletionRequest)
        .where(ChildDeletionRequest.parent_id == auth_session.parent_id)
        .order_by(ChildDeletionRequest.created_at.desc(), ChildDeletionRequest.id)
        .limit(50)
    ).all()
    result = []
    for row in rows:
        pending = db.scalar(
            select(func.count()).select_from(ChildDeletionDevice).where(
                ChildDeletionDevice.deletion_id == row.id,
                ChildDeletionDevice.acknowledged_at.is_(None),
            )
        ) or 0
        result.append({
            "deletion_id": row.id,
            "created_at": _as_utc(row.created_at).isoformat(),
            "status": "completed" if row.completed_at else "waiting_for_devices",
            "pending_devices": int(pending),
        })
    return result


def _as_utc(value):
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


@router.get("/device/deletion-status")
def get_device_deletion_status(
    authorization: str | None = Header(default=None, alias="Authorization"),
    db: Session = Depends(get_db),
) -> dict[str, object] | None:
    device_id = _device_id_from_wipe_token(authorization)
    pending = pending_deletion_for_device(db, device_id=device_id)
    if pending is None:
        detached = detached_deletion_for_device(db, device_id)
        if detached is None:
            return {"wipe_required": False}
        return {"wipe_required": True, "deletion_id": detached.deletion_id, "child_id": detached.child_id}
    deletion, _ticket = pending
    return {
        "wipe_required": True,
        "deletion_id": deletion.id,
        "child_id": deletion.child_id,
    }


@router.post("/device/deletions/{deletion_id}/ack", status_code=204)
def acknowledge_device_deletion(
    deletion_id: str,
    authorization: str | None = Header(default=None, alias="Authorization"),
    db: Session = Depends(get_db),
) -> Response:
    device_id = _device_id_from_wipe_token(authorization)
    try:
        acknowledge_child_data_deletion(
            db,
            deletion_id=deletion_id,
            device_id=device_id,
        )
        db.commit()
    except ChildDeletionError as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail="deletion_ticket_not_found") from exc
    except Exception:
        db.rollback()
        raise
    return Response(status_code=204)
