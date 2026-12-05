"""Server-side parent sessions and secure browser-cookie helpers."""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from fastapi import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuthSession


SESSION_COOKIE_NAME = "openguard_session"
SESSION_TTL = timedelta(hours=12)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _token_hash(token: str) -> bytes:
    return hashlib.sha256(token.encode("ascii")).digest()


def _csrf_hash(token: str) -> bytes:
    return hashlib.sha256(token.encode("ascii")).digest()


def issue_session(
    session: Session,
    parent_id: str,
    *,
    now: datetime | None = None,
) -> tuple[str, AuthSession]:
    """Create a random bearer token while storing only its SHA-256 hash."""
    issued_at = now or _utc_now()
    token = secrets.token_urlsafe(32)
    row = AuthSession(
        parent_id=parent_id,
        session_token_hash=_token_hash(token),
        csrf_token_hash=secrets.token_bytes(32),
        created_at=issued_at,
        expires_at=issued_at + SESSION_TTL,
    )
    session.add(row)
    session.flush()
    return token, row


def issue_csrf_token(session: Session, auth_session: AuthSession) -> str:
    """Create a session-bound CSRF token and persist only its hash."""
    token = secrets.token_urlsafe(32)
    auth_session.csrf_token_hash = _csrf_hash(token)
    session.flush()
    return token


def verify_csrf_token(auth_session: AuthSession, token: str | None) -> bool:
    """Constant-time check that a submitted CSRF token belongs to this session."""
    if not token or len(token) > 256:
        return False
    import hmac

    return hmac.compare_digest(auth_session.csrf_token_hash, _csrf_hash(token))


def get_active_session(
    session: Session,
    token: str,
    *,
    now: datetime | None = None,
) -> AuthSession | None:
    """Return an unrevoked, unexpired session matching a cookie token."""
    if not token or len(token) > 256:
        return None
    current_time = now or _utc_now()
    row = session.scalar(
        select(AuthSession).where(AuthSession.session_token_hash == _token_hash(token))
    )
    if row is None or row.revoked_at is not None:
        return None
    expires_at = row.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= current_time:
        return None
    return row


def revoke_session(
    session: Session,
    token: str,
    *,
    now: datetime | None = None,
) -> bool:
    """Revoke a session token; return False when no matching live session exists."""
    if not token or len(token) > 256:
        return False
    row = session.scalar(
        select(AuthSession).where(AuthSession.session_token_hash == _token_hash(token))
    )
    if row is None or row.revoked_at is not None:
        return False
    row.revoked_at = now or _utc_now()
    session.flush()
    return True


def set_session_cookie(
    response: Response,
    token: str,
    *,
    secure: bool = True,
) -> None:
    """Set a fixed-lifetime, host-only browser cookie."""
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=int(SESSION_TTL.total_seconds()),
        httponly=True,
        secure=secure,
        samesite="lax",
        path="/",
    )


def clear_session_cookie(response: Response, *, secure: bool = True) -> None:
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=secure,
        samesite="lax",
    )
