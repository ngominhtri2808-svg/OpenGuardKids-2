"""Guard the current prototype against collecting prohibited usage data."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

from fastapi.routing import APIRoute
from pydantic import ValidationError
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.main import app  # noqa: E402
from app.models import UsageEvent  # noqa: E402
from app.schemas.events import UsageEventPayload  # noqa: E402


ALLOWED_EVENT_FIELDS = {
    "ts",
    "device_id",
    "child_id",
    "type",
    "subject",
    "duration_sec",
    "policy_id",
}
FORBIDDEN_FIELDS = {
    "url",
    "full_url",
    "window_title",
    "keystrokes",
    "screenshot",
    "screen_capture",
}
CAPTURE_MODULES = {"pynput", "keyboard", "pyautogui", "mss"}
FORBIDDEN_ROUTE_TOKENS = {
    "capture",
    "screenshot",
    "keystroke",
    "keylog",
    "window-title",
    "full-url",
    "clipboard",
    "screen-record",
}


def main() -> int:
    if set(UsageEventPayload.model_fields) != ALLOWED_EVENT_FIELDS:
        raise RuntimeError("Event schema differs from the seven-field allow-list")
    print("Event allow-list: PASS (exactly seven fields)")

    for forbidden in sorted(FORBIDDEN_FIELDS):
        try:
            UsageEventPayload.model_validate(
                {
                    "ts": "2026-12-03T12:00:00Z",
                    "device_id": "device-demo-01",
                    "child_id": "child-demo-01",
                    "type": "domain_query",
                    "subject": "example.com",
                    "duration_sec": 0,
                    "policy_id": None,
                    forbidden: "synthetic-forbidden-value",
                }
            )
        except ValidationError:
            continue
        raise RuntimeError(f"Prohibited field {forbidden!r} was accepted")
    print("Prohibited payload fields: PASS (URL/title/keystroke/screenshot rejected)")

    column_names = {column.name.lower() for column in UsageEvent.__table__.columns}
    unexpected = column_names & FORBIDDEN_FIELDS
    if unexpected:
        raise RuntimeError(f"Forbidden data columns found: {sorted(unexpected)}")
    if "subject_ciphertext" not in column_names or "subject" in column_names:
        raise RuntimeError("Event subject is not represented as ciphertext at rest")
    print("Event database columns: PASS (subject encrypted; no prohibited columns)")

    runtime_routes = {
        (method, route.path)
        for route in app.routes
        if isinstance(route, APIRoute)
        for method in (route.methods or set())
    }
    if ("GET", "/health") not in runtime_routes:
        raise RuntimeError("Health endpoint is missing")
    unsafe_routes = sorted(
        (method, path)
        for method, path in runtime_routes
        if any(token in path.lower() for token in FORBIDDEN_ROUTE_TOKENS)
    )
    if unsafe_routes:
        raise RuntimeError(f"Potential content-capture routes found: {unsafe_routes}")
    print(
        "Network surface: PASS "
        f"({len(runtime_routes)} route methods registered; no prohibited capture endpoint)"
    )

    offenders: list[str] = []
    for source_path in (PROJECT_ROOT / "app").rglob("*.py"):
        tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=str(source_path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules = [alias.name.split(".", 1)[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                modules = [node.module.split(".", 1)[0]]
            else:
                continue
            if set(modules) & CAPTURE_MODULES:
                offenders.append(f"{source_path.relative_to(PROJECT_ROOT)} imports {set(modules) & CAPTURE_MODULES}")
    if offenders:
        raise RuntimeError("Potential capture modules found: " + "; ".join(offenders))
    print("Capture APIs: PASS (no keyboard/screenshot/window capture imports in app)")
    print("TASK-010 current-code minimization check: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
