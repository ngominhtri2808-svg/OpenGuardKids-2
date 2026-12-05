"""Check the imported 240-item reference catalog against TASK-052 criteria."""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.schemas.catalog import ClassificationCatalog  # noqa: E402


CATALOG_PATH = PROJECT_ROOT / "catalogs" / "classification_catalog_seed_240.json"
EXPECTED_GROUPS = {
    "EDUCATION",
    "ENTERTAINMENT",
    "SOCIAL",
    "GAMES",
    "AGE_INAPPROPRIATE",
    "UNCLASSIFIED",
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def valid_hostname(value: str) -> bool:
    if not value or len(value) > 253 or not value.isascii():
        return False
    labels = value.split(".")
    return len(labels) >= 2 and all(
        len(label) <= 63
        and re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) is not None
        for label in labels
    )


def main() -> None:
    raw = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    catalog = ClassificationCatalog.model_validate(raw)
    require(catalog.approval_status == "reference_only", "catalog is not marked reference-only")
    require(all(item.review_status == "unreviewed" for item in catalog.items),
            "an item was marked reviewed without approval")
    print("Source provenance and reference-only/unreviewed status: PASS")

    group_counts = Counter(item.category_code for item in catalog.items)
    require(set(group_counts) == EXPECTED_GROUPS, "catalog is missing a required category")
    require(len(catalog.items) >= 200 and set(group_counts.values()) == {40},
            "expected 240 items with 40 in each of six categories")
    require(len({item.id for item in catalog.items}) == len(catalog.items), "duplicate item IDs")
    print("240 items, six required categories, 40 items per category, and unique IDs: PASS")

    source_fields = {
        "id", "name", "object_type", "identifier", "category_code", "category_name",
        "description", "age_label", "suggested_action", "policy_note", "source_confidence",
    }
    require(all(source_fields.issubset(item.model_fields_set) for item in catalog.items),
            "a source field was not imported")
    require(all(getattr(item, field) for item in catalog.items for field in source_fields),
            "a required imported field is blank")
    actions = Counter(item.suggested_action for item in catalog.items)
    require(actions == {"ALLOW": 40, "LIMIT": 120, "BLOCK": 40, "REVIEW": 40},
            "suggested-action counts changed from the source workbook")
    print("All source fields are populated and suggested-action counts are preserved: PASS")

    kind_counts = Counter(item.identifier_kind for item in catalog.items)
    domains = [item for item in catalog.items if item.identifier_kind == "domain"]
    abstract_rules = [
        item for item in catalog.items
        if item.identifier_kind in {"category_rule", "pattern_rule", "source_reference", "state_rule", "rating_rule"}
    ]
    require(all(valid_hostname(item.normalized_identifier or "") for item in domains),
            "a domain identifier is not a canonical hostname")
    require(all(item.identifier_kind != "domain" for item in catalog.items
                if item.category_code == "AGE_INAPPROPRIATE"),
            "age-inappropriate test records must not contain real domain identifiers")
    require(len(domains) == 83 and len(abstract_rules) == 80,
            "concrete hostnames or abstract rule counts changed from the source")
    print("Domains, app/game identifiers, and abstract category/pattern rules are distinct: PASS")
    print("No real age-inappropriate domain is included in the seed catalog: PASS")

    domain_occurrences = Counter(item.normalized_identifier for item in domains)
    duplicates = {key: count for key, count in domain_occurrences.items() if count > 1}
    require(len(duplicates) == 2 and all(count == 2 for count in duplicates.values()),
            "expected repeated cross-category domain entries were lost or changed")
    print("Repeated domain entries remain separate catalog records across categories: PASS")
    require(kind_counts["process_name"] == 44 and kind_counts["game_title"] == 33,
            "application/game source identifiers were misclassified")
    print("TASK-052 catalog verification: PASS (reference data only; no runtime policy activated)")


if __name__ == "__main__":
    main()
