"""Turn the approved category catalogue into domain and application rules."""

from __future__ import annotations

import json
from collections.abc import Mapping
from functools import lru_cache
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from app.schemas.applications import ApplicationRule, CatalogApplicationHash
from app.schemas.category_filter import CategoryFilterPolicy
from app.schemas.domains import DomainFilterPolicy
from app.dns_filter import REVIEW_UNKNOWN_DOMAINS, ReviewedDomainPolicy


CATALOGS = Path(__file__).resolve().parents[1] / "catalogs"
CATALOG_FILES = ("classification_catalog_seed_240.json", "age_inappropriate_seed_v1.json")
CATEGORY_NAMES = {
    "EDUCATION": "Giáo dục",
    "ENTERTAINMENT": "Giải trí",
    "SOCIAL": "Mạng xã hội",
    "GAMES": "Trò chơi",
    "AGE_INAPPROPRIATE": "Không phù hợp lứa tuổi",
}
RULE_SET_BY = "Chính sách mặc định 6–11 tuổi"
APP_ID_PREFIX = "catalog."
CATALOG_HASHES = "catalog_application_hashes"
_CATALOG_HASH_LIST = TypeAdapter(list[CatalogApplicationHash])
_STRICTNESS = {"ALLOW": 0, "LIMIT": 1, "BLOCK": 2}


@lru_cache(maxsize=1)
def _catalog() -> tuple[dict[str, tuple[str, ...]], dict[str, str]]:
    """Return domain categories and process-name categories; wildcards and signals are skipped."""
    items = json.loads((CATALOGS / CATALOG_FILES[0]).read_text(encoding="utf-8"))["items"]
    domains: dict[str, tuple[str, ...]] = {}
    processes: dict[str, str] = {}
    for item in items:
        identifier, category = item["identifier"].strip().casefold(), item["category_code"]
        if category not in CATEGORY_NAMES or ":" in identifier or "*" in identifier:
            continue
        if identifier.endswith(".exe"):
            processes.setdefault(identifier, category)
        elif "." in identifier and " " not in identifier:
            domains[identifier] = (*domains.get(identifier, ()), category)
    simulated = json.loads((CATALOGS / CATALOG_FILES[1]).read_text(encoding="utf-8"))["domains"]
    domains.update({domain: ("AGE_INAPPROPRIATE",) for domain in simulated})
    return domains, processes


def category_policy(payload: Mapping[str, object]) -> CategoryFilterPolicy | None:
    """None when the parent has not enabled category rules in this policy."""
    value = payload.get("category_filter")
    return None if value is None else CategoryFilterPolicy.model_validate(value)


def _limits_configured(payload: Mapping[str, object]) -> bool:
    return "daily_quota" in payload or "weekly_schedule" in payload


def block_reason(category: str, payload: Mapping[str, object], access: str, time_reason: str | None) -> str | None:
    """Apply ALLOW, LIMIT or BLOCK for one category; None means usable now."""
    name = CATEGORY_NAMES[category]
    if access == "BLOCK":
        return f"Thuộc nhóm {name}."
    if access == "LIMIT":
        if not _limits_configured(payload):
            return f"Nhóm {name} cần bố mẹ đặt hạn mức, đặt lịch hoặc cho phép riêng."
        if time_reason is not None:
            return f"Nhóm {name}: {time_reason}"
    return None


def blocked_category_domains(payload: Mapping[str, object], time_reason: str | None) -> dict[str, str]:
    """Map each catalogue domain blocked now to its reason; the parent's own list comes first."""
    policy = category_policy(payload)
    if policy is None:
        return {}
    own = DomainFilterPolicy.model_validate(payload.get("domain_filter_policy", {}))
    decided = {*own.allowed_domains, *own.blocked_domains}
    result = {}
    for domain, categories in _catalog()[0].items():
        if any(domain == rule or domain.endswith("." + rule) for rule in decided):
            continue
        category = max(categories, key=lambda code: _STRICTNESS[policy.access(code)])
        reason = block_reason(category, payload, policy.access(category), time_reason)
        if reason is not None:
            result[domain] = reason
    return result


def effective_domain_policy(
    payload: Mapping[str, object], time_reason: str | None, *, control_host: str | None = None,
) -> tuple[DomainFilterPolicy, dict[str, str]]:
    """Add blocked category domains to the parent's list, with the reason for each addition."""
    own = DomainFilterPolicy.model_validate(payload.get("domain_filter_policy", {}))
    extra = blocked_category_domains(payload, time_reason)
    if payload.get(REVIEW_UNKNOWN_DOMAINS) is True:
        return ReviewedDomainPolicy.model_construct(
            blocked_domains=[*own.blocked_domains, *extra], allowed_domains=own.allowed_domains,
            catalogued_hosts=frozenset(_catalog()[0]), control_host=control_host,
        ), extra
    if not extra:
        return own, {}
    # Catalogue entries may be one service of a site, such as music.example.com,
    # which a parent rule may not be; they are trusted project data here.
    return DomainFilterPolicy.model_construct(
        blocked_domains=[*own.blocked_domains, *extra], allowed_domains=own.allowed_domains,
    ), extra


def category_application_rules(
    payload: Mapping[str, object], parent_rules: list[ApplicationRule],
) -> tuple[list[ApplicationRule], dict[str, str]]:
    """Return content and name rules, with explicit parent rules taking precedence."""
    policy = category_policy(payload)
    if policy is None:
        return [], {}
    decided_names = {rule.process_name for rule in parent_rules}
    explicit_names = {rule.process_name for rule in parent_rules if rule.sha256 is None}
    hashes = {rule.sha256 for rule in parent_rules if rule.sha256 is not None}
    used_ids = {rule.app_id for rule in parent_rules}
    rules, categories = [], {}

    def add_rule(app_id: str, name: str, category: str, sha256: str | None = None) -> None:
        if app_id in used_ids or len(parent_rules) + len(rules) >= 500:
            return
        rules.append(ApplicationRule(
            app_id=app_id, process_name=name, sha256=sha256,
            action="block" if policy.access(category) == "BLOCK" else "allow",
            group_id={"EDUCATION": "study", "GAMES": "games"}.get(category),
        ))
        categories[app_id] = category
        used_ids.add(app_id)

    catalogue = _catalog()[1]
    for item in catalog_hashes(payload):
        if item.process_name not in explicit_names and item.sha256 not in hashes:
            add_rule("catalog.sha256." + item.sha256[:48], item.process_name,
                     catalogue[item.process_name], item.sha256)
            hashes.add(item.sha256)
    for name, category in catalogue.items():
        if name not in decided_names:
            app_id = APP_ID_PREFIX + "".join(char if char.isalnum() else "-" for char in name[:-4])[:50]
            add_rule(app_id, name, category)
    return rules, categories


def catalog_applications() -> dict[str, str]:
    return dict(_catalog()[1])


def catalog_hashes(payload: Mapping[str, object]) -> list[CatalogApplicationHash]:
    """Read supported bindings from the signed policy, including legacy snapshots."""
    try:
        entries = _CATALOG_HASH_LIST.validate_python(payload.get(CATALOG_HASHES, []))
    except ValidationError:
        return []
    return [entry for entry in entries[:100] if entry.process_name in _catalog()[1]]
