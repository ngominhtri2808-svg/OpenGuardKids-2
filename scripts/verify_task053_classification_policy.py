"""Verify approved age 6–11 category decisions with synthetic inputs."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from pydantic import ValidationError  # noqa: E402

from app.classification_policy import evaluate_category_access  # noqa: E402
from app.schemas.catalog import ClassificationCatalog  # noqa: E402
from app.schemas.classification_policy import ClassificationPolicy  # noqa: E402
from app.schemas.safety import SafetyExceptionPolicy  # noqa: E402


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def main() -> None:
    catalog_path = PROJECT_ROOT / "catalogs" / "classification_catalog_seed_240.json"
    policy_path = PROJECT_ROOT / "catalogs" / "classification_policy_6_11_v1.json"
    catalog = ClassificationCatalog.model_validate(
        json.loads(catalog_path.read_text(encoding="utf-8"))
    )
    policy_data = json.loads(policy_path.read_text(encoding="utf-8"))
    policy = ClassificationPolicy.model_validate(policy_data)
    require(policy.status == "approved", "category policy is not owner-approved")
    require(policy.source_catalog_id == catalog.catalog_id, "policy does not reference the catalog")
    require(policy.source_workbook_sha256 == catalog.source.sha256,
            "policy checksum does not match the source workbook")
    require(
        [rule.model_dump(exclude={"category_code"}) for rule in policy.category_actions]
        == [
            {
                "default_action": category.default_action,
                "interpretation": category.interpretation,
                "parent_guidance": category.implementation_note,
            }
            for category in catalog.categories
        ],
        "approved policy differs from the source mapping/guidance",
    )
    require(policy.limit_semantics == "existing_quota_and_schedule_or_parent_approval",
            "LIMIT semantics differ from owner's choice")
    require(policy.review_semantics == "deny_until_parent_approval",
            "REVIEW semantics differ from owner's choice")
    print("Owner-approved mapping and semantics match the source-linked policy: PASS")

    sample_domains = {
        "EDUCATION": "education-sample.example",
        "ENTERTAINMENT": "entertainment-sample.example",
        "SOCIAL": "social-sample.example",
        "GAMES": "games-sample.example",
        "AGE_INAPPROPRIATE": "age-sample.example",
        "UNCLASSIFIED": "unclassified-sample.example",
    }
    expected_actions = {
        "EDUCATION": "ALLOW",
        "ENTERTAINMENT": "LIMIT",
        "SOCIAL": "LIMIT",
        "GAMES": "LIMIT",
        "AGE_INAPPROPRIATE": "BLOCK",
        "UNCLASSIFIED": "REVIEW",
    }
    for code, domain in sample_domains.items():
        result = evaluate_category_access(code, policy, target_domain=domain)
        require(result["category_action"] == expected_actions[code], f"wrong category action: {code}")
    print("Representative synthetic domain in each of six categories gets its approved action: PASS")

    limit_ready = evaluate_category_access(
        "ENTERTAINMENT", policy, quota_allows=True, schedule_allows=True
    )
    require(limit_ready["access_allowed"] and limit_ready["reason"] == "allowed_with_existing_limits",
            "LIMIT did not use configured quota/schedule")
    limit_missing = evaluate_category_access("GAMES", policy)
    require(not limit_missing["access_allowed"]
            and limit_missing["reason"] == "limit_needs_configuration_or_approval",
            "LIMIT without configured gates did not require parent approval")
    limit_approved = evaluate_category_access("GAMES", policy, parent_approved=True)
    require(limit_approved["access_allowed"] and limit_approved["reason"] == "parent_approved_limit",
            "LIMIT parent approval was not honored")
    quota_denied = evaluate_category_access(
        "GAMES", policy, quota_allows=False, parent_approved=True
    )
    require(not quota_denied["access_allowed"] and quota_denied["reason"] == "time_policy_denied",
            "parent approval bypassed a denied quota")
    print("LIMIT uses existing quota/schedule or requires parent approval; time denial remains enforced: PASS")

    review = evaluate_category_access("UNCLASSIFIED", policy)
    review_approved = evaluate_category_access("UNCLASSIFIED", policy, parent_approved=True)
    require(not review["access_allowed"] and review["reason"] == "pending_parent_approval",
            "REVIEW did not deny access while awaiting parent")
    require(review_approved["access_allowed"] and review_approved["reason"] == "parent_approved_review",
            "parent approval did not resolve REVIEW")
    print("REVIEW denies access until parent approval: PASS")

    safety = SafetyExceptionPolicy(school_portal_domains=["school-portal.example"])
    safe_result = evaluate_category_access(
        "AGE_INAPPROPRIATE",
        policy,
        target_domain="school-portal.example",
        safety_policy=safety,
        globally_locked=True,
        quota_allows=False,
    )
    require(safe_result["access_allowed"] and safe_result["reason"] == "safety_exception",
            "approved safety exception did not precede category/time BLOCK")
    print("Configured safety exception precedes category and time denial: PASS")

    invalid = dict(policy_data)
    invalid["status"] = "proposed"
    try:
        ClassificationPolicy.model_validate(invalid)
    except ValidationError:
        pass
    else:
        raise RuntimeError("approved policy schema accepted an unapproved status")
    print("Schema rejects unapproved policy state: PASS")
    print("TASK-053 classification-policy verification: PASS (synthetic inputs; no live enforcement performed)")


if __name__ == "__main__":
    main()
