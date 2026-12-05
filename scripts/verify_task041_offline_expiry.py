"""Verify offline expiry boundary and the limited fail-open policy shape."""

from __future__ import annotations

import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.local_store import LocalStateStore  # noqa: E402
from app.offline_policy import MAX_OFFLINE_SECONDS, offline_policy_status  # noqa: E402


SAFE_EXCEPTIONS = ["school_portal", "helpline_111", "rescue_services"]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def main() -> None:
    verified_at = datetime.now(timezone.utc).replace(microsecond=0)
    original_payload = {
        "mode": "remote-demo",
        "daily_minutes": 60,
        "schedule": {"weekdays": ["08:00-20:00"]},
        "blocked_domains": ["example.invalid"],
        "safety_exceptions": SAFE_EXCEPTIONS,
        "remaining_seconds": 7200,
    }

    with tempfile.TemporaryDirectory(prefix="ogk-task041-") as temp:
        database_path = Path(temp) / "agent-state.sqlite3"
        store = LocalStateStore(database_path)
        store.save_remote_policy(
            1,
            policy_id="task041-policy-1",
            child_id="task041-child",
            payload=original_payload,
            verified_at=verified_at,
        )
        store.mark_server_connectivity("offline", verified_at)

        before_boundary = offline_policy_status(
            store,
            now=verified_at + timedelta(seconds=MAX_OFFLINE_SECONDS - 1),
        )
        require(before_boundary["policy_status"] == "cached_valid", "Policy expired before N days")
        require(before_boundary["enforcement_enabled"] is True, "Policy was disabled before N days")
        require(
            before_boundary["effective_policy"]["daily_minutes"] == 60
            and before_boundary["effective_policy"]["blocked_domains"] == ["example.invalid"],
            "Cached policy hard rules disappeared before expiry",
        )
        require(
            before_boundary["effective_policy"]["safety_exceptions"] == SAFE_EXCEPTIONS,
            "Safety exceptions changed before expiry",
        )
        print("At N-1 seconds, cached policy rules remain effective: PASS")

        at_boundary = offline_policy_status(
            store,
            now=verified_at + timedelta(seconds=MAX_OFFLINE_SECONDS),
        )
        require(at_boundary["policy_status"] == "limited_fail_open", "At-N boundary did not fail open")
        require(at_boundary["enforcement_enabled"] is False, "Hard enforcement remained enabled at N")
        effective = at_boundary["effective_policy"]
        require(effective["mode"] == "limited_fail_open", "Limited fail-open mode was not explicit")
        require(effective["safety_exceptions"] == SAFE_EXCEPTIONS, "Safety exceptions were lost at expiry")
        require(effective["emergency_calls_allowed"] is True, "Emergency calls were not explicitly preserved")
        require(
            not {"daily_minutes", "schedule", "blocked_domains"}.intersection(effective),
            "Expired quota/schedule/block rules remained actionable",
        )
        print("At N, hard rules are removed while safe exceptions remain: PASS")

        reopened_store = LocalStateStore(database_path)
        after_boundary = offline_policy_status(
            reopened_store,
            now=verified_at + timedelta(days=8),
        )
        require(after_boundary["policy_status"] == "limited_fail_open", "Fail-open did not persist after N")
        require(
            after_boundary["effective_policy"]["safety_exceptions"] == SAFE_EXCEPTIONS,
            "Safety exceptions were lost after N days",
        )
        print("After N days, limited fail-open and exceptions persist across store reopen: PASS")

        refreshed_at = verified_at + timedelta(days=8)
        require(reopened_store.mark_remote_policy_verified(refreshed_at), "Cached policy was not revalidated")
        reopened_store.mark_server_connectivity("online", refreshed_at)
        restored = offline_policy_status(reopened_store, now=refreshed_at)
        require(restored["policy_status"] == "cached_valid", "Verified revalidation did not restore cached policy")
        require(restored["effective_policy"]["daily_minutes"] == 60, "Verified policy did not restore its hard rules")
        require(restored["effective_policy"]["safety_exceptions"] == SAFE_EXCEPTIONS,
                "Revalidation changed safety exceptions")
        print("Simulated successful revalidation restores the verified policy: PASS")

    print("TASK-041 offline-expiry verification: PASS (temporary database removed)")


if __name__ == "__main__":
    main()
