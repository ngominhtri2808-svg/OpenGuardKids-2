"""Transparent handling for an explicitly blocked application identity."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable, Mapping

from app.local_store import LocalStateStore
from app.schemas.events import UsageEventPayload
from app.block_explanations import format_block_explanation


class ApplicationEnforcementError(ValueError):
    """A block decision could not be safely applied or recorded."""


def handle_application_decision(
    identity: Mapping[str, Any],
    *,
    process_id: int,
    terminate_process: Callable[[int], None],
    show_notice: Callable[[str, str], None],
    store: LocalStateStore,
    device_id: str,
    child_id: str,
    policy_id: str | None,
    rule_reason: str = "Ứng dụng này nằm trong danh sách bị chặn.",
    rule_set_by: str = "Phụ huynh",
    now: datetime | None = None,
) -> dict[str, Any]:
    """Apply only a hash-recognized block rule; surface a reason and audit it.

    Process termination is injected by the caller so the library has no implicit
    access to arbitrary Windows processes. Allowed and unknown applications do
    not get terminated, notified, or logged as blocked.
    """
    if isinstance(process_id, bool) or not isinstance(process_id, int) or process_id <= 0:
        raise ApplicationEnforcementError("process_id must be a positive integer")
    process_name = identity.get("process_name")
    if not isinstance(process_name, str) or not process_name:
        raise ApplicationEnforcementError("application identity is invalid")

    if identity.get("recognized") is not True or identity.get("action") != "block":
        status = "allowed" if identity.get("recognized") is True and identity.get("action") == "allow" else "unknown"
        return {"status": status, "process_name": process_name, "reason": "no_block_rule"}

    app_name = process_name[:-4] if process_name.casefold().endswith(".exe") else process_name
    explanation = format_block_explanation("application", app_name, rule_reason, rule_set_by)
    try:
        terminate_process(process_id)
    except Exception as exc:
        failure = (
            f"Không thể kết thúc {app_name}; ứng dụng vẫn có thể đang chạy. "
            f"Lý do: {rule_reason} Người đặt luật: {rule_set_by}."
        )
        show_notice("Không thể hoàn tất chặn ứng dụng", failure)
        return {"status": "termination_failed", "process_name": process_name, "reason": "termination_failed"}

    shown_at = now or datetime.now(timezone.utc)
    if shown_at.tzinfo is None or shown_at.utcoffset() is None:
        raise ApplicationEnforcementError("now must include a timezone")
    event = UsageEventPayload(
        ts=shown_at,
        device_id=device_id,
        child_id=child_id,
        type="blocked_app",
        subject=process_name,
        duration_sec=None,
        policy_id=policy_id,
    )
    store.enqueue_event(event.model_dump(mode="json"))
    show_notice("Ứng dụng bị chặn", explanation)
    return {
        "status": "blocked",
        "process_name": process_name,
        "reason": "explicit_block_rule",
        "explanation": explanation,
    }
