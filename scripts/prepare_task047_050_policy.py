"""Stage signed rules for the paired synthetic VM profile; never touch other profiles."""

from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path

import win32crypt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from sqlalchemy import select

from app.database import create_store
from app.models import Device, Policy
from app.schemas.applications import ApplicationPolicy
from app.security.data_cipher import DataCipher
from app.services.policies import decode_policy_payload, save_application_policy_version, save_daily_quota_version


ROOT = Path(__file__).resolve().parents[1]
PROFILE = "vm-acceptance-20261211-002500"
DEVICE = "d6613eb1-c517-4efb-a409-a987e72cf789"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="commit signed lab policy after review")
    parser.add_argument("--quota-minutes", type=int, help="set both weekday and weekend lab quota")
    args = parser.parse_args()
    profile = ROOT / ".local-certs" / PROFILE
    description, plaintext = win32crypt.CryptUnprotectData(
        (profile / "backend-keys.dpapi").read_bytes(), None, None, None, 1,
    )
    if description != PROFILE:
        raise RuntimeError("lab key profile mismatch")
    config = json.loads(plaintext)
    signer = Ed25519PrivateKey.from_private_bytes(base64.b64decode(config["OPENGUARD_POLICY_SIGNING_PRIVATE_KEY_B64"]))
    cipher = DataCipher.from_environment(config)
    engine, sessions = create_store(ROOT / "data" / PROFILE / "lab.sqlite3")
    try:
        with sessions() as session:
            device = session.get(Device, DEVICE)
            if device is None or device.revoked_at is not None:
                raise RuntimeError("paired lab device missing or revoked")
            latest = session.scalar(select(Policy).where(Policy.child_id == device.child_id).order_by(Policy.version.desc()).limit(1))
            if latest is None:
                raise RuntimeError("paired child has no policy")
            payload = decode_policy_payload(latest, data_cipher=cipher)
            rules = json.loads((ROOT / "dist/task047-050-lab-apps/rules.json").read_text(encoding="utf-8-sig"))
            application_policy = ApplicationPolicy.model_validate({"rules": rules})
            print(f"Paired lab device, policy v{latest.version}; quota={payload.get('daily_quota')}; app rules={len(rules)}")
            print("Fixture names and SHA-256:")
            for rule in application_policy.rules:
                binary = ROOT / "dist/task047-050-lab-apps" / rule.process_name
                import hashlib
                if hashlib.sha256(binary.read_bytes()).hexdigest() != rule.sha256:
                    raise RuntimeError(f"fixture checksum mismatch: {rule.process_name}")
                print(f"  {rule.process_name} {rule.sha256} {rule.group_id}")
            if args.apply:
                if args.quota_minutes is not None:
                    if not 1 <= args.quota_minutes <= 1440:
                        raise ValueError("quota minutes must be 1..1440")
                    policy = save_daily_quota_version(
                        session, parent_id=device.child.parent_id, child_id=device.child_id,
                        weekday_minutes=args.quota_minutes, weekend_minutes=args.quota_minutes,
                        data_cipher=cipher, signing_key=signer,
                        signing_key_id=config["OPENGUARD_POLICY_SIGNING_KEY_ID"],
                    )
                else:
                    policy = save_application_policy_version(
                        session, parent_id=device.child.parent_id, child_id=device.child_id,
                        application_policy=application_policy, data_cipher=cipher,
                        signing_key=signer, signing_key_id=config["OPENGUARD_POLICY_SIGNING_KEY_ID"],
                    )
                session.commit()
                print(f"Applied signed policy v{policy.version}")
            else:
                print("Dry run only; use --apply after the fixture is installed in VM LabApps.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
