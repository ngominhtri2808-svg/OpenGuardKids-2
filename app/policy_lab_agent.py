"""Lab agent that polls, verifies, and caches signed policy over HTTP.

This deliberately separate runner is for end-to-end lab verification. It does
not enforce policy or change Windows settings.
"""

from __future__ import annotations

import base64
import getpass
import json
import os
import ssl
import sys
import time
import argparse
import threading
from datetime import datetime, timezone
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
from app.command_client import run_command_channel  # noqa: E402


POLL_SECONDS = 5
WEEKDAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def _required_environment(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def _open_api(request: Request, *, timeout: float = 10):
    """Open a lab API request with normal TLS and optional specific lab trust."""
    if urlsplit(request.full_url).scheme != "https":
        return urlopen(request, timeout=timeout)
    ca_file = os.environ.get("OPENGUARD_LAB_AGENT_CA_FILE", "").strip()
    context = ssl.create_default_context(cafile=ca_file or None)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    return urlopen(request, timeout=timeout, context=context)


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


def _load_trust(path: Path | None = None) -> tuple[str, Ed25519PublicKey]:
    path = path or _trust_file()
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


def _fetcher(base_url: str, token: str, *, open_api=_open_api):
    def fetch(known_version: int | None):
        query = urlencode({"known_version": known_version}) if known_version is not None else ""
        url = f"{base_url}/policy" + (f"?{query}" if query else "")
        request = Request(
            url,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            method="GET",
        )
        try:
            with open_api(request) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            if exc.code == 304:
                return None
            raise

    return fetch


def _pending_deletion(base_url: str, token: str, *, open_api=_open_api) -> dict[str, str] | None:
    request = Request(
        f"{base_url}/device/deletion-status",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
        method="GET",
    )
    with open_api(request) as response:
        result = json.loads(response.read().decode("utf-8"))
    if not isinstance(result, dict) or result.get("wipe_required") is not True:
        return None
    deletion_id, child_id = result.get("deletion_id"), result.get("child_id")
    if not isinstance(deletion_id, str) or not isinstance(child_id, str):
        raise ValueError("Deletion ticket response is invalid")
    return {"deletion_id": deletion_id, "child_id": child_id}


def _sync_reward_tasks(base_url: str, token: str, child_id: str, store: LocalStateStore) -> None:
    """Apply server-approved grants once in this lab agent's local day."""
    request = Request(
        f"{base_url}/device/reward-tasks",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
        method="GET",
    )
    with _open_api(request) as response:
        rows = json.loads(response.read().decode("utf-8"))
    if not isinstance(rows, list):
        raise ValueError("Reward-task response is invalid")
    local_day = time.strftime("%Y-%m-%d")
    for row in rows:
        if not isinstance(row, dict) or row.get("child_id") != child_id:
            raise ValueError("Reward task child scope mismatch")
        if row.get("status") != "approved":
            continue
        task_id, minutes = row.get("id"), row.get("reward_minutes")
        if not isinstance(task_id, str) or isinstance(minutes, bool) or not isinstance(minutes, int):
            raise ValueError("Approved reward task is malformed")
        if store.apply_reward_grant(
            task_id=task_id, child_id=child_id, local_day=local_day, reward_minutes=minutes,
        ):
            print(f"Applied one-time task reward: {minutes} minutes (lab quota cache only).")


def _submit_reward_task(base_url: str, token: str, task_id: str) -> None:
    request = Request(
        f"{base_url}/device/reward-tasks/{task_id}/submit",
        data=b"{}",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST",
    )
    with _open_api(request) as response:
        result = json.loads(response.read().decode("utf-8"))
    if not isinstance(result, dict) or result.get("status") != "submitted":
        raise ValueError("Reward task submission response is invalid")
    print("Task completion reported to parent; waiting for their decision.")


def _queue_extra_time_request(
    store: LocalStateStore, device_id: str, child_id: str
) -> str:
    """Persist one 15-minute child request before attempting network delivery."""
    event = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "device_id": device_id,
        "child_id": child_id,
        "type": "unlock_request",
        "subject": "extra_time",
        "duration_sec": 900,
        "policy_id": None,
    }
    return store.enqueue_event(event)


def _sync_pending_events(base_url: str, token: str, store: LocalStateStore, *, open_api=_open_api) -> int:
    """Upload a stable local batch; remove it only after a complete server ACK."""
    batch = store.claim_event_batch()
    if batch is None:
        return 0
    batch_id, original_size, rows = batch
    event_ids = [str(row["event_id"]) for row in rows]
    events = [row["payload"] for row in rows]
    request = Request(
        f"{base_url}/events",
        data=json.dumps({"events": events}, separators=(",", ":")).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Idempotency-Key": f"ogk-outbox:{batch_id}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with open_api(request) as response:
            if response.status != 202:
                raise RuntimeError(f"Event batch returned HTTP {response.status}")
            result = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        if exc.code != 409 or len(rows) >= original_size:
            raise
        with exc:
            detail = json.load(exc)
        if detail != {"detail": "idempotency_key_reused_with_different_batch"}:
            raise
        # Retention can remove members of a claimed batch but never adds any.
        # This conflict confirms the server already committed the original batch.
        result = {"accepted": 0, "duplicates": len(rows), "rejected": []}
    if (
        not isinstance(result, dict)
        or isinstance(result.get("accepted"), bool)
        or not isinstance(result.get("accepted"), int)
        or isinstance(result.get("duplicates"), bool)
        or not isinstance(result.get("duplicates"), int)
        or result["accepted"] + result["duplicates"] != len(event_ids)
        or result.get("rejected") != []
    ):
        raise ValueError("Server did not confirm every queued event")
    removed = store.remove_events(event_ids)
    if removed != len(event_ids):
        raise RuntimeError("Server acknowledged the batch but the local outbox changed concurrently")
    return removed


def _acknowledge_deletion(base_url: str, token: str, deletion_id: str, *, open_api=_open_api) -> None:
    request = Request(
        f"{base_url}/device/deletions/{deletion_id}/ack",
        data=b"",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
        method="POST",
    )
    with open_api(request) as _response:
        return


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
        with _open_api(request) as response:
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


def _format_weekly_schedule(payload: dict[str, object]) -> str:
    schedule = payload.get("weekly_schedule")
    if not isinstance(schedule, dict):
        return "weekly schedule unset"
    days = schedule.get("days")
    if not isinstance(days, list) or len(days) != 7:
        return "weekly schedule unavailable"
    summaries: list[str] = []
    for day_name, row in zip(WEEKDAY_NAMES, days):
        if not isinstance(row, list) or len(row) != 48:
            return "weekly schedule unavailable"
        ranges: list[str] = []
        start: int | None = None
        for index in range(49):
            allowed = bool(row[index]) if index < 48 else False
            if allowed and start is None:
                start = index
            elif not allowed and start is not None:
                start_minute, end_minute = start * 30, index * 30
                ranges.append(
                    f"{start_minute // 60:02d}:{start_minute % 60:02d}-"
                    f"{end_minute // 60:02d}:{end_minute % 60:02d}"
                )
                start = None
        summaries.append(f"{day_name} " + (", ".join(ranges) if ranges else "none"))
    return " | ".join(summaries)


def _format_application_policy(payload: dict[str, object]) -> str:
    app_policy = payload.get("application_policy")
    if not isinstance(app_policy, dict):
        return "applications unset"
    rules = app_policy.get("rules")
    if not isinstance(rules, list):
        return "applications unavailable"
    summary = [
        f"{rule.get('process_name')}={rule.get('action')}"
        + (f"@{rule.get('group_id')}" if rule.get("group_id") else "")
        for rule in rules
        if isinstance(rule, dict)
    ]
    study = app_policy.get("study_limit_minutes")
    games = app_policy.get("games_limit_minutes", 45)
    study_label = "unlimited" if study is None else f"{study}min"
    return (
        "applications: " + (", ".join(summary) if summary else "empty")
        + f"; group budgets study={study_label}, games={games}min"
    )


def _format_domain_policy(payload: dict[str, object]) -> str:
    domain_policy = payload.get("domain_filter_policy")
    if not isinstance(domain_policy, dict):
        return "domains unset"
    parts: list[str] = []
    for key, label in (("blocked_domains", "block"), ("allowed_domains", "allow")):
        values = domain_policy.get(key)
        if not isinstance(values, list):
            return "domains unavailable"
        shown = [str(value) for value in values[:10]]
        if len(values) > 10:
            shown.append(f"+{len(values) - 10} more")
        parts.append(f"{label}=[{', '.join(shown)}]")
    return "domains: " + "; ".join(parts)


def main() -> None:
    parser = argparse.ArgumentParser(description="Lab agent to verify signed policy synchronization.")
    parser.add_argument("--enroll", action="store_true", help="Enroll with a one-time parent pairing code, then poll")
    parser.add_argument("--submit-task", metavar="TASK_ID", help="Report one assigned lab task complete, then poll")
    parser.add_argument(
        "--commands",
        action="store_true",
        help="Also connect to the authenticated command WebSocket (lab cache only; no Windows lock action)",
    )
    parser.add_argument(
        "--request-extra-time",
        action="store_true",
        help="Submit one 15-minute request for this enrolled device",
    )
    args = parser.parse_args()
    if args.request_extra_time and not args.commands:
        parser.error("--request-extra-time requires --commands so the response can be received")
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
    if args.commands:
        command_stop = threading.Event()
        command_thread = threading.Thread(
            target=run_command_channel,
            kwargs={
                "base_url": base_url,
                "token": token,
                "child_id": child_id,
                "store": store,
                "stop_event": command_stop,
                "ca_file": os.environ.get("OPENGUARD_LAB_AGENT_CA_FILE"),
            },
            name="OpenGuardLabCommandChannel",
            daemon=True,
        )
        command_thread.start()
    if args.submit_task:
        _submit_reward_task(base_url, token, args.submit_task)
    if args.request_extra_time:
        queued_id = _queue_extra_time_request(store, device_id, child_id)
        print(f"15-minute request queued locally ({queued_id}); waiting for server delivery.")
    fetch_policy = _fetcher(base_url, token)
    print("Lab agent is polling signed policy every 5 seconds. Ctrl+C stops it.")
    print(f"Device: {device_id}; child: {child_id}; trust key: {key_id}")
    while True:
        before = store.latest_remote_policy()
        try:
            sent = _sync_pending_events(base_url, token, store)
            if sent:
                print(f"Uploaded and acknowledged {sent} queued event(s); outbox cleared for those events.")
        except (HTTPError, URLError, TimeoutError, OSError, ValueError, RuntimeError) as exc:
            print(f"Event outbox sync deferred ({type(exc).__name__}); queued events remain for retry.")
        try:
            deletion = _pending_deletion(base_url, token)
            if deletion is not None:
                if deletion["child_id"] != child_id:
                    raise RuntimeError("Server deletion ticket does not match this agent's enrolled child")
                erased = store.erase_child_data(child_id)
                _acknowledge_deletion(base_url, token, deletion["deletion_id"])
                print(
                    "Child data erased from this agent cache and deletion acknowledged; "
                    f"removed={sum(erased.values())} local records."
                )
                return
            version = synchronize_policy_once(
                fetch_policy,
                expected_device_id=device_id,
                expected_child_id=child_id,
                trusted_public_keys=trusted_keys,
                store=store,
            )
            after = store.latest_remote_policy()
            if before is None or int(before["revision"]) != version:
                applied_payload = (after or {}).get("payload", {})
                quota = applied_payload.get("daily_quota", {})
                print(
                    f"Applied policy version {version}; "
                    f"weekday={quota.get('weekday_minutes', 'unset')} min, "
                    f"weekend={quota.get('weekend_minutes', 'unset')} min; "
                    f"{_format_weekly_schedule(applied_payload)}; "
                    f"{_format_application_policy(applied_payload)}; "
                    f"{_format_domain_policy(applied_payload)}"
                )
            else:
                print(f"Policy version {version} is current; signature verified.")
            _sync_reward_tasks(base_url, token, child_id, store)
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
