"""Run the security acceptance suite using synthetic/temp data only."""

from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VERIFIERS = (
    "verify_task010_minimization.py",
    "verify_task011_passwords.py",
    "verify_task012_lockout.py",
    "verify_task013_rate_pagination.py",
    "verify_task014_session_cookie.py",
    "verify_task015_logout.py",
    "verify_task016_csrf.py",
    "verify_task017_tls.py",
    "verify_task018_certificate_pin.py",
    "verify_task019_device_tokens.py",
    "verify_task020_device_revocation.py",
    "verify_task021_encryption.py",
    "verify_task022_device_secret.py",
    "verify_task023_authorization.py",
    "verify_task024_ownership_queries.py",
    "verify_task029_watchdog.py",
)


def main() -> int:
    results: list[dict[str, object]] = []
    for name in VERIFIERS:
        script = ROOT / "scripts" / name
        print(f"\n=== {name} ===", flush=True)
        completed = subprocess.run(
            [sys.executable, str(script)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            errors="replace",
            check=False,
        )
        output = "\n".join(part for part in (completed.stdout, completed.stderr) if part).strip()
        if output:
            print(output)
        results.append(
            {
                "verifier": name,
                "exit_code": completed.returncode,
                "result": "PASS" if completed.returncode == 0 else "FAIL",
            }
        )

    passed = sum(item["result"] == "PASS" for item in results)
    failed = len(results) - passed
    evidence = {
        "task": "TASK-079",
        "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
        "python_executable": sys.executable,
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "synthetic_or_temporary_data_only": True,
        "network_scope": "loopback-only TLS checks; no external requests",
        "results": results,
        "summary": {"passed": passed, "failed": failed, "total": len(results)},
    }
    evidence_path = Path(os.environ.get("OGK_TEST_EVIDENCE_DIR", ROOT / "evidence")) / "TASK-079-security-verification.json"
    evidence_path.parent.mkdir(parents=True, exist_ok=True)
    evidence_path.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nSecurity suite: {passed}/{len(results)} PASS; {failed} FAIL")
    print(f"Evidence summary: {evidence_path}")
    if failed:
        print("Some checks failed. Review the output above; do not mark TASK-079 Done.")
        return 1
    print("Automated TASK-079 checks: PASS (manual ACL/schema evidence is recorded separately)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
