"""Start an isolated Windows VM lab backend with restartable application keys."""

from __future__ import annotations

import argparse
import base64
import ipaddress
import json
import os
import re
import secrets
import subprocess
import sys
from pathlib import Path

import win32crypt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


ROOT = Path(__file__).resolve().parents[1]
NO_DPAPI_UI = 1


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True, help="New or existing vm-acceptance-YYYYMMDD-HHMMSS profile")
    parser.add_argument("--listen-address", default="127.0.0.1", type=ipaddress.IPv4Address)
    parser.add_argument("--port", default=8443, type=int)
    parser.add_argument("--initialize", action="store_true", help="Create keys for this profile and exit")
    args = parser.parse_args()
    if not re.fullmatch(r"vm-acceptance-\d{8}-\d{6}", args.profile):
        parser.error("invalid acceptance profile name")
    if args.listen_address.is_unspecified or args.listen_address.is_multicast or not 1 <= args.port <= 65535:
        parser.error("specify a lab interface address and valid port")

    profile = ROOT / ".local-certs" / args.profile
    database = ROOT / "data" / args.profile / "lab.sqlite3"
    protected_file = profile / "backend-keys.dpapi"
    trust_file = profile / "policy-trust.json"
    if args.initialize:
        profile.mkdir(parents=True, exist_ok=True)
        if database.exists() or trust_file.exists() or protected_file.exists():
            parser.error("keys, trust file or database already exist; use a new profile")
        signer = Ed25519PrivateKey.generate()
        config = {
            "OPENGUARD_DATA_KEY_B64": base64.b64encode(secrets.token_bytes(32)).decode("ascii"),
            "OPENGUARD_DATA_KEY_ID": args.profile,
            "OPENGUARD_DEVICE_TOKEN_SIGNING_KEY_B64": base64.b64encode(secrets.token_bytes(32)).decode("ascii"),
            "OPENGUARD_POLICY_SIGNING_PRIVATE_KEY_B64": base64.b64encode(signer.private_bytes_raw()).decode("ascii"),
            "OPENGUARD_POLICY_SIGNING_KEY_ID": args.profile,
        }
        protected = win32crypt.CryptProtectData(
            json.dumps(config).encode(), args.profile, None, None, None, NO_DPAPI_UI,
        )
        with protected_file.open("xb") as output:
            output.write(protected)
        print(f"Initialized DPAPI-protected keys for {args.profile}")
    else:
        description, plaintext = win32crypt.CryptUnprotectData(
            protected_file.read_bytes(), None, None, None, NO_DPAPI_UI,
        )
        if description != args.profile:
            parser.error("protected keys belong to another lab profile")
        config = json.loads(plaintext)
        signer = Ed25519PrivateKey.from_private_bytes(
            base64.b64decode(config["OPENGUARD_POLICY_SIGNING_PRIVATE_KEY_B64"], validate=True),
        )

    trust = {
        "key_id": config["OPENGUARD_POLICY_SIGNING_KEY_ID"],
        "public_key_b64": base64.b64encode(signer.public_key().public_bytes_raw()).decode("ascii"),
    }
    if args.initialize:
        with trust_file.open("x", encoding="utf-8") as output:
            json.dump(trust, output)
        return
    if json.loads(trust_file.read_text(encoding="utf-8")) != trust:
        parser.error("public policy trust file does not match the lab keys")

    database.parent.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable, str(ROOT / "scripts" / "run_https.py"),
        "--cert", str(profile / "server-cert.pem"), "--key", str(profile / "server-key.pem"),
        "--host", str(args.listen_address), "--port", str(args.port),
    ]
    result = subprocess.run(command, cwd=ROOT, env=os.environ | config | {"OPENGUARD_DB_PATH": str(database)})
    raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
