"""Plain-language explanations that identify why and by whom something was blocked."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class BlockExplanation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["website", "application"]
    subject: str = Field(min_length=1, max_length=253)
    reason: str = Field(min_length=1, max_length=160)
    rule_set_by: str = Field(min_length=1, max_length=80)

    @field_validator("subject", "reason", "rule_set_by")
    @classmethod
    def trim_and_reject_control_characters(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized or any(ord(char) < 32 for char in normalized):
            raise ValueError("block explanation fields must be non-empty plain text")
        return normalized

    def message(self, limit: int = 240) -> str:
        """Shorten only what does not fit, so the reason stays complete when there is room."""
        label = "Website" if self.kind == "website" else "Ứng dụng"
        # Keep the rule author visible within the Windows notification limit.
        subject = self.subject if len(self.subject) <= 90 else self.subject[:89] + "…"
        rule_set_by = self.rule_set_by if len(self.rule_set_by) <= 30 else self.rule_set_by[:29] + "…"
        fixed = len(f"{label} {subject} bị chặn. Lý do:  Người đặt luật: {rule_set_by}.")
        room = max(60, limit - fixed)
        reason = self.reason if len(self.reason) <= room else self.reason[: room - 1] + "…"
        return f"{label} {subject} bị chặn. Lý do: {reason} Người đặt luật: {rule_set_by}."


def format_block_explanation(
    kind: Literal["website", "application"],
    subject: str,
    reason: str,
    rule_set_by: str,
    *,
    limit: int = 240,
) -> str:
    return BlockExplanation(kind=kind, subject=subject, reason=reason, rule_set_by=rule_set_by).message(limit)
