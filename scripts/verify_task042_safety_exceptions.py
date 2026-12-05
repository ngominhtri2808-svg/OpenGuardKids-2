"""Verify permanent safety exceptions under simulated lock/block policy."""

from __future__ import annotations

import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pydantic import ValidationError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.local_store import LocalStateStore  # noqa: E402
from app.offline_policy import MAX_OFFLINE_SECONDS, offline_policy_status  # noqa: E402
from app.safety_exceptions import is_safety_exception, should_block_access  # noqa: E402
from app.schemas.safety import SafetyExceptionPolicy  # noqa: E402


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def main() -> None:
    policy = SafetyExceptionPolicy(
        school_portal_domains=["school.example"],
        rescue_service_domains=["rescue.example"],
        rescue_service_numbers=["12345"],
    )
    exact_domains = {
        "school.example",
        "rescue.example",
        "blocked.example",
    }

    require(
        is_safety_exception("school_portal", "school.example", policy=policy),
        "Configured school portal was not treated as a safety exception",
    )
    require(
        is_safety_exception("rescue_service", "rescue.example", policy=policy),
        "Configured rescue service was not treated as a safety exception",
    )
    require(
        is_safety_exception("rescue_service", "12345", policy=policy),
        "Configured rescue service number was not treated as a safety exception",
    )
    require(is_safety_exception("helpline_111", "111", policy=policy), "111 was not permanently allowed")
    require(
        is_safety_exception("os_emergency_call", policy=SafetyExceptionPolicy()),
        "OS emergency calling depended on a configurable policy",
    )
    print("Approved school portal, rescue service, 111, and OS emergency calls are exempt: PASS")

    for kind, target in (
        ("school_portal", "school.example"),
        ("rescue_service", "rescue.example"),
        ("rescue_service", "12345"),
        ("helpline_111", "111"),
        ("os_emergency_call", None),
    ):
        require(
            not should_block_access(
                kind,
                target,
                globally_locked=True,
                blocked_domains=exact_domains,
                safety_policy=policy,
            ),
            f"Safety exception {kind} was blocked by a simulated global lock",
        )
    require(
        should_block_access(
            "ordinary",
            "blocked.example",
            globally_locked=True,
            blocked_domains=exact_domains,
            safety_policy=policy,
        ),
        "Ordinary target bypassed the simulated global lock",
    )
    require(
        should_block_access(
            "school_portal",
            "unlisted-school.example",
            globally_locked=True,
            blocked_domains=exact_domains,
            safety_policy=policy,
        ),
        "An unlisted school domain received a broad wildcard exemption",
    )
    print("Safety exemptions run before lock rules; unlisted targets remain controlled: PASS")

    invalid_configs = (
        {"school_portal_domains": ["*.school.example"]},
        {"school_portal_domains": ["portal.school.example"]},
        {"rescue_service_domains": ["bad domain"]},
        {"rescue_service_numbers": ["12"]},
        {"helpline_numbers": []},
        {"helpline_numbers": ["999"]},
        {"all_domains_allowed": True},
    )
    for invalid in invalid_configs:
        try:
            SafetyExceptionPolicy.model_validate(invalid)
        except ValidationError:
            continue
        raise RuntimeError(f"Unsafe exception configuration was accepted: {invalid!r}")
    print("Wildcard, malformed, removable 111, and unknown-field configs are rejected: PASS")

    verified_at = datetime.now(timezone.utc).replace(microsecond=0)
    cached_payload = {
        "daily_minutes": 30,
        "blocked_domains": ["blocked.example"],
        "safety_exception_policy": policy.model_dump(mode="json"),
    }
    with tempfile.TemporaryDirectory(prefix="ogk-task042-") as temp:
        store = LocalStateStore(Path(temp) / "agent-state.sqlite3")
        store.save_remote_policy(
            1,
            policy_id="task042-policy",
            child_id="task042-child",
            payload=cached_payload,
            verified_at=verified_at,
        )
        expired = offline_policy_status(
            store,
            now=verified_at + timedelta(seconds=MAX_OFFLINE_SECONDS),
        )
        effective = expired["effective_policy"]
        require(expired["policy_status"] == "limited_fail_open", "Expired policy did not enter fail-open")
        require("daily_minutes" not in effective and "blocked_domains" not in effective,
                "Expired hard rules remained in effective policy")
        require(effective["safety_exception_policy"] == policy.model_dump(mode="json"),
                "Structured safety exceptions were not preserved past expiry")
        require(effective["emergency_calls_allowed"] is True,
                "OS emergency calls were not preserved past expiry")
    print("Structured exceptions survive offline expiry while hard rules are removed: PASS")

    print("TASK-042 safety-exception verification: PASS (temporary database removed; no live calls made)")


if __name__ == "__main__":
    main()
