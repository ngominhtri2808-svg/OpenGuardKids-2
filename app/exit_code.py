"""Parent code for leaving the tray ("Mã thoát"): format, salted hash and attempt limit.

Standard library only, so the Windows service and the server share it. Only the
hash is stored or sent; the code itself is never written to a database or log.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import os
import re
import threading
import time


MAX_ATTEMPTS = 5
LOCKOUT_SECONDS = 300
_CODE = re.compile(r"[0-9]{4,8}\Z")
_N, _R, _P = 2**14, 8, 1


def _derive(code: str, salt: bytes) -> bytes:
    return hashlib.scrypt(code.encode("ascii"), salt=salt, n=_N, r=_R, p=_P, dklen=32)


def is_valid_code(code: object) -> bool:
    return isinstance(code, str) and _CODE.match(code) is not None


def hash_exit_code(code: str) -> str:
    if not is_valid_code(code):
        raise ValueError("exit_code_invalid")
    salt = os.urandom(16)
    return "scrypt$" + "$".join(base64.b64encode(part).decode("ascii") for part in (salt, _derive(code, salt)))


def _parts(code_hash: object) -> tuple[bytes, bytes] | None:
    if not isinstance(code_hash, str) or len(code_hash) > 128:
        return None
    try:
        scheme, salt, digest = code_hash.split("$")
        parts = base64.b64decode(salt, validate=True), base64.b64decode(digest, validate=True)
    except (ValueError, binascii.Error):
        return None
    return parts if scheme == "scrypt" and len(parts[0]) == 16 and len(parts[1]) == 32 else None


def is_valid_hash(code_hash: object) -> bool:
    return _parts(code_hash) is not None


def verify_exit_code(code: object, code_hash: str) -> bool:
    parts = _parts(code_hash)
    if parts is None or not is_valid_code(code):
        return False
    return hmac.compare_digest(_derive(code, parts[0]), parts[1])


class ExitGuard:
    """Decide whether the tray may exit; five wrong codes pause checking for five minutes."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._failures = 0
        self._blocked_until = 0.0

    def check(self, code_hash: str | None, code: object) -> dict[str, object]:
        if code_hash is None:
            return {"allowed": True}
        with self._lock:
            now = time.monotonic()
            if now < self._blocked_until:
                return {"allowed": False, "reason": "too_many_attempts",
                        "retry_after": int(self._blocked_until - now) + 1}
            if code == "":  # The tray asks whether a code is needed; not an attempt.
                return {"allowed": False, "reason": "code_required"}
            if verify_exit_code(code, code_hash):
                self._failures = 0
                return {"allowed": True}
            self._failures += 1
            if self._failures >= MAX_ATTEMPTS:
                self._failures = 0
                self._blocked_until = now + LOCKOUT_SECONDS
                return {"allowed": False, "reason": "too_many_attempts", "retry_after": LOCKOUT_SECONDS}
            return {"allowed": False, "reason": "wrong_code", "attempts_left": MAX_ATTEMPTS - self._failures}
