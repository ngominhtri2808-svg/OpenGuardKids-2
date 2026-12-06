"""Validate the TASK-074 safe synthetic domain corpus without network access."""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.dns_filter import decide_domain  # noqa: E402
from app.schemas.domains import DomainFilterPolicy  # noqa: E402

CORPUS_PATH = PROJECT_ROOT / "catalogs" / "task074_safe_domain_corpus.json"
EXPECTED_CATEGORIES = {
    "EDUCATION": 20,
    "ENTERTAINMENT": 10,
    "SOCIAL": 8,
    "GAMES": 7,
    "DOH_ENDPOINT_SIMULATION": 5,
    "SIMULATION": 10,
    "BLOCK_CONTROL": 10,
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def main() -> None:
    corpus = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
    cases = corpus["cases"]
    ids = [case["id"] for case in cases]
    hostnames = [case["hostname"] for case in cases]

    require(corpus["approval_status"] == "test_only", "corpus is not marked test-only")
    require(corpus["source"]["reference_catalog_sha256"] ==
            "4b537454f55cb269e1b32083b7853db40ca67eae8a29bbeec48972ff087e3f1f",
            "reference catalog source hash changed")
    require(len(cases) == 70 and len(set(ids)) == 70 and len(set(hostnames)) == 70,
            "expected 70 cases with unique IDs and hostnames")
    require(all(hostname.endswith(".example") for hostname in hostnames),
            "all test hostnames must use the reserved .example suffix")
    counts = Counter(case["category"] for case in cases)
    require(counts == Counter(EXPECTED_CATEGORIES), "category counts do not match the approved counting plan")
    actions = Counter(case["expected_action"] for case in cases)
    require(actions == {"block": 50, "allow": 20}, "expected 50 BLOCK and 20 ALLOW cases")
    print("70 reserved synthetic hostnames, unique labels, and source provenance: PASS")
    print("Appendix category counts and separate 50 BLOCK / 20 education ALLOW denominators: PASS")

    blocked = [case["hostname"] for case in cases if case["expected_action"] == "block"]
    allowed = [case["hostname"] for case in cases if case["expected_action"] == "allow"]
    policy = DomainFilterPolicy(blocked_domains=blocked, allowed_domains=allowed)
    for case in cases:
        result = decide_domain(case["hostname"], policy)
        require(result["action"] == case["expected_action"],
                f"unexpected policy result for case {case['id']}")
    print("Every labeled hostname matches its expected policy decision: PASS")

    require(all(decide_domain(f"child.{host}", policy)["action"] == "allow" for host in allowed),
            "an education subdomain did not remain allowed")
    require(all(decide_domain(f"child.{host}", policy)["action"] == "block" for host in blocked),
            "a blocked subdomain did not remain blocked")
    print("Education and block subdomain behavior matches the labeled roots: PASS")
    print("TASK-074 corpus verification: PASS (reserved names only; no DNS traffic or runtime policy change)")


if __name__ == "__main__":
    main()
