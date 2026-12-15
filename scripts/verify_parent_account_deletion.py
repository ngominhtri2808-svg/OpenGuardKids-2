"""Verify parent account erasure and offline wipe tickets using temporary SQLite."""

import time
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi import HTTPException, Request, Response
from sqlalchemy import func, select

from app.database import create_store
from app.models import (
    AuthSession, Child, ChildDeletionRequest, DetachedDeletionTicket, Device, Parent, ParentEmailState,
    ParentEmailToken, ParentProfile, ParentRecoveryCode, ParentTotp,
)
from app.routes import parent_deletion as routes
from app.security.data_cipher import DataCipher
from app.security.device_tokens import DeviceTokenError, issue_device_tokens, validate_access_token
from app.security.passwords import hash_parent_password
from app.security.sessions import issue_csrf_token, issue_session
from app.security.totp import begin_enrollment, code_for_step, confirm_enrollment, replace_recovery_codes
from app.services.child_data_deletion import request_child_data_deletion


def expect_status(code, operation, *args):
    try:
        operation(*args)
    except HTTPException as exc:
        assert exc.status_code == code
    else:
        raise AssertionError(f"Expected HTTP {code}")


def main():
    now = datetime.now(timezone.utc)
    cipher = DataCipher(b"k" * 32, "delete-test")
    signing_key = b"s" * 32
    password = "Synthetic account password"
    with TemporaryDirectory() as path, ExitStack() as cleanup, patch.object(
        DataCipher, "from_environment", return_value=cipher,
    ), patch.object(routes, "device_token_signing_key_from_environment", return_value=signing_key):
        engine, sessions = create_store(Path(path) / "accounts.sqlite3")
        cleanup.callback(engine.dispose)
        with sessions() as db:
            parents = [Parent(email_lookup_hash=bytes([i]) * 32, email_ciphertext=b"test",
                              email_nonce=b"n" * 12, email_key_id="test",
                              password_hash=hash_parent_password(password)) for i in (1, 2)]
            db.add_all(parents)
            db.flush()
            parent_id, other_id = (parent.id for parent in parents)
            children = [Child(parent_id=owner, display_name_ciphertext=b"synthetic",
                              display_name_nonce=b"n" * 12, display_name_key_id="test")
                        for owner in (parent_id, parent_id, other_id)]
            db.add_all(children)
            db.flush()
            child_ids = [child.id for child in children]
            devices = [Device(child_id=child_id, fingerprint_minimal={}, device_secret_hash=b"d" * 32)
                       for child_id in child_ids]
            db.add_all(devices)
            db.flush()
            device_ids = [device.id for device in devices]
            credentials = [issue_device_tokens(db, device_id, signing_key).access_token for device_id in device_ids]
            first_wipe = request_child_data_deletion(db, parent_id=parent_id, child_id=child_ids[0])
            db.add_all([
                ParentProfile(parent_id=parent_id, ciphertext=b"profile", nonce=b"n" * 12, key_id="test"),
                ParentEmailState(parent_id=parent_id, verified_at=now),
                ParentEmailToken(parent_id=parent_id, purpose="reset", digest=b"d" * 32, sent_at=now,
                                 expires_at=now + timedelta(minutes=30)),
            ])
            setup_time = now - timedelta(seconds=30)
            secret = begin_enrollment(db, parent_id=parent_id, cipher=cipher, now=setup_time)
            confirm_enrollment(db, parent_id=parent_id, code=code_for_step(secret, int(setup_time.timestamp()) // 30),
                               cipher=cipher, now=setup_time)
            replace_recovery_codes(db, parent_id, cipher)
            token, auth_session = issue_session(db, parent_id)
            csrf = issue_csrf_token(db, auth_session)
            _, other_session = issue_session(db, other_id)
            other_session_id = other_session.id
            db.commit()

            request = Request({
                "type": "http", "method": "POST", "scheme": "https", "path": "/parent/account/delete",
                "server": ("lab.test", 443), "client": ("127.0.0.1", 1234),
                "headers": [(b"origin", b"https://lab.test"), (b"x-csrf-token", csrf.encode()),
                            (b"cookie", f"openguard_session={token}".encode())],
            })
            payload = routes.DeleteParentConfirmation(confirmation="XOA TAI KHOAN", password=password)
            expect_status(400, routes.delete_parent_account, payload.model_copy(update={"confirmation": "XOA"}),
                          request, Response(), auth_session, db)
            expect_status(401, routes.delete_parent_account, payload.model_copy(update={"password": "wrong"}),
                          request, Response(), auth_session, db)
            expect_status(401, routes.delete_parent_account, payload, request, Response(), auth_session, db)
            assert db.get(Parent, parent_id) is not None

            response = Response()
            result = routes.delete_parent_account(
                payload.model_copy(update={"totp_code": code_for_step(secret, int(time.time()) // 30)}),
                request, response, auth_session, db,
            )
            assert result == {"pending_devices": 2}
            cleared = response.headers.getlist("set-cookie")
            assert any(cookie.startswith("openguard_session=") and "Max-Age=0" in cookie for cookie in cleared)
            assert any(cookie.startswith("openguard_child_view=") and "Path=/child-view" in cookie
                       and "Max-Age=0" in cookie for cookie in cleared)
            assert db.get(Parent, parent_id) is None and db.get(Parent, other_id) is not None
            for model in (ParentProfile, ParentEmailState, ParentEmailToken, ParentRecoveryCode,
                          ParentTotp, AuthSession, Child, ChildDeletionRequest):
                assert not db.scalar(select(func.count()).select_from(model).where(model.parent_id == parent_id))
            assert db.get(AuthSession, other_session_id).revoked_at is None
            assert db.get(Child, child_ids[2]) is not None
            assert validate_access_token(db, credentials[2], signing_key) == device_ids[2]
            for i in (0, 1):
                assert db.get(Device, device_ids[i]) is None
                try:
                    validate_access_token(db, credentials[i], signing_key)
                except DeviceTokenError:
                    pass
                else:
                    raise AssertionError("Deleted device still has normal access")
                authorization = f"Bearer {credentials[i]}"
                ticket = routes.get_device_deletion_status(authorization, db)
                assert ticket["wipe_required"] and ticket["child_id"] == child_ids[i]
                if i == 0:
                    assert ticket["deletion_id"] == first_wipe.deletion_id
                expect_status(404, routes.acknowledge_device_deletion, ticket["deletion_id"],
                              f"Bearer {credentials[2]}", db)
                for _ in range(2):
                    assert routes.acknowledge_device_deletion(ticket["deletion_id"], authorization, db).status_code == 204
                assert routes.get_device_deletion_status(authorization, db) == {"wipe_required": False}
            assert not db.scalar(select(func.count()).select_from(DetachedDeletionTicket)
                                 .where(DetachedDeletionTicket.child_id.is_not(None)))
    print("Account deletion, reauthentication, scope isolation and offline wipe ACK: PASS")


if __name__ == "__main__":
    main()
