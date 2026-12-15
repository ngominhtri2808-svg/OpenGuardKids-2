"""Verify provisioning and platform authorization with a disposable database."""

import asyncio
import os
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi import HTTPException, Request

from app.database import create_store
from app.models import Parent, ParentTotp
from app.routes.admin import platform_manage, platform_overview, platform_principal
from app.security.authorization import Action, Role, is_allowed
from app.security.sessions import issue_session


def main():
    with TemporaryDirectory() as folder:
        engine, sessions = create_store(Path(folder) / "admin.sqlite3")
        try:
            with sessions.begin() as db:
                account = Parent(email_lookup_hash=b"p" * 32, email_ciphertext=b"synthetic-email",
                                 email_nonce=b"n" * 12, email_key_id="test", password_hash="test")
                db.add(account)
                db.flush()
                token, _ = issue_session(db, account.id)
                request = Request({
                    "type": "http", "method": "GET", "scheme": "https", "path": "/admin",
                    "server": ("lab.test", 443), "client": ("127.0.0.1", 12345),
                    "headers": [(b"cookie", f"openguard_session={token}".encode())],
                })
                with patch.dict(os.environ, {"OGK_PLATFORM_ADMIN_IDS": account.id}):
                    ordinary = platform_principal(request, db)
                    assert ordinary.role == Role.PARENT
                    try:
                        asyncio.run(platform_manage(request, ordinary))
                    except HTTPException as exc:
                        assert exc.status_code == 403
                    else:
                        raise AssertionError("Operator without TOTP accessed admin")
                    db.add(ParentTotp(parent_id=account.id, secret_ciphertext=b"test", secret_nonce=b"n" * 12,
                                      secret_key_id="test", enabled_at=datetime.now(timezone.utc)))
                    db.flush()
                    operator = platform_principal(request, db)
                    assert asyncio.run(platform_manage(request, operator)).role == Role.ADMIN
                    assert not is_allowed(operator, Action.REPORT_VIEW)
                    assert not is_allowed(operator, Action.AUDIT_VIEW)
                    page = platform_overview(request, operator, db)
                    assert "Quản trị hệ thống" in page.body.decode() and b"synthetic-email" not in page.body
                    assert page.headers["cache-control"] == "no-store"
                with patch.dict(os.environ, {"OGK_PLATFORM_ADMIN_IDS": ""}):
                    assert platform_principal(request, db).role == Role.PARENT
        finally:
            engine.dispose()
    print("PASS: explicit provisioning, TOTP requirement, aggregate overview, no family grants.")


if __name__ == "__main__":
    main()
