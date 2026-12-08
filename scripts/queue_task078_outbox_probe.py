"""Queue one clearly labelled synthetic event in the lab agent's local outbox."""

from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.local_store import LocalStateStore  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Queue a zero-duration synthetic app event to verify offline outbox retry."
    )
    parser.add_argument("--device-id", required=True)
    parser.add_argument("--child-id", required=True)
    args = parser.parse_args()

    configured = os.environ.get("OPENGUARD_LAB_AGENT_DB", "").strip()
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    if configured:
        store_path = Path(configured).expanduser()
    elif local_app_data:
        store_path = Path(local_app_data) / "OpenGuardKids" / "lab-agent-state.sqlite3"
    else:
        raise RuntimeError("Set OPENGUARD_LAB_AGENT_DB or use a Windows user profile with LOCALAPPDATA")

    store = LocalStateStore(store_path)
    policy = store.latest_remote_policy()
    if policy is None:
        raise RuntimeError("No verified remote policy is cached; enroll the lab agent first")
    if policy.get("child_id") != args.child_id:
        raise RuntimeError("Child ID does not match the verified cached policy")
    if not isinstance(args.device_id, str) or not args.device_id:
        raise RuntimeError("Device ID is required")
    policy_id = policy.get("policy_id") if policy else None
    event_id = store.enqueue_event(
        {
            "ts": datetime.now(timezone.utc).isoformat(),
            "device_id": args.device_id,
            "child_id": args.child_id,
            "type": "app_start",
            "subject": "OpenGuardLabOutboxProbe",
            "duration_sec": 0,
            "policy_id": policy_id,
        }
    )
    print(f"Queued synthetic zero-duration event in local outbox: {event_id}")
    print("No network request was sent. The running lab agent can upload it after reconnection.")


if __name__ == "__main__":
    main()
