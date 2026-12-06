"""Verify role/action permissions for parent, child-view, and admin."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.security.authorization import Action, Principal, Role, authorize, is_allowed  # noqa: E402


def main() -> None:
    parent = Principal(subject_id="parent-a", role=Role.PARENT)
    child_view = Principal(subject_id="child-a", role=Role.CHILD_VIEW, child_id="child-a")
    admin = Principal(subject_id="admin-1", role=Role.ADMIN)
    audit_admin = Principal(
        subject_id="admin-2",
        role=Role.ADMIN,
        admin_permissions=frozenset({"audit:view:any"}),
    )

    parent_allowed = {
        Action.CHILD_LIST,
        Action.POLICY_WRITE,
        Action.DEVICE_MANAGE,
        Action.PAIRING_CODE_CREATE,
        Action.COMMAND_WRITE,
        Action.REPORT_VIEW,
        Action.AUDIT_VIEW,
    }
    child_allowed = {Action.REPORT_VIEW}
    admin_allowed = {Action.PLATFORM_MANAGE}

    for action in Action:
        if is_allowed(parent, action) != (action in parent_allowed):
            raise RuntimeError(f"Parent permission mismatch for {action.value}")
        expected_child = action in child_allowed
        if is_allowed(child_view, action, target_child_id="child-a") != expected_child:
            raise RuntimeError(f"Child-view permission mismatch for {action.value}")
        if is_allowed(admin, action) != (action in admin_allowed):
            raise RuntimeError(f"Admin default permission mismatch for {action.value}")
    print("Parent/child-view/admin role matrix: PASS")

    if not is_allowed(child_view, Action.REPORT_VIEW, target_child_id="child-a"):
        raise RuntimeError("Child-view cannot read own report")
    if is_allowed(child_view, Action.REPORT_VIEW, target_child_id="child-b"):
        raise RuntimeError("Child-view can read another child's report")
    print("Child-view report scope: PASS (self only)")

    if is_allowed(admin, Action.AUDIT_VIEW):
        raise RuntimeError("Admin received family audit permission by default")
    if not is_allowed(audit_admin, Action.AUDIT_VIEW):
        raise RuntimeError("Explicitly granted admin audit permission was ignored")
    print("Admin least privilege/explicit audit grant: PASS")

    for principal, action in (
        (child_view, Action.POLICY_WRITE),
        (child_view, Action.AUDIT_VIEW),
        (admin, Action.POLICY_WRITE),
    ):
        try:
            authorize(principal, action)
        except PermissionError:
            continue
        raise RuntimeError(f"Forbidden action was accepted: {principal.role.value} {action.value}")
    print("Forbidden action enforcement: PASS")
    print("TASK-023 authorization verification: PASS")


if __name__ == "__main__":
    main()
