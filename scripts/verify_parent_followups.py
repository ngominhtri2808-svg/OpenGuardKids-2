"""Verify two parent actions: the games lock reaches computers paired later, and
approving a wrongly blocked site opens it. Temporary database and synthetic data only."""

from __future__ import annotations

import base64
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException
from sqlalchemy import func, select
from starlette.requests import Request

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.category_filter import effective_domain_policy  # noqa: E402
from app.config import policy_signing_key_from_environment  # noqa: E402
from app.database import create_store  # noqa: E402
from app.dns_filter import decide_domain  # noqa: E402
from app.models import AuditRecord, Child, Device, FalseBlockReport, Parent, Policy  # noqa: E402
from app.routes.parent_policies import decide_child_request, remove_device, set_manual_lock  # noqa: E402
from app.security.data_cipher import DataCipher  # noqa: E402
from app.services.commands import latest_manual_lock, pending_commands_for_device  # noqa: E402
from app.services.enrollment import enroll_device  # noqa: E402
from app.services.pairing_codes import CONSENT_STATEMENT_VERSION, issue_pairing_code  # noqa: E402
from app.services.policies import decode_policy_payload, default_child_policy, save_policy_version  # noqa: E402

OWNER, STRANGER = SimpleNamespace(parent_id="own"), SimpleNamespace(parent_id="other")


def check(ok: object, message: str) -> None:
    if not ok:
        raise AssertionError(message)


def post() -> Request:
    return Request({
        "type": "http", "method": "POST", "scheme": "http", "path": "/x", "query_string": b"",
        "server": ("127.0.0.1", 8000), "client": ("127.0.0.1", 50000), "root_path": "",
        "headers": [(b"host", b"127.0.0.1:8000"), (b"origin", b"http://127.0.0.1:8000")],
    })


def verify_lock(db, cipher: DataCipher) -> None:
    def pair() -> str:
        issued = issue_pairing_code(db, parent_id="own", child_id="kid", consent_confirmed=True,
                                    consent_statement_version=CONSENT_STATEMENT_VERSION)
        device = enroll_device(db, pairing_code=issued.code, fingerprint={"platform": "windows"}, signing_key=b"k" * 32,
                               data_cipher=cipher, client_ip="127.0.0.1").device
        db.commit()
        return device.id

    def waiting(device_id: str) -> list[str]:
        return [command.command_type for command in pending_commands_for_device(db, device_id=device_id)]

    first = pair()
    check(waiting(first) == [], "a new computer was locked although nobody locked it")
    set_manual_lock("kid", "lock", post(), OWNER, db)
    second = pair()
    check(waiting(first) == ["lock"] and waiting(second) == ["lock"], "the lock missed the later computer")
    set_manual_lock("kid", "unlock", post(), OWNER, db)
    check(waiting(second)[-1] == "unlock", "the later computer cannot be unlocked")
    check(waiting(pair()) == [], "a computer paired after the unlock was locked")
    set_manual_lock("kid", "lock", post(), OWNER, db)
    for device_id in db.scalars(select(Device.id).where(Device.child_id == "kid")).all():
        remove_device(device_id, post(), OWNER, db)
    check(latest_manual_lock(db, "kid") is None and waiting(pair()) == [], "a removed computer passed its lock on")
    print("Games lock reaches a computer paired later and can be released there: PASS")


def verify_reports(db, cipher: DataCipher) -> None:
    signing_key, key_id = policy_signing_key_from_environment()
    payload = default_child_policy() | {
        "daily_quota": {"weekday_minutes": 60, "weekend_minutes": 60},
        "domain_filter_policy": {"blocked_domains": ["wrong.example", "keep.example"], "allowed_domains": ["old.example"]},
    }
    save_policy_version(db, parent_id="own", child_id="kid", payload=payload, data_cipher=cipher,
                        signing_key=signing_key, signing_key_id=key_id)
    device_id = db.scalar(select(Device.id).where(Device.revoked_at.is_(None)))
    for report_id, domain in (("listed", "wrong.example"), ("category", "facebook.com"), ("refused", "keep.example")):
        value = cipher.encrypt_text(domain, purpose="false_block_reports.domain")
        db.add(FalseBlockReport(id=report_id, child_id="kid", device_id=device_id, domain_ciphertext=value.ciphertext,
                                domain_nonce=value.nonce, domain_key_id=value.key_id, status="pending"))
    db.commit()

    def latest() -> tuple[int, dict]:
        row = db.scalar(select(Policy).where(Policy.child_id == "kid").order_by(Policy.version.desc()).limit(1))
        return row.version, decode_policy_payload(row, data_cipher=cipher)

    def action(domain: str) -> str:
        # Time is up, so every limited category is closed as well.
        return decide_domain(domain, effective_domain_policy(latest()[1], "hết giờ")[0])["action"]

    def decide(report_id: str, outcome: str, parent=OWNER) -> str:
        return decide_child_request("kid", "false-block", report_id, outcome, post(), auth_session=parent, db=db).message

    def rejected(report_id: str, outcome: str, status: int, parent=OWNER) -> None:
        try:
            decide(report_id, outcome, parent)
        except HTTPException as exc:
            check(exc.status_code == status, f"expected {status}, got {exc.status_code}")
        else:
            raise AssertionError(f"{report_id} {outcome} was accepted")

    start = latest()[0]
    check(action("wrong.example") == action("www.facebook.com") == "block", "the sites were not blocked at first")
    rejected("listed", "approved", 404, STRANGER)
    with patch.dict(os.environ, {"OPENGUARD_POLICY_SIGNING_PRIVATE_KEY_B64": ""}):
        rejected("listed", "approved", 503)
    db.expire_all()
    check(db.get(FalseBlockReport, "listed").status == "pending" and latest()[0] == start,
          "a failed approval was saved although the site stayed blocked")

    check("wrong.example" in decide("listed", "approved"), "the parent is not told which site opened")
    version, current = latest()
    check(version == start + 1 and action("www.wrong.example") == "allow", "the approved site is still blocked")
    check(current["domain_filter_policy"] == {
        "blocked_domains": ["keep.example"], "allowed_domains": ["old.example", "wrong.example"]}, "other site rules changed")
    check({key: value for key, value in current.items() if key != "domain_filter_policy"}
          == {key: value for key, value in payload.items() if key != "domain_filter_policy"}, "other settings changed")
    decide("listed", "approved")
    check(latest()[0] == version, "repeating the approval made another policy")
    rejected("listed", "rejected", 409)
    decide("category", "approved")
    check(action("www.facebook.com") == "allow" and action("instagram.com") == "block", "category approval is wrong")
    version = latest()[0]
    decide("refused", "rejected")
    check(latest()[0] == version and action("keep.example") == "block", "a refusal changed the rules")
    audits = db.scalar(select(func.count()).select_from(AuditRecord).where(AuditRecord.action == "policy.domains.update"))
    check(audits == 2, f"{audits} rule changes recorded instead of 2")
    print("Approving a report opens only that site, is recorded, and fails without side effects: PASS")


def main() -> None:
    secret = lambda: base64.b64encode(os.urandom(32)).decode()  # noqa: E731
    env = {
        "OPENGUARD_DATA_KEY_ID": "followups", "OPENGUARD_DATA_KEY_B64": secret(),
        "OPENGUARD_POLICY_SIGNING_KEY_ID": "followups", "OPENGUARD_POLICY_SIGNING_PRIVATE_KEY_B64": secret(),
    }
    with tempfile.TemporaryDirectory(prefix="ogk-followups-") as temp, patch.dict(os.environ, env):
        engine, sessions = create_store(Path(temp) / "server.sqlite3")
        try:
            cipher = DataCipher.from_environment()
            with sessions() as db:
                for parent_id, byte in (("own", b"o"), ("other", b"x")):
                    db.add(Parent(id=parent_id, email_lookup_hash=byte * 32, email_ciphertext=b"e",
                                  email_nonce=b"n" * 12, email_key_id=cipher.key_id, password_hash="synthetic"))
                db.flush()
                name = cipher.encrypt_text("Bé thử", purpose="children.display_name")
                db.add(Child(id="kid", parent_id="own", display_name_ciphertext=name.ciphertext,
                             display_name_nonce=name.nonce, display_name_key_id=name.key_id))
                db.commit()
                verify_lock(db, cipher)
                verify_reports(db, cipher)
        finally:
            engine.dispose()
    print("Parent follow-up verification: PASS")


if __name__ == "__main__":
    main()
