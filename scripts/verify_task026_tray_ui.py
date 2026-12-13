"""Check TASK-026 tray UI source markers; visual behavior is verified manually."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))


def main() -> None:
    source = (PROJECT_ROOT / "app" / "tray_agent.py").read_text(encoding="utf-8")
    required_markers = (
        "self._shell_icon(gui.NIM_ADD, self._nid)",
        "NIM_DELETE",
        "def hide_window",
        "Tắt OpenGuard",
        "Thời gian còn lại",
        "time.monotonic() + 3600",
        "OpenGuard trên máy này chưa kết nối.",
    )
    missing = [marker for marker in required_markers if marker not in source]
    if missing:
        raise RuntimeError(f"TASK-026 tray implementation markers missing: {missing}")
    from app.tray_agent import remaining_fraction, split_timer_text
    timer_ok = (
        split_timer_text("Thời gian còn lại: 00:10:00") == ("Thời gian còn lại", "00:10:00")
        and split_timer_text("Thời gian lưu bài còn lại: 30 giây") == ("Thời gian lưu bài còn lại", "30 giây")
        and split_timer_text("Đã ngoài khung giờ được phép.") == ("Đã ngoài khung giờ được phép.", "")
        and remaining_fraction({"limit_seconds": 7200, "remaining_seconds": 1800}) == 0.25
        and remaining_fraction({"limit_seconds": 0, "remaining_seconds": 0}) is None
        and remaining_fraction({"remaining_seconds": 60}) is None
        and remaining_fraction({"limit_seconds": 60, "remaining_seconds": 60, "parent_lock": True}) is None
    )
    if not timer_ok:
        raise RuntimeError("TASK-026 large timer or progress bar logic is wrong")
    from app.tray_agent import APP_USER_MODEL_ID
    for script in ("install_agent.ps1", "uninstall_agent.ps1"):
        if f"AppUserModelId\\{APP_USER_MODEL_ID}'" not in (PROJECT_ROOT / "scripts" / script).read_text(encoding="utf-8-sig"):
            raise RuntimeError(f"{script} does not match the tray's Windows identity")
    print("TASK-026 tray UI source check: PASS")
    print("This source check does not replace the manual Windows tray interaction check.")


if __name__ == "__main__":
    main()
