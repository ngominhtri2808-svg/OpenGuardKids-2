"""Which environment the backend serves, and the wording that depends on it.

Set ``OGK_ENVIRONMENT=production`` to hide the lab notices on the web pages.
Any other value, or none, keeps the lab wording: the product has only been
accepted in the lab, so lab is the safe default.

Jinja pages use ``{% if ogk_is_lab() %}…{% else %}…{% endif %}``. Pages served
as plain files (sign-in, sign-up) mark the same choice with HTML comments:
``<!--ogk:lab-->lab text<!--ogk:else-->other text<!--/ogk:lab-->``.
``<!--ogk:invite-->…<!--/ogk:invite-->`` stays only where signing up needs an invitation.
"""

from __future__ import annotations

import os
import re
from urllib.parse import urlsplit

ENVIRONMENT_VARIABLE = "OGK_ENVIRONMENT"
PUBLIC_ORIGIN_VARIABLE = "OGK_PUBLIC_ORIGIN"  # set by scripts/run_production.py
SIGNUP_VARIABLE = "OGK_SIGNUP"  # "open" lets anyone sign up in production
LAB = "lab"
PRODUCTION = "production"

_LAB_BLOCK = re.compile(
    r"<!--ogk:lab-->(?P<lab>.*?)(?:<!--ogk:else-->(?P<other>.*?))?<!--/ogk:lab-->",
    re.DOTALL,
)


_INVITE_BLOCK = re.compile(r"<!--ogk:invite-->(.*?)<!--/ogk:invite-->", re.DOTALL)


def environment() -> str:
    value = os.environ.get(ENVIRONMENT_VARIABLE, "").strip().lower()
    return PRODUCTION if value == PRODUCTION else LAB


def is_lab() -> bool:
    return environment() == LAB


def invitation_required() -> bool:
    """In production a new parent needs an invitation unless sign-up was opened on purpose."""
    return not is_lab() and os.environ.get(SIGNUP_VARIABLE, "").strip().lower() != "open"


def render_static_page(text: str) -> str:
    """Keep the lab or the other branch of each marked block, drop the markers."""
    lab = is_lab()
    text = _INVITE_BLOCK.sub(lambda match: match.group(1) if invitation_required() else "", text)

    def choose(match: re.Match[str]) -> str:
        return match.group("lab") if lab else (match.group("other") or "")

    return _LAB_BLOCK.sub(choose, text)


def install_template_globals(templates) -> None:
    """Expose the environment to a Jinja2Templates instance."""
    templates.env.globals["ogk_is_lab"] = is_lab
    templates.env.globals["ogk_environment"] = environment


def public_host(origin: str) -> str:
    """Return the host (with a non-default port) of a public HTTPS origin."""
    parts = urlsplit(origin)
    if (parts.scheme != "https" or not parts.hostname or parts.username is not None or parts.password is not None
            or parts.path not in {"", "/"} or parts.query or parts.fragment):
        raise ValueError("The public address must look like https://kids.example.com")
    return parts.hostname if parts.port in {None, 443} else f"{parts.hostname}:{parts.port}"


def api_docs_settings() -> dict[str, None]:
    """FastAPI arguments: the interactive API pages exist only in the lab."""
    return {} if is_lab() else {"docs_url": None, "redoc_url": None, "openapi_url": None}


class ProductionGuardMiddleware:
    """Refuse requests that did not come over HTTPS to the public address.

    The server listens on loopback behind a reverse proxy. Without this check a proxy that
    forgets X-Forwarded-Proto would look like local development, where plain HTTP is allowed.
    """

    _HEADERS = (
        (b"strict-transport-security", b"max-age=31536000"),
        (b"x-content-type-options", b"nosniff"),
        (b"x-frame-options", b"DENY"),
        (b"referrer-policy", b"same-origin"),
    )

    def __init__(self, app, *, host: str | None) -> None:
        self.app = app
        self.host = host.lower().encode("ascii") if host else None

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] not in {"http", "websocket"}:
            await self.app(scope, receive, send)
            return
        # The monitor on the server itself may ask for the health page directly.
        if scope["type"] == "http" and scope["path"] == "/health":
            await self.app(scope, receive, send)
            return
        hosts = [value.lower().removesuffix(b":443") for name, value in scope["headers"] if name == b"host"]
        if scope["scheme"] not in {"https", "wss"} or (self.host is not None and hosts != [self.host]):
            if scope["type"] == "websocket":
                await send({"type": "websocket.close", "code": 1008})
                return
            body = b'{"detail":"request_not_addressed_to_this_server"}'
            await send({"type": "http.response.start", "status": 400, "headers": [
                (b"content-type", b"application/json"), (b"content-length", str(len(body)).encode("ascii"))]})
            await send({"type": "http.response.body", "body": body})
            return

        async def send_with_headers(message) -> None:
            if message["type"] == "http.response.start":
                present = {name.lower() for name, _ in message.get("headers", ())}
                message = {**message, "headers": [
                    *message.get("headers", ()), *(item for item in self._HEADERS if item[0] not in present)]}
            await send(message)

        await self.app(scope, receive, send_with_headers)


def install_production_guard(app) -> None:
    """Outermost check in production; the lab server is left as it is."""
    if not is_lab():
        origin = os.environ.get(PUBLIC_ORIGIN_VARIABLE, "").strip()
        app.add_middleware(ProductionGuardMiddleware, host=public_host(origin) if origin else None)
