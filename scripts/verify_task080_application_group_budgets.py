"""Verify independent application-group counters and per-group budget evaluation."""

from __future__ import annotations

import hashlib
import sys
import tempfile
from datetime import date
from pathlib import Path

from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.application_group_quota import (  # noqa: E402
    evaluate_application_group_budget,
    record_application_group_usage,
    stored_application_group_usage,
)
from app.local_store import LocalStateStore  # noqa: E402
from app.schemas.applications import ApplicationPolicy  # noqa: E402


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> None:
    day = date(2026, 12, 6)
    policy = ApplicationPolicy(
        study_limit_minutes=None,
        games_limit_minutes=45,
        rules=[
            {
                "app_id": "study-app",
                "process_name": "study.exe",
                "sha256": hashlib.sha256(b"study fixture").hexdigest(),
                "action": "allow",
                "group_id": "study",
            },
            {
                "app_id": "game-app",
                "process_name": "game.exe",
                "sha256": hashlib.sha256(b"game fixture").hexdigest(),
                "action": "allow",
                "group_id": "games",
            },
            {
                "app_id": "blocked-app",
                "process_name": "blocked.exe",
                "sha256": hashlib.sha256(b"blocked fixture").hexdigest(),
                "action": "block",
                "group_id": "games",
            },
        ],
    )
    round_trip = ApplicationPolicy.model_validate(policy.model_dump(mode="json"))
    check(
        round_trip.study_limit_minutes is None
        and round_trip.games_limit_minutes == 45
        and [rule.group_id for rule in round_trip.rules] == ["study", "games", "games"],
        "application-group assignment/budget did not survive policy serialization",
    )
    print("Group assignments and budgets survive application-policy serialization: PASS")

    with tempfile.TemporaryDirectory(prefix="ogk-task080-") as temp:
        database = Path(temp) / "task080.sqlite3"
        store = LocalStateStore(database)
        study = record_application_group_usage(
            store, policy, app_id="study-app", local_day=day, additional_seconds=7200
        )
        games = record_application_group_usage(
            store, policy, app_id="game-app", local_day=day, additional_seconds=2400
        )
        check(study["tracked"] and study["limit_seconds"] is None and not study["limit_reached"],
              "study group should track time without a limit")
        check(games["tracked"] and games["used_seconds"] == 2400 and games["remaining_seconds"] == 300,
              "game group did not keep its own 45-minute budget")
        check(stored_application_group_usage(store, local_day=day, group_id="study")["used_seconds"] == 7200,
              "study counter was changed by game usage")
        check(stored_application_group_usage(store, local_day=day, group_id="games")["used_seconds"] == 2400,
              "game counter has an incorrect initial value")
        check(evaluate_application_group_budget(store, policy, app_id="game-app", local_day=day)["budget_allowed"],
              "game budget was denied before its limit")
        print("Study and games accrue into separate daily counters: PASS")

        reached = record_application_group_usage(
            store, policy, app_id="game-app", local_day=day, additional_seconds=300
        )
        check(reached["used_seconds"] == 2700 and reached["remaining_seconds"] == 0 and reached["limit_reached"],
              "games limit did not transition at exactly 45 minutes")
        check(not evaluate_application_group_budget(store, policy, app_id="game-app", local_day=day)["budget_allowed"],
              "game budget remained allowed at its limit")
        after_limit = record_application_group_usage(
            store, policy, app_id="game-app", local_day=day, additional_seconds=600
        )
        check(after_limit["used_seconds"] == 2700, "game counter exceeded its configured cap")
        study_after = stored_application_group_usage(store, local_day=day, group_id="study")
        check(study_after["used_seconds"] == 7200,
              "reaching the games limit modified the study counter")
        print("Game limit boundary at 45 minutes does not affect study usage: PASS")

        ignored_blocked = record_application_group_usage(
            store, policy, app_id="blocked-app", local_day=day, additional_seconds=900
        )
        ignored_unknown = record_application_group_usage(
            store, policy, app_id="not-configured", local_day=day, additional_seconds=900
        )
        check(not ignored_blocked["tracked"] and not ignored_unknown["tracked"],
              "blocked or unknown apps must not accrue group time")
        print("Blocked, unknown, and ungrouped applications are excluded: PASS")

        reopened = LocalStateStore(database)
        persisted_games = stored_application_group_usage(reopened, local_day=day, group_id="games")
        persisted_study = stored_application_group_usage(reopened, local_day=day, group_id="study")
        check(persisted_games is not None and persisted_games["used_seconds"] == 2700,
              "game group counter did not persist after store reopen")
        check(persisted_study is not None and persisted_study["used_seconds"] == 7200,
              "study group counter did not persist after store reopen")
        next_day = stored_application_group_usage(reopened, local_day=date(2026, 12, 7), group_id="games")
        check(next_day is None, "a new day inherited the previous day's group usage")
        print("Both group counters persist across reopen and remain scoped by day: PASS")

    invalid = (
        {"games_limit_minutes": -1},
        {"games_limit_minutes": 1441},
        {"games_limit_minutes": True},
        {"study_limit_minutes": 1.5},
        {"unknown_group_limit": 10},
    )
    for item in invalid:
        try:
            ApplicationPolicy.model_validate(item)
        except ValidationError:
            continue
        raise AssertionError(f"invalid group budget accepted: {item!r}")
    print("Negative, oversized, non-integer, and unknown budget fields are rejected: PASS")
    print("TASK-080 group-budget verification: PASS (temporary database removed; synthetic app IDs only)")


if __name__ == "__main__":
    main()
