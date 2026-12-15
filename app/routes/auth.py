"""Browser login, session introspection, and logout for parent accounts."""

from __future__ import annotations

import hmac
import hashlib
import logging
import os
import secrets
import smtplib
import ssl
from datetime import datetime, timedelta, timezone
from email.errors import HeaderParseError
from email.headerregistry import Address
from email.message import EmailMessage
from ipaddress import ip_address
from urllib.parse import urlsplit

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, select, update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database_dependencies import get_db
from app.models import AuthSession, Parent, ParentEmailState, ParentEmailToken, ParentTotp
from app.deployment import invitation_required, is_lab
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
from app.security.passwords import hash_parent_password, verify_parent_password
from app.security.totp import TotpError, remove_totp, verify_and_consume
from app.services.signup_invites import consume_invite, invite_is_valid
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
_EMAIL_REPLY = "Nếu yêu cầu phù hợp và máy chủ gửi được thư, hãy kiểm tra hộp thư đến và thư rác."


def _mail_origin() -> str | None:
    origin = os.getenv("OGK_MAIL_ORIGIN", "").rstrip("/")
    parsed = urlsplit(origin)
    if (not os.getenv("OGK_SMTP_HOST") or not os.getenv("OGK_SMTP_FROM")
            or parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
            or parsed.path or parsed.query or parsed.fragment):
        return None
    return origin


def _send_link(email: str, purpose: str, raw: str, origin: str) -> None:
    # A fragment keeps the secret out of HTTP access logs and referrers.
    message = EmailMessage()
    message["From"] = os.environ["OGK_SMTP_FROM"]
    message["To"] = Address(addr_spec=email)
    message["Subject"] = "OpenGuard Kids — xác minh email" if purpose == "verify" else "OpenGuard Kids — đặt lại mật khẩu"
    message.set_content(
        f"Mở liên kết sau để tiếp tục. Liên kết dùng một lần và hết hạn sau 30 phút.\n\n"
        f"{origin}/auth/email-action#{purpose}/{raw}\n\n"
        "Nếu bạn không yêu cầu, hãy bỏ qua thư này."
    )
    try:
        with smtplib.SMTP_SSL(os.environ["OGK_SMTP_HOST"], int(os.getenv("OGK_SMTP_PORT", "465")),
                              context=ssl.create_default_context(), timeout=10) as smtp:
            if username := os.getenv("OGK_SMTP_USERNAME"):
                smtp.login(username, os.environ["OGK_SMTP_PASSWORD"])
            smtp.send_message(message)
    except (OSError, ValueError, KeyError, smtplib.SMTPException):
        logging.getLogger(__name__).warning("Account email could not be delivered")


def _queue_link(db: Session, tasks: BackgroundTasks, parent_id: str, email: str,
                purpose: str, origin: str) -> None:
    now = datetime.now(timezone.utc)
    raw = secrets.token_urlsafe(32)
    values = dict(parent_id=parent_id, purpose=purpose, digest=hashlib.sha256(raw.encode()).digest(),
                  sent_at=now, expires_at=now + timedelta(minutes=30))
    statement = insert(ParentEmailToken).values(**values)
    result = db.execute(statement.on_conflict_do_update(
        index_elements=["parent_id", "purpose"],
        set_={key: values[key] for key in ("digest", "sent_at", "expires_at")},
        where=ParentEmailToken.sent_at <= now - timedelta(minutes=1),
    ))
    db.commit()
    if result.rowcount:
        tasks.add_task(_send_link, email, purpose, raw, origin)


class EmailLinkRequest(BaseModel):
    email: str = Field(max_length=254)
    csrf_token: str = Field(max_length=128)


class EmailLinkConfirmation(BaseModel):
    token: str = Field(min_length=43, max_length=43, pattern=r"^[A-Za-z0-9_-]+$")
    password: str = Field(min_length=10, max_length=256)
    password_confirmation: str = Field(min_length=10, max_length=256)
    current_password: str = Field(default="", max_length=256)
    csrf_token: str = Field(max_length=128)


def _check_email_form(request: Request, response: Response, csrf: str) -> None:
    _require_secure_transport(request)
    _require_same_origin(request)
    cookie = request.cookies.get(_LOGIN_CSRF_COOKIE, "")
    if not cookie or not hmac.compare_digest(cookie, csrf):
        raise HTTPException(403, "login_csrf_validation_failed")
    response.headers["Cache-Control"] = "no-store"


@router.get("/auth/email-action", include_in_schema=False)
def email_action_page(request: Request) -> HTMLResponse:
    from pathlib import Path

    _require_secure_transport(request)
    path = Path(__file__).resolve().parents[2] / "templates" / "parent_email_action.html"
    return HTMLResponse(path.read_text(encoding="utf-8"), headers={
        "Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
    })


@router.post("/auth/email-action/{purpose}")
def request_email_link(purpose: str, payload: EmailLinkRequest, request: Request,
                       response: Response, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    _check_email_form(request, response, payload.csrf_token)
    if purpose not in {"verify", "reset"}:
        raise HTTPException(404)
    origin = _mail_origin()
    if not origin:
        raise HTTPException(503, "account_email_unavailable")
    try:
        email = normalize_parent_email(payload.email)
        Address(addr_spec=email)
        digest = parent_email_lookup_hash(DataCipher.from_environment(), email)
    except (ValueError, HeaderParseError):
        return {"message": _EMAIL_REPLY}
    parent = db.scalar(select(Parent).where(Parent.email_lookup_hash == digest))
    if parent is not None:
        state = db.get(ParentEmailState, parent.id)
        verified = state is not None and state.verified_at is not None
        if verified == (purpose == "reset"):
            _queue_link(db, tasks, parent.id, email, purpose, origin)
    return {"message": _EMAIL_REPLY}


@router.post("/auth/email-action/{purpose}/confirm")
def confirm_email_link(purpose: str, payload: EmailLinkConfirmation, request: Request,
                       response: Response, db: Session = Depends(get_db)):
    _check_email_form(request, response, payload.csrf_token)
    if purpose not in {"verify", "reset"}:
        raise HTTPException(404)
    if payload.password != payload.password_confirmation:
        raise HTTPException(400, "password_confirmation_mismatch")
    now = datetime.now(timezone.utc)
    token_match = (
        ParentEmailToken.digest == hashlib.sha256(payload.token.encode()).digest(),
        ParentEmailToken.purpose == purpose,
    )
    row = db.scalar(select(ParentEmailToken).where(*token_match, ParentEmailToken.expires_at > now))
    if row is None:
        raise HTTPException(400, "invalid_or_expired_email_link")
    parent = db.get(Parent, row.parent_id)
    state = db.get(ParentEmailState, row.parent_id)
    verified = state is not None and state.verified_at is not None
    if verified != (purpose == "reset") or parent is None:
        raise HTTPException(400, "invalid_or_expired_email_link")
    if state is None and not verify_parent_password(payload.current_password, parent.password_hash):
        raise HTTPException(401, "current_password_required")
    password_hash = hash_parent_password(payload.password)
    consumed = db.execute(delete(ParentEmailToken).where(
        *token_match, ParentEmailToken.expires_at > datetime.now(timezone.utc),
    ).execution_options(synchronize_session=False))
    if consumed.rowcount != 1:
        db.rollback()
        raise HTTPException(400, "invalid_or_expired_email_link")
    if purpose == "verify":
        if state is None:
            db.add(ParentEmailState(parent_id=parent.id, verified_at=now))
        else:
            state.verified_at = now
    parent.password_hash = password_hash
    parent.failed_login_attempts = 0
    parent.locked_until = None
    db.execute(update(AuthSession).where(AuthSession.parent_id == parent.id, AuthSession.revoked_at.is_(None))
               .values(revoked_at=now))
    db.commit()
    return {"message": "Đã lưu mật khẩu. Hãy đăng nhập lại."}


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
    tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> ParentRegistrationResponse:
    _require_secure_transport(request)
    _require_same_origin(request)
    csrf_cookie = request.cookies.get(_LOGIN_CSRF_COOKIE, "")
    if not csrf_cookie or not hmac.compare_digest(csrf_cookie, payload.csrf_token):
        raise HTTPException(status_code=403, detail="registration_csrf_validation_failed")
    if payload.password != payload.password_confirmation:
        raise HTTPException(status_code=400, detail="password_confirmation_mismatch")

    origin = _mail_origin()
    if not origin and not is_lab():
        raise HTTPException(503, "account_email_unavailable")
    invite = (payload.invite or "").strip() if invitation_required() else None
    if invite is not None and not invite_is_valid(db, invite):
        raise HTTPException(403, "invitation_required")
    try:
        normalized_email = normalize_parent_email(payload.email)
        if origin:
            try:
                Address(addr_spec=normalized_email)
            except (ValueError, HeaderParseError) as exc:
                raise ValueError("invalid_email") from exc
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
    # An invitation is used up in both cases, for the same reason.
    if invite is not None and not consume_invite(db, invite):
        db.rollback()
        raise HTTPException(403, "invitation_required")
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
            if origin:
                db.flush()
                db.add(ParentEmailState(parent_id=parent.id))
            db.commit()
        except IntegrityError:
            db.rollback()
            # A concurrent registration may win the unique email-digest race.
            # Keep the same public response used for an already-existing account.
            if invite is not None:
                consume_invite(db, invite)
                db.commit()
        except Exception:
            db.rollback()
            raise
        else:
            if origin:
                _queue_link(db, tasks, parent.id, normalized_email, "verify", origin)
    else:
        db.commit()

    response.headers["Cache-Control"] = "no-store"
    return ParentRegistrationResponse(
        message=(
            _EMAIL_REPLY if origin else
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

    login_password_hash = parent.password_hash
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

    current_password_hash = db.scalar(select(Parent.password_hash).where(Parent.id == parent.id))
    if current_password_hash != login_password_hash:
        db.rollback()
        raise HTTPException(status_code=401, detail="invalid_email_or_password")

    email_state = db.get(ParentEmailState, parent.id)
    if email_state is not None and email_state.verified_at is None:
        db.commit()
        raise HTTPException(403, "email_verification_required")
    totp = db.get(ParentTotp, parent.id)
    if totp is not None and totp.enabled_at is not None:
        now = datetime.now(timezone.utc)
        try:
            verify_and_consume(
                db, row=totp, code=payload.totp_code, cipher=data_cipher,
                now=now, require_enabled=True, recovery_code=payload.recovery_code,
            )
        except TotpError as exc:
            db.commit()
            if str(exc) == "totp_temporarily_locked" or exc.retry_after_seconds:
                raise HTTPException(
                    status_code=423, detail="totp_temporarily_locked",
                    headers={"Retry-After": str(exc.retry_after_seconds)},
                ) from exc
            raise HTTPException(status_code=401, detail="invalid_or_expired_totp") from exc
        if payload.reset_totp:
            remove_totp(db, parent.id, now)
    elif payload.recovery_code:
        db.rollback()
        raise HTTPException(status_code=401, detail="invalid_or_expired_totp")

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
