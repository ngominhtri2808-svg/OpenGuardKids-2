"""Parent-controlled TOTP enrollment and removal, using the existing session/CSRF boundary."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database_dependencies import get_db
from app.models import AuthSession, ParentRecoveryCode, ParentTotp
from app.routes.auth import _require_same_origin, _require_secure_transport, _secure_cookie
from app.security.csrf import require_csrf
from app.security.data_cipher import DataCipher
from app.security.login_attempts import authenticate_parent
from app.security.sessions import SESSION_COOKIE_NAME, clear_session_cookie, get_active_session
from app.security.totp import (
    TotpError, begin_enrollment, confirm_enrollment, remove_totp, replace_recovery_codes, verify_and_consume,
)


router = APIRouter(tags=["parent TOTP"])
_parent_csrf = require_csrf(get_db)


class PasswordConfirmation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    password: str = Field(min_length=1, max_length=256)


class TotpCode(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(pattern=r"^[0-9]{6}$")


class DisableTotp(BaseModel):
    model_config = ConfigDict(extra="forbid")
    password: str = Field(min_length=1, max_length=256)
    code: str = Field(pattern=r"^[0-9]{6}$")


def _csrf_request(request: Request) -> None:
    _require_secure_transport(request)
    _require_same_origin(request)


def _password(db: Session, parent_id: str, password: str) -> None:
    result = authenticate_parent(db, parent_id, password)
    if not result.authenticated:
        db.commit()
        if result.locked:
            raise HTTPException(status_code=423, detail="account_temporarily_locked", headers={"Retry-After": str(result.retry_after_seconds)})
        raise HTTPException(status_code=401, detail="invalid_password")


@router.get("/auth/totp", response_class=HTMLResponse, include_in_schema=False)
def totp_page(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    _require_secure_transport(request)
    if get_active_session(db, request.cookies.get(SESSION_COOKIE_NAME, "")) is None:
        raise HTTPException(status_code=401, detail="authentication_required")
    path = Path(__file__).resolve().parents[2] / "templates" / "parent_totp.html"
    return HTMLResponse(path.read_text(encoding="utf-8"), headers={"Cache-Control": "no-store"})


@router.get("/auth/totp/status")
def totp_status(request: Request, response: Response, db: Session = Depends(get_db)) -> dict[str, bool | int]:
    _require_secure_transport(request)
    session = get_active_session(db, request.cookies.get(SESSION_COOKIE_NAME, ""))
    if session is None:
        raise HTTPException(status_code=401, detail="authentication_required")
    row = db.get(ParentTotp, session.parent_id)
    response.headers["Cache-Control"] = "no-store"
    count = db.scalar(select(func.count()).select_from(ParentRecoveryCode)
                      .where(ParentRecoveryCode.parent_id == session.parent_id))
    return {"enabled": row is not None and row.enabled_at is not None, "recovery_codes_remaining": count}


@router.post("/auth/totp/setup")
def start_totp_setup(
    payload: PasswordConfirmation, request: Request, response: Response, session: AuthSession = Depends(_parent_csrf),
    db: Session = Depends(get_db),
) -> dict[str, str | int]:
    _csrf_request(request)
    _password(db, session.parent_id, payload.password)
    try:
        secret = begin_enrollment(
            db, parent_id=session.parent_id, cipher=DataCipher.from_environment(),
            now=datetime.now(timezone.utc),
        )
        db.commit()
    except TotpError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    response.headers["Cache-Control"] = "no-store"
    return {"secret_base32": secret, "expires_in_seconds": 600}


@router.post("/auth/totp/confirm")
def finish_totp_setup(
    payload: TotpCode, request: Request, response: Response,
    session: AuthSession = Depends(_parent_csrf), db: Session = Depends(get_db),
) -> dict[str, bool | list[str]]:
    _csrf_request(request)
    cipher = DataCipher.from_environment()
    parent_id = session.parent_id
    try:
        confirm_enrollment(
            db, parent_id=parent_id, code=payload.code, cipher=cipher, now=datetime.now(timezone.utc),
        )
        codes = replace_recovery_codes(db, parent_id, cipher)
        db.commit()
    except TotpError as exc:
        db.commit()  # Wrong-code attempts must survive.
        raise HTTPException(status_code=423 if exc.retry_after_seconds else 401, detail=str(exc)) from exc
    clear_session_cookie(response, secure=_secure_cookie(request))
    response.headers["Cache-Control"] = "no-store"
    return {"enabled": True, "recovery_codes": codes}


@router.post("/auth/totp/recovery-codes")
def rotate_recovery_codes(
    payload: DisableTotp, request: Request, response: Response, session: AuthSession = Depends(_parent_csrf),
    db: Session = Depends(get_db),
) -> dict[str, list[str]]:
    _csrf_request(request)
    parent_id = session.parent_id
    _password(db, parent_id, payload.password)
    row = db.get(ParentTotp, parent_id)
    if row is None or row.enabled_at is None:
        raise HTTPException(status_code=409, detail="totp_not_enabled")
    cipher = DataCipher.from_environment()
    try:
        verify_and_consume(db, row=row, code=payload.code, cipher=cipher,
                           now=datetime.now(timezone.utc), require_enabled=True)
    except TotpError as exc:
        db.commit()
        raise HTTPException(status_code=423 if exc.retry_after_seconds else 401, detail=str(exc)) from exc
    codes = replace_recovery_codes(db, parent_id, cipher)
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return {"recovery_codes": codes}


@router.post("/auth/totp/disable")
def disable_totp(
    payload: DisableTotp, request: Request, response: Response,
    session: AuthSession = Depends(_parent_csrf), db: Session = Depends(get_db),
) -> dict[str, bool]:
    _csrf_request(request)
    _password(db, session.parent_id, payload.password)
    row = db.get(ParentTotp, session.parent_id)
    if row is None or row.enabled_at is None:
        raise HTTPException(status_code=409, detail="totp_not_enabled")
    try:
        verify_and_consume(
            db, row=row, code=payload.code, cipher=DataCipher.from_environment(),
            now=datetime.now(timezone.utc), require_enabled=True,
        )
    except TotpError as exc:
        db.commit()
        raise HTTPException(status_code=423 if exc.retry_after_seconds else 401, detail=str(exc)) from exc
    remove_totp(db, session.parent_id, datetime.now(timezone.utc))
    db.commit()
    db.expire_all()
    clear_session_cookie(response, secure=_secure_cookie(request))
    response.headers["Cache-Control"] = "no-store"
    return {"enabled": False}
