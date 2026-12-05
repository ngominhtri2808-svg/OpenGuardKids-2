"""Run the loopback DNS proxy with the approved SafeSearch CNAME policy."""

from __future__ import annotations

import argparse
import json
import threading
from pathlib import Path

from app.dns_filter import LocalDnsFilteringProxy
from app.schemas.domains import DomainFilterPolicy
from app.schemas.safe_search import SafeSearchPolicy
from app.schemas.safety import SafetyExceptionPolicy


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("catalogs/safe_search_policy_strict.json"),
        help="SafeSearch DNS policy JSON",
    )
    parser.add_argument("--upstream-ip", required=True, help="IPv4 DNS resolver to forward ordinary queries to")
    parser.add_argument("--bind-ip", default="127.0.0.1", help="loopback address only")
    parser.add_argument("--port", type=int, default=15353, help="UDP DNS port (15353 by default; port 53 may need admin)")
    parser.add_argument("--debug", action="store_true", help="print received DNS queries and SafeSearch rewrites")
    parser.add_argument("--show-notices", action="store_true", help="show blocked-domain notices in the Windows tray UI")
    parser.add_argument("--block-domain", action="append", default=[], help="explicit blocked domain (repeatable)")
    parser.add_argument("--block-reason", default="Tên miền này nằm trong danh sách bị chặn.")
    parser.add_argument("--rule-set-by", default="Phụ huynh")
    args = parser.parse_args()

    raw_policy = json.loads(args.config.read_text(encoding="utf-8"))
    policy = SafeSearchPolicy.model_validate(raw_policy)
    if not policy.enabled:
        parser.error("SafeSearch policy is disabled")

    ui = None
    if args.show_notices:
        from app.tray_agent import TrayApplication

        ui = TrayApplication()
        ui.token = ""

    server = LocalDnsFilteringProxy(
        policy=DomainFilterPolicy(blocked_domains=args.block_domain),
        safety_policy=SafetyExceptionPolicy(),
        safe_search_policy=policy,
        upstream_ip=args.upstream_ip,
        bind_ip=args.bind_ip,
        bind_port=args.port,
        debug=args.debug,
        on_blocked_domain=ui.enqueue_block_notice if ui is not None else None,
        block_reason=args.block_reason,
        block_rule_set_by=args.rule_set_by,
    )
    if ui is not None:
        server_thread = threading.Thread(target=server.serve_forever, name="OpenGuardDNSDemo", daemon=True)
        server_thread.start()
        print(f"SafeSearch DNS demo and block notices active on {args.bind_ip}:{args.port}/UDP; close tray or Ctrl+C to stop")
        try:
            ui.run()
        finally:
            server.shutdown()
            server.server_close()
            server_thread.join(timeout=2)
        return

    print(f"SafeSearch DNS demo listening on {args.bind_ip}:{args.port}/UDP; Ctrl+C to stop")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopping SafeSearch DNS demo")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
