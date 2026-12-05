"""Export only the public half of the configured lab policy signing key."""

from __future__ import annotations

import argparse
import base64
import json
import os
from pathlib import Path
import sys

from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import policy_signing_key_from_environment


def main() -> None:
    parser = argparse.ArgumentParser(description="Export the Ed25519 policy verification key for a lab agent.")
    parser.add_argument("--output", type=Path, help="Output JSON path; defaults to the current user's LocalAppData")
    args = parser.parse_args()
    private_key, key_id = policy_signing_key_from_environment()
    public_bytes = private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    output = args.output
    if output is None:
        local_app_data = os.environ.get("LOCALAPPDATA")
        if not local_app_data:
            raise SystemExit("LOCALAPPDATA is unavailable; pass --output.")
        output = Path(local_app_data) / "OpenGuardKids" / "policy-trust.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(
            {"key_id": key_id, "public_key_b64": base64.b64encode(public_bytes).decode("ascii")},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"Policy verification public key exported to: {output}")
    print("The exported file contains no private signing key.")


if __name__ == "__main__":
    main()
