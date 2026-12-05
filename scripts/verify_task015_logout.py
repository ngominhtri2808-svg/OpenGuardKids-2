"""Verify server-side session revocation and browser cookie clearing."""

from __future__ import annotations

import hashlib
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Response

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.database import create_store  # noqa: E402
from app.models import AuthSession, Parent  # noqa: E402
from app.security.sessions import (  # noqa: E402
    SESSION_COOKIE_NAME,
    get_active_session,
    issue_session,
    revoke_session,
    set_session_cookie,
    clear_session_cookie,
)


def check(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def main() -> None:
    now = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)
    with tempfile.TemporaryDirectory(prefix="openguard-task015-") as temp_dir:
        engine, sessions = create_store(Path(temp_dir) / "task015-check.db")
        try:
            with sessions.begin() as db:
                parent = Parent(
                    email_lookup_hash=hashlib.sha256(b"task015@example.invalid").digest(),
                    email_ciphertext=b"synthetic-email",
                    email_nonce=b"0" * 12,
                    email_key_id="test-key",
                    password_hash="test-hash",
                )
                db.add(parent)
                db.flush()
                token, auth_session = issue_session(db, parent.id, now=now)
                session_id = auth_session.id

            with sessions() as db:
                check(get_active_session(db, token, now=now) is not None, "New session was not active")

            logout_response = Response()
            clear_session_cookie(logout_response)
            cookie_header = logout_response.headers.get("set-cookie", "")
            lowered = cookie_header.lower()
            check(cookie_header.startswith(f"{SESSION_COOKIE_NAME}="), "Logout did not target session cookie")
            check("max-age=0" in lowered or "expires=" in lowered, "Cookie was not expired")
            check("httponly" in lowered, "Clearing cookie omitted HttpOnly")
            check("secure" in lowered, "Clearing cookie omitted Secure")
            check("samesite=lax" in lowered, "Clearing cookie omitted SameSite=Lax")
            check("path=/" in lowered, "Clearing cookie path does not match set path")
            print("Browser cookie clearing: PASS (expired with matching security/path attributes)")

            with sessions.begin() as db:
                check(revoke_session(db, token, now=now), "Logout did not revoke session")
            with sessions() as db:
                check(get_active_session(db, token, now=now) is None, "Old token remained active after logout")
                stored = db.get(AuthSession, session_id)
                revoked_at = stored.revoked_at if stored is not None else None
                if revoked_at is not None and revoked_at.tzinfo is None:
                    revoked_at = revoked_at.replace(tzinfo=timezone.utc)
                check(revoked_at == now, "Revocation timestamp was not persisted")
                check(not revoke_session(db, token, now=now), "Repeated revocation should be idempotent")
            print("Server-side logout: PASS (old token rejected; revocation persisted)")
            print("Repeated logout: PASS (idempotent)")
        finally:
            engine.dispose()

    print("Temporary database: removed automatically")
    print("TASK-015 logout verification: PASS")


if __name__ == "__main__":
    main()
