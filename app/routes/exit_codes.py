"""Parent sets the code for leaving the tray; paired devices read only its hash."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.database_dependencies import get_db
from app.exit_code import hash_exit_code
from app.models import AuthSession, ChildExitCode
from app.repositories import get_child_for_parent
from app.routes.parent_policies import _require_parent_csrf, _require_parent_transport, _require_same_origin
from app.routes.reward_tasks import _bearer, _device
from app.security.data_cipher import CiphertextIntegrityError, DataCipher
from app.services.audit_log import record_change


router = APIRouter(tags=["tray exit code"])


def _store(db: Session, request: Request, parent_id: str, child_id: str, code_hash: str | None) -> dict[str, object]:
    _require_parent_transport(request)
    _require_same_origin(request)
    if get_child_for_parent(db, parent_id, child_id) is None:
        raise HTTPException(status_code=404, detail="child_not_found")
    try:
        row = db.get(ChildExitCode, child_id)
        was_set = row is not None
        if code_hash is None:
            if row is None:
                return {"set": False}
            db.delete(row)
        elif row is None:
            db.add(ChildExitCode(child_id=child_id, code_hash=code_hash))
        else:
            row.code_hash = code_hash
            row.updated_at = datetime.now(timezone.utc)
        # The audit says only that a code was set, changed or removed.
        record_change(
            db, cipher=DataCipher.from_environment(), request=request, parent_id=parent_id,
            action="child.exit_code", object_type="child", object_id=child_id,
            before={"exit_code_set": was_set},
            after={"exit_code_set": code_hash is not None, "changed": True},
        )
        db.commit()
    except (RuntimeError, ValueError, CiphertextIntegrityError) as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail="exit_code_unavailable") from exc
    return {"set": code_hash is not None}


@router.put("/parent/children/{child_id}/exit-code")
def set_exit_code(
    child_id: str,
    payload: dict[str, object],
    request: Request,
    auth_session: AuthSession = Depends(_require_parent_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    if set(payload) != {"code"}:
        raise HTTPException(status_code=422, detail="exit_code_invalid")
    try:
        code_hash = hash_exit_code(payload["code"])
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="exit_code_invalid") from exc
    return _store(db, request, auth_session.parent_id, child_id, code_hash)


@router.delete("/parent/children/{child_id}/exit-code")
def remove_exit_code(
    child_id: str,
    request: Request,
    auth_session: AuthSession = Depends(_require_parent_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    return _store(db, request, auth_session.parent_id, child_id, None)


@router.get("/device/exit-code")
def get_device_exit_code(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer), db: Session = Depends(get_db),
) -> dict[str, object]:
    device = _device(credentials, db)
    row = db.get(ChildExitCode, device.child_id)
    return {"child_id": device.child_id, "code_hash": row.code_hash if row is not None else None}
