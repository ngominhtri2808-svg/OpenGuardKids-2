"""Server-side role and action authorization for API routes."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Callable

from fastapi import Depends, HTTPException, Request


class Role(str, Enum):
    PARENT = "parent"
    CHILD_VIEW = "child-view"
    ADMIN = "admin"


class Action(str, Enum):
    CHILD_LIST = "child:list"
    POLICY_WRITE = "policy:write"
    DEVICE_MANAGE = "device:manage"
    PAIRING_CODE_CREATE = "pairing_code:create"
    COMMAND_WRITE = "command:write"
    REPORT_VIEW = "report:view"
    AUDIT_VIEW = "audit:view"
    PLATFORM_MANAGE = "platform:manage"


@dataclass(frozen=True)
class Principal:
    """Identity built from server-side authentication state, never request role data."""

    subject_id: str
    role: Role
    child_id: str | None = None
    admin_permissions: frozenset[str] = field(default_factory=frozenset)


_PARENT_ACTIONS = frozenset(
    {
        Action.CHILD_LIST,
        Action.POLICY_WRITE,
        Action.DEVICE_MANAGE,
        Action.PAIRING_CODE_CREATE,
        Action.COMMAND_WRITE,
        Action.REPORT_VIEW,
        Action.AUDIT_VIEW,
    }
)
_ADMIN_PERMISSIONS = {
    Action.AUDIT_VIEW: "audit:view:any",
}


class AuthorizationDenied(PermissionError):
    """Raised when the authenticated principal lacks an action permission."""


def is_allowed(
    principal: Principal,
    action: Action,
    *,
    target_child_id: str | None = None,
) -> bool:
    """Evaluate role-level permission; parent ownership is checked separately by query."""
    if principal.role is Role.PARENT:
        return action in _PARENT_ACTIONS
    if principal.role is Role.CHILD_VIEW:
        return (
            action is Action.REPORT_VIEW
            and principal.child_id is not None
            and target_child_id == principal.child_id
        )
    if principal.role is Role.ADMIN:
        if action is Action.PLATFORM_MANAGE:
            return True
        required_grant = _ADMIN_PERMISSIONS.get(action)
        return required_grant is not None and required_grant in principal.admin_permissions
    return False


def authorize(
    principal: Principal,
    action: Action,
    *,
    target_child_id: str | None = None,
) -> None:
    if not is_allowed(principal, action, target_child_id=target_child_id):
        raise AuthorizationDenied("forbidden")


def require_action(
    action: Action,
    get_principal: Callable,
    *,
    target_child_param: str | None = "child_id",
):
    """Build a FastAPI dependency to attach to a protected route."""

    async def dependency(
        request: Request,
        principal: Principal = Depends(get_principal),
    ) -> Principal:
        target_child_id = (
            request.path_params.get(target_child_param)
            if target_child_param is not None
            else None
        )
        if not is_allowed(principal, action, target_child_id=target_child_id):
            raise HTTPException(status_code=403, detail="forbidden")
        return principal

    return dependency
