"""Build the owner-approved age 6–11 default policy from the reference catalog."""

from __future__ import annotations

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CATALOG = PROJECT_ROOT / "catalogs" / "classification_catalog_seed_240.json"
OUTPUT = PROJECT_ROOT / "catalogs" / "classification_policy_6_11_v1.json"


def main() -> None:
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    if catalog.get("approval_status") != "reference_only":
        raise ValueError("source catalog must remain reference-only")
    policy = {
        "schema_version": 1,
        "policy_id": "classification-6-11-v1",
        "status": "approved",
        "age_min": 6,
        "age_max": 11,
        "approved_by": "project_owner",
        "approved_on": "2026-12-05",
        "source_catalog_id": catalog["catalog_id"],
        "source_workbook_sha256": catalog["source"]["sha256"],
        "limit_semantics": "existing_quota_and_schedule_or_parent_approval",
        "review_semantics": "deny_until_parent_approval",
        "category_actions": [
            {
                "category_code": category["code"],
                "default_action": category["default_action"],
                "interpretation": category["interpretation"],
                "parent_guidance": category["implementation_note"],
            }
            for category in catalog["categories"]
        ],
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(policy, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Built owner-approved age 6–11 default category policy v1.")
    print("LIMIT uses configured quota/schedule; if neither exists, parent approval is required.")
    print("REVIEW denies access until parent approval.")
    print("The policy evaluator is not connected to DNS, Windows service, or agent enforcement.")
    print(f"Output: {OUTPUT}")


if __name__ == "__main__":
    main()
