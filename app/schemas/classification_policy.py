"""Approved age 6–11 category policy schema."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.catalog import CategoryCode, CatalogAction


class CategoryPolicyRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category_code: CategoryCode
    default_action: CatalogAction
    interpretation: str = Field(min_length=1, max_length=500)
    parent_guidance: str = Field(min_length=1, max_length=1000)


class ClassificationPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = 1
    policy_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,99}$")
    status: Literal["approved"]
    age_min: Literal[6] = 6
    age_max: Literal[11] = 11
    approved_by: Literal["project_owner"]
    approved_on: date
    source_catalog_id: str = Field(min_length=1, max_length=100)
    source_workbook_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    limit_semantics: Literal["existing_quota_and_schedule_or_parent_approval"]
    review_semantics: Literal["deny_until_parent_approval"]
    category_actions: list[CategoryPolicyRule] = Field(min_length=6, max_length=6)

    @model_validator(mode="after")
    def require_each_category_once(self) -> ClassificationPolicy:
        codes = [item.category_code for item in self.category_actions]
        required = {
            "EDUCATION",
            "ENTERTAINMENT",
            "SOCIAL",
            "GAMES",
            "AGE_INAPPROPRIATE",
            "UNCLASSIFIED",
        }
        if len(set(codes)) != len(codes) or set(codes) != required:
            raise ValueError("policy must define each of the six categories exactly once")
        return self
