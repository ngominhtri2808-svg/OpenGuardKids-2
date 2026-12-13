"""Browser login, session introspection, and logout for parent accounts."""

from __future__ import annotations

import hmac
import secrets
from datetime import datetime, timezone
from ipaddress import ip_address
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database_dependencies import get_db
from app.models import Parent, ParentTotp
from app.schemas.auth import (
    LoginCsrfResponse,
    ParentLoginRequest,
    ParentLoginResponse,
    ParentRegistrationRequest,
    ParentRegistrationResponse,
    ParentSessionResponse,
)
from app.security.data_cipher import DataCipher
from app.security.login_attempts import authenticate_parent
from app.security.parent_identity import normalize_parent_email, parent_email_lookup_hash
from app.security.passwords import hash_parent_password
from app.security.totp import TotpError, verify_and_consume
from app.security.sessions import (
    SESSION_COOKIE_NAME,
    clear_session_cookie,
    get_active_session,
    issue_csrf_token,
    issue_session,
    revoke_session,
    set_session_cookie,
    verify_csrf_token,
)


router = APIRouter(tags=["parent authentication"])
_LOGIN_CSRF_COOKIE = "openguard_login_csrf"
_LOGIN_CSRF_TTL = 600
_DUMMY_PASSWORD_HASH = None


def _require_same_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if not origin:
        raise HTTPException(status_code=403, detail="origin_required")
    parsed = urlsplit(origin)
    base = urlsplit(str(request.base_url))
    if parsed.scheme != base.scheme or parsed.netloc.lower() != base.netloc.lower():
        raise HTTPException(status_code=403, detail="cross_origin_request_rejected")


def _require_secure_transport(request: Request) -> None:
    """Permit plain HTTP only on loopback for local development."""
    client_host = request.client.host if request.client else ""
    try:
        is_loopback = ip_address(client_host).is_loopback
    except ValueError:
        is_loopback = False
    if request.url.scheme != "https" and not is_loopback:
        raise HTTPException(status_code=400, detail="https_required_for_parent_login")


def _secure_cookie(request: Request) -> bool:
    """Use Secure cookies on HTTPS; HTTP is allowed only for loopback lab use."""
    return request.url.scheme == "https"


@router.get("/auth/login", response_class=HTMLResponse, include_in_schema=False)
def parent_login_page() -> HTMLResponse:
    from pathlib import Path

    template_path = Path(__file__).resolve().parents[2] / "templates" / "parent_login.html"
    return HTMLResponse(
        template_path.read_text(encoding="utf-8"),
        headers={"Cache-Control": "no-store"},
    )


@router.get("/auth/register", response_class=HTMLResponse, include_in_schema=False)
def parent_registration_page() -> HTMLResponse:
    from pathlib import Path

    from app.deployment import render_static_page

    template_path = Path(__file__).resolve().parents[2] / "templates" / "parent_register.html"
    return HTMLResponse(
        render_static_page(template_path.read_text(encoding="utf-8")),
        headers={"Cache-Control": "no-store"},
    )


@router.get("/auth/csrf", response_model=LoginCsrfResponse)
def bootstrap_login_csrf(request: Request, response: Response) -> LoginCsrfResponse:
    _require_secure_transport(request)
    token = secrets.token_urlsafe(32)
    secure_cookie = _secure_cookie(request)
    response.set_cookie(
        _LOGIN_CSRF_COOKIE,
        token,
        max_age=_LOGIN_CSRF_TTL,
        httponly=True,
        secure=secure_cookie,
        samesite="strict",
        path="/auth",
    )
    response.headers["Cache-Control"] = "no-store"
    return LoginCsrfResponse(csrf_token=token)


@router.post(
    "/auth/register",
    response_model=ParentRegistrationResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def register_parent(
    payload: ParentRegistrationRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> ParentRegistrationResponse:
    _require_secure_transport(request)
    _require_same_origin(request)
    csrf_cookie = request.cookies.get(_LOGIN_CSRF_COOKIE, "")
    if not csrf_cookie or not hmac.compare_digest(csrf_cookie, payload.csrf_token):
        raise HTTPException(status_code=403, detail="registration_csrf_validation_failed")
    if payload.password != payload.password_confirmation:
        raise HTTPException(status_code=400, detail="password_confirmation_mismatch")

    try:
        normalized_email = normalize_parent_email(payload.email)
        cipher = DataCipher.from_environment()
        email_hash = parent_email_lookup_hash(cipher, normalized_email)
        encrypted_email = cipher.encrypt_text(normalized_email, purpose="parents.email")
        password_hash = hash_parent_password(payload.password)
    except ValueError as exc:
        if str(exc) == "invalid_email":
            raise HTTPException(status_code=400, detail="invalid_registration_request") from exc
        raise HTTPException(status_code=503, detail="authentication_security_configuration_unavailable") from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="authentication_security_configuration_unavailable") from exc

    # Keep the response indistinguishable for new and existing addresses so this
    # public endpoint cannot be used to enumerate registered parent accounts.
    existing = db.scalar(select(Parent).where(Parent.email_lookup_hash == email_hash))
    if existing is None:
        parent = Parent(
            email_lookup_hash=email_hash,
            email_ciphertext=encrypted_email.ciphertext,
            email_nonce=encrypted_email.nonce,
            email_key_id=encrypted_email.key_id,
            password_hash=password_hash,
        )
        db.add(parent)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            # A concurrent registration may win the unique email-digest race.
            # Keep the same public response used for an already-existing account.
        except Exception:
            db.rollback()
            raise
    else:
        db.rollback()

    response.headers["Cache-Control"] = "no-store"
    return ParentRegistrationResponse(
        message=(
            "Nếu email chưa được đăng ký, tài khoản đã sẵn sàng để đăng nhập. "
            "Nếu email đã có tài khoản, hãy dùng tài khoản hiện có hoặc nhờ quản trị viên lab đặt lại mật khẩu."
        )
    )


@router.post("/auth/login", response_model=ParentLoginResponse)
def parent_login(
    payload: ParentLoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> ParentLoginResponse:
    _require_secure_transport(request)
    _require_same_origin(request)
    csrf_cookie = request.cookies.get(_LOGIN_CSRF_COOKIE, "")
    if not csrf_cookie or not hmac.compare_digest(csrf_cookie, payload.csrf_token):
        raise HTTPException(status_code=403, detail="login_csrf_validation_failed")

    try:
        data_cipher = DataCipher.from_environment()
        email_hash = parent_email_lookup_hash(data_cipher, payload.email)
    except (RuntimeError, ValueError) as exc:
        if isinstance(exc, ValueError) and str(exc) == "invalid_email":
            raise HTTPException(status_code=400, detail="invalid_login_request") from exc
        raise HTTPException(status_code=503, detail="authentication_security_configuration_unavailable") from exc

    parent = db.scalar(select(Parent).where(Parent.email_lookup_hash == email_hash))
    if parent is None:
        # Spend password-hash work for unknown identifiers too, reducing timing-based enumeration.
        from app.security.passwords import hash_parent_password, verify_parent_password

        global _DUMMY_PASSWORD_HASH
        if _DUMMY_PASSWORD_HASH is None:
            _DUMMY_PASSWORD_HASH = hash_parent_password(secrets.token_urlsafe(24))
        verify_parent_password(payload.password, _DUMMY_PASSWORD_HASH)
        db.rollback()
        raise HTTPException(status_code=401, detail="invalid_email_or_password")

    result = authenticate_parent(db, parent.id, payload.password)
    if not result.authenticated:
        db.commit()
        if result.locked:
            raise HTTPException(
                status_code=423,
                detail="account_temporarily_locked",
                headers={"Retry-After": str(result.retry_after_seconds)},
            )
        raise HTTPException(status_code=401, detail="invalid_email_or_password")

    totp = db.get(ParentTotp, parent.id)
    if totp is not None and totp.enabled_at is not None:
        try:
            verify_and_consume(
                db, row=totp, code=payload.totp_code, cipher=data_cipher,
                now=datetime.now(timezone.utc), require_enabled=True,
            )
        except TotpError as exc:
            db.commit()
            if str(exc) == "totp_temporarily_locked" or exc.retry_after_seconds:
                raise HTTPException(
                    status_code=423, detail="totp_temporarily_locked",
                    headers={"Retry-After": str(exc.retry_after_seconds)},
                ) from exc
            raise HTTPException(status_code=401, detail="invalid_or_expired_totp") from exc

    session_token, auth_session = issue_session(db, parent.id)
    csrf_token = issue_csrf_token(db, auth_session)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    secure_cookie = _secure_cookie(request)
    set_session_cookie(response, session_token, secure=secure_cookie)
    response.delete_cookie(
        _LOGIN_CSRF_COOKIE,
        path="/auth",
        httponly=True,
        secure=secure_cookie,
        samesite="strict",
    )
    response.headers["Cache-Control"] = "no-store"
    return ParentLoginResponse(parent_id=parent.id, csrf_token=csrf_token)


@router.get("/auth/session", response_model=ParentSessionResponse)
def current_parent_session(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> ParentSessionResponse:
    _require_secure_transport(request)
    raw_token = request.cookies.get(SESSION_COOKIE_NAME, "")
    auth_session = get_active_session(db, raw_token)
    if auth_session is None:
        raise HTTPException(status_code=401, detail="authentication_required")
    csrf_token = issue_csrf_token(db, auth_session)
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return ParentSessionResponse(parent_id=auth_session.parent_id, csrf_token=csrf_token)


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def parent_logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> Response:
    _require_secure_transport(request)
    _require_same_origin(request)
    raw_token = request.cookies.get(SESSION_COOKIE_NAME, "")
    if raw_token:
        auth_session = get_active_session(db, raw_token)
        if auth_session is not None:
            if not verify_csrf_token(auth_session, request.headers.get("x-csrf-token")):
                raise HTTPException(status_code=403, detail="csrf_validation_failed")
            revoke_session(db, raw_token)
            db.commit()
        else:
            # Logout is idempotent: an expired/revoked/stale cookie must still
            # be cleared so the browser returns to a signed-out state in one click.
            revoke_session(db, raw_token)
            db.commit()
    clear_session_cookie(response, secure=_secure_cookie(request))
    response.headers["Cache-Control"] = "no-store"
    response.status_code = status.HTTP_204_NO_CONTENT
    return response
