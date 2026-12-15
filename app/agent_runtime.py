"""Remote policy and device lifecycle owned by the Windows service."""

from __future__ import annotations

import getpass
import ipaddress
import json
import os
import queue
import sqlite3
import ssl
import threading
import time
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPSHandler, HTTPRedirectHandler, ProxyHandler, Request, build_opener
from uuid import UUID

from app.dns_switch import AUTO_UPSTREAM
from app.exit_code import LOCKOUT_SECONDS, ExitGuard, is_valid_hash
from app.application_enforcement import handle_application_decision
from app.application_group_quota import evaluate_group_usage, record_application_group_usage
from app.application_identity import identify_executable
from app.category_filter import (
    RULE_SET_BY, block_reason, category_application_rules, category_policy, effective_domain_policy,
)
from app.clock_guard import ClockRollbackGuard
from app.protection_pause import PAUSE_KEY, pause_seconds_remaining
from app.command_client import _apply_lab_command, run_command_channel
from app.daily_quota import evaluate_daily_quota, record_daily_usage, stored_daily_usage
from app.dns_filter import LOCAL_DOMAINS, LOCAL_DOMAIN_SUFFIXES, REVIEW_RULE_SET_BY, LocalDnsFilteringProxy
from app.heartbeat_client import HEARTBEAT_INTERVAL_SECONDS
from app.local_store import LocalStateStore, data_directory
from app.offline_policy import offline_policy_status
from app.policy_lab_agent import (
    POLL_SECONDS,
    _acknowledge_deletion,
    _fetcher,
    _load_trust,
    _pending_deletion,
    _sync_pending_events,
)
from app.policy_sync import synchronize_policy_once
from app.schemas.applications import ApplicationPolicy, ApplicationRule
from app.schemas.domains import DomainFilterPolicy
from app.schemas.events import is_application_name, registrable_domain
from app.schemas.false_block_reports import FalseBlockReportRequest
from app.schemas.safe_search import SafeSearchPolicy
from app.schemas.safety import SafetyExceptionPolicy
from app.security.tls import pinned_client_context
from app.time_warnings import QuotaWarningTracker
from app.usage_counter import UsageCounter
from app.weekly_schedule import evaluate_weekly_schedule
from app.windows_app_controller import HASHES, enforce_applications, foreground_application


# A page triggers many lookups; one domain counts once per window.
DOMAIN_VISIT_WINDOW_SECONDS = 300
BLOCK_REPEAT_SECONDS = 60
GROUP_NAMES = {"study": "Học tập", "games": "Trò chơi"}
GROUP_SAVE_SECONDS = 60
PARENT = "Phụ huynh"


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class AgentApi:
    def __init__(self, base_url: str, pin: str, ca_file: Path | None) -> None:
        parts = urlsplit(base_url)
        if (
            parts.scheme != "https"
            or not parts.hostname
            or parts.username is not None
            or parts.password is not None
            or parts.path not in {"", "/"}
            or parts.query
            or parts.fragment
        ):
            raise ValueError("An HTTPS origin without credentials or a path is required")
        self.base_url = base_url.rstrip("/")
        self.context = pinned_client_context(pin, ca_file)
        self.opener = build_opener(ProxyHandler({}), _NoRedirect(), HTTPSHandler(context=self.context))

    @property
    def server_key_pin(self) -> str:
        """Public-key pin of the server whose certificate was accepted on this connection."""
        if self.context.server_key_pin is None:
            raise RuntimeError("No verified connection to the server yet")
        return self.context.server_key_pin

    def open(self, request: Request):
        if not request.full_url.startswith(self.base_url + "/"):
            raise ValueError("Request does not target the configured server")
        return self.opener.open(request, timeout=5)

    def post(self, path: str, payload: dict[str, object], token: str | None = None):
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        request = Request(self.base_url + path, json.dumps(payload).encode("utf-8"), headers)
        with self.open(request) as response:
            return {} if response.status == 204 else json.load(response)


class DeviceEnrollment:
    """Persist rotating credentials with DPAPI inside the ACL-protected store."""

    def __init__(self, root: Path) -> None:
        self.path = root / "device-enrollment.dpapi"
        self.trust_file = root / "policy-trust.json"
        self.ca_file = root / "server-ca.pem"

    def read(self) -> dict[str, str]:
        import win32crypt

        _, plaintext = win32crypt.CryptUnprotectData(
            self.path.read_bytes(), None, None, None, 1  # CRYPTPROTECT_UI_FORBIDDEN
        )
        return json.loads(plaintext)

    def write(self, state: dict[str, str]) -> None:
        import win32crypt

        protected = win32crypt.CryptProtectData(
            json.dumps(state).encode(), "OpenGuard Kids", None, None, None,
            5,  # CRYPTPROTECT_LOCAL_MACHINE | CRYPTPROTECT_UI_FORBIDDEN
        )
        with NamedTemporaryFile(dir=self.path.parent, delete=False) as temp:
            temp.write(protected)
            temp.flush()
            os.fsync(temp.fileno())
        temporary_path = Path(temp.name)
        try:
            os.replace(temporary_path, self.path)
        finally:
            temporary_path.unlink(missing_ok=True)

    def api(self, base_url: str, pin: str) -> AgentApi:
        return AgentApi(base_url, pin, self.ca_file if self.ca_file.is_file() else None)


def _dns_upstream_setting(value: str) -> str:
    """Return ``auto`` (follow Windows and filter browsers), ``off`` or a fixed IPv4 resolver."""
    value = value.strip().lower()
    if value in {AUTO_UPSTREAM, "off"}:
        return value
    upstream = ipaddress.IPv4Address(value)
    if upstream.is_loopback or upstream.is_unspecified or upstream.is_multicast or upstream.is_reserved:
        raise ValueError("Specify a reachable IPv4 DNS resolver for the lab")
    return str(upstream)


def pair_device(base_url: str, pin: str, dns_upstream: str | None = None) -> None:
    """Pair from an administrator console after provisioning ProgramData ACLs."""
    import win32com.shell.shell

    if not win32com.shell.shell.IsUserAnAdmin():
        raise PermissionError("Run pairing in an Administrator console in the lab VM")
    enrollment = DeviceEnrollment(data_directory())
    previous = enrollment.read() if enrollment.path.exists() else None
    if previous is not None and not previous.get("removed_by_server"):
        raise RuntimeError("This service already has an enrollment")
    dns_upstream = _dns_upstream_setting(dns_upstream or AUTO_UPSTREAM)
    _load_trust(enrollment.trust_file)
    api = enrollment.api(base_url, pin)
    result = None
    while result is None:
        try:
            code = getpass.getpass("Mã ghép đôi (8 ký tự, không hiện khi nhập): ").strip()
        except (KeyboardInterrupt, EOFError):
            raise SystemExit("Đã dừng khi chưa nhập mã ghép đôi.") from None
        if not (len(code) == 8 and code.isascii() and code.isalnum()):
            print("Cần nhập đúng 8 ký tự chữ hoặc số. Hãy nhập lại.")
            continue
        try:
            result = api.post("/enroll", {
                "code": code,
                "device_fingerprint": {"platform": "windows", "agent_version": "0.1.0-service"},
            })
        except HTTPError as exc:
            with exc:
                message = {
                    400: "Mã ghép đôi sai định dạng.",
                    404: "Máy chủ không tìm thấy mã ghép đôi.",
                    409: "Mã ghép đôi đã được dùng.",
                    410: "Mã ghép đôi đã hết hạn hoặc không còn hiệu lực.",
                }.get(exc.code)
                if message is None:
                    raise SystemExit(f"Máy chủ từ chối ghép đôi (HTTP {exc.code}).") from None
            # A mistyped or old code must not cost the whole installation.
            print(f"{message} Nhập lại, hoặc tạo mã mới trên trang phụ huynh. Nhấn Ctrl+C để dừng.")
    if previous is not None:
        # The parent removed this computer earlier; start again without the old rules and counters.
        LocalStateStore().erase_child_data(previous["child_id"], dedicated_store=True)
    enrollment.write({
        **{key: result[key] for key in (
            "device_id", "child_id", "access_token", "refresh_token", "access_expires_at",
        )},
        "base_url": api.base_url,
        # The installer confirmed this exact certificate. Keep its key, so a renewal does not cut us off.
        "certificate_pin": api.server_key_pin,
        "dns_upstream": dns_upstream,
    })


def set_dns_upstream(dns_upstream: str) -> str:
    """Change the DNS setting of an existing enrollment.

    ``auto`` follows the network and switches Windows DNS while the child uses the
    machine, ``off`` disables the proxy, an IPv4 address only fixes the upstream.
    ``default`` means ``auto`` unless an administrator chose ``off`` before.
    Administrator only; the service reads the value at start, so restart it afterwards.
    """
    import win32com.shell.shell

    if not win32com.shell.shell.IsUserAnAdmin():
        raise PermissionError("Run this in an Administrator console in the lab VM")
    keep_off = dns_upstream.strip().lower() == "default"
    value = AUTO_UPSTREAM if keep_off else _dns_upstream_setting(dns_upstream)
    enrollment = DeviceEnrollment(data_directory())
    if not enrollment.path.exists():
        raise RuntimeError("This service has no enrollment; pair it first")
    state = enrollment.read()
    if keep_off and state.get("dns_upstream") == "off":
        return "off"
    state["dns_upstream"] = value
    enrollment.write(state)
    return value


class AgentRuntime:
    def __init__(
        self,
        store: LocalStateStore,
        enrollment: DeviceEnrollment,
        *,
        tray_present: Callable[[], bool],
        log: Callable[[str], None],
    ) -> None:
        self.store = store
        self.enrollment = enrollment
        self.tray_present = tray_present
        self.log = log
        self.state = enrollment.read()
        self.api = enrollment.api(self.state["base_url"], self.state["certificate_pin"])
        key_id, public_key = _load_trust(enrollment.trust_file)
        self.trusted_keys = {key_id: public_key}
        cached = store.latest_remote_policy()
        if cached is not None and cached["child_id"] != self.state["child_id"]:
            raise ValueError("The local policy belongs to another enrollment")
        self.next_heartbeat = 0.0
        self.stop_event = threading.Event()
        self.command_stop = threading.Event()
        self.command_thread: threading.Thread | None = None
        self.thread = threading.Thread(target=self.run, name="OpenGuardAgentSync", daemon=True)
        self._command_lock = threading.Lock()
        self.device_status = "deleting" if self.state.get("pending_deletion_id") else "starting"
        self.usage = UsageCounter()
        self.clock: ClockRollbackGuard | None = None
        self.last_sample: float | None = None
        self.fractional_usage = 0.0
        self.usage_day = None
        self.quota_used_seconds = 0
        self.dns_server: LocalDnsFilteringProxy | None = None
        self.dns_tcp_server = None
        self.dns_ipv6_servers: list = []
        # Whether Windows uses the filter: "on", "other_account", "unavailable" or None (not expected).
        self.web_filter: str | None = None
        self.dns_threads: list[threading.Thread] = []
        self.dns_notices: queue.Queue[dict[str, str]] = queue.Queue(maxsize=24)
        self.domain_visits: queue.Queue[tuple[str, str]] = queue.Queue(maxsize=500)
        self._domain_lock = threading.Lock()
        self._domain_seen: dict[str, float] = {}
        self._active_until = 0.0
        self._next_review_notice = 0.0
        # Blocked domain -> when it was last looked up, and when it was last reported.
        self._block_seen: dict[str, tuple[float, float]] = {}
        self.app_notices: queue.Queue[dict[str, str]] = queue.Queue(maxsize=24)
        self.app_thread: threading.Thread | None = None
        self.child_account_sid: str | None = None
        self.app_session: tuple[int, str, str] | None = None
        self.app_session_seconds = 0.0
        self._app_rules: tuple[object, ApplicationPolicy, dict[str, str]] | None = None
        self._group_fraction = {"study": 0.0, "games": 0.0}
        # When a group reached its limit on a day; the child then has a minute to save.
        self._group_ended: dict[tuple[str, str], float] = {}
        self._warning_tracker = QuotaWarningTracker()
        self._locked_by: str | None = None
        self._category_blocks: dict[str, str] = {}
        self.strict_search = SafeSearchPolicy()
        # Last synchronized task states; approved entries are cached only after their grant is recorded.
        self.exit_guard = ExitGuard()
        self.reward_task_states: dict[str, str] = {}
        self.reward_task_notes: dict[str, str] = {}

    def start(self) -> None:
        upstream = self.state.get("dns_upstream")
        if upstream and upstream != "off":
            try:
                catalog = Path(__file__).resolve().parents[1] / "catalogs" / "safe_search_policy_strict.json"
                self.strict_search = SafeSearchPolicy.model_validate_json(catalog.read_text(encoding="utf-8"))
                self.dns_server = LocalDnsFilteringProxy(
                    policy=DomainFilterPolicy(), upstream_ip=None if upstream == AUTO_UPSTREAM else upstream,
                    policy_provider=self._dns_policies, on_blocked_domain=self._note_dns_block,
                    on_resolved_domain=self._note_domain_visit,
                )
                self.dns_tcp_server = self.dns_server.tcp_listener()
            except (OSError, ValueError) as exc:
                if self.dns_server is not None:
                    self.dns_server.server_close()
                    self.dns_server = None
                self.web_filter = "unavailable"
                self.log(f"Local DNS proxy could not start ({type(exc).__name__})")
            else:
                try:
                    self.dns_ipv6_servers = self.dns_server.ipv6_listeners()
                except OSError as exc:
                    # Windows without IPv6 has no IPv6 resolver to replace either.
                    self.log(f"Local IPv6 DNS listener could not start ({type(exc).__name__})")
                listeners = [("UDP", self.dns_server), ("TCP", self.dns_tcp_server)]
                listeners += zip(("UDP6", "TCP6"), self.dns_ipv6_servers)
                for protocol, listener in listeners:
                    worker = threading.Thread(
                        target=listener.serve_forever, kwargs={"poll_interval": 0.25},
                        name=f"OpenGuardDnsProxy{protocol}", daemon=True,
                    )
                    worker.start()
                    self.dns_threads.append(worker)
        account_file = self.enrollment.path.parent / "child-account.sid"
        if account_file.is_file():
            self.child_account_sid = account_file.read_text(encoding="ascii").strip()
            self.app_thread = threading.Thread(
                target=self._run_app_controller, args=(self.child_account_sid,),
                name="OpenGuardAppController", daemon=True,
            )
            self.app_thread.start()
        self.thread.start()

    def _run_app_controller(self, child_sid: str) -> None:
        while not self.stop_event.wait(2):
            if not self.tray_present() or self.device_status not in {"starting", "paired"}:
                continue
            try:
                self._scan_apps(child_sid)
            except (OSError, ValueError, RuntimeError) as exc:
                self.log(f"Application controller scan deferred ({type(exc).__name__})")

    def _application_rules(self, policy_id: object, payload: dict) -> tuple[ApplicationPolicy, dict[str, str]]:
        """Join the parent's rules with the default category rules; parsed once per policy."""
        cached = self._app_rules
        if cached is not None and cached[0] == policy_id:
            return cached[1], cached[2]
        policy = ApplicationPolicy.model_validate(payload.get("application_policy", {}))
        extra, categories = category_application_rules(payload, policy.rules)
        if extra:
            policy = policy.model_copy(update={"rules": [*policy.rules, *extra]})
        self._app_rules = (policy_id, policy, categories)
        return policy, categories

    def _application_block(
        self, rule: ApplicationRule, policy: ApplicationPolicy, categories: dict[str, str],
        payload: dict, now: datetime, time_reason: str | None,
    ) -> tuple[str, str] | None:
        """Return the reason and author of a block that applies to this rule now."""
        category = categories.get(rule.app_id)
        if category is not None:
            selected = category_policy(payload)
            reason = block_reason(category, payload, selected.access(category), time_reason) if selected else None
            if reason is not None:
                return reason, RULE_SET_BY
        elif rule.action == "block":
            return "Ứng dụng này nằm trong danh sách bị chặn.", PARENT
        elif rule.group_id == "games" and time_reason is not None:
            return time_reason, PARENT
        if rule.group_id is not None and self._group_closed(policy, rule.group_id, now):
            return f"Đã hết thời gian của nhóm {GROUP_NAMES[rule.group_id]} hôm nay.", PARENT
        return None

    def _group_closed(self, policy: ApplicationPolicy, group_id: str, now: datetime) -> bool:
        """True once the group's daily limit and its one minute for saving have passed."""
        limit = policy.study_limit_minutes if group_id == "study" else policy.games_limit_minutes
        if limit is None:
            return False
        day = now.astimezone().date().isoformat()
        row = self.store.application_group_usage(day, group_id)
        usage = evaluate_group_usage(
            policy, group_id=group_id, used_seconds=int(row["used_seconds"]) if row else 0,
            extra_seconds=self.store.reward_seconds(child_id=self.state["child_id"], local_day=day),
        )
        if not usage["limit_reached"]:
            self._group_ended.pop((day, group_id), None)
            return False
        if usage["limit_seconds"] == 0:
            return True
        current = time.monotonic()
        ended = self._group_ended.setdefault((day, group_id), current)
        return current - ended >= GROUP_SAVE_SECONDS

    def _scan_apps(self, child_sid: str) -> None:
        now = datetime.now(timezone.utc)
        if self.clock is not None:
            now = max(now, self.clock.effective_wall_time)
        snapshot = offline_policy_status(self.store, remote_only=True, now=now)
        policy = snapshot["policy"]
        if not snapshot["enforcement_enabled"] or policy is None:
            return
        payload = snapshot["effective_policy"]
        rules, categories = self._application_rules(policy["policy_id"], payload)
        time_reason = self._app_time_limit_reason(payload, now)
        active = rules.model_copy(update={"rules": [
            rule.model_copy(update={
                "action": "block" if self._application_block(
                    rule, rules, categories, payload, now, time_reason,
                ) else "allow",
            })
            for rule in rules.rules
        ]})
        by_id = {rule.app_id: rule for rule in rules.rules}
        reported: set[str] = set()

        def block(identity, pid, terminate):
            with self._command_lock:
                current = datetime.now(timezone.utc)
                if self.clock is not None:
                    current = max(current, self.clock.effective_wall_time)
                effective = offline_policy_status(self.store, remote_only=True, now=current)
                cached = effective["policy"]
                if (
                    not self.tray_present() or self.stop_event.is_set()
                    or self.device_status not in {"starting", "paired"}
                    or not effective["enforcement_enabled"]
                    or cached is None or cached["revision"] != policy["revision"]
                ):
                    return
                # The parent may have granted time or unlocked since the scan began.
                decision = self._application_block(
                    by_id[identity["app_id"]], rules, categories, effective["effective_policy"], current,
                    self._app_time_limit_reason(effective["effective_policy"], current),
                )
                if decision is None:
                    return
                if identity["process_name"] in reported:
                    terminate(pid)  # Another process of an application already explained in this scan.
                    return
                reported.add(identity["process_name"])
                handle_application_decision(
                    identity, process_id=pid, terminate_process=terminate,
                    show_notice=lambda _title, message: self._app_notice(identity["process_name"], message),
                    store=self.store, device_id=self.state["device_id"],
                    child_id=self.state["child_id"], policy_id=policy["policy_id"],
                    rule_reason=decision[0], rule_set_by=decision[1],
                )

        enforce_applications(active, child_sid=child_sid, handle_block=block)

    def _app_notice(self, title: str, message: str, *, kind: str = "closed") -> None:
        try:
            self.app_notices.put_nowait({"title": title, "message": message, "kind": kind})
        except queue.Full:
            pass

    def _time_limit(self, payload: dict, now: datetime) -> tuple[str, str] | None:
        """Return the active time limit as an event subject and an explanation."""
        if self.store.parent_locked(self.state["child_id"]):
            return "parent_lock", "Bố mẹ đã khoá trò chơi. Ứng dụng học tập vẫn dùng được."
        if self._pause_remaining(payload, now):
            return None
        local_time = now.astimezone()
        if "weekly_schedule" in payload and evaluate_weekly_schedule(
            payload["weekly_schedule"], local_time=local_time,
        )["locked"]:
            return "weekly_schedule", "Đã ngoài khung giờ được phép dùng trò chơi."
        if "daily_quota" in payload:
            day = local_time.date()
            usage = stored_daily_usage(self.store, day)
            if usage is not None and evaluate_daily_quota(
                payload["daily_quota"], local_day=day, used_seconds=usage["used_seconds"],
                reward_seconds=self.store.reward_seconds(child_id=self.state["child_id"], local_day=day.isoformat()),
            )["locked"]:
                return "daily_quota", "Đã hết hạn mức hôm nay và thời gian lưu bài."
        return None

    def _pause_remaining(self, payload: dict, now: datetime) -> int:
        # If the wall clock falls behind the persisted guard, restore protection
        # immediately. A clock rollback must not stretch a permissive window.
        if (now - datetime.now(timezone.utc)).total_seconds() > 2:
            return 0
        return pause_seconds_remaining(payload.get(PAUSE_KEY), now)

    def _app_time_limit_reason(self, payload: dict, now: datetime) -> str | None:
        limit = self._time_limit(payload, now)
        return None if limit is None else limit[1]

    def _dns_policies(self) -> tuple[DomainFilterPolicy, SafetyExceptionPolicy, SafeSearchPolicy]:
        if not self.tray_present() or self.stop_event.is_set() or self.device_status not in {"starting", "paired"}:
            return DomainFilterPolicy(), SafetyExceptionPolicy(), SafeSearchPolicy()
        now = datetime.now(timezone.utc)
        if self.clock is not None:
            now = max(now, self.clock.effective_wall_time)
        snapshot = offline_policy_status(self.store, remote_only=True, now=now)
        payload = snapshot["effective_policy"]
        time_reason = self._app_time_limit_reason(payload, now) if "category_filter" in payload else None
        domains, self._category_blocks = effective_domain_policy(
            payload, time_reason, control_host=urlsplit(self.state["base_url"]).hostname,
        )
        return (
            domains,
            SafetyExceptionPolicy.model_validate(payload["safety_exception_policy"]),
            self.strict_search if snapshot["enforcement_enabled"] else SafeSearchPolicy(),
        )

    def _note_dns_block(self, matched_domain: str, reason: str, rule_set_by: str) -> None:
        domain = registrable_domain(matched_domain)
        if domain is None:
            return
        category_reason = self._category_blocks.get(matched_domain)
        if category_reason is not None:
            reason, rule_set_by = category_reason, RULE_SET_BY
        needs_review = rule_set_by == REVIEW_RULE_SET_BY
        with self._command_lock:
            if self.device_status not in {"starting", "paired"} or self.stop_event.is_set() or not self.tray_present():
                return
            # Opening one page looks the address up dozens of times, and browsers retry by themselves.
            # The child is told again only after the address was quiet for a while; the report
            # counts an address that keeps being looked up once per window.
            now = time.monotonic()
            with self._domain_lock:
                seen, reported = self._block_seen.get(domain, (float("-inf"), float("-inf")))
                tell = now - seen >= BLOCK_REPEAT_SECONDS
                report = not needs_review and now - reported >= BLOCK_REPEAT_SECONDS
                if needs_review and tell:
                    # Do not log every background DNS miss or create automatic requests.
                    if now > self._active_until or now < self._next_review_notice:
                        return
                    self._next_review_notice = now + 10
                self._block_seen = {
                    name: times for name, times in self._block_seen.items()
                    if now - max(times) < BLOCK_REPEAT_SECONDS
                }
                self._block_seen[domain] = (now, now if report else reported)
            if tell:
                try:
                    self.dns_notices.put_nowait({"domain": domain, "reason": reason, "rule_set_by": rule_set_by})
                except queue.Full:
                    pass
            if not report:
                return
            policy = self.store.latest_remote_policy()
            self.store.enqueue_event({
                "ts": datetime.now(timezone.utc).isoformat(),
                "device_id": self.state["device_id"],
                "child_id": self.state["child_id"],
                "type": "blocked_domain",
                "subject": domain,
                "duration_sec": None,
                "policy_id": policy["policy_id"] if policy else None,
            })

    def _note_domain_visit(self, hostname: str) -> None:
        """Remember one registrable domain while the child is using the computer.

        Runs on DNS worker threads, so it only touches memory; ``observe_activity``
        writes the events.
        """
        domain = registrable_domain(hostname)
        if domain is None or domain in LOCAL_DOMAINS or domain.rsplit(".", 1)[-1] in LOCAL_DOMAIN_SUFFIXES:
            return
        now = time.monotonic()
        with self._domain_lock:
            if now > self._active_until or now < self._domain_seen.get(domain, 0.0):
                return
            try:
                self.domain_visits.put_nowait((datetime.now(timezone.utc).isoformat(), domain))
            except queue.Full:
                return
            self._domain_seen = {name: until for name, until in self._domain_seen.items() if until > now}
            self._domain_seen[domain] = now + DOMAIN_VISIT_WINDOW_SECONDS

    def _save_domain_visits(self, policy_id: str) -> None:
        while True:
            try:
                visited_at, domain = self.domain_visits.get_nowait()
            except queue.Empty:
                return
            self.store.enqueue_event({
                "ts": visited_at,
                "device_id": self.state["device_id"],
                "child_id": self.state["child_id"],
                "type": "domain_query",
                "subject": domain,
                "duration_sec": None,
                "policy_id": policy_id,
            })

    def _app_event(self, event_type: str, name: str, policy_id: str | None, duration: int | None) -> None:
        self.store.enqueue_event({
            "ts": datetime.now(timezone.utc).isoformat(),
            "device_id": self.state["device_id"],
            "child_id": self.state["child_id"],
            "type": event_type,
            "subject": name,
            "duration_sec": duration,
            "policy_id": policy_id,
        })

    def _finish_app_session(self) -> None:
        if self.app_session is not None:
            _, name, policy_id = self.app_session
            self._app_event("app_stop", name, policy_id, int(self.app_session_seconds))
            self.app_session = None
            self.app_session_seconds = 0.0

    def _observe_app(self, pid: int | None, policy_id: str, payload: dict, elapsed: float, day: date) -> None:
        executable = name = None
        if pid is not None and self.child_account_sid:
            executable = foreground_application(pid, self.child_account_sid)
        if executable is not None and is_application_name(executable.name.casefold()):
            name = executable.name.casefold()
        next_session = (pid, name, policy_id) if name is not None else None
        if self.app_session != next_session:
            self._finish_app_session()
            if next_session is not None:
                self._app_event("app_start", name, policy_id, None)
                self.app_session = next_session
        elif next_session is not None:
            self.app_session_seconds += elapsed
            self._count_group(executable, policy_id, payload, elapsed, day)

    def _count_group(self, executable: Path, policy_id: str, payload: dict, elapsed: float, day: date) -> None:
        """Add foreground time to the daily budget of the application's group."""
        policy, _ = self._application_rules(policy_id, payload)
        try:
            # The controller thread reads the file; until then only name rules can match.
            digest = HASHES.known(executable) or "unread"
        except OSError:
            return
        identity = identify_executable(executable, policy, digest=digest)
        rule = next((item for item in policy.rules if item.app_id == identity["app_id"]), None)
        if rule is None or rule.group_id is None:
            return
        self._group_fraction[rule.group_id] += elapsed
        seconds = int(self._group_fraction[rule.group_id])
        if seconds == 0:
            return
        self._group_fraction[rule.group_id] -= seconds
        extra = self.store.reward_seconds(child_id=self.state["child_id"], local_day=day.isoformat())
        usage = record_application_group_usage(
            self.store, policy, app_id=rule.app_id, local_day=day, additional_seconds=seconds, extra_seconds=extra,
        )
        remaining = usage.get("remaining_seconds")
        if remaining is None:
            return
        group = GROUP_NAMES[rule.group_id]
        for minutes in (5, 1):
            if remaining <= minutes * 60 < remaining + seconds:
                self._app_notice(f"Nhóm {group}", f"Còn {minutes} phút của nhóm {group} hôm nay.",
                                 kind="time")
        if remaining == 0 and (day.isoformat(), rule.group_id) not in self._group_ended:
            self._group_ended[(day.isoformat(), rule.group_id)] = time.monotonic()
            self._app_notice(
                f"Nhóm {group}",
                f"Đã hết thời gian của nhóm {group} hôm nay. Con có {GROUP_SAVE_SECONDS} giây để lưu bài.",
                kind="time",
            )

    def _note_time_events(self, status: dict[str, object], policy: dict, now: datetime) -> None:
        """Record quota warnings and the moment a time limit starts, once each."""
        policy_id = policy["policy"]["policy_id"]
        remaining = None if status.get("pause_remaining_seconds") else status["remaining_seconds"]
        if self._warning_tracker.update(remaining, policy_revision=policy["policy"]["revision"]) and remaining:
            self._app_event("quota_warning", "daily_quota", policy_id, remaining)
        limit = self._time_limit(policy["effective_policy"], now)
        locked_by = None if limit is None else limit[0]
        if locked_by != self._locked_by:
            self._locked_by = locked_by
            if locked_by is not None:
                self._app_event("locked", locked_by, policy_id, None)

    def observe_activity(
        self, idle_seconds: float, locked: bool, foreground_pid: int | None = None,
    ) -> dict[str, object]:
        with self._command_lock:
            status: dict[str, object] = {
                "device_status": self.device_status,
                "enforcement_enabled": False,
                "remaining_seconds": None,
                "dns_proxy_listening": self.dns_server is not None,
                "web_filter": self.web_filter,
            }
            if self.stop_event.is_set() or self.device_status not in {"starting", "paired"}:
                self.last_sample = None
                if self.device_status == "policy_unavailable":
                    self._finish_app_session()
                return status
            now = time.monotonic()
            wall_now = datetime.now().astimezone()
            if self.clock is None:
                self.clock = ClockRollbackGuard(self.store, wall_now=wall_now, monotonic_now=now)
            self.clock.observe(wall_now=wall_now, monotonic_now=now)
            effective_local_time = self.clock.effective_wall_time.astimezone()
            policy = offline_policy_status(
                self.store, remote_only=True, now=self.clock.effective_wall_time,
            )
            if not policy["enforcement_enabled"]:
                self.last_sample = None
                self.quota_used_seconds = 0
                self._finish_app_session()
                return status
            day = effective_local_time.date()
            if self.usage_day != day:
                self.usage_day = day
                self.fractional_usage = 0.0
                self.last_sample = None
                self._finish_app_session()
            if self.last_sample is None or now - self.last_sample > 4:
                self.usage = UsageCounter()
                self._finish_app_session()
            self.last_sample = now
            sample = self.usage.sample(monotonic_now=now, workstation_locked=locked, idle_seconds=idle_seconds)
            with self._domain_lock:
                self._active_until = now + 4 if sample["counting"] else 0.0
            self._save_domain_visits(policy["policy"]["policy_id"])
            self._observe_app(
                foreground_pid if sample["counting"] else None,
                policy["policy"]["policy_id"], policy["effective_policy"], sample["counted_delta_seconds"], day,
            )
            payload = policy["effective_policy"]
            paused_seconds = self._pause_remaining(payload, self.clock.effective_wall_time)
            status["pause_remaining_seconds"] = paused_seconds
            if "daily_quota" in payload:
                self.fractional_usage += sample["counted_delta_seconds"]
                elapsed = int(self.fractional_usage)
                quota = record_daily_usage(
                    self.store, payload["daily_quota"], local_day=day, additional_seconds=elapsed,
                    child_id=self.state["child_id"],
                )
                self.fractional_usage -= elapsed
                self.quota_used_seconds = quota["used_seconds"]
                status.update(
                    remaining_seconds=max(0, quota["limit_seconds"] - quota["used_seconds"]),
                    limit_seconds=quota["limit_seconds"],
                    quota_warnings_enabled=not paused_seconds,
                    grace_seconds=0 if paused_seconds else quota["grace_seconds"],
                    quota_lock_due=quota["locked"] and not paused_seconds,
                )
                if payload.get("lock_windows_on_quota") is True and self.child_account_sid:
                    status["windows_quota_lock_sid"] = self.child_account_sid
            else:
                self.quota_used_seconds = 0
            if "weekly_schedule" in payload:
                schedule = evaluate_weekly_schedule(
                    payload["weekly_schedule"], local_time=effective_local_time,
                )
                status["schedule_lock_due"] = schedule["locked"] and not paused_seconds
            status["parent_lock"] = self.store.parent_locked(self.state["child_id"])
            self._note_time_events(status, policy, self.clock.effective_wall_time)
            try:
                status["blocked_domain_notice"] = self.dns_notices.get_nowait()
            except queue.Empty:
                pass
            try:
                status["blocked_application_notice"] = self.app_notices.get_nowait()
            except queue.Empty:
                pass
            return status

    def tray_request(self, payload: dict[str, object]) -> dict[str, object]:
        """Limit IPC to the child's existing request and response operations."""
        action = payload.get("action")
        if action == "exit" and set(payload) == {"action", "code"}:
            # Works offline and in every device state: the hash is cached locally.
            result = self.exit_guard.check(
                self.store.exit_code_hash(self.state["child_id"]), payload["code"],
            )
            if result.get("reason") == "wrong_code" or result.get("retry_after") == LOCKOUT_SECONDS:
                self.log("A wrong parent exit code was entered in the tray.")
            return result
        request_states = {"starting", "paired", "policy_unavailable"}
        if self.device_status not in request_states or not self.tray_present() or self.stop_event.is_set():
            raise RuntimeError("The paired device is unavailable")
        token = self.state["access_token"]
        note = payload.get("note", "")
        if not isinstance(note, str) or len(note) > 200:
            raise ValueError("The note is invalid")
        note = note.strip()
        if action == "extra_time" and {"action"} <= set(payload) <= {"action", "note"}:
            with self._command_lock:
                if self.device_status not in request_states:
                    raise RuntimeError("The paired device is unavailable")
                asked_at = datetime.now(timezone.utc).isoformat()
                event_id = self.store.enqueue_event({
                    "ts": asked_at,
                    "device_id": self.state["device_id"],
                    "child_id": self.state["child_id"],
                    "type": "unlock_request",
                    "subject": "extra_time",
                    "duration_sec": 900,
                    "policy_id": None,
                })
                if note:  # The event keeps its seven fields; the words follow separately.
                    self.store.save_request_note(event_id, asked_at, note)
            return {"queued": True}
        if action == "false_block" and {"action", "domain"} <= set(payload) <= {"action", "domain", "note"}:
            report = FalseBlockReportRequest.model_validate({"domain": payload["domain"], "note": note})
            return self.api.post("/reports/false-block", report.model_dump(exclude_defaults=True), token)
        if action == "opinions" and set(payload) == {"action"}:
            with self.api.open(Request(self.api.base_url + "/device/opinions", headers={
                "Authorization": f"Bearer {token}", "Accept": "application/json",
            })) as response:
                return json.load(response)
        if action == "send_opinion" and set(payload) == {"action", "topic", "text"}:
            topic, text = payload["topic"], payload["text"]
            if topic not in ("time", "content", "rule", "other") or not isinstance(text, str) or not 1 <= len(text) <= 300:
                raise ValueError("The opinion is invalid")
            return self.api.post("/device/opinions", {"topic": topic, "text": text}, token)
        if action == "responses" and set(payload) == {"action"}:
            with self.api.open(Request(self.api.base_url + "/requests/responses", headers={
                "Authorization": f"Bearer {token}", "Accept": "application/json",
            })) as response:
                return json.load(response)
        if action == "child_report" and set(payload) == {"action"}:
            with self.api.open(Request(self.api.base_url + "/device/child-report", headers={
                "Authorization": f"Bearer {token}", "Accept": "application/json",
            })) as response:
                return json.load(response)
        if action == "reward_tasks" and set(payload) == {"action"}:
            return {"tasks": [
                {key: row.get(key) for key in ("id", "title", "status", "reward_minutes")}
                for row in self._device_reward_tasks(token)
            ]}
        if action == "reward_task_status" and set(payload) == {"action", "task_id"}:
            # Answered from the last sync; no extra server request per tray poll.
            task_id = str(UUID(str(payload["task_id"])))
            return {"task_id": task_id, "status": self.reward_task_states.get(task_id),
                    "note": self.reward_task_notes.get(task_id, "")}
        if action == "submit_reward_task" and {"action", "task_id"} <= set(payload) <= {"action", "task_id", "note"}:
            task_id = str(UUID(str(payload["task_id"])))
            return self.api.post(f"/device/reward-tasks/{task_id}/submit", {"note": note} if note else {}, token)
        if action == "ack" and set(payload) == {"action", "decision_id"}:
            decision_id = str(UUID(str(payload["decision_id"])))
            return self.api.post(f"/requests/responses/{decision_id}/ack", {}, token)
        raise ValueError("Unsupported tray operation")

    def _device_reward_tasks(self, token: str) -> list[dict[str, object]]:
        with self.api.open(Request(self.api.base_url + "/device/reward-tasks", headers={
            "Authorization": f"Bearer {token}", "Accept": "application/json",
        })) as response:
            rows = json.load(response)
        if not isinstance(rows, list) or not all(
            isinstance(row, dict) and row.get("child_id") == self.state["child_id"] for row in rows
        ):
            raise ValueError("Reward-task response is invalid or out of scope")
        return rows

    def _sync_exit_code(self, token: str) -> None:
        try:
            with self.api.open(Request(self.api.base_url + "/device/exit-code", headers={
                "Authorization": f"Bearer {token}", "Accept": "application/json",
            })) as response:
                row = json.load(response)
        except HTTPError as exc:
            if exc.code == 404:  # An older server has no exit codes.
                exc.close()
                return
            raise
        if not isinstance(row, dict) or row.get("child_id") != self.state["child_id"] or "code_hash" not in row:
            raise ValueError("Exit-code response is invalid or out of scope")
        code_hash = row["code_hash"]
        if code_hash is not None and not is_valid_hash(code_hash):
            raise ValueError("Exit-code hash is malformed")
        if self.store.save_exit_code(self.state["child_id"], code_hash):
            self.log("Parent exit code updated." if code_hash else "Parent exit code removed.")

    def _sync_reward_tasks(self, token: str) -> None:
        """Credit each parent-approved task once to the local day it is first seen."""
        local_day = datetime.now().astimezone().date().isoformat()
        rows = self._device_reward_tasks(token)
        states: dict[str, str] = {}
        for row in rows:
            if isinstance(row.get("id"), str) and row.get("status") in {"assigned", "submitted", "rejected"}:
                states[row["id"]] = row["status"]
        for row in rows:
            if row.get("status") != "approved":
                continue
            task_id, minutes = row.get("id"), row.get("reward_minutes")
            if not isinstance(task_id, str) or isinstance(minutes, bool) or not isinstance(minutes, int):
                raise ValueError("Approved reward task is malformed")
            with self._command_lock:
                applied = self.store.apply_reward_grant(
                    task_id=task_id, child_id=self.state["child_id"], local_day=local_day,
                    reward_minutes=minutes, reuse_recorded_day=True,
                )
                if applied:
                    cached = self.store.latest_remote_policy()
                    self._app_event(
                        "override_granted", "reward_task", cached["policy_id"] if cached else None, minutes * 60,
                    )
            if applied:
                self.log(f"Applied one-time task reward: {minutes} minutes")
            states[task_id] = "approved"
        self.reward_task_notes = {
            row["id"]: row["parent_note"][:200] for row in rows
            if isinstance(row.get("id"), str) and isinstance(row.get("parent_note"), str)
        }
        self.reward_task_states = states

    def _sync_request_notes(self, token: str) -> None:
        """Send the child's optional words after their extra-time request was delivered."""
        for row in self.store.sendable_notes():
            try:
                self.api.post("/device/extra-time-notes", {"ts": row["event_ts"], "note": row["note"]}, token)
            except HTTPError as exc:
                if exc.code not in {404, 409, 422}:
                    raise
                exc.close()  # The request is gone or the server is older; the request itself still stands.
            self.store.remove_request_note(row["event_id"])

    def close(self) -> None:
        self.stop_event.set()
        self.command_stop.set()
        with self._command_lock:
            if self.device_status in {"starting", "paired"}:
                try:
                    self._finish_app_session()
                except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
                    self.log(f"Application session could not be saved ({type(exc).__name__})")
        for listener in (self.dns_server, self.dns_tcp_server, *self.dns_ipv6_servers):
            if listener is not None:
                listener.shutdown()
                listener.server_close()
        for worker in self.dns_threads:
            worker.join()
        if self.app_thread is not None:
            self.app_thread.join()
        self.thread.join()

    def _stop_commands(self) -> None:
        with self._command_lock:
            self.command_stop.set()
        if self.command_thread is not None:
            self.command_thread.join()
            self.command_thread = None

    def _apply_command(self, command: dict[str, object]) -> tuple[str, str]:
        if command.get("command_type") in {"lock", "unlock"}:
            return self._apply_parent_lock(command)
        with self._command_lock:
            if (
                self.command_stop.is_set() or self.stop_event.is_set() or not self.tray_present()
                or self.device_status != "paired"
            ):
                return "failed", "The visible tray is unavailable"
            now = datetime.now(timezone.utc)
            if self.clock is not None:
                now = max(now, self.clock.effective_wall_time)
            policy = offline_policy_status(self.store, remote_only=True, now=now)
            if not {"daily_quota", "application_policy", "category_filter"} & policy["effective_policy"].keys():
                return "failed", "There is no active daily quota"
            scope = {"child_id": self.state["child_id"], "local_day": now.astimezone().date().isoformat()}
            before = self.store.reward_seconds(**scope)
            result = _apply_lab_command(command, store=self.store, **scope)
            granted = self.store.reward_seconds(**scope) - before
            if granted > 0:
                self._app_event("override_granted", "extra_time", policy["policy"]["policy_id"], granted)
            return result

    def _apply_parent_lock(self, command: dict[str, object]) -> tuple[str, str]:
        """Record "Khoá ngay"/"Mở khoá"; enforcement reads it on the next app scan."""
        command_id = command.get("command_id")
        issued_raw = command.get("issued_at")
        if not isinstance(command_id, str) or not command_id or command.get("payload") != {}:
            return "failed", "malformed command"
        try:
            issued_at = datetime.fromisoformat(str(issued_raw).replace("Z", "+00:00"))
        except ValueError:
            return "failed", "malformed issued_at"
        if issued_at.tzinfo is None:
            return "failed", "issued_at must include a timezone"
        with self._command_lock:
            if self.command_stop.is_set() or self.stop_event.is_set() or self.device_status != "paired":
                return "failed", "The device is not paired"
            locked = command["command_type"] == "lock"
            changed = self.store.apply_parent_lock(
                child_id=self.state["child_id"], locked=locked, issued_at=issued_at, command_id=command_id,
            )
        if not changed:
            return "applied", "A newer parent lock choice is already recorded"
        self.log("Parent locked games on this device." if locked else "Parent released the games lock.")
        return "applied", "games locked by parent" if locked else "games lock released by parent"

    def _start_commands(self, token: str) -> None:
        self.command_stop = threading.Event()
        self.command_thread = threading.Thread(
            target=run_command_channel,
            kwargs={
                "base_url": self.api.base_url,
                "token": token,
                "child_id": self.state["child_id"],
                "store": self.store,
                "stop_event": self.command_stop,
                "tls_context": self.api.context,
                "apply_command": self._apply_command,
                "log": self.log,
            },
            name="OpenGuardAgentCommands",
            daemon=True,
        )
        self.command_thread.start()

    def _refresh(self) -> None:
        self._stop_commands()
        try:
            result = self.api.post("/device/refresh", {"refresh_token": self.state["refresh_token"]})
        except HTTPError as exc:
            if exc.code == 401 and not self.state.get("removed_by_server"):
                # Only a new pairing code can reconnect this computer now.
                self.state["removed_by_server"] = True
                self.enrollment.write(self.state)
                self.log("The server no longer accepts this device; it can be paired again.")
            raise
        if result["device_id"] != self.state["device_id"]:
            raise ValueError("Refresh response is for another device")
        # Keep the rotated token in memory even if disk persistence must be retried.
        self.state.update({key: result[key] for key in (
            "access_token", "refresh_token", "access_expires_at",
        )})

    def sync_once(self) -> None:
        base_url = self.api.base_url
        token = self.state["access_token"]
        child_id = self.state["child_id"]
        deletion_id = self.state.get("pending_deletion_id")
        deletion = None if deletion_id else _pending_deletion(base_url, token, open_api=self.api.open)
        if deletion is not None:
            if deletion["child_id"] != child_id:
                raise ValueError("Deletion ticket is for another child")
            deletion_id = deletion["deletion_id"]
        if deletion_id:
            self.device_status = "deleting"
            self._stop_commands()
            self.state["pending_deletion_id"] = deletion_id
            self.enrollment.write(self.state)
            try:
                with self._command_lock:
                    self.store.erase_child_data(child_id, dedicated_store=True)
            except sqlite3.OperationalError as exc:
                self.log(f"Local data deletion deferred ({type(exc).__name__})")
                return
            _acknowledge_deletion(base_url, token, deletion_id, open_api=self.api.open)
            self.enrollment.path.unlink(missing_ok=True)
            self.device_status = "deleted"
            self.stop_event.set()
            return

        expires = datetime.fromisoformat(self.state["access_expires_at"])
        if expires <= datetime.now(timezone.utc) + timedelta(minutes=2):
            self._refresh()
        if self.command_thread is None:
            self.enrollment.write(self.state)
        token = self.state["access_token"]
        now = time.monotonic()
        if now >= self.next_heartbeat:
            wall = datetime.now(timezone.utc)
            if self.clock is not None:
                wall = max(wall, self.clock.effective_wall_time)
            snapshot = offline_policy_status(self.store, remote_only=True, now=wall)
            cached = snapshot["policy"]
            ready = (
                self.device_status in {"starting", "paired"}
                and self.tray_present()
                and snapshot["enforcement_enabled"]
            )
            quota_used_seconds = 0
            if cached is not None and "daily_quota" in cached["payload"]:
                usage = stored_daily_usage(self.store, wall.astimezone().date())
                if usage is not None:
                    quota_used_seconds = usage["used_seconds"]
            web_filter = self.web_filter if ready else None
            self.api.post("/heartbeat", {
                "agent_status": "running" if ready else "degraded",
                "quota_used_seconds": quota_used_seconds,
                "policy_version": int(cached["revision"]) if cached else 0,
                **({"web_filter": web_filter} if web_filter else {}),
            }, token)
            self.next_heartbeat = now + HEARTBEAT_INTERVAL_SECONDS
        try:
            synchronize_policy_once(
                _fetcher(base_url, token, open_api=self.api.open),
                expected_device_id=self.state["device_id"],
                expected_child_id=child_id,
                trusted_public_keys=self.trusted_keys,
                store=self.store,
            )
        except HTTPError as exc:
            if exc.code != 404:
                raise
            with exc:
                detail = json.load(exc)
            if detail not in ({"detail": "no_policy"}, {"detail": "no_valid_policy"}):
                raise
            self.device_status = "policy_unavailable"
            self.store.mark_server_connectivity("online")
        else:
            self.device_status = "paired"
        if self.command_thread is None and not self.stop_event.is_set():
            self._start_commands(token)
        _sync_pending_events(base_url, token, self.store, open_api=self.api.open)
        self._sync_request_notes(token)
        self._sync_reward_tasks(token)
        self._sync_exit_code(token)

    def run(self) -> None:
        try:
            while not self.stop_event.is_set():
                if not self.tray_present():
                    self._stop_commands()
                    self.stop_event.wait(1)
                    continue
                try:
                    self.sync_once()
                except HTTPError as exc:
                    self.store.mark_server_connectivity("unknown")
                    if exc.code == 401 and self.device_status != "deleting":
                        # A revoked device may still use its old access token for a wipe.
                        self.device_status = "credentials_rejected"
                        self._stop_commands()
                        try:
                            if datetime.fromisoformat(self.state["access_expires_at"]) > datetime.now(timezone.utc):
                                self._refresh()
                                self.enrollment.write(self.state)
                        except (OSError, ValueError, KeyError):
                            pass
                    self.log(f"Agent synchronization deferred (HTTP {exc.code})")
                except (OSError, ValueError, RuntimeError, KeyError) as exc:
                    # urllib wraps TLS errors in URLError (an OSError).
                    reason = getattr(exc, "reason", exc)
                    connectivity = "offline" if isinstance(exc, OSError) and not isinstance(reason, ssl.SSLError) else "unknown"
                    self.store.mark_server_connectivity(connectivity)
                    self.log(f"Agent synchronization deferred ({type(reason).__name__})")
                self.stop_event.wait(POLL_SECONDS)
        finally:
            self._stop_commands()
