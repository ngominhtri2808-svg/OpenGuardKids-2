"""Strict allow/block domain policy for the local DNS filtering prototype."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.events import is_second_level_domain


class DomainFilterPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid")

    blocked_domains: list[str] = Field(default_factory=list, max_length=5000)
    allowed_domains: list[str] = Field(default_factory=list, max_length=1000)

    @field_validator("blocked_domains", "allowed_domains")
    @classmethod
    def validate_canonical_roots(cls, domains: list[str]) -> list[str]:
        if len(set(domains)) != len(domains):
            raise ValueError("domain rules must be unique")
        if any(not is_second_level_domain(domain) for domain in domains):
            raise ValueError("domain rules must be lowercase canonical registrable domains")
        return domains

    @model_validator(mode="after")
    def reject_exact_allow_block_conflicts(self) -> DomainFilterPolicy:
        conflicts = set(self.blocked_domains) & set(self.allowed_domains)
        if conflicts:
            raise ValueError("a domain cannot be both explicitly allowed and blocked")
        return self
