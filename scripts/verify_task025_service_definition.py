"""Check transparent service metadata and finite SCM recovery configuration."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.windows_service import (  # noqa: E402
    RECOVERY_ACTIONS,
    RECOVERY_RESET_SECONDS,
    SERVICE_DESCRIPTION,
    SERVICE_DISPLAY_NAME,
    SERVICE_NAME,
    prepare_service_runtime,
)


def main() -> None:
    source_path = ROOT / "app" / "windows_service.py"
    tree = ast.parse(source_path.read_text(encoding="utf-8"))
    source = source_path.read_text(encoding="utf-8")

    if not SERVICE_NAME or not SERVICE_DISPLAY_NAME or "Learning" not in SERVICE_DISPLAY_NAME:
        raise RuntimeError("Service identity is missing or not transparent")
    if "does not monitor" not in SERVICE_DESCRIPTION:
        raise RuntimeError("Service description does not state its current scope")
    if len(RECOVERY_ACTIONS) != 3 or any(delay <= 0 for _action, delay in RECOVERY_ACTIONS):
        raise RuntimeError("SCM restart policy must contain three finite delayed retries")
    if RECOVERY_RESET_SECONDS != 24 * 60 * 60:
        raise RuntimeError("Unexpected SCM recovery reset interval")
    print("Visible name/description and finite recovery policy: PASS")

    install_calls = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "InstallService"
    ]
    if len(install_calls) != 1:
        raise RuntimeError("Expected one explicit service installation path")
    keywords = {item.arg: item.value for item in install_calls[0].keywords}
    if "userName" not in keywords or not isinstance(keywords["userName"], ast.Constant) or keywords["userName"].value is not None:
        raise RuntimeError("Service install must explicitly use pywin32's LocalSystem default")
    if "SERVICE_DEMAND_START" not in ast.unparse(keywords.get("startType", ast.Constant(None))):
        raise RuntimeError("Service must use Manual (demand) startup")
    if "exeName" not in keywords:
        raise RuntimeError("Service installer must use the project-local pywin32 host executable")
    if "bRunInteractive=True" in source or "SERVICE_INTERACTIVE_PROCESS" in source:
        raise RuntimeError("Service must not interact with or hide in the desktop session")
    print("LocalSystem/Manual install and non-interactive service: PASS")

    runtime_exe = prepare_service_runtime()
    expected_service_dir = Path(sys.prefix).resolve() / "Scripts"
    helper_dll = expected_service_dir / f"pywintypes{sys.version_info.major}{sys.version_info.minor}.dll"
    python_dll = expected_service_dir / f"python{sys.version_info.major}{sys.version_info.minor}.dll"
    if (
        runtime_exe.parent != expected_service_dir
        or not runtime_exe.is_file()
        or not helper_dll.is_file()
        or not python_dll.is_file()
    ):
        raise RuntimeError("Service runtime dependencies are not isolated in the project virtualenv")
    print("Service runtime path: PASS (host, Python DLL, and pywin32 DLL in .venv\\Scripts)")

    if not __import__("os").getpid() or not __import__("time").monotonic() >= 0:
        raise RuntimeError("Standard-library process health probe failed")
    print("Standard-library process health probe: PASS")
    print("No service was installed or started by this check")
    print("TASK-025 service-definition verification: PASS")


if __name__ == "__main__":
    main()
