"""Check live parent-session and CSRF rejection without creating a pairing code.

Run on the same computer as the loopback API. Credentials stay in memory and
are never printed or written by this script.
"""

from __future__ import annotations

import getpass
import json
from http.cookiejar import CookieJar
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener


BASE_URL = "http://127.0.0.1:8000"
PROBE_PAYLOAD = {
    "child_id": "00000000-0000-0000-0000-000000000000",
    "consent_confirmed": True,
    "consent_statement_version": "device-pairing-v1",
}


def request_json(opener, path: str, *, payload: dict | None = None, headers: dict | None = None):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = Request(
        BASE_URL + path,
        data=data,
        headers={"Accept": "application/json", **({"Content-Type": "application/json"} if data else {}), **(headers or {})},
        method="POST" if data is not None else "GET",
    )
    try:
        with opener.open(request, timeout=10) as response:
            body = response.read()
            return response.status, json.loads(body) if body else {}
    except HTTPError as exc:
        body = exc.read()
        try:
            detail = json.loads(body).get("detail") if body else None
        except (UnicodeDecodeError, json.JSONDecodeError):
            detail = None
        return exc.code, {"detail": detail}


def main() -> None:
    anonymous = build_opener(HTTPCookieProcessor(CookieJar()))
    status, _ = request_json(anonymous, "/enroll/codes", payload=PROBE_PAYLOAD)
    if status != 401:
        raise RuntimeError(f"Missing parent session was not rejected (HTTP {status})")
    print("Missing parent session rejected (HTTP 401): PASS")

    email = input("Email tài khoản phụ huynh lab: ").strip()
    password = getpass.getpass("Mật khẩu (không hiện khi nhập): ")
    totp_code = getpass.getpass("Mã xác thực 6 số nếu đã bật, nếu chưa thì nhấn Enter: ").strip()
    if not email or not password:
        raise RuntimeError("Email and password are required")

    browser = build_opener(HTTPCookieProcessor(CookieJar()))
    status, bootstrap = request_json(browser, "/auth/csrf")
    if status != 200 or not isinstance(bootstrap.get("csrf_token"), str):
        raise RuntimeError(f"Login CSRF bootstrap failed (HTTP {status})")
    status, login = request_json(
        browser,
        "/auth/login",
        payload={
            "email": email,
            "password": password,
            "csrf_token": bootstrap["csrf_token"],
            **({"totp_code": totp_code} if totp_code else {}),
        },
        headers={"Origin": BASE_URL},
    )
    password = ""
    totp_code = ""
    if status != 200 or not isinstance(login.get("csrf_token"), str):
        raise RuntimeError(f"Parent login failed (HTTP {status}; detail={login.get('detail')})")
    print("Separate lab parent session created (HTTP 200): PASS")

    try:
        status, _ = request_json(browser, "/enroll/codes", payload=PROBE_PAYLOAD)
        if status != 403:
            raise RuntimeError(f"Missing X-CSRF-Token was not rejected (HTTP {status})")
        print("Authenticated pairing request without CSRF rejected (HTTP 403): PASS")
    finally:
        logout_request = Request(
            BASE_URL + "/auth/logout",
            data=b"",
            headers={"Origin": BASE_URL, "X-CSRF-Token": login["csrf_token"]},
            method="POST",
        )
        try:
            with browser.open(logout_request, timeout=10) as response:
                if response.status != 204:
                    print(f"Separate lab session logout returned HTTP {response.status}")
        except HTTPError as exc:
            print(f"Separate lab session logout returned HTTP {exc.code}")

    print("TASK-032 live HTTP session/CSRF verification: PASS (no pairing code created)")


if __name__ == "__main__":
    main()
