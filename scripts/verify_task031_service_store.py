"""Verify the running Windows service reads the initialized ProgramData policy."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from urllib.request import Request, urlopen

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.local_channel import token_path  # noqa: E402


def get_json(path: str, token: str) -> tuple[int, dict[str, object]]:
    request = Request(
        f"http://127.0.0.1:45731{path}",
        headers={"Accept": "application/json", "Authorization": f"Bearer {token}"},
    )
    with urlopen(request, timeout=4) as response:
        return response.status, json.loads(response.read())


def main() -> None:
    token = token_path().read_text(encoding="ascii").strip()
    if not token:
        raise RuntimeError("Local IPC token is empty")

    status_code, status = get_json("/v1/status", token)
    if status_code != 200 or status.get("service") != "running":
        raise RuntimeError("The local Windows service did not report a running status")
    print("Authenticated local service status: PASS")

    policy_code, policy = get_json("/v1/policy", token)
    payload = policy.get("payload")
    if (
        policy_code != 200
        or policy.get("revision") != 1
        or not isinstance(payload, dict)
        or payload.get("mode") != "demo"
        or payload.get("remaining_seconds") != 3600
    ):
        raise RuntimeError("Service did not read the initialized TASK-031 demo policy")
    print("ProgramData demo policy readable through service after startup: PASS")
    print("TASK-031 service-store verification: PASS (token contents not displayed)")


if __name__ == "__main__":
    main()
