"""Parent-authorized deletion of one child's server and agent data."""

from __future__ import annotations

from datetime import timezone
from ipaddress import ip_address
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import device_token_signing_key_from_environment
from app.database_dependencies import get_db
from app.models import AuthSession, ChildDeletionDevice, ChildDeletionRequest
from app.security.csrf import require_csrf
from app.security.device_tokens import DeviceTokenError, validate_deletion_access_token
from app.security.sessions import SESSION_COOKIE_NAME, get_active_session
from app.services.child_data_deletion import (
    ChildDeletionError,
    acknowledge_child_data_deletion,
    pending_deletion_for_device,
    pending_deletion_for_child,
    request_child_data_deletion,
)


router = APIRouter(tags=["child data deletion"])
_require_parent_csrf = require_csrf(get_db)


class DeleteChildConfirmation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmation: str = Field(min_length=3, max_length=16)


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
        return {"wipe_required": False}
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
