"""Reference-only classification catalog imported from the project workbook."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


CategoryCode = Literal[
    "EDUCATION",
    "ENTERTAINMENT",
    "SOCIAL",
    "GAMES",
    "AGE_INAPPROPRIATE",
    "UNCLASSIFIED",
]
CatalogAction = Literal["ALLOW", "LIMIT", "BLOCK", "REVIEW"]
ObjectType = Literal["Website", "Application", "Game"]
IdentifierKind = Literal[
    "domain",
    "process_name",
    "game_title",
    "category_rule",
    "pattern_rule",
    "source_reference",
    "state_rule",
    "rating_rule",
]


class CatalogSource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filename: str = Field(min_length=1, max_length=200)
    sheet: str = Field(min_length=1, max_length=100)
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    note: str = Field(min_length=1, max_length=500)


class ClassificationCategory(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: CategoryCode
    name: str = Field(min_length=1, max_length=100)
    default_action: CatalogAction
    interpretation: str = Field(min_length=1, max_length=500)
    implementation_note: str = Field(min_length=1, max_length=1000)


class CatalogItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^OGK-[0-9]{3,6}$")
    name: str = Field(min_length=1, max_length=200)
    object_type: ObjectType
    identifier: str = Field(min_length=1, max_length=253)
    identifier_kind: IdentifierKind
    normalized_identifier: str | None = Field(default=None, max_length=253)
    category_code: CategoryCode
    category_name: str = Field(min_length=1, max_length=100)
    description: str = Field(min_length=1, max_length=1000)
    age_label: str = Field(min_length=1, max_length=200)
    suggested_action: CatalogAction
    policy_note: str = Field(min_length=1, max_length=1000)
    source_confidence: str = Field(min_length=1, max_length=500)
    review_status: Literal["unreviewed", "reviewed"] = "unreviewed"


class ClassificationCatalog(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = 1
    catalog_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,99}$")
    approval_status: Literal["reference_only"]
    source: CatalogSource
    categories: list[ClassificationCategory] = Field(min_length=6, max_length=6)
    items: list[CatalogItem] = Field(min_length=200, max_length=5000)

    @model_validator(mode="after")
    def validate_catalog_links(self) -> ClassificationCatalog:
        codes = [category.code for category in self.categories]
        if len(set(codes)) != len(codes):
            raise ValueError("category codes must be unique")
        if set(codes) != {
            "EDUCATION",
            "ENTERTAINMENT",
            "SOCIAL",
            "GAMES",
            "AGE_INAPPROPRIATE",
            "UNCLASSIFIED",
        }:
            raise ValueError("catalog must define all six required categories")
        names = {category.code: category.name for category in self.categories}
        ids = [item.id for item in self.items]
        if len(set(ids)) != len(ids):
            raise ValueError("catalog item IDs must be unique")
        if any(names[item.category_code] != item.category_name for item in self.items):
            raise ValueError("catalog item category name does not match its category code")
        if any(item.review_status != "unreviewed" for item in self.items):
            raise ValueError("seed catalog items must remain unreviewed")
        if any(
            item.identifier_kind == "domain" and item.normalized_identifier != item.identifier.lower().rstrip(".")
            for item in self.items
        ):
            raise ValueError("domain normalized_identifier must be the lowercase hostname")
        return self
