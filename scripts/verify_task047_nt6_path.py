"""Check the same safety policy through quota and DNS decisions after grace."""

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.dns_filter import decide_domain
from app.save_grace import evaluate_quota_gate


def main() -> None:
    safety = {
        "school_portal_domains": ["school.example"],
        "rescue_service_domains": ["rescue.example"],
        "rescue_service_numbers": ["112"],
        "helpline_numbers": ["111"],
    }
    quota = {"weekday_minutes": 3, "weekend_minutes": 3}
    domains = {"blocked_domains": ["school.example", "rescue.example", "game.example"]}
    for kind, value in (("school_portal", "school.example"), ("rescue_service", "rescue.example"),
                        ("rescue_service", "112"), ("helpline_111", "111"),
                        ("os_emergency_call", None)):
        result = evaluate_quota_gate(quota, local_day=date(2026, 12, 11), used_seconds=240,
                                     target_kind=kind, target_value=value, safety_policy=safety)
        assert result["target_allowed"] and result["state"] == "safety_exception", (kind, value)
    ordinary = evaluate_quota_gate(quota, local_day=date(2026, 12, 11), used_seconds=240,
                                   target_kind="ordinary", target_value="game.example", safety_policy=safety)
    assert not ordinary["target_allowed"] and ordinary["state"] == "locked"
    for domain in ("school.example", "rescue.example"):
        assert decide_domain(domain, domains, safety_policy=safety)["reason"] == "safety_exception"
    assert decide_domain("game.example", domains, safety_policy=safety)["action"] == "block"
    print("TASK-047 locked quota + NT6 quota/DNS decisions: PASS (logic only; no Windows session lock)")


if __name__ == "__main__":
    main()
