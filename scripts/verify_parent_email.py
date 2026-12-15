"""Check parent email recovery with temporary SQLite and a fake mail sender."""

import os
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi import BackgroundTasks, HTTPException, Request, Response
from sqlalchemy import select, update

from app.database import create_store
from app.models import AuthSession, ParentEmailToken
from app.routes import auth
from app.schemas.auth import ParentLoginRequest, ParentRegistrationRequest
from app.security.data_cipher import DataCipher


def expect_status(code, operation, *args):
    try:
        operation(*args)
    except HTTPException as exc:
        assert exc.status_code == code, exc.status_code
    else:
        raise AssertionError(f"Expected HTTP {code}")


def main():
    csrf = "c" * 32
    origin = "https://open.example.invalid"
    request = Request({
        "type": "http", "scheme": "https", "path": "/auth/email-action",
        "headers": [(b"host", b"open.example.invalid"), (b"origin", origin.encode()),
                    (b"cookie", f"openguard_login_csrf={csrf}".encode())],
        "client": ("127.0.0.1", 1234), "server": ("open.example.invalid", 443),
    })
    email = "parent@example.invalid"
    initial = "Initial test password"
    verified = "Verified test password"
    recovered = "Recovered test password"
    environment = {"OGK_MAIL_ORIGIN": origin, "OGK_SMTP_HOST": "unused.example.invalid",
                   "OGK_SMTP_FROM": "sender@example.invalid"}
    with TemporaryDirectory() as folder, patch.dict(os.environ, environment), patch.object(
        DataCipher, "from_environment", return_value=DataCipher(b"x" * 32, "test")
    ), ExitStack() as cleanup:
        engine, sessions = create_store(Path(folder) / "email.sqlite3")
        cleanup.callback(engine.dispose)
        with sessions() as db:
            tasks = BackgroundTasks()
            auth.register_parent(ParentRegistrationRequest(
                email=email, password=initial, password_confirmation=initial, csrf_token=csrf,
            ), request, Response(), tasks, db)
            assert len(tasks.tasks) == 1
            verification_token = tasks.tasks[0].args[2]
            with patch.object(auth.smtplib, "SMTP_SSL") as smtp:
                tasks.tasks[0].func(*tasks.tasks[0].args)
                message = smtp.return_value.__enter__.return_value.send_message.call_args.args[0]
                assert str(message["To"]) == email
                assert f"{origin}/auth/email-action#verify/{verification_token}" in message.get_content()
            assert verification_token.encode() != db.scalar(select(ParentEmailToken)).digest
            expect_status(403, auth.parent_login, ParentLoginRequest(
                email=email, password=initial, csrf_token=csrf,
            ), request, Response(), db)
            db.rollback()
            verify = auth.EmailLinkConfirmation(token=verification_token, password=verified,
                                                password_confirmation=verified, csrf_token=csrf)
            expect_status(400, auth.confirm_email_link, "reset", verify, request, Response(), db)
            auth.confirm_email_link("verify", verify, request, Response(), db)
            auth.parent_login(ParentLoginRequest(email=email, password=verified, csrf_token=csrf),
                              request, Response(), db)
            tasks = BackgroundTasks()
            reset = auth.EmailLinkRequest(email=email, csrf_token=csrf)
            known = auth.request_email_link("reset", reset, request, Response(), tasks, db)
            unknown = auth.request_email_link(
                "reset", reset.model_copy(update={"email": "unknown@example.invalid"}),
                request, Response(), tasks, db,
            )
            assert known == unknown
            auth.request_email_link("reset", reset, request, Response(), tasks, db)
            assert len(tasks.tasks) == 1
            confirmation = auth.EmailLinkConfirmation(token=tasks.tasks[0].args[2], password=recovered,
                                                      password_confirmation=recovered, csrf_token=csrf)
            db.execute(update(ParentEmailToken).values(expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)))
            db.commit()
            expect_status(400, auth.confirm_email_link, "reset", confirmation, request, Response(), db)
            db.execute(update(ParentEmailToken).values(expires_at=datetime.now(timezone.utc) + timedelta(minutes=5)))
            db.commit()
            auth.confirm_email_link("reset", confirmation, request, Response(), db)
            assert db.scalar(select(AuthSession)).revoked_at is not None
            expect_status(400, auth.confirm_email_link, "reset", confirmation, request, Response(), db)
            expect_status(401, auth.parent_login, ParentLoginRequest(email=email, password=verified, csrf_token=csrf),
                          request, Response(), db)
            auth.parent_login(ParentLoginRequest(email=email, password=recovered, csrf_token=csrf),
                              request, Response(), db)
    print("Parent email verification and recovery: PASS (no mail sent)")


if __name__ == "__main__":
    main()
