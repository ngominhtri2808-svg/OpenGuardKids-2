"""Verify the internet server mode with temporary keys; the lab server stays unchanged."""

from __future__ import annotations

import asyncio
import http.client
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from cryptography.hazmat.primitives.serialization import Encoding  # noqa: E402
from sqlalchemy import select  # noqa: E402

import run_production  # noqa: E402
import verify_certificate_renewal as certificates  # noqa: E402
from app.database import create_store  # noqa: E402
from app.deployment import ProductionGuardMiddleware  # noqa: E402
from app.models import Parent  # noqa: E402
from app.security.data_cipher import DataCipher  # noqa: E402
from app.security.parent_identity import normalize_parent_email, parent_email_lookup_hash  # noqa: E402
from app.security.passwords import hash_parent_password  # noqa: E402

HOST, ORIGIN = "127.0.0.1", "https://127.0.0.1"
EMAIL, PASSWORD = "parent.server@example.test", "synthetic-password-1"
UNSET = ("OGK_ENVIRONMENT", "OGK_PUBLIC_ORIGIN", "OGK_SMTP_HOST", "OGK_SMTP_FROM", "OGK_MAIL_ORIGIN", "OGK_SIGNUP", "OGK_INSTALLER_FILE",
         "OPENGUARD_DB_PATH", "OPENGUARD_TLS_CERT_FILE", "FORWARDED_ALLOW_IPS", *run_production.KEY_NAMES)


def clean_environment() -> dict[str, str]:
    return {key: value for key, value in os.environ.items() if key not in UNSET}


def refused(action, text: str) -> None:
    try:
        action()
    except SystemExit as exc:
        assert text in str(exc), (text, str(exc))
    else:
        raise AssertionError(f"accepted although: {text}")


def write_certificate(path: Path, host: str = HOST, *, expired: bool = False) -> Path:
    key = certificates.new_key()
    path.write_bytes(certificates.certificate("server", key, "server", key, host=host, expired=expired)
                     .public_bytes(Encoding.PEM))
    return path


def verify_state(folder: Path) -> tuple[Path, Path]:
    state = folder / "state"
    run_production.initialize(state)
    keys_file = state / run_production.KEYS_NAME
    before = keys_file.read_bytes()
    refused(lambda: run_production.initialize(state), "already exists")
    assert keys_file.read_bytes() == before
    assert "PRIVATE" not in (state / run_production.TRUST_NAME).read_text()
    try:
        run_production._state_folder(str(ROOT / "data" / "x"))
    except Exception as exc:
        assert "outside the source code" in str(exc)
    else:
        raise AssertionError("keys could be created inside the source code")

    good = write_certificate(folder / "good.pem")
    values = run_production.settings(state, ORIGIN + "/", good)
    assert values["OGK_ENVIRONMENT"] == "production" and values["OGK_PUBLIC_ORIGIN"] == ORIGIN
    refused(lambda: run_production.settings(state, "http://127.0.0.1", good), "https://")
    refused(lambda: run_production.settings(state, ORIGIN + "/path", good), "https://")
    refused(lambda: run_production.settings(state, ORIGIN, write_certificate(folder / "a.pem", "127.0.0.9")), "is not for")
    refused(lambda: run_production.settings(state, ORIGIN, write_certificate(folder / "b.pem", expired=True)), "expired")
    refused(lambda: run_production.settings(state, ORIGIN, folder / "none.pem"), "Cannot read")
    refused(lambda: run_production.load_keys(folder), "run init first")
    other = folder / "other"
    run_production.initialize(other)
    (other / run_production.KEYS_NAME).write_bytes(before)
    refused(lambda: run_production.load_keys(other), "does not belong")
    if os.name != "nt":
        keys_file.chmod(0o644)
        refused(lambda: run_production.load_keys(state), "chmod 600")
        keys_file.chmod(0o600)
    print("Keys are created once, checked at start, never replaced; wrong certificates are refused: PASS")
    return state, good


def wait_until_released(database: Path) -> None:
    """On Windows the venv launcher ends first; its child frees the database a moment later."""
    for _ in range(150):
        try:
            if database.exists():
                os.rename(database, database)  # refused by Windows while another process has it open
            return
        except PermissionError:
            time.sleep(0.1)
    raise AssertionError("the stopped server still has the database open")


@contextmanager
def running(state: Path, certificate: Path):
    with socket.socket() as probe:
        probe.bind((HOST, 0))
        port = probe.getsockname()[1]
    log = state.parent / f"server-{port}.log"
    with log.open("wb") as output:
        process = subprocess.Popen(
            [sys.executable, "-X", "utf8", str(ROOT / "scripts/run_production.py"), "run", "--state-dir", str(state),
             "--public-origin", ORIGIN, "--certificate", str(certificate), "--port", str(port)],
            env=clean_environment(), cwd=state, stdout=output, stderr=subprocess.STDOUT)
        try:
            for _ in range(150):
                assert process.poll() is None, log.read_text(encoding="utf-8", errors="replace")[-2000:]
                try:
                    if call(port, "/health", proxied=False)[0] == 200:
                        break
                except OSError:
                    time.sleep(0.2)
            else:
                raise AssertionError("the server did not start")
            yield port, log
        finally:
            process.terminate()
            process.wait(15)
            wait_until_released(state / run_production.DATABASE_NAME)


def call(port: int, path: str, *, client: str = "203.0.113.5", proxied: bool = True, host: str = HOST,
         body: dict | None = None, cookie: str = "", extra: dict | None = None):
    """One request as the reverse proxy passes it on."""
    headers = {"Host": host, **(extra or {})}
    if proxied:
        headers |= {"X-Forwarded-For": client, "X-Forwarded-Proto": "https"}
    if cookie:
        headers["Cookie"] = cookie
    if body is not None:
        headers |= {"Content-Type": "application/json", "Origin": ORIGIN}
    connection = http.client.HTTPConnection(HOST, port, timeout=20)
    try:
        connection.request("GET" if body is None else "POST", path, json.dumps(body) if body is not None else None, headers)
        response = connection.getresponse()
        return response.status, response.headers, response.read().decode("utf-8", "replace")
    finally:
        connection.close()


def csrf(port: int, client: str) -> tuple[str, str]:
    status, headers, text = call(port, "/auth/csrf", client=client)
    assert status == 200 and "Secure" in headers["Set-Cookie"] and "HttpOnly" in headers["Set-Cookie"], (status, text)
    return json.loads(text)["csrf_token"], headers["Set-Cookie"].partition(";")[0]


def sign_in(port: int, client: str) -> int:
    token, cookie = csrf(port, client)
    status, headers, _ = call(port, "/auth/login", client=client, cookie=cookie,
                              body={"email": EMAIL, "password": PASSWORD, "csrf_token": token})
    if status == 200:
        assert "Secure" in headers["Set-Cookie"]
    return status


def add_parent(state: Path) -> None:
    keys = run_production.load_keys(state)
    cipher = DataCipher.from_environment(keys)
    email = normalize_parent_email(EMAIL)
    value = cipher.encrypt_text(email, purpose="parents.email")
    engine, factory = create_store(state / run_production.DATABASE_NAME)
    with factory() as db:
        db.add(Parent(email_lookup_hash=parent_email_lookup_hash(cipher, email), email_ciphertext=value.ciphertext,
                      email_nonce=value.nonce, email_key_id=value.key_id, password_hash=hash_parent_password(PASSWORD)))
        db.commit()
        assert len(db.scalars(select(Parent)).all()) == 1
    engine.dispose()


def verify_server(state: Path, certificate: Path) -> None:
    add_parent(state)
    with running(state, certificate) as (port, log):
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert call(port, path)[0] == 404, f"{path} is public"
        print("API documentation pages are off: PASS")

        status, headers, page = call(port, "/auth/register")
        assert status == 200 and "máy chủ lab" not in page
        for name in ("Strict-Transport-Security", "X-Content-Type-Options", "X-Frame-Options", "Referrer-Policy"):
            assert headers[name], f"{name} is missing"
        assert headers["Server"] is None
        for arguments in ({"proxied": False}, {"host": "evil.example"}, {"host": ""}):
            assert call(port, "/auth/login", **arguments)[0] == 400, arguments
            assert call(port, "/auth/csrf", **arguments)[0] == 400, arguments
        assert call(port, "/auth/login", host=HOST + ":443")[0] == 200
        print("Only HTTPS requests to the public address are served, with security headers: PASS")

        # Five sign-ups a minute for each real visitor; extra addresses sent by the visitor do not help.
        attempts = [call(port, "/auth/register", client="198.51.100.7", body={})[0] for _ in range(5)]
        assert 429 not in attempts, attempts
        assert call(port, "/auth/register", client="198.51.100.7", body={})[0] == 429
        assert call(port, "/auth/register", client="192.0.2.99, 198.51.100.7", body={})[0] == 429
        assert call(port, "/auth/register", client="198.51.100.8", body={})[0] != 429
        print("Limits follow the visitor's address, not the proxy's, and cannot be dodged: PASS")

        token, cookie = csrf(port, "198.51.100.20")
        new_account = {"email": "new@example.test", "password": PASSWORD, "password_confirmation": PASSWORD, "csrf_token": token}
        assert call(port, "/auth/register", client="198.51.100.20", cookie=cookie, body=new_account)[0] == 503
        assert sign_in(port, "198.51.100.21") == 200
        assert "email is not configured" in log.read_text(encoding="utf-8")
        print("No unverified sign-ups without email; an existing parent signs in with a Secure cookie: PASS")
    with running(state, certificate) as (port, _log):
        assert sign_in(port, "198.51.100.22") == 200
        private = [value for name, value in run_production.load_keys(state).items() if name.endswith("_B64")]
    assert not any(value in text for value in private
                   for text in [path.read_text(encoding="utf-8") for path in state.parent.glob("server-*.log")])
    assert not any("198.51.100." in path.read_text(encoding="utf-8") for path in state.parent.glob("server-*.log"))
    print("Accounts and keys survive a restart; no key or visitor address reaches the log: PASS")


def verify_websocket_guard() -> None:
    reached: list[str] = []

    async def inner(scope, _receive, _send) -> None:
        reached.append(scope["scheme"])

    async def attempt(scheme: str, host: bytes) -> list[dict]:
        sent: list[dict] = []

        async def send(message) -> None:
            sent.append(message)

        await ProductionGuardMiddleware(inner, host="kids.example.com")(
            {"type": "websocket", "scheme": scheme, "path": "/commands/ws", "headers": [(b"host", host)]}, None, send)
        return sent

    assert asyncio.run(attempt("wss", b"kids.example.com")) == [] and reached == ["wss"]
    for scheme, host in (("ws", b"kids.example.com"), ("wss", b"evil.example")):
        assert asyncio.run(attempt(scheme, host))[0]["type"] == "websocket.close" and len(reached) == 1
    print("The command channel follows the same rule: PASS")


def verify_lab_unchanged() -> None:
    code = ("import app.main as m; from app.deployment import ProductionGuardMiddleware as G;"
            "print(m.app.docs_url, m.app.openapi_url, any(x.cls is G for x in m.app.user_middleware))")
    result = subprocess.run([sys.executable, "-c", code], env=clean_environment(), cwd=ROOT, capture_output=True, text=True)
    assert result.stdout.split() == ["/docs", "/openapi.json", "False"], (result.stdout, result.stderr[-800:])
    print("The lab server keeps its pages and has no extra checks: PASS")


def verify_no_windows_packages() -> None:
    code = """
import sys
class Block:
    def find_spec(self, name, path=None, target=None):
        if name.split(".")[0] in {"win32api","win32crypt","win32con","win32com","win32service","pythoncom","pywintypes","winreg","psutil"}:
            raise ModuleNotFoundError(name)
import uvicorn, fastapi, sqlalchemy
sys.meta_path.insert(0, Block())
sys.path[:0] = [%r, %r]
import app.main, run_production
""" % (str(ROOT), str(ROOT / "scripts"))
    result = subprocess.run([sys.executable, "-c", code], env=clean_environment(), capture_output=True, text=True)
    assert result.returncode == 0, result.stderr[-1500:]
    print("The server loads without any Windows package: PASS")


def main() -> None:
    with patch.dict(os.environ, clean_environment(), clear=True), \
            tempfile.TemporaryDirectory(prefix="ogk-production-", ignore_cleanup_errors=True) as temp:
        verify_server(*verify_state(Path(temp)))
        verify_websocket_guard()
        verify_lab_unchanged()
        verify_no_windows_packages()
    print("Production mode verification: PASS (temporary keys and data removed)")


if __name__ == "__main__":
    main()
