"""Verify signed pause publication and automatic offline recovery without real devices."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import HTTPException, Request
from sqlalchemy import select

from app.agent_runtime import AgentRuntime
from app.database import create_store
from app.dns_filter import decide_domain
from app.local_store import LocalStateStore
from app.models import Child, Parent, Policy
from app.protection_pause import PAUSE_KEY, pause_seconds_remaining
from app.routes.parent_policies import set_time_limit_pause
from app.schemas.parent_policies import ProtectionPauseRequest
from app.security.data_cipher import DataCipher
from app.security.passwords import hash_parent_password
from app.security.sessions import issue_csrf_token, issue_session
from app.services.policies import decode_policy_payload, save_policy_version
from scripts.verify_task077_managed import open_runtime


class SimulatedDatetime(datetime):
    wall: datetime

    @classmethod
    def now(cls, tz=None):
        return cls.wall.astimezone().replace(tzinfo=None) if tz is None else cls.wall.astimezone(tz)


def make_policy(root):
    engine, sessions = create_store(root / "server.sqlite3")
    cipher = DataCipher(b"p" * 32, "pause-test")
    signer = Ed25519PrivateKey.generate()
    password = "Synthetic pause password"
    settings = {
        "daily_quota": {"weekday_minutes": 0, "weekend_minutes": 0},
        "weekly_schedule": {"days": [[False] * 48 for _ in range(7)]},
        "domain_filter_policy": {"blocked_domains": ["blocked.example", "school.example"]},
        "safety_exception_policy": {"school_portal_domains": ["school.example"]},
    }
    try:
        with sessions() as db, patch.object(DataCipher, "from_environment", return_value=cipher), patch(
            "app.routes.parent_policies.policy_signing_key_from_environment", return_value=(signer, "pause-test"),
        ):
            parent = Parent(email_lookup_hash=b"p" * 32, email_ciphertext=b"synthetic",
                            email_nonce=b"n" * 12, email_key_id="pause-test", password_hash=hash_parent_password(password))
            db.add(parent)
            db.flush()
            child = Child(parent_id=parent.id, display_name_ciphertext=b"synthetic",
                          display_name_nonce=b"n" * 12, display_name_key_id="pause-test")
            db.add(child)
            db.flush()
            save_policy_version(db, parent_id=parent.id, child_id=child.id, payload=settings,
                                data_cipher=cipher, signing_key=signer, signing_key_id="pause-test")
            token, session = issue_session(db, parent.id)
            csrf = issue_csrf_token(db, session)
            db.commit()
            request = Request({
                "type": "http", "method": "POST", "scheme": "https", "path": "/pause",
                "server": ("lab.test", 443), "client": ("127.0.0.1", 1234),
                "headers": [(b"origin", b"https://lab.test"), (b"x-csrf-token", csrf.encode()),
                            (b"cookie", f"openguard_session={token}".encode())],
            })

            def publish(minutes, supplied_password=""):
                return set_time_limit_pause(child.id, ProtectionPauseRequest(minutes=minutes, password=supplied_password),
                                            request, session, db)

            def reject(status, minutes, supplied_password):
                try:
                    publish(minutes, supplied_password)
                except HTTPException as exc:
                    assert exc.status_code == status
                    db.rollback()
                else:
                    raise AssertionError("Unexpected pause success")

            reject(401, 5, "wrong")
            headers = [(key, value) for key, value in request.scope["headers"] if key != b"x-csrf-token"]
            stale_csrf = Request({**request.scope, "headers": headers})
            try:
                set_time_limit_pause(child.id, ProtectionPauseRequest(minutes=5, password=password),
                                     stale_csrf, session, db)
            except HTTPException as exc:
                assert exc.status_code == 403
            else:
                raise AssertionError("Pause accepted without CSRF")
            assert publish(5, password)["policy_version"] == 2
            signed = db.scalar(select(Policy).where(Policy.version == 2))
            paused = decode_policy_payload(signed, data_cipher=cipher)
            assert {key: value for key, value in paused.items() if key != PAUSE_KEY} == settings
            reject(409, 30, password)
            assert publish(0) == {"policy_version": 3, "pause_seconds_remaining": 0}
            resumed = db.scalar(select(Policy).where(Policy.version == 3))
            assert decode_policy_payload(resumed, data_cipher=cipher) == settings
            return paused
    finally:
        engine.dispose()


def main():
    with TemporaryDirectory() as folder:
        root = Path(folder)
        paused = make_policy(root)
        start = datetime.fromtimestamp(paused[PAUSE_KEY]["starts_at"], timezone.utc)
        assert pause_seconds_remaining(paused[PAUSE_KEY], start) == 300
        assert not pause_seconds_remaining({"starts_at": 1, "ends_at": 3601}, start)
        print("PASS signed pause, password, non-extension and early resume")
        runtime = open_runtime(root / "agent", paused, start)
        second = 0
        with patch("app.agent_runtime.datetime", SimulatedDatetime), patch(
            "app.agent_runtime.time", SimpleNamespace(monotonic=lambda: second),
        ):
            SimulatedDatetime.wall = start
            status = runtime.observe_activity(0, False)
            assert status["pause_remaining_seconds"] == 300 and not status["schedule_lock_due"]
            assert runtime._time_limit(paused, start) is None
            domains, safety, _ = runtime._dns_policies()
            assert decide_domain("blocked.example", domains, safety_policy=safety)["action"] == "block"
            assert decide_domain("school.example", domains, safety_policy=safety)["reason"] == "safety_exception"
            runtime.store.apply_parent_lock(child_id="synthetic-child", locked=True,
                                            issued_at=start, command_id="manual-lock")
            assert runtime._time_limit(paused, start)[0] == "parent_lock"
            runtime.store.apply_parent_lock(child_id="synthetic-child", locked=False,
                                            issued_at=start + timedelta(seconds=1), command_id="manual-unlock")
            for second in range(1, 62):
                SimulatedDatetime.wall = start + timedelta(seconds=second)
                status = runtime.observe_activity(0, False)
            assert runtime.quota_used_seconds > 0 and not status["quota_lock_due"]
            second = 120
            SimulatedDatetime.wall = start + timedelta(seconds=110)
            status = runtime.observe_activity(0, False)
            assert status["pause_remaining_seconds"] == 0 and status["schedule_lock_due"]
            second = 299
            SimulatedDatetime.wall = start + timedelta(seconds=299)
            assert runtime.observe_activity(0, False)["pause_remaining_seconds"] == 1
            second = 300
            SimulatedDatetime.wall = start + timedelta(seconds=300)
            reopened = AgentRuntime(LocalStateStore(runtime.store.database_path), runtime.enrollment,
                                    tray_present=lambda: True, log=lambda _: None)
            status = reopened.observe_activity(0, False)
            assert status["pause_remaining_seconds"] == 0 and status["schedule_lock_due"]
            assert status["quota_lock_due"] or status["grace_seconds"] > 0
        print("PASS offline expiry across restart, clock rollback, explicit web block, manual lock and safety exception")


if __name__ == "__main__":
    main()
