"""Verify monotonic active-time accounting with lock and idle intervals."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.usage_counter import (  # noqa: E402
    IDLE_TIMEOUT_SECONDS,
    USAGE_SAMPLE_INTERVAL_SECONDS,
    UsageCounter,
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def verify_simulation() -> None:
    counter = UsageCounter()
    counter.sample(monotonic_now=0, workstation_locked=False, idle_seconds=0)
    active = counter.sample(monotonic_now=10, workstation_locked=False, idle_seconds=0)
    require(active["counted_delta_seconds"] == 10, "Unlocked active time was not counted")

    locked_start = counter.sample(monotonic_now=11, workstation_locked=True, idle_seconds=1)
    locked_end = counter.sample(monotonic_now=101, workstation_locked=True, idle_seconds=91)
    unlocked = counter.sample(monotonic_now=102, workstation_locked=False, idle_seconds=0)
    require(locked_start["counted_delta_seconds"] == 0 and locked_end["counted_delta_seconds"] == 0,
            "Locked workstation time was counted")
    require(unlocked["counted_delta_seconds"] == 0,
            "The sample spanning unlock was credited without a fresh active interval")
    print("Locked workstation intervals are excluded: PASS")

    idle_counter = UsageCounter()
    idle_counter.sample(monotonic_now=0, workstation_locked=False, idle_seconds=0)
    at_threshold = idle_counter.sample(
        monotonic_now=IDLE_TIMEOUT_SECONDS,
        workstation_locked=False,
        idle_seconds=IDLE_TIMEOUT_SECONDS,
    )
    over_threshold = idle_counter.sample(
        monotonic_now=IDLE_TIMEOUT_SECONDS + 1,
        workstation_locked=False,
        idle_seconds=IDLE_TIMEOUT_SECONDS + 1,
    )
    require(at_threshold["counted_delta_seconds"] == IDLE_TIMEOUT_SECONDS,
            "Usage stopped before the five-minute idle threshold")
    require(over_threshold["counted_delta_seconds"] == 0 and not over_threshold["counting"],
            "Usage continued after more than five minutes idle")
    resumed = idle_counter.sample(
        monotonic_now=IDLE_TIMEOUT_SECONDS + 2,
        workstation_locked=False,
        idle_seconds=0,
    )
    require(resumed["counted_delta_seconds"] == 0,
            "The long idle period was credited when activity resumed")
    resumed_next = idle_counter.sample(
        monotonic_now=IDLE_TIMEOUT_SECONDS + 3,
        workstation_locked=False,
        idle_seconds=0,
    )
    require(resumed_next["counted_delta_seconds"] == 1,
            "Counting did not resume after fresh user activity")
    print("Five-minute idle cutoff and resume after input: PASS")

    hourly = UsageCounter()
    hourly.sample(monotonic_now=0, workstation_locked=False, idle_seconds=0)
    for second in range(1, 3601):
        if 1000 <= second < 1300:
            is_locked = True
            idle = float(second - 1000)
        elif 1300 <= second < 1700:
            is_locked = False
            idle = float(second - 1300)
        else:
            is_locked = False
            idle = 0.0
        hourly.sample(
            monotonic_now=float(second),
            workstation_locked=is_locked,
            idle_seconds=idle,
        )

    independently_expected_active = 3600 - 300 - 100
    measured = hourly.total_active_seconds
    error = abs(measured - independently_expected_active)
    require(error <= 30, f"Simulated one-hour counter error exceeded 30 seconds: {error}")
    print(
        "One-hour monotonic scenario with locked and long-idle periods "
        f"(expected {independently_expected_active}s, counted {measured:.0f}s, error {error:.0f}s): PASS"
    )

    try:
        hourly.sample(monotonic_now=3599, workstation_locked=False, idle_seconds=0)
    except ValueError:
        pass
    else:
        raise RuntimeError("A backwards monotonic sample was accepted")
    print("Backwards monotonic sample is rejected: PASS")
    print("Simulated one-hour usage-counter verification: PASS")


def verify_live_hour() -> None:
    if sys.platform != "win32":
        raise RuntimeError("--live-hour requires an interactive Windows session")

    from app.windows_activity import WindowsActivitySource

    verify_simulation()
    print("Bắt đầu kiểm tra thật trong 60 phút; không cần quyền Administrator.")
    print("Hãy bật đồng hồ độc lập cùng lúc với lúc nhấn Enter.")
    print("Lịch thử: phút 0–15 dùng máy bình thường; 15–20 khóa máy;")
    print("20–30 mở máy rồi để yên; 30–60 dùng máy bình thường.")
    print("Kỳ vọng khoảng 3000 giây được tính (sai số tối đa 30 giây).")
    input("Nhấn Enter để bắt đầu: ")

    source = WindowsActivitySource()
    counter = UsageCounter()
    start = time.monotonic()
    next_sample = start
    next_phase_report = 15 * 60
    phase_names = ("0-15", "15-20", "20-30", "30-60")
    phase_totals = {name: 0.0 for name in phase_names}
    phase_locked_samples = {name: 0 for name in phase_names}
    phase_idle_samples = {name: 0 for name in phase_names}
    while True:
        now = time.monotonic()
        elapsed = now - start
        if elapsed >= 3600:
            break
        signals = source.sample()
        sample = counter.sample(
            monotonic_now=now,
            workstation_locked=bool(signals["workstation_locked"]),
            idle_seconds=float(signals["idle_seconds"]),
        )
        phase = phase_names[0 if elapsed < 900 else 1 if elapsed < 1200 else 2 if elapsed < 1800 else 3]
        phase_totals[phase] += float(sample["counted_delta_seconds"])
        phase_locked_samples[phase] += int(bool(signals["workstation_locked"]))
        phase_idle_samples[phase] += int(float(signals["idle_seconds"]) > IDLE_TIMEOUT_SECONDS)
        if elapsed >= next_phase_report:
            if next_phase_report == 15 * 60:
                print("Mốc 15 phút: hãy khóa máy trong 5 phút.")
                next_phase_report = 20 * 60
            elif next_phase_report == 20 * 60:
                print("Mốc 20 phút: mở khóa, sau đó để máy không thao tác trong 10 phút.")
                next_phase_report = 30 * 60
            elif next_phase_report == 30 * 60:
                print("Mốc 30 phút: hãy tiếp tục sử dụng máy đến khi hết giờ.")
                next_phase_report = 3600
        next_sample += USAGE_SAMPLE_INTERVAL_SECONDS
        delay = max(0.0, next_sample - time.monotonic())
        time.sleep(min(delay, max(0.0, 3600 - (time.monotonic() - start))))

    independently_expected_active = 3000
    measured = counter.total_active_seconds
    error = abs(measured - independently_expected_active)
    print("Target elapsed duration: 3600 seconds (compare with your independent stopwatch)")
    print(f"Expected active time: {independently_expected_active} seconds")
    print(f"Counter active time: {measured:.1f} seconds")
    print(f"Absolute error: {error:.1f} seconds")
    for phase in phase_names:
        print(
            f"Phase {phase} min: counted={phase_totals[phase]:.1f}s; "
            f"locked_samples={phase_locked_samples[phase]}; "
            f"long_idle_samples={phase_idle_samples[phase]}"
        )
    require(error <= 30, f"Live one-hour counter error exceeded 30 seconds: {error:.1f}")
    print("TASK-045 live one-hour verification: PASS")


def verify_activity_probe(seconds: int) -> None:
    if sys.platform != "win32":
        raise RuntimeError("--probe-seconds requires an interactive Windows session")
    from app.windows_activity import WindowsActivitySource

    print(f"Kiểm tra tín hiệu Windows trong {seconds} giây. Di chuột trong VM mỗi 5–10 giây.")
    print("Giữ VM mở khóa; lệnh này không phải bài nghiệm thu 60 phút.")
    source = WindowsActivitySource()
    counter = UsageCounter()
    start = time.monotonic()
    next_sample = start
    next_report = start
    locked_samples = 0
    long_idle_samples = 0
    while True:
        now = time.monotonic()
        if now - start >= seconds:
            break
        signals = source.sample()
        sample = counter.sample(
            monotonic_now=now,
            workstation_locked=bool(signals["workstation_locked"]),
            idle_seconds=float(signals["idle_seconds"]),
        )
        locked_samples += int(bool(signals["workstation_locked"]))
        long_idle_samples += int(float(signals["idle_seconds"]) > IDLE_TIMEOUT_SECONDS)
        if now >= next_report:
            print(
                f"t={now - start:.0f}s locked={signals['workstation_locked']} "
                f"idle={float(signals['idle_seconds']):.1f}s "
                f"counted={float(sample['total_active_seconds']):.1f}s",
                flush=True,
            )
            next_report = now + 10
        next_sample += USAGE_SAMPLE_INTERVAL_SECONDS
        time.sleep(min(max(0.0, next_sample - time.monotonic()), max(0.0, seconds - (time.monotonic() - start))))
    print(
        f"Probe complete: counted={counter.total_active_seconds:.1f}s; "
        f"locked_samples={locked_samples}; long_idle_samples={long_idle_samples}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify active-time counting and idle/lock exclusions")
    parser.add_argument(
        "--live-hour",
        action="store_true",
        help="run the one-hour Windows lab check with locked and idle intervals",
    )
    parser.add_argument(
        "--probe-seconds",
        type=int,
        metavar="N",
        help="print Windows lock/idle signals for N seconds without running the one-hour acceptance test",
    )
    args = parser.parse_args()
    if args.probe_seconds is not None:
        if args.live_hour or not 1 <= args.probe_seconds <= 300:
            parser.error("--probe-seconds requires 1..300 and cannot be combined with --live-hour")
        verify_activity_probe(args.probe_seconds)
        return
    if args.live_hour:
        verify_live_hour()
    else:
        verify_simulation()
        print("TASK-045 simulated verification: PASS (live one-hour check still required)")


if __name__ == "__main__":
    main()
