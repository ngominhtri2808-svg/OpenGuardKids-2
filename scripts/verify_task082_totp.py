"""Verify TOTP enrollment and parent login with a temporary account/database."""

from __future__ import annotations

import base64
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException, Request, Response

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import create_store  # noqa: E402
from app.routes.auth import parent_login  # noqa: E402
from app.routes.parent_totp import DisableTotp, TotpCode, disable_totp, finish_totp_setup, rotate_recovery_codes  # noqa: E402
from app.models import AuthSession, Parent, ParentRecoveryCode, ParentTotp  # noqa: E402
from app.schemas.auth import ParentLoginRequest  # noqa: E402
from app.security.data_cipher import DataCipher  # noqa: E402
from app.security.parent_identity import parent_email_lookup_hash  # noqa: E402
from app.security.passwords import hash_parent_password  # noqa: E402
from app.security.sessions import issue_csrf_token, issue_session, set_session_cookie  # noqa: E402
from app.security.totp import (  # noqa: E402
    TotpError, begin_enrollment, code_for_step, confirm_enrollment, matching_step, verify_and_consume,
)


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> None:
    now = datetime.now(timezone.utc) - timedelta(minutes=2)
    rfc_secret = base64.b32encode(b"12345678901234567890").decode("ascii")
    check(code_for_step(rfc_secret, 1) == "287082", "RFC 6238 SHA-1 test vector mismatch")
    with tempfile.TemporaryDirectory(prefix="ogk-task082-") as temp:
        engine, sessions = create_store(Path(temp) / "totp.sqlite3")
        cipher = DataCipher(b"t" * 32, "task082-test")
        email = "totp@example.invalid"
        password = "Example lab password 082"
        with sessions.begin() as db:
            parent = Parent(
                email_lookup_hash=parent_email_lookup_hash(cipher, email),
                email_ciphertext=b"test", email_nonce=b"n" * 12, email_key_id="test",
                password_hash=hash_parent_password(password),
            )
            db.add(parent)
            db.flush()
            parent_id = parent.id
            old_token, old_session = issue_session(db, parent_id, now=now)
            old_session_id = old_session.id
            csrf = issue_csrf_token(db, old_session)
            secret = begin_enrollment(db, parent_id=parent_id, cipher=cipher, now=now)
            check(len(secret) == 32, "TOTP secret length is wrong")
            check(secret.encode() not in db.get(ParentTotp, parent_id).secret_ciphertext, "plaintext secret stored")
            check(matching_step(secret, code_for_step(secret, int(now.timestamp()) // 30), now=now) is not None, "valid code rejected")
            check(matching_step(secret, "00000x", now=now) is None, "invalid format accepted")
            old_code = code_for_step(secret, int(now.timestamp()) // 30 - 2)
            check(matching_step(secret, old_code, now=now) is None, "expired code accepted")
            print("RFC 6238-style 30-second code, malformed and expired-code checks: PASS")

            try:
                confirm_enrollment(db, parent_id=parent_id, code="123456", cipher=cipher, now=now)
            except TotpError:
                pass
            else:
                raise AssertionError("wrong setup code enabled TOTP")
            check(db.get(ParentTotp, parent_id).enabled_at is None, "TOTP enabled before confirmation")
            try:
                confirm_enrollment(db, parent_id=parent_id, code=code_for_step(secret, int(now.timestamp()) // 30), cipher=cipher, now=now + timedelta(minutes=11))
            except TotpError:
                pass
            else:
                raise AssertionError("expired enrollment was accepted")
            confirm_enrollment(db, parent_id=parent_id, code=code_for_step(secret, int(now.timestamp()) // 30), cipher=cipher, now=now)
            check(db.get(AuthSession, old_session_id).revoked_at is not None, "old session remained active")
            print("Wrong setup code rejected; correct code enables TOTP and revokes old session: PASS")

            row = db.get(ParentTotp, parent_id)
            try:
                verify_and_consume(db, row=row, code=code_for_step(secret, int(now.timestamp()) // 30), cipher=cipher, now=now, require_enabled=True)
            except TotpError:
                pass
            else:
                raise AssertionError("replayed activation code accepted")
            print("Previously used TOTP step cannot be replayed: PASS")

        key_env = {
            "OPENGUARD_DATA_KEY_B64": base64.b64encode(b"t" * 32).decode("ascii"),
            "OPENGUARD_DATA_KEY_ID": "task082-test",
        }
        with patch.dict(os.environ, key_env):
            def attempt(code: str | None, recovery: str | None = None, *, reset: bool = False,
                        login_password: str = password) -> tuple[int, Response]:
                request = Request({
                    "type": "http", "method": "POST", "scheme": "https", "path": "/auth/login",
                    "server": ("testserver", 443), "client": ("127.0.0.1", 12345),
                    "headers": [(b"origin", b"https://testserver"), (b"cookie", f"openguard_login_csrf={csrf}".encode())],
                    "query_string": b"",
                })
                response = Response()
                with sessions() as db:
                    try:
                        parent_login(
                            ParentLoginRequest(email=email, password=login_password, csrf_token=csrf, totp_code=code,
                                               recovery_code=recovery, reset_totp=reset),
                            request, response, db,
                        )
                        return 200, response
                    except HTTPException as exc:
                        return exc.status_code, response

            missing_status, _ = attempt(None)
            check(missing_status == 401, f"missing code issued a session or failed unexpectedly: {missing_status}")
            check(attempt("000000")[0] == 401, "wrong code was accepted")
            print("Enabled TOTP blocks login without a code or with a wrong code: PASS")
            current_step = int(datetime.now(timezone.utc).timestamp()) // 30
            valid_status, valid_response = attempt(code_for_step(secret, current_step))
            check(valid_status == 200 and "openguard_session=" in valid_response.headers.get("set-cookie", ""), "current code was rejected")
            check(attempt(code_for_step(secret, current_step))[0] == 401, "replayed login code accepted")
            check(attempt(code_for_step(secret, current_step - 2))[0] == 401, "expired login code accepted")
            print("Correct login code is accepted once; replay and expired login codes are rejected: PASS")
            with sessions() as db:
                active_session = db.query(AuthSession).filter(
                    AuthSession.parent_id == parent_id, AuthSession.revoked_at.is_(None)
                ).order_by(AuthSession.created_at.desc()).first()
                check(active_session is not None, "no active TOTP session to revoke")
                request = Request({
                    "type": "http", "method": "POST", "scheme": "https", "path": "/auth/totp/disable",
                    "server": ("testserver", 443), "client": ("127.0.0.1", 12345),
                    "headers": [(b"origin", b"https://testserver")], "query_string": b"",
                })
                result = disable_totp(
                    DisableTotp(password=password, code=code_for_step(secret, current_step + 1)),
                    request, Response(), active_session, db,
                )
                check(result["enabled"] is False and db.get(ParentTotp, parent_id) is None, "TOTP disabling failed")
                check(db.get(AuthSession, active_session.id).revoked_at is not None, "disable left a session active")
            print("Password plus fresh TOTP disables the factor and revokes sessions: PASS")
            check(attempt(None)[0] == 200, "password-only login did not recover after disabling TOTP")
            print("Account without TOTP still supports password-only login: PASS")
            with sessions() as db:
                active = db.query(AuthSession).filter_by(parent_id=parent_id, revoked_at=None).first()
                check(active is not None, "no active account session")
                present = datetime.now(timezone.utc)
                secret = begin_enrollment(db, parent_id=parent_id, cipher=cipher, now=present)
                step = int(present.timestamp()) // 30
                response = Response()
                result = finish_totp_setup(TotpCode(code=code_for_step(secret, step)), request, response, active, db)
                codes = result["recovery_codes"]
                digests = {record.digest for record in db.query(ParentRecoveryCode).all()}
                check(len(set(codes)) == len(digests) == 10 and all(len(digest) == 32 for digest in digests),
                      "setup did not return ten codes and store only digests")
                check(response.headers.get("cache-control") == "no-store", "setup may be cached")
            check(attempt(None, codes[0], login_password="Invalid example password")[0] == 401, "code replaced password")
            check(attempt(None, codes[0].lower().replace("-", ""))[0] == 200, "valid code rejected")
            check(attempt(None, codes[0])[0] == 401, "used recovery code accepted again")
            with sessions() as db:
                active = db.query(AuthSession).filter_by(parent_id=parent_id, revoked_at=None).first()
                result = rotate_recovery_codes(DisableTotp(password=password, code=code_for_step(secret, step + 1)),
                                               request, Response(), active, db)
                replacement = result["recovery_codes"]
                check(len(replacement) == 10 and not set(replacement).intersection(codes), "codes not replaced")
            check(attempt(None, codes[1])[0] == 401, "rotation left old code valid")
            check(attempt(None, replacement[-1], reset=True)[0] == 200, "recovery reset failed")
            with sessions() as db:
                check(db.get(ParentTotp, parent_id) is None and db.query(ParentRecoveryCode).count() == 0,
                      "recovery reset kept old factors")
                check(db.query(AuthSession).filter_by(parent_id=parent_id, revoked_at=None).count() == 1,
                      "recovery reset did not revoke old sessions")
            print("Recovery codes are single use, replaceable and can reset TOTP and revoke sessions: PASS")
            with sessions() as db:
                future = datetime.now(timezone.utc) + timedelta(minutes=2)
                new_secret = begin_enrollment(db, parent_id=parent_id, cipher=cipher, now=future)
                confirm_enrollment(db, parent_id=parent_id, code=code_for_step(new_secret, int(future.timestamp()) // 30), cipher=cipher, now=future)
                row = db.get(ParentTotp, parent_id)
                for _ in range(5):
                    try:
                        verify_and_consume(db, row=row, code="xxxxxx", cipher=cipher, now=future + timedelta(seconds=30), require_enabled=True)
                    except TotpError:
                        pass
                    else:
                        raise AssertionError("invalid code passed during lockout test")
                check(row.locked_until is not None, "five bad codes did not lock TOTP")
                try:
                    verify_and_consume(db, row=row, code=code_for_step(new_secret, int(future.timestamp()) // 30 + 1), cipher=cipher, now=future + timedelta(seconds=30), require_enabled=True)
                except TotpError as exc:
                    check(str(exc) == "totp_temporarily_locked", "valid code was not locked out")
                else:
                    raise AssertionError("locked TOTP accepted a code")
            print("Five wrong codes lock TOTP temporarily, including otherwise valid codes: PASS")
        engine.dispose()
    print("TASK-082 TOTP verification: PASS (temporary database removed; secret/code not printed)")


if __name__ == "__main__":
    main()
