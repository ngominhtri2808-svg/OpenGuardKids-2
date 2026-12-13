"""Verify per-IP rate limiting and bounded pagination with synthetic data."""

from __future__ import annotations

import asyncio
import sys
import tempfile
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import select

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.database import create_store  # noqa: E402
from app.models import Parent  # noqa: E402
from app.pagination import PaginationParams, paginate_query  # noqa: E402
from app.security.rate_limit import IPRateLimitMiddleware  # noqa: E402


async def invoke(
    middleware, *, path: str, client_ip: str, method: str = "GET", forwarded_for: str | None = None,
):
    sent: list[dict[str, object]] = []
    headers = []
    if forwarded_for:
        headers.append((b"x-forwarded-for", forwarded_for.encode("ascii")))
    scope = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": b"",
        "root_path": "",
        "headers": headers,
        "client": (client_ip, 43210),
        "server": ("test.local", 80),
        "state": {},
    }
    first_receive = True

    async def receive():
        nonlocal first_receive
        if first_receive:
            first_receive = False
            return {"type": "http.request", "body": b"", "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message):
        sent.append(message)

    await middleware(scope, receive, send)
    start = next(message for message in sent if message["type"] == "http.response.start")
    body = next(message for message in sent if message["type"] == "http.response.body")
    return start, body


async def check_rate_limits() -> None:
    current_time = [100.0]

    async def ok_app(_scope, _receive, send):
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    middleware = IPRateLimitMiddleware(
        ok_app,
        general_limit=3,
        auth_limit=2,
        window_seconds=60,
        max_tracked_ips=100,
        clock=lambda: current_time[0],
    )

    for _ in range(3):
        response, _ = await invoke(middleware, path="/reports", client_ip="198.51.100.10")
        if response["status"] != 200:
            raise RuntimeError("Request under general limit was rejected")

    response, body = await invoke(
        middleware,
        path="/reports",
        client_ip="198.51.100.10",
        forwarded_for="203.0.113.99",
    )
    headers = dict(response["headers"])
    if response["status"] != 429 or headers.get(b"retry-after") != b"60":
        raise RuntimeError("General over-limit request was not throttled with Retry-After")
    if b"rate_limited" not in body["body"]:
        raise RuntimeError("429 response did not use the standard rate-limit error")
    print("General IP limit: PASS (3 allowed; 4th receives 429)")
    print("Forwarded IP spoofing: PASS (X-Forwarded-For does not change client bucket)")

    response, _ = await invoke(middleware, path="/reports", client_ip="198.51.100.11")
    if response["status"] != 200:
        raise RuntimeError("Rate limit incorrectly affected a different IP")
    print("Per-IP isolation: PASS")

    for _ in range(2):
        response, _ = await invoke(middleware, path="/auth/login", client_ip="192.0.2.20")
        if response["status"] != 200:
            raise RuntimeError("Auth request under its limit was rejected")
    response, _ = await invoke(middleware, path="/auth/login", client_ip="192.0.2.20")
    if response["status"] != 429:
        raise RuntimeError("Auth-specific limit was not applied")
    print("Auth IP limit: PASS (2 allowed in isolated test config; next receives 429)")

    # In one minute the managed tray polls every 3s and the agent every 5s.
    # A report and its ACK must still fit in the sensitive request budget.
    live_middleware = IPRateLimitMiddleware(ok_app, clock=lambda: current_time[0])
    live_ip = "192.0.2.21"
    for path, count in (("/requests/responses", 20), ("/policy", 12), ("/device/deletion-status", 12)):
        for _ in range(count):
            response, _ = await invoke(live_middleware, path=path, client_ip=live_ip)
            assert response["status"] == 200, path
    for path in ("/heartbeat", "/reports/false-block", "/requests/responses/test/ack"):
        response, _ = await invoke(live_middleware, path=path, client_ip=live_ip, method="POST")
        assert response["status"] == 200, path
    response, _ = await invoke(live_middleware, path="/auth/login", client_ip=live_ip, method="POST")
    assert response["status"] == 200
    print("Managed tray and policy polls leave room for reports and ACKs: PASS")

    current_time[0] += 61
    response, _ = await invoke(middleware, path="/reports", client_ip="198.51.100.10")
    if response["status"] != 200:
        raise RuntimeError("Expired rate window did not admit a new request")
    print("Window expiry: PASS")


def check_pagination() -> None:
    try:
        PaginationParams(page_size=101)
    except ValidationError:
        pass
    else:
        raise RuntimeError("Pagination accepted a page size above the cap")

    try:
        PaginationParams(page=0)
    except ValidationError:
        pass
    else:
        raise RuntimeError("Pagination accepted page zero")

    with tempfile.TemporaryDirectory(prefix="ogk-task013-") as temp_dir:
        engine, sessions = create_store(Path(temp_dir) / "task013-check.db")
        try:
            with sessions.begin() as session:
                session.add_all(
                    [
                        Parent(
                            email_lookup_hash=bytes([index]) * 32,
                            email_ciphertext=f"synthetic-{index}".encode(),
                            email_nonce=bytes([index]) * 12,
                            email_key_id="test-key",
                            password_hash="synthetic-only",
                        )
                        for index in range(1, 6)
                    ]
                )

            with sessions() as session:
                statement = select(Parent.id)
                first = paginate_query(
                    session,
                    statement,
                    PaginationParams(page=1, page_size=2),
                    order_by=Parent.id,
                )
                second = paginate_query(
                    session,
                    statement,
                    PaginationParams(page=2, page_size=2),
                    order_by=Parent.id,
                )
                third = paginate_query(
                    session,
                    statement,
                    PaginationParams(page=3, page_size=2),
                    order_by=Parent.id,
                )
            all_ids = first.items + second.items + third.items
            if (first.total, first.pages) != (5, 3):
                raise RuntimeError("Pagination totals are incorrect")
            if (len(first.items), len(second.items), len(third.items)) != (2, 2, 1):
                raise RuntimeError("Pagination page sizes are incorrect")
            if len(set(all_ids)) != 5:
                raise RuntimeError("Pagination pages overlap or omit records")
            print("Pagination bounds: PASS (page size capped at 100)")
            print("Multi-page query: PASS (5 rows => 2, 2, 1; no duplicates/missing rows)")
        finally:
            engine.dispose()


def main() -> int:
    asyncio.run(check_rate_limits())
    check_pagination()
    print("Temporary database: removed automatically")
    print("TASK-013 rate/pagination verification: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
