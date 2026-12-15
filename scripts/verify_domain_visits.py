"""Verify F3 domain reporting and the child's lock history with synthetic data.

Agent: an answered address lookup becomes one ``domain_query`` event per registrable
domain and five-minute window, only while the child uses the computer. School and
rescue domains, failed lookups, local names and blocked domains are never recorded.
Server: the events feed the parent's top-domains report; the child's rule history
shows games locks without any identifier. Uses loopback sockets and temporary
databases only; no real site is contacted.
"""

from __future__ import annotations

import base64
import os
import queue
import socketserver
import struct
import sys
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from starlette.requests import Request

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app import agent_runtime  # noqa: E402
from app.agent_runtime import AgentRuntime  # noqa: E402
from app.database import create_store  # noqa: E402
from app.dns_filter import LocalDnsFilteringProxy, parse_dns_question  # noqa: E402
from app.local_store import LocalStateStore  # noqa: E402
from app.models import AuditRecord, Child, Device, Parent, UsageEvent  # noqa: E402
from app.routes.child_view import get_child_view_policy_history  # noqa: E402
from app.schemas.domains import DomainFilterPolicy  # noqa: E402
from app.schemas.safety import SafetyExceptionPolicy  # noqa: E402
from app.security.child_view_sessions import CHILD_VIEW_COOKIE_NAME, issue_child_view_session  # noqa: E402
from app.security.data_cipher import DataCipher, EncryptedValue  # noqa: E402
from app.services.audit_log import record_change  # noqa: E402
from app.services.usage_reports import build_top_domains_report  # noqa: E402
from app.time_warnings import QuotaWarningTracker  # noqa: E402
from app.usage_counter import UsageCounter  # noqa: E402


def check(ok: bool, message: str) -> None:
    if not ok:
        raise AssertionError(message)


def dns_query(hostname: str, qtype: int = 1) -> bytes:
    name = b"".join(bytes((len(label),)) + label.encode() for label in hostname.split("."))
    return struct.pack("!HHHHHH", 7, 0x0100, 1, 0, 0, 0) + name + b"\x00" + struct.pack("!HH", qtype, 1)


class Upstream(socketserver.BaseRequestHandler):
    """Answer 192.0.2.1 for every name except missing.example (NXDOMAIN)."""

    def handle(self) -> None:
        query, client = self.request
        hostname, end = parse_dns_question(query)
        missing = hostname == "missing.example"
        header = struct.pack("!2sHHHHH", query[:2], 0x8183 if missing else 0x8180, 1, 0 if missing else 1, 0, 0)
        answer = b"" if missing else b"\xc0\x0c" + struct.pack("!HHIH4s", 1, 1, 60, 4, b"\xc0\x00\x02\x01")
        client.sendto(header + query[12:end] + answer, self.client_address)


def agent(store: LocalStateStore) -> AgentRuntime:
    runtime = AgentRuntime.__new__(AgentRuntime)
    runtime.store = store
    runtime.state = {"child_id": "visit-child", "device_id": "visit-device"}
    runtime._command_lock = threading.Lock()
    runtime.stop_event = threading.Event()
    runtime.device_status = "paired"
    runtime.tray_present = lambda: True
    runtime.usage = UsageCounter()
    runtime.clock = runtime.last_sample = runtime.usage_day = runtime.app_session = None
    runtime.fractional_usage = runtime.app_session_seconds = 0.0
    runtime.quota_used_seconds = 0
    runtime.dns_server = runtime.child_account_sid = None
    runtime.web_filter = None
    runtime.dns_notices = queue.Queue()
    runtime.app_notices = queue.Queue()
    runtime._app_rules = runtime._locked_by = None
    runtime._category_blocks = {}
    runtime._warning_tracker = QuotaWarningTracker()
    runtime.domain_visits = queue.Queue(maxsize=500)
    runtime._domain_lock = threading.Lock()
    runtime._domain_seen = {}
    runtime._active_until = runtime._next_review_notice = 0.0
    runtime._block_seen = {}
    return runtime


def visits(store: LocalStateStore) -> list[str]:
    return [row["payload"]["subject"] for row in store.pending_events() if row["payload"]["type"] == "domain_query"]


def verify_agent(root: Path) -> list[dict[str, object]]:
    store = LocalStateStore(root / "agent.sqlite3")
    now = datetime.now(timezone.utc)
    store.save_remote_policy(
        1, policy_id="visit-policy", child_id="visit-child",
        payload={"daily_quota": {"weekday_minutes": 60, "weekend_minutes": 60}},
        verified_at=now, expires_at=now + timedelta(hours=1),
    )
    runtime = agent(store)
    with socketserver.ThreadingUDPServer(("127.0.0.1", 0), Upstream) as upstream:
        worker = threading.Thread(target=upstream.serve_forever, daemon=True)
        worker.start()
        proxy = LocalDnsFilteringProxy(
            policy=DomainFilterPolicy(blocked_domains=["blocked.example"]),
            safety_policy=SafetyExceptionPolicy(
                school_portal_domains=["school.example"], rescue_service_domains=["rescue.example"],
            ),
            upstream_ip="127.0.0.1", upstream_port=upstream.server_address[1], bind_port=20000 + os.getpid() % 30000,
            on_resolved_domain=runtime._note_domain_visit,
        )
        try:
            proxy.resolve_dns(dns_query("idle.example"))
            runtime.observe_activity(0, False)
            check(visits(store) == [], "a lookup before any activity was recorded")

            time.sleep(1.05)
            runtime.observe_activity(0, False)
            check(proxy.resolve_dns(dns_query("www.video.example"))[3] & 0x0F == 0, "allowed lookup failed")
            for hostname, qtype in (
                ("cdn.video.example", 1), ("www.video.example", 28), ("text.example", 16), ("missing.example", 1),
                ("blocked.example", 1), ("school.example", 1), ("rescue.example", 1),
                ("printer.local", 1), ("host.mshome.net", 1), ("lop.truong.edu.vn", 1),
            ):
                proxy.resolve_dns(dns_query(hostname, qtype))
            runtime.observe_activity(0, False)
            check(visits(store) == ["video.example", "truong.edu.vn"], f"unexpected domains {visits(store)}")
            print("Only answered, registrable, non-local domains are recorded; school/rescue never: PASS")

            runtime._domain_seen["video.example"] = time.monotonic() - 1
            proxy.resolve_dns(dns_query("www.video.example"))
            runtime.observe_activity(0, False)
            check(visits(store).count("video.example") == 2, "a new window did not count the domain again")
            time.sleep(0.2)
            runtime.observe_activity(0, True)
            proxy.resolve_dns(dns_query("locked.example"))
            runtime.observe_activity(0, True)
            check("locked.example" not in visits(store), "a lookup on a locked workstation was recorded")
            check(agent_runtime.DOMAIN_VISIT_WINDOW_SECONDS == 300, "window must stay five minutes")
            print("One visit per domain and window, none while the workstation is locked: PASS")
        finally:
            proxy.server_close()
            upstream.shutdown()
    return [row["payload"] for row in store.pending_events()]


def verify_block_notices(root: Path) -> None:
    store = LocalStateStore(root / "blocks.sqlite3")
    runtime = agent(store)
    clock = [1000.0]
    runtime._active_until = float("inf")

    def look_up(domain: str, times: int = 1, rule_set_by: str = "Phụ huynh") -> list[str]:
        for _ in range(times):
            runtime._note_dns_block(domain, "reason", rule_set_by)
        told = []
        while not runtime.dns_notices.empty():
            told.append(runtime.dns_notices.get_nowait()["domain"])
        return told

    def reported() -> int:
        return sum(row["payload"]["type"] == "blocked_domain" for row in store.pending_events())

    with patch.object(agent_runtime.time, "monotonic", lambda: clock[0]):
        check(look_up("blocked.example", 76) == ["blocked.example"], "one page opened many notices")
        check(reported() == 1, "one page was reported as many blocks")
        check(look_up("other.example", 5) == ["other.example"] and reported() == 2, "another address was not told")
        for _ in range(5):
            clock[0] += 30
            check(look_up("blocked.example", 3) == [], "background retries kept telling the child")
        check(reported() == 4, "an address that keeps being looked up must be reported once a minute")
        clock[0] += 61
        check(look_up("blocked.example", 9) == ["blocked.example"], "a later visit was not explained")
        before = reported()
        review = agent_runtime.REVIEW_RULE_SET_BY
        check(look_up("new.example", 9, review) == ["new.example"], "a page awaiting approval was not told once")
        check(look_up("second.example", 1, review) == [], "review notices must stay ten seconds apart")
        clock[0] += 11
        check(look_up("second.example", 4, review) == ["second.example"] and reported() == before,
              "a held-back review notice was lost, or a review was reported as a block")
    print("One notice and one report per visit to a blocked page, however often it is looked up: PASS")


def verify_server(root: Path, events: list[dict[str, object]], cipher: DataCipher) -> None:
    engine, sessions = create_store(root / "server.sqlite3")
    try:
        with sessions() as db:
            db.add(Parent(
                id="visit-parent", email_lookup_hash=b"p" * 32, email_ciphertext=b"x", email_nonce=b"n" * 12,
                email_key_id=cipher.key_id, password_hash="synthetic",
            ))
            db.flush()
            name = cipher.encrypt_text("Bé thử", purpose="children.display_name")
            for child_id in ("visit-child", "sibling-child"):
                db.add(Child(
                    id=child_id, parent_id="visit-parent", display_name_ciphertext=name.ciphertext,
                    display_name_nonce=name.nonce, display_name_key_id=name.key_id,
                ))
            db.flush()
            db.add(Device(id="visit-device", child_id="visit-child", fingerprint_minimal={"platform": "synthetic"},
                          device_secret_hash=b"1" * 32))
            db.flush()
            for event in events:
                subject = cipher.encrypt_text(str(event["subject"]), purpose="usage_events.subject")
                db.add(UsageEvent(
                    child_id="visit-child", device_id="visit-device", event_type=event["type"],
                    ts=datetime.fromisoformat(str(event["ts"])), subject_ciphertext=subject.ciphertext,
                    subject_nonce=subject.nonce, subject_key_id=subject.key_id,
                ))
            db.commit()
            report = build_top_domains_report(
                db, "visit-child",
                decode_subject=lambda c, n, k: cipher.decrypt_text(EncryptedValue(c, n, k), purpose="usage_events.subject"),
            )
            check([(row["domain"], row["count"]) for row in report["domains"]] == [("video.example", 2), ("truong.edu.vn", 1)],
                  "agent events did not reach the top-domains report")
            print("Agent events feed the parent's top-domains report: PASS")

            token, _ = issue_child_view_session(db, parent_id="visit-parent", child_id="visit-child")
            request = Request({
                "type": "http", "method": "GET", "scheme": "http", "path": "/child-view/changes", "query_string": b"",
                "server": ("127.0.0.1", 8000), "client": ("127.0.0.1", 50000), "root_path": "",
                "headers": [(b"host", b"127.0.0.1:8000"), (b"cookie", f"{CHILD_VIEW_COOKIE_NAME}={token}".encode())],
            })
            empty = get_child_view_policy_history(request, db).body.decode()
            check("Chưa có thay đổi luật nào" in empty, "empty history is wrong")
            for child_id, locked in (("visit-child", True), ("sibling-child", False)):
                record_change(
                    db, cipher=cipher, request=request, parent_id="visit-parent", action="child.manual_lock",
                    object_type="child", object_id=child_id, before={"locked": not locked},
                    after={"locked": locked, "devices": 1}, created_at=datetime.now(timezone.utc),
                )
            db.commit()
            check(db.query(AuditRecord).count() == 2, "audit setup failed")
            page = get_child_view_policy_history(request, db).body.decode()
            check(page.count('<article class="card change">') == 1, "history is not limited to this child")
            check("<h2>Khoá trò chơi</h2>" in page
                  and '<span class="main">Trò chơi</span><span class="now"><strong>đang khoá</strong>' in page,
                  "the games lock is missing or reversed")
            check("đã mở lại" not in page, "the sibling's unlock is shown to this child")
            check("127.0.0.1" not in page and "visit-parent" not in page, "history exposes identifiers")
            print("Child sees games locks for this profile only, without identifiers: PASS")
    finally:
        engine.dispose()


def main() -> None:
    key = b"v" * 32
    cipher = DataCipher(key, "domain-visit-test")
    values = {
        "OPENGUARD_DATA_KEY_B64": base64.b64encode(key).decode("ascii"),
        "OPENGUARD_DATA_KEY_ID": cipher.key_id,
    }
    previous = {name: os.environ.get(name) for name in values}
    os.environ.update(values)
    try:
        with tempfile.TemporaryDirectory(prefix="ogk-domain-visits-") as temp:
            verify_block_notices(Path(temp))
            verify_server(Path(temp), verify_agent(Path(temp)), cipher)
    finally:
        for name, value in previous.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
    print("Domain visits and child lock history verification: PASS (temporary databases removed)")


if __name__ == "__main__":
    main()
