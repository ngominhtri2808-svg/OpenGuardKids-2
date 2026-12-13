"""TASK-080: the parent portal keeps group assignments and budgets after save and reload.

Uses the real route handlers with a temporary SQLite store and synthetic app IDs only.
"""

from __future__ import annotations

import base64
import os
import re
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from starlette.requests import Request  # noqa: E402

from app.database import create_store  # noqa: E402
from app.models import Child, Parent  # noqa: E402
from app.routes.parent_policies import (  # noqa: E402
    get_child_applications_page,
    put_child_applications,
    put_child_quota,
)
from app.schemas.applications import ApplicationPolicy, ApplicationRule  # noqa: E402
from app.schemas.parent_policies import DailyQuotaWriteRequest  # noqa: E402
from app.security.data_cipher import DataCipher  # noqa: E402
from app.security.sessions import SESSION_COOKIE_NAME, get_active_session, issue_session  # noqa: E402


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def make_request(path: str, token: str, method: str) -> Request:
    return Request(
        {
            "type": "http",
            "http_version": "1.1",
            "method": method,
            "scheme": "http",
            "path": path,
            "raw_path": path.encode("ascii"),
            "query_string": b"",
            "headers": [
                (b"cookie", f"{SESSION_COOKIE_NAME}={token}".encode("ascii")),
                (b"origin", b"http://127.0.0.1:8000"),
            ],
            "client": ("127.0.0.1", 48123),
            "server": ("127.0.0.1", 8000),
            "root_path": "",
            "asgi": {"version": "3.0", "spec_version": "2.3"},
        }
    )


def selected_group(page: str, app_id: str) -> str:
    match = re.search(
        r'value="' + re.escape(app_id) + r'".*?<select class="select group-id">(.*?)</select>', page, re.S
    )
    require(match is not None, f"Rule {app_id} missing from reloaded page")
    chosen = re.search(r'<option value="([a-z]*)" selected>', match.group(1))
    require(chosen is not None, f"No group selected for {app_id}")
    return chosen.group(1)


def input_value(page: str, element_id: str) -> str:
    match = re.search(r'id="' + element_id + r'"[^>]*value="([^"]*)"', page)
    require(match is not None, f"Input {element_id} missing")
    return match.group(1)


def reload_page(sessions, child_id: str, token: str) -> str:
    with sessions() as session:
        path = f"/parent/children/{child_id}/applications"
        response = get_child_applications_page(child_id, make_request(path, token, "GET"), session)
        require(response.status_code == 200, f"Reload returned {response.status_code}")
        return response.body.decode("utf-8")


def main() -> None:
    parent_id, child_id = "task080-parent", "task080-child"
    key = b"k" * 32
    cipher = DataCipher(key, "task080-test-key")
    env = {
        "OPENGUARD_DATA_KEY_B64": base64.b64encode(key).decode("ascii"),
        "OPENGUARD_DATA_KEY_ID": cipher.key_id,
        "OPENGUARD_POLICY_SIGNING_PRIVATE_KEY_B64": base64.b64encode(b"s" * 32).decode("ascii"),
        "OPENGUARD_POLICY_SIGNING_KEY_ID": "task080-test-signing",
    }
    previous = {name: os.environ.get(name) for name in env}
    os.environ.update(env)
    try:
        with tempfile.TemporaryDirectory(prefix="ogk-task080-") as temp:
            engine, sessions = create_store(Path(temp) / "portal.sqlite3")
            try:
                with sessions() as session:
                    session.add(Parent(id=parent_id, email_lookup_hash=b"p" * 32, email_ciphertext=b"test",
                                       email_nonce=b"e" * 12, email_key_id=cipher.key_id,
                                       password_hash="synthetic-hash"))
                    name = cipher.encrypt_text("Test Child", purpose="children.display_name")
                    session.add(Child(id=child_id, parent_id=parent_id, display_name_ciphertext=name.ciphertext,
                                      display_name_nonce=name.nonce, display_name_key_id=name.key_id))
                    session.flush()
                    token, _ = issue_session(session, parent_id)
                    session.commit()

                prefix = f"/parent/children/{child_id}"
                saved = ApplicationPolicy(
                    rules=[
                        ApplicationRule(app_id="study-lab", process_name="study-lab.exe", sha256="1" * 64,
                                        action="allow", group_id="study"),
                        ApplicationRule(app_id="game-lab", process_name="game-lab.exe", sha256="2" * 64,
                                        action="allow", group_id="games"),
                        ApplicationRule(app_id="other-lab", process_name="other-lab.exe", sha256="3" * 64,
                                        action="block"),
                    ],
                    study_limit_minutes=120,
                    games_limit_minutes=30,
                )
                with sessions() as session:
                    auth = get_active_session(session, token)
                    require(auth is not None, "Synthetic parent session missing")
                    result = put_child_applications(child_id, saved, make_request(f"{prefix}/applications", token, "PUT"),
                                                    auth, session)
                saved_version = result.policy_version
                print(f"Application groups and budgets saved as policy version {saved_version}: PASS")

                page = reload_page(sessions, child_id, token)
                require(selected_group(page, "study-lab") == "study", "study-lab lost its group")
                require(selected_group(page, "game-lab") == "games", "game-lab lost its group")
                require(selected_group(page, "other-lab") == "", "Ungrouped rule gained a group")
                require(input_value(page, "study-limit") == "120", "Study budget not kept")
                require(input_value(page, "games-limit") == "30", "Games budget not kept")
                require(f"Cài đặt đang dùng: bản số {saved_version}" in page, "Policy version missing after reload")
                print("Reload shows both group assignments, the ungrouped rule and both budgets: PASS")

                with sessions() as session:
                    auth = get_active_session(session, token)
                    quota = put_child_quota(child_id, DailyQuotaWriteRequest(weekday_minutes=90, weekend_minutes=120),
                                            make_request(f"{prefix}/quota", token, "PUT"), auth, session)
                require(quota.policy_version > saved_version, "Quota edit did not create a newer version")
                page = reload_page(sessions, child_id, token)
                require(selected_group(page, "game-lab") == "games", "Groups lost after unrelated quota edit")
                require(input_value(page, "study-limit") == "120" and input_value(page, "games-limit") == "30",
                        "Budgets lost after unrelated quota edit")
                print(f"Groups and budgets carried into policy version {quota.policy_version} after a quota edit: PASS")

                unlimited = saved.model_copy(update={"study_limit_minutes": None, "games_limit_minutes": 45})
                with sessions() as session:
                    auth = get_active_session(session, token)
                    put_child_applications(child_id, unlimited, make_request(f"{prefix}/applications", token, "PUT"),
                                           auth, session)
                page = reload_page(sessions, child_id, token)
                require(input_value(page, "study-limit") == "", "Unlimited study budget not shown as empty")
                require(input_value(page, "games-limit") == "45", "Default games budget not kept")
                print("Unlimited study and 45-minute game budget survive reload: PASS")
            finally:
                engine.dispose()
    finally:
        for name, value in previous.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
    print("TASK-080 portal reload verification: PASS (temporary database removed; synthetic app IDs only)")


if __name__ == "__main__":
    main()
