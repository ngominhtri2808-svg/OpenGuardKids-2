"""Check TASK-026 tray UI source markers; visual behavior is verified manually."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))


def main() -> None:
    source = (PROJECT_ROOT / "app" / "tray_agent.py").read_text(encoding="utf-8")
    required_markers = (
        "Shell_NotifyIcon(gui.NIM_ADD, self._nid)",
        "NIM_DELETE",
        "def hide_window",
        "Thoát agent",
        "Thời gian còn lại",
        "time.monotonic() + 3600",
        "Chế độ demo độc lập",
    )
    missing = [marker for marker in required_markers if marker not in source]
    if missing:
        raise RuntimeError(f"TASK-026 tray implementation markers missing: {missing}")
    print("TASK-026 tray UI source check: PASS")
    print("This source check does not replace the manual Windows tray interaction check.")


if __name__ == "__main__":
    main()
