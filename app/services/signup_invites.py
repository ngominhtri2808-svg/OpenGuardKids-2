"""One-time invitations that let a new parent sign up on a server that is not open to everyone."""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import SignupInvite

INVITE_DAYS = 7


def _digest(code: str) -> bytes:
    return hashlib.sha256(code.encode("utf-8")).digest()


def create_invite(session: Session, *, days: int = INVITE_DAYS, now: datetime | None = None) -> str:
    """Store only the hash and return the code once. Caller commits."""
    current = now or datetime.now(timezone.utc)
    session.execute(delete(SignupInvite).where(SignupInvite.expires_at <= current))
    code = secrets.token_urlsafe(24)
    session.add(SignupInvite(digest=_digest(code), created_at=current, expires_at=current + timedelta(days=days)))
    session.flush()
    return code


def invite_is_valid(session: Session, code: str | None, *, now: datetime | None = None) -> bool:
    return bool(code) and session.scalar(select(SignupInvite.digest).where(
        SignupInvite.digest == _digest(code), SignupInvite.expires_at > (now or datetime.now(timezone.utc)))) is not None


def consume_invite(session: Session, code: str, *, now: datetime | None = None) -> bool:
    """Use the invitation; only one of two simultaneous sign-ups succeeds. Caller commits."""
    result = session.execute(delete(SignupInvite).where(
        SignupInvite.digest == _digest(code), SignupInvite.expires_at > (now or datetime.now(timezone.utc)),
    ).execution_options(synchronize_session=False))
    return result.rowcount == 1
