"""Strict configuration for permanent safety exceptions."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.events import is_second_level_domain


class SafetyExceptionPolicy(BaseModel):
    """Exact-match approved portal/rescue domains and the mandatory 111 line."""

    model_config = ConfigDict(extra="forbid")

    school_portal_domains: list[str] = Field(default_factory=list, max_length=100)
    rescue_service_domains: list[str] = Field(default_factory=list, max_length=100)
    rescue_service_numbers: list[str] = Field(default_factory=list, max_length=20)
    helpline_numbers: list[Literal["111"]] = Field(
        default_factory=lambda: ["111"],
        min_length=1,
        max_length=1,
    )

    @field_validator("school_portal_domains", "rescue_service_domains")
    @classmethod
    def validate_exact_domains(cls, domains: list[str]) -> list[str]:
        if len(set(domains)) != len(domains):
            raise ValueError("safety exception domains must be unique")
        if any(not is_second_level_domain(domain) for domain in domains):
            raise ValueError("safety exception domains must be canonical exact domains without wildcards")
        return domains

    @field_validator("rescue_service_numbers")
    @classmethod
    def validate_exact_numbers(cls, numbers: list[str]) -> list[str]:
        if len(set(numbers)) != len(numbers):
            raise ValueError("rescue service numbers must be unique")
        if any(not number.isascii() or not number.isdigit() or not 3 <= len(number) <= 15 for number in numbers):
            raise ValueError("rescue service numbers must be exact 3-15 digit numbers")
        return numbers

    @model_validator(mode="after")
    def keep_mandatory_helpline(self) -> SafetyExceptionPolicy:
        if self.helpline_numbers != ["111"]:
            raise ValueError("the 111 child helpline is a mandatory safety exception")
        return self


SafetyTargetKind = Literal[
    "school_portal",
    "helpline_111",
    "rescue_service",
    "os_emergency_call",
    "ordinary",
]
