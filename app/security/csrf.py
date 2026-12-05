"""FastAPI dependency for protecting cookie-authenticated write routes."""

from __future__ import annotations

from typing import Callable

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.models import AuthSession
from app.security.sessions import (
    SESSION_COOKIE_NAME,
    get_active_session,
    verify_csrf_token,
)


def require_csrf(get_db: Callable):
    """Build a dependency to attach to every cookie-authenticated write route.

    The dependency requires a live session cookie and an X-CSRF-Token header
    whose value hashes to the token stored for that specific session.
    """

    async def dependency(
        request: Request,
        db: Session = Depends(get_db),
    ) -> AuthSession:
        raw_session = request.cookies.get(SESSION_COOKIE_NAME)
        auth_session = get_active_session(db, raw_session or "")
        if auth_session is None:
            raise HTTPException(status_code=401, detail="authentication_required")

        csrf_token = request.headers.get("x-csrf-token")
        if not verify_csrf_token(auth_session, csrf_token):
            raise HTTPException(status_code=403, detail="csrf_validation_failed")
        return auth_session

    return dependency
