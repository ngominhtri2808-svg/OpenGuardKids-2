"""Lab agent that polls, verifies, and caches signed policy over HTTP.

This deliberately separate runner is for end-to-end lab verification. It does
not enforce policy or change Windows settings.
"""

from __future__ import annotations

import base64
import getpass
import json
import os
import sys
import time
import argparse
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey  # noqa: E402

from app.local_store import LocalStateStore  # noqa: E402
from app.policy_sync import synchronize_policy_once  # noqa: E402


POLL_SECONDS = 5


def _required_environment(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def _trust_file() -> Path:
    configured = os.environ.get("OPENGUARD_LAB_AGENT_TRUST_FILE", "").strip()
    if configured:
        return Path(configured).expanduser()
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        raise RuntimeError("LOCALAPPDATA is unavailable; set OPENGUARD_LAB_AGENT_TRUST_FILE")
    return Path(local_app_data) / "OpenGuardKids" / "policy-trust.json"


def _local_store_path() -> Path:
    configured = os.environ.get("OPENGUARD_LAB_AGENT_DB", "").strip()
    if configured:
        return Path(configured).expanduser()
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        raise RuntimeError("LOCALAPPDATA is unavailable; set OPENGUARD_LAB_AGENT_DB")
    return Path(local_app_data) / "OpenGuardKids" / "lab-agent-state.sqlite3"


def _load_trust() -> tuple[str, Ed25519PublicKey]:
    path = _trust_file()
    document = json.loads(path.read_text(encoding="utf-8"))
    key_id = document.get("key_id")
    encoded = document.get("public_key_b64")
    if not isinstance(key_id, str) or not key_id or not isinstance(encoded, str):
        raise RuntimeError("Policy trust file has an invalid format")
    try:
        public_bytes = base64.b64decode(encoded, validate=True)
        public_key = Ed25519PublicKey.from_public_bytes(public_bytes)
    except (ValueError, TypeError) as exc:
        raise RuntimeError("Policy trust file contains an invalid Ed25519 public key") from exc
    return key_id, public_key


def _fetcher(base_url: str, token: str):
    def fetch(known_version: int | None):
        query = urlencode({"known_version": known_version}) if known_version is not None else ""
        url = f"{base_url}/policy" + (f"?{query}" if query else "")
        request = Request(
            url,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            method="GET",
        )
        try:
            with urlopen(request, timeout=10) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            if exc.code == 304:
                return None
            raise

    return fetch


def _enroll(base_url: str) -> tuple[str, str, str]:
    code = getpass.getpass("Mã ghép đôi (không hiện khi nhập): ").strip()
    if not code:
        raise RuntimeError("Pairing code is required")
    request = Request(
        f"{base_url}/enroll",
        data=json.dumps(
            {"code": code, "device_fingerprint": {"platform": "windows", "agent_version": "0.1.0-lab"}}
        ).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=10) as response:
            enrolled = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        try:
            error_document = json.loads(exc.read().decode("utf-8"))
            detail = error_document.get("detail", "request_failed")
            if not isinstance(detail, str):
                detail = "request_failed"
        except (UnicodeDecodeError, json.JSONDecodeError):
            detail = "request_failed"
        raise RuntimeError(f"Device enrollment failed with HTTP {exc.code}: {detail}") from exc
    token = enrolled.get("access_token")
    device_id = enrolled.get("device_id")
    child_id = enrolled.get("child_id")
    if not all(isinstance(value, str) and value for value in (token, device_id, child_id)):
        raise RuntimeError("Enrollment response is missing required fields")
    return token, device_id, child_id


def main() -> None:
    parser = argparse.ArgumentParser(description="Lab agent to verify signed policy synchronization.")
    parser.add_argument("--enroll", action="store_true", help="Enroll with a one-time parent pairing code, then poll")
    args = parser.parse_args()
    base_url = _required_environment("OPENGUARD_LAB_AGENT_API_URL").rstrip("/")
    parsed = urlsplit(base_url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise RuntimeError("API URL must be an http(s) URL")
    if parsed.scheme == "http" and parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise RuntimeError("HTTP is allowed only for loopback lab servers; use HTTPS for remote servers")

    if args.enroll:
        token, device_id, child_id = _enroll(base_url)
        print("Device enrolled. Credentials remain in memory and will not be printed or saved.")
    else:
        token = _required_environment("OPENGUARD_LAB_AGENT_ACCESS_TOKEN")
        device_id = _required_environment("OPENGUARD_LAB_AGENT_DEVICE_ID")
        child_id = _required_environment("OPENGUARD_LAB_AGENT_CHILD_ID")

    key_id, public_key = _load_trust()
    trusted_keys = {key_id: public_key}
    store = LocalStateStore(_local_store_path())
    fetch_policy = _fetcher(base_url, token)
    print("Lab agent is polling signed policy every 5 seconds. Ctrl+C stops it.")
    print(f"Device: {device_id}; child: {child_id}; trust key: {key_id}")
    while True:
        before = store.latest_remote_policy()
        try:
            version = synchronize_policy_once(
                fetch_policy,
                expected_device_id=device_id,
                expected_child_id=child_id,
                trusted_public_keys=trusted_keys,
                store=store,
            )
            after = store.latest_remote_policy()
            if before is None or int(before["revision"]) != version:
                quota = (after or {}).get("payload", {}).get("daily_quota", {})
                print(
                    f"Applied policy version {version}; "
                    f"weekday={quota.get('weekday_minutes', 'unset')} min, "
                    f"weekend={quota.get('weekend_minutes', 'unset')} min"
                )
            else:
                print(f"Policy version {version} is current; signature verified.")
        except HTTPError as exc:
            print(f"Policy request failed with HTTP {exc.code}; cached policy remains unchanged.")
            if exc.code in {401, 403, 404}:
                raise SystemExit(1) from exc
        except (URLError, TimeoutError, OSError) as exc:
            print(f"Server unreachable; keeping the last verified policy ({type(exc).__name__}).")
        except ValueError as exc:
            print(f"Policy was not applied ({exc}); cached policy remains unchanged.")
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()
