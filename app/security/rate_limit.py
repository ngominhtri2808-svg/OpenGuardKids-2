"""In-process sliding-window request limiting by direct client IP."""

from __future__ import annotations

import asyncio
import json
import time
from collections import OrderedDict, deque
from dataclasses import dataclass
from math import ceil
from typing import Callable


@dataclass(frozen=True)
class RateDecision:
    allowed: bool
    remaining: int
    retry_after_seconds: int = 0


class SlidingWindowIPLimiter:
    """Bounded-memory per-IP sliding window; no IP log or persistent store."""

    def __init__(
        self,
        *,
        window_seconds: int = 60,
        max_tracked_ips: int = 10_000,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.window_seconds = window_seconds
        self.max_tracked_ips = max_tracked_ips
        self._clock = clock
        self._requests: OrderedDict[str, deque[float]] = OrderedDict()
        self._lock = asyncio.Lock()

    async def consume(self, ip_address: str, limit: int) -> RateDecision:
        now = self._clock()
        cutoff = now - self.window_seconds
        async with self._lock:
            requests = self._requests.get(ip_address)
            if requests is None:
                while len(self._requests) >= self.max_tracked_ips:
                    self._requests.popitem(last=False)
                requests = deque()
                self._requests[ip_address] = requests
            else:
                self._requests.move_to_end(ip_address)

            while requests and requests[0] <= cutoff:
                requests.popleft()

            if len(requests) >= limit:
                retry_after = max(1, ceil(requests[0] + self.window_seconds - now))
                return RateDecision(False, remaining=0, retry_after_seconds=retry_after)

            requests.append(now)
            return RateDecision(True, remaining=limit - len(requests))


class IPRateLimitMiddleware:
    """ASGI middleware; trusts the socket peer, not X-Forwarded-For."""

    def __init__(
        self,
        app,
        *,
        general_limit: int = 120,
        auth_limit: int = 30,
        registration_limit: int = 5,
        window_seconds: int = 60,
        max_tracked_ips: int = 10_000,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.app = app
        self.general_limit = general_limit
        self.auth_limit = auth_limit
        self.registration_limit = registration_limit
        self.limiter = SlidingWindowIPLimiter(
            window_seconds=window_seconds,
            max_tracked_ips=max_tracked_ips,
            clock=clock,
        )

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        client = scope.get("client")
        ip_address = str(client[0]) if client else "unknown"
        path = scope.get("path", "")
        is_poll = scope["method"] == "GET" and path in {"/policy", "/requests/responses"}
        is_auth = not is_poll and (
            path == "/auth"
            or path.startswith("/auth/")
            or path.startswith("/commands/")
            or path == "/events"
            or path == "/reports/false-block"
            or path.startswith("/requests/")
            or path in {"/enroll", "/enroll/codes", "/heartbeat", "/policy", "/device/refresh"}
        )
        is_registration = path == "/auth/register"
        limit = self.registration_limit if is_registration else self.auth_limit if is_auth else self.general_limit
        bucket_name = "registration" if is_registration else "auth" if is_auth else "general"
        bucket = f"{ip_address}\x1f{bucket_name}"
        decision = await self.limiter.consume(bucket, limit)

        if not decision.allowed:
            body = json.dumps(
                {"error": {"code": "rate_limited", "message": "Too many requests"}},
                separators=(",", ":"),
            ).encode("utf-8")
            await send(
                {
                    "type": "http.response.start",
                    "status": 429,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(body)).encode("ascii")),
                        (b"retry-after", str(decision.retry_after_seconds).encode("ascii")),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": body})
            return

        await self.app(scope, receive, send)
