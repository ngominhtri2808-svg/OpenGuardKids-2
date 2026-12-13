"""Stage a signed lab domain-filter revision for the paired synthetic VM profile.

Keeps the existing quota and application rules. Dry run by default; --apply commits.
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
from pathlib import Path

import win32crypt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from sqlalchemy import select

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.database import create_store  # noqa: E402
from app.models import Device, Policy  # noqa: E402
from app.schemas.domains import DomainFilterPolicy  # noqa: E402
from app.security.data_cipher import DataCipher  # noqa: E402
from app.services.policies import decode_policy_payload, save_domain_filter_policy_version  # noqa: E402

PROFILE = "vm-acceptance-20261211-002500"
DEVICE = "d6613eb1-c517-4efb-a409-a987e72cf789"
# Synthetic .example names plus one reserved documentation domain for the browser check.
BLOCKED = ["blocked-demo.example", "games-demo.example", "example.net"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    description, plaintext = win32crypt.CryptUnprotectData(
        (ROOT / ".local-certs" / PROFILE / "backend-keys.dpapi").read_bytes(), None, None, None, 1,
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
            payload = decode_policy_payload(latest, data_cipher=cipher) if latest else {}
            print(f"Current policy v{latest.version if latest else 0}; sections={sorted(payload)}")
            domain_policy = DomainFilterPolicy(blocked_domains=BLOCKED, allowed_domains=[])
            print("Blocked domains:", domain_policy.blocked_domains)
            if args.apply:
                policy = save_domain_filter_policy_version(
                    session, parent_id=device.child.parent_id, child_id=device.child_id,
                    domain_policy=domain_policy, data_cipher=cipher, signing_key=signer,
                    signing_key_id=config["OPENGUARD_POLICY_SIGNING_KEY_ID"],
                )
                session.commit()
                print(f"Applied signed policy v{policy.version}")
            else:
                print("Dry run only; use --apply.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
