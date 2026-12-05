"""Report whether the OpenGuard Kids development prerequisites are available."""

from __future__ import annotations

import importlib
import importlib.metadata
import platform
import sqlite3
import sys
import sysconfig


PACKAGES = {
    "fastapi": "fastapi",
    "uvicorn": "uvicorn",
    "sqlalchemy": "sqlalchemy",
    "passlib": "passlib",
    "pywin32": "win32api",
    "psutil": "psutil",
}


def main() -> int:
    print(f"OS: {platform.platform()}")
    print(f"Windows: {platform.win32_ver()}")
    print(f"Python: {platform.python_version()} ({sysconfig.get_platform()})")
    print(f"Executable: {sys.executable}")
    print(f"SQLite: {sqlite3.sqlite_version}")

    missing: list[str] = []
    for distribution, module in PACKAGES.items():
        try:
            importlib.import_module(module)
            version = importlib.metadata.version(distribution)
            print(f"{distribution}: {version} [OK]")
        except (ImportError, importlib.metadata.PackageNotFoundError) as exc:
            print(f"{distribution}: MISSING ({exc})")
            missing.append(distribution)

    if sys.version_info < (3, 11):
        print("Python requirement: FAIL (need 3.11 or newer)")
        return 1
    print("Python requirement: OK (3.11 or newer)")

    if missing:
        print("Environment check: FAIL")
        return 1
    print("Environment check: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
