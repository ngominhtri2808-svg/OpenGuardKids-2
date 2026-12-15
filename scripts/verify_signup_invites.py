"""Check invitation-only sign-up with temporary SQLite and a fake mail sender."""

from __future__ import annotations

import contextlib
import io
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from fastapi import BackgroundTasks, HTTPException, Request, Response  # noqa: E402
from sqlalchemy import select  # noqa: E402

import run_production  # noqa: E402
from app.database import create_store  # noqa: E402
from app.deployment import render_static_page  # noqa: E402
from app.models import Parent, SignupInvite  # noqa: E402
from app.routes import auth  # noqa: E402
from app.schemas.auth import ParentRegistrationRequest  # noqa: E402
from app.services.signup_invites import create_invite, invite_is_valid  # noqa: E402
from verify_production_mode import clean_environment  # noqa: E402

ORIGIN, CSRF, PASSWORD = "https://kids.example.invalid", "c" * 32, "synthetic-password-1"
REQUEST = Request({
    "type": "http", "scheme": "https", "path": "/auth/register", "client": ("127.0.0.1", 1), "server": ("kids.example.invalid", 443),
    "headers": [(b"host", b"kids.example.invalid"), (b"origin", ORIGIN.encode()), (b"cookie", f"openguard_login_csrf={CSRF}".encode())],
})


def sign_up(db, email: str, invite: str | None) -> tuple[int, str, int]:
    tasks = BackgroundTasks()
    try:
        result = auth.register_parent(ParentRegistrationRequest(
            email=email, password=PASSWORD, password_confirmation=PASSWORD, csrf_token=CSRF, invite=invite,
        ), REQUEST, Response(), tasks, db)
    except HTTPException as exc:
        db.rollback()
        return exc.status_code, str(exc.detail), 0
    return 202, result.message, len(tasks.tasks)


def command(*arguments: str) -> str:
    output = io.StringIO()
    with patch.object(sys, "argv", ["run_production.py", *arguments]), contextlib.redirect_stdout(output):
        run_production.main()
    return output.getvalue()


def main() -> None:
    with patch.dict(os.environ, clean_environment(), clear=True), \
            tempfile.TemporaryDirectory(prefix="ogk-invite-", ignore_cleanup_errors=True) as temp:
        state = Path(temp) / "state"
        command("init", "--state-dir", str(state))
        where = ("--state-dir", str(state), "--public-origin", ORIGIN)
        text = command("invite", *where)
        link = text.strip().splitlines()[-1]
        assert link.startswith(f"{ORIGIN}/auth/register#invite/"), text
        code = link.rpartition("/")[2]
        os.environ.update(run_production.load_keys(state) | {
            "OGK_ENVIRONMENT": "production", "OGK_MAIL_ORIGIN": ORIGIN, "OGK_SMTP_HOST": "unused.example.invalid",
            "OGK_SMTP_FROM": "sender@example.invalid"})
        page = (ROOT / "templates/parent_register.html").read_text(encoding="utf-8")
        engine, sessions = create_store(state / run_production.DATABASE_NAME)
        with sessions() as db:
            assert code.encode() != db.scalar(select(SignupInvite.digest))
            for wrong in (None, "", "x" * 32, code[:-1]):
                assert sign_up(db, "a@example.invalid", wrong)[:2] == (403, "invitation_required"), wrong
            assert db.scalar(select(Parent)) is None
            first = sign_up(db, "a@example.invalid", code)
            assert first[0] == 202 and first[2] == 1
            assert sign_up(db, "b@example.invalid", code)[0] == 403, "one invitation made two accounts"
            print("Only a valid invitation makes an account, and only one: PASS")

            # The answer and the cost are the same when the address already has an account.
            second = create_invite(db)
            db.commit()
            known = sign_up(db, "a@example.invalid", second)
            assert known == (202, first[1], 0) and not invite_is_valid(db, second)
            assert len(db.scalars(select(Parent)).all()) == 1
            old = create_invite(db, now=datetime.now(timezone.utc) - timedelta(days=8))
            db.commit()
            assert sign_up(db, "c@example.invalid", old)[0] == 403
            print("An invitation does not reveal existing accounts and expires after seven days: PASS")

            cancelled = create_invite(db)
            db.commit()
            assert "Cancelled" in command("invite", *where, "--cancel-all")
            assert sign_up(db, "c@example.invalid", cancelled)[0] == 403
            assert 'id="invite"' in render_static_page(page)
            print("Unused invitations can be cancelled; the form asks for the code: PASS")

            os.environ["OGK_SIGNUP"] = "open"
            assert sign_up(db, "d@example.invalid", None)[0] == 202 and 'id="invite"' not in render_static_page(page)
            del os.environ["OGK_SIGNUP"], os.environ["OGK_ENVIRONMENT"]
            assert sign_up(db, "e@example.invalid", None)[0] == 202 and 'id="invite"' not in render_static_page(page)
            print("Open sign-up is a choice of the operator; the lab needs no invitation: PASS")
        engine.dispose()
    print("Sign-up invitation verification: PASS (no mail sent, temporary data removed)")


if __name__ == "__main__":
    main()
