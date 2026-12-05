"""Persistent account lockout after repeated failed parent logins."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from math import ceil

from sqlalchemy import case, or_, select, update
from sqlalchemy.orm import Session

from app.models import Parent
from app.security.passwords import verify_parent_password


MAX_FAILED_ATTEMPTS = 5
LOCKOUT_DURATION = timedelta(minutes=15)


@dataclass(frozen=True)
class LoginResult:
    authenticated: bool
    locked: bool = False
    retry_after_seconds: int = 0


def _utc(value: datetime | None, fallback: datetime) -> datetime:
    if value is None:
        return fallback
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def lockout_remaining_seconds(
    session: Session,
    parent_id: str,
    *,
    now: datetime | None = None,
) -> int:
    """Return positive seconds remaining, or clear an expired lock and return 0."""
    current = _utc(now, datetime.now(timezone.utc))
    parent = session.get(Parent, parent_id)
    if parent is None or parent.locked_until is None:
        return 0

    locked_until = _utc(parent.locked_until, current)
    if current < locked_until:
        return max(1, ceil((locked_until - current).total_seconds()))

    # Expiry resets the consecutive-failure window. The WHERE protects a newer
    # lock written by another request after this row was read.
    session.execute(
        update(Parent)
        .where(Parent.id == parent_id, Parent.locked_until <= current)
        .values(failed_login_attempts=0, locked_until=None)
        .execution_options(synchronize_session=False)
    )
    session.expire(parent, ["failed_login_attempts", "locked_until"])
    session.flush()
    return 0


def record_failed_login(
    session: Session,
    parent_id: str,
    *,
    now: datetime | None = None,
) -> LoginResult:
    """Atomically count a failure; the fifth failure starts a 15-minute lock."""
    current = _utc(now, datetime.now(timezone.utc))
    lock_until = current + LOCKOUT_DURATION
    expired_lock = Parent.locked_until.is_not(None) & (Parent.locked_until <= current)
    base_count = case(
        (expired_lock, 0),
        else_=Parent.failed_login_attempts,
    )
    new_count = base_count + 1
    new_locked_until = case(
        (new_count >= MAX_FAILED_ATTEMPTS, lock_until),
        else_=None,
    )
    eligible = or_(Parent.locked_until.is_(None), Parent.locked_until <= current)

    result = session.execute(
        update(Parent)
        .where(Parent.id == parent_id, eligible)
        .values(failed_login_attempts=new_count, locked_until=new_locked_until)
        .execution_options(synchronize_session=False)
    )
    session.expire_all()
    session.flush()
    if result.rowcount == 0:
        remaining = lockout_remaining_seconds(session, parent_id, now=current)
        return LoginResult(False, locked=remaining > 0, retry_after_seconds=remaining)

    remaining = lockout_remaining_seconds(session, parent_id, now=current)
    return LoginResult(False, locked=remaining > 0, retry_after_seconds=remaining)


def clear_failed_logins(session: Session, parent_id: str) -> None:
    session.execute(
        update(Parent)
        .where(Parent.id == parent_id)
        .values(failed_login_attempts=0, locked_until=None)
        .execution_options(synchronize_session=False)
    )
    session.expire_all()
    session.flush()


def authenticate_parent(
    session: Session,
    parent_id: str,
    password: str,
    *,
    now: datetime | None = None,
) -> LoginResult:
    """Authenticate by internal parent ID after account lookup.

    Routes should return a generic authentication error for unknown accounts
    and wrong passwords. IP-based rate limits are handled separately by TASK-013.
    """
    current = _utc(now, datetime.now(timezone.utc))
    parent = session.scalar(select(Parent).where(Parent.id == parent_id))
    if parent is None:
        return LoginResult(False)

    remaining = lockout_remaining_seconds(session, parent_id, now=current)
    if remaining > 0:
        return LoginResult(False, locked=True, retry_after_seconds=remaining)

    if verify_parent_password(password, parent.password_hash):
        clear_failed_logins(session, parent_id)
        return LoginResult(True)
    return record_failed_login(session, parent_id, now=current)
