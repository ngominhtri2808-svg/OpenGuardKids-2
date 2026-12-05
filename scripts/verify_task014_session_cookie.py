"""Verify TASK-014 cookie attributes and 12-hour server session expiry."""

from __future__ import annotations

import hashlib
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import Response

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.database import create_store  # noqa: E402
from app.models import AuthSession, Parent  # noqa: E402
from app.security.sessions import (  # noqa: E402
    SESSION_COOKIE_NAME,
    SESSION_TTL,
    get_active_session,
    issue_session,
    set_session_cookie,
)


def check(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def main() -> None:
    now = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)
    with tempfile.TemporaryDirectory(prefix="openguard-task014-") as temp_dir:
        engine, sessions = create_store(Path(temp_dir) / "task014-check.db")
        try:
            with sessions.begin() as db:
                parent = Parent(
                    email_lookup_hash=hashlib.sha256(b"task014@example.invalid").digest(),
                    email_ciphertext=b"synthetic-email",
                    email_nonce=b"0" * 12,
                    email_key_id="test-key",
                    password_hash="test-hash",
                )
                db.add(parent)
                db.flush()
                parent_id = parent.id
                token, row = issue_session(db, parent_id, now=now)
                session_id = row.id

            cookie_response = Response()
            set_session_cookie(cookie_response, token)
            cookie_header = cookie_response.headers["set-cookie"]
            check(f"{SESSION_COOKIE_NAME}={token}" in cookie_header, "Cookie name/value missing")
            check("httponly" in cookie_header.lower(), "HttpOnly flag missing")
            check("secure" in cookie_header.lower(), "Secure flag missing")
            check("samesite=lax" in cookie_header.lower(), "SameSite=Lax missing")
            check("path=/" in cookie_header.lower(), "Cookie path missing")
            check("max-age=43200" in cookie_header.lower(), "Cookie Max-Age is not 12 hours")
            print("Cookie attributes: PASS (HttpOnly, Secure, SameSite=Lax, Max-Age=43200)")

            with sessions() as db:
                active = get_active_session(db, token, now=now + SESSION_TTL - timedelta(seconds=1))
                check(active is not None and active.id == session_id, "Session expired before 12 hours")
                expired = get_active_session(db, token, now=now + SESSION_TTL)
                check(expired is None, "Session remained active at 12 hours")
                print("Server session expiry: PASS (active before 12h; expired at 12h)")

                stored_hash = db.get(AuthSession, session_id)
                check(stored_hash is not None, "Session row missing")
                check(stored_hash.session_token_hash == hashlib.sha256(token.encode("ascii")).digest(), "Raw token was stored")
                print("Token storage: PASS (only SHA-256 hash persisted)")
        finally:
            engine.dispose()

    print("Temporary database: removed automatically")
    print("TASK-014 session-cookie verification: PASS")


if __name__ == "__main__":
    main()
