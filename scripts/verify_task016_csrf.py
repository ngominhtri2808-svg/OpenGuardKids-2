"""Verify CSRF enforcement on cookie-authenticated FastAPI write routes."""

from __future__ import annotations

import asyncio
import hashlib
import sys
import tempfile
from pathlib import Path

from fastapi import Depends, FastAPI

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.database import create_store  # noqa: E402
from app.models import Parent  # noqa: E402
from app.security.csrf import require_csrf  # noqa: E402
from app.security.sessions import issue_csrf_token, issue_session  # noqa: E402


async def invoke(app, *, cookie: str | None, csrf: str | None) -> tuple[int, bytes]:
    headers = []
    if cookie is not None:
        headers.append((b"cookie", cookie.encode("latin-1")))
    if csrf is not None:
        headers.append((b"x-csrf-token", csrf.encode("latin-1")))
    scope = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/write",
        "raw_path": b"/write",
        "query_string": b"",
        "root_path": "",
        "headers": headers,
        "client": ("127.0.0.1", 12345),
        "server": ("testserver", 80),
    }
    sent = False
    output: list[dict] = []

    async def receive():
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": b"", "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message):
        output.append(message)

    await app(scope, receive, send)
    status = next(item["status"] for item in output if item["type"] == "http.response.start")
    body = b"".join(item.get("body", b"") for item in output if item["type"] == "http.response.body")
    return status, body


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="openguard-task016-") as temp_dir:
        engine, sessions = create_store(Path(temp_dir) / "task016-check.db")
        try:
            with sessions.begin() as db:
                parent = Parent(
                    email_lookup_hash=hashlib.sha256(b"task016@example.invalid").digest(),
                    email_ciphertext=b"synthetic-email",
                    email_nonce=b"0" * 12,
                    email_key_id="test-key",
                    password_hash="test-hash",
                )
                db.add(parent)
                db.flush()
                session_token, auth_session = issue_session(db, parent.id)
                csrf_token = issue_csrf_token(db, auth_session)

            def get_db():
                with sessions() as db:
                    yield db

            app = FastAPI()
            app.post("/write", dependencies=[Depends(require_csrf(get_db))])(lambda: {"ok": True})
            cookie = f"openguard_session={session_token}"

            missing_status, _ = asyncio.run(invoke(app, cookie=cookie, csrf=None))
            if missing_status != 403:
                raise RuntimeError(f"Missing CSRF token returned {missing_status}, expected 403")
            invalid_status, _ = asyncio.run(invoke(app, cookie=cookie, csrf="wrong-token"))
            if invalid_status != 403:
                raise RuntimeError(f"Invalid CSRF token returned {invalid_status}, expected 403")
            print("Missing/invalid CSRF token: PASS (both rejected with 403)")

            accepted_status, accepted_body = asyncio.run(invoke(app, cookie=cookie, csrf=csrf_token))
            if accepted_status != 200 or accepted_body != b'{"ok":true}':
                raise RuntimeError(f"Valid CSRF token was not accepted: {accepted_status} {accepted_body!r}")
            print("Valid session-bound CSRF token: PASS")

            unauthenticated_status, _ = asyncio.run(
                invoke(app, cookie="openguard_session=unknown-session", csrf=csrf_token)
            )
            if unauthenticated_status != 401:
                raise RuntimeError(f"Invalid session returned {unauthenticated_status}, expected 401")
            print("Missing/invalid session: PASS (rejected with 401)")
        finally:
            engine.dispose()

    print("Temporary database: removed automatically")
    print("TASK-016 CSRF verification: PASS")


if __name__ == "__main__":
    main()
