"""Verify monotonic active-time accounting with lock and idle intervals."""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
PREFLIGHT_RESUME_SECONDS = 12 * 60 + 10
PREFLIGHT_FINISH_SECONDS = PREFLIGHT_RESUME_SECONDS + 25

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


def verify_live_hour(*, preflight: bool = False, idle_only: bool = False,
                     wait_for_start: bool = True, collect_only: bool = False) -> None:
    if sys.platform != "win32":
        raise RuntimeError("--live-hour requires an interactive Windows session")

    from app.windows_activity import WindowsActivitySource

    preflight = preflight or idle_only
    lock_at, unlock_at, resume_at, finish_at = (
        (20, 320, PREFLIGHT_RESUME_SECONDS, PREFLIGHT_FINISH_SECONDS)
        if preflight else (900, 1200, 1800, 3600)
    )
    if idle_only:
        lock_at, unlock_at, resume_at, finish_at = 0, 0, 350, 375
        print("Kiểm tra riêng pha idle. Để VM mở khóa và không thao tác đến 05:50.")
        print("Từ 05:50, bấm chuột trong cửa sổ kiểm tra. Kết thúc lúc 06:15.")
    elif preflight:
        print("Kiểm tra trước nghiệm thu trong 12 phút 35 giây. Dùng VM đến 00:20,")
        print("khóa VM từ 00:20 đến 05:20. Mở khóa, thao tác một lần, rồi để yên tới 12:10.")
        print("Từ 12:10, bấm chuột và tiếp tục dùng VM đến khi kết thúc.")
    else:
        verify_simulation()
        print("Bắt đầu kiểm tra thật trong 60 phút; không cần quyền Administrator.")
        print("Ghi mốc khóa, mở khóa, thao tác cuối trước khi để yên, thao tác lại và kết thúc.")
        print("Dùng VM đến 15:00, khóa đến 20:00, mở rồi để yên đến 30:00, dùng tiếp đến 60:00.")
        if collect_only:
            print("Mốc đồng hồ độc lập được đối chiếu riêng sau khi ghi xong mẫu Windows.")
        else:
            print("Cuối bài, nhập các mốc trên đồng hồ. Chương trình sẽ tự tính số giây sử dụng.")
    if wait_for_start:
        print("Bật đồng hồ độc lập khi nhấn Enter.")
        input("Nhấn Enter để bắt đầu: ")

    source = WindowsActivitySource()
    counter = UsageCounter()
    print(f"PID={os.getpid()} started_utc={datetime.now(timezone.utc).isoformat()}", flush=True)
    start = time.monotonic()
    wall_start = time.time()
    next_sample = start
    phase_names = (f"0-{lock_at} sec", f"{lock_at}-{unlock_at} sec", f"{unlock_at}-{resume_at} sec", f"{resume_at}-{finish_at} sec") if preflight else (
        "0-15 min", "15-20 min", "20-30 min", "30-60 min",
    )
    phase_totals = {name: 0.0 for name in phase_names}
    phase_locked_samples = {name: 0 for name in phase_names}
    phase_idle_samples = {name: 0 for name in phase_names}
    previous_phase = None
    previous_state = None
    idle_streak = 0
    longest_idle_streak = 0
    credited_while_already_idle = 0.0
    next_idle_report = 30
    next_live_report = 60
    late_idle_samples = 0
    idle_tail_open = False
    phase_messages = ("Dùng VM", "Khóa VM", "Mở khóa VM và để yên", "Dùng lại VM")
    while True:
        now = time.monotonic()
        elapsed = now - start
        if elapsed >= finish_at:
            break
        signals = source.sample()
        sample = counter.sample(
            monotonic_now=now,
            workstation_locked=bool(signals["workstation_locked"]),
            idle_seconds=float(signals["idle_seconds"]),
        )
        phase_index = 0 if elapsed < lock_at else 1 if elapsed < unlock_at else 2 if elapsed < resume_at else 3
        phase = phase_names[phase_index]
        delta = float(sample["counted_delta_seconds"])
        state = (bool(signals["workstation_locked"]), float(signals["idle_seconds"]) > IDLE_TIMEOUT_SECONDS)
        unlocked_idle = state == (False, True)
        phase_totals[phase] += delta
        phase_locked_samples[phase] += int(state[0])
        phase_idle_samples[phase] += int(unlocked_idle)
        # The idle and activity phases use nominal boundaries. Count a tail
        # of the planned idle period separately until the first fresh input.
        if phase_index == 3 and not preflight:
            if previous_phase == phase_names[2]:
                idle_tail_open = previous_state == (False, True)
            idle_tail_open = idle_tail_open and unlocked_idle
            late_idle_samples += int(idle_tail_open)
        if preflight and phase_index == 2 and unlocked_idle:
            if idle_streak:
                credited_while_already_idle += delta
            idle_streak += 1
            longest_idle_streak = max(longest_idle_streak, idle_streak)
        else:
            idle_streak = 0
        if phase != previous_phase:
            print(f"t={elapsed:.1f}s {phase_messages[phase_index]}", flush=True)
            previous_phase = phase
        if state != previous_state:
            print(f"t={elapsed:.1f}s locked={state[0]} idle_over_300={state[1]} "
                  f"idle_seconds={signals['idle_seconds']:.1f} counted={counter.total_active_seconds:.1f}", flush=True)
            previous_state = state
        if idle_only and elapsed >= next_idle_report:
            print(f"Idle VM t={elapsed:.1f}s input_age={signals['idle_seconds']:.1f}s "
                  f"locked={state[0]} counted={counter.total_active_seconds:.1f}", flush=True)
            next_idle_report += 30
        if collect_only and elapsed >= next_live_report:
            print(f"Tiến độ {int(elapsed) // 60:02d}/60 phút; counted={counter.total_active_seconds:.1f}s", flush=True)
            next_live_report += 60
        next_sample += USAGE_SAMPLE_INTERVAL_SECONDS
        delay = max(0.0, next_sample - time.monotonic())
        time.sleep(min(delay, max(0.0, finish_at - (time.monotonic() - start))))

    wall_elapsed = time.time() - wall_start
    monotonic_elapsed = time.monotonic() - start
    measured = counter.total_active_seconds
    print("Kết thúc lấy mẫu." if collect_only or preflight else
          "Kết thúc lấy mẫu. Dừng đồng hồ độc lập và ghi số giây.")
    print(f"Counter active time: {measured:.1f} seconds")
    for phase in (phase_names[2:] if idle_only else phase_names):
        print(
            f"Phase {phase}: counted={phase_totals[phase]:.1f}s; "
            f"locked_samples={phase_locked_samples[phase]}; "
            f"long_idle_samples={phase_idle_samples[phase]}"
        )
    if preflight:
        print(f"Wall elapsed: {wall_elapsed:.2f}s; monotonic elapsed: {monotonic_elapsed:.2f}s")
        print(f"Longest unlocked idle streak: {longest_idle_streak} samples; "
              f"credited after the threshold sample: {credited_while_already_idle:.2f}s")
        require(abs(wall_elapsed - monotonic_elapsed) <= 2, "Windows clocks disagree by more than two seconds")
        active_phase, locked_phase, idle_phase, resumed_phase = phase_names
        if idle_only:
            require(phase_locked_samples[idle_phase] == 0, "VM locked during the unlocked idle check")
        else:
            require(phase_totals[active_phase] >= 10, "Preflight did not count initial active use")
            require(phase_locked_samples[locked_phase] >= 290 and phase_totals[locked_phase] <= 10,
                    "Preflight did not observe near-continuous lock over the five-minute phase")
        require(longest_idle_streak >= 15, "Preflight observed fewer than 15 consecutive unlocked idle samples")
        require(phase_totals[idle_phase] >= 270 and credited_while_already_idle <= 1,
                "Preflight detected incorrect usage accounting around the idle cutoff")
        require(phase_totals[resumed_phase] >= 10, "Preflight did not resume counting after input")
        print("TASK-045 real VM idle check: PASS" if idle_only else "TASK-045 real VM preflight: PASS")
        return
    if collect_only:
        print(f"Guest wall elapsed: {wall_elapsed:.2f}s; guest monotonic elapsed: {monotonic_elapsed:.2f}s")
        print(f"Guest collection finished UTC: {datetime.now(timezone.utc).isoformat()}")
        print(f"Planned idle tail samples at start of active phase: {late_idle_samples}")
        print("TASK-045 live-hour samples collected. Independent reference pending.")
        return
    elapsed = read_stopwatch_seconds("Mốc kết thúc: ", maximum=7200)
    locked_at = read_stopwatch_seconds("Mốc khóa: ", maximum=elapsed)
    unlocked_at = read_stopwatch_seconds("Mốc mở khóa: ", minimum=locked_at, maximum=elapsed)
    last_input_at = read_stopwatch_seconds("Mốc thao tác cuối trước khi để yên: ", minimum=unlocked_at, maximum=elapsed)
    resumed_at = read_stopwatch_seconds("Mốc thao tác lại: ", minimum=last_input_at, maximum=elapsed)
    verify_hour_reference(
        measured=measured,
        locked_samples=phase_locked_samples[phase_names[1]],
        long_idle_samples=phase_idle_samples[phase_names[2]],
        unexpected_idle_samples=phase_idle_samples[phase_names[0]] + phase_idle_samples[phase_names[3]],
        planned_idle_tail_samples=late_idle_samples,
        elapsed=elapsed, locked_at=locked_at, unlocked_at=unlocked_at,
        last_input_at=last_input_at, resumed_at=resumed_at,
    )


def verify_hour_reference(*, measured: float, locked_samples: int, long_idle_samples: int,
                          unexpected_idle_samples: int, planned_idle_tail_samples: int = 0,
                          elapsed: float, locked_at: float, unlocked_at: float,
                          last_input_at: float, resumed_at: float,
                          reference_uncertainty: float = 0.0) -> None:
    require(math.isfinite(measured) and measured >= 0, "Invalid usage-counter observation")
    require(math.isfinite(reference_uncertainty) and reference_uncertainty >= 0,
            "Invalid independent reference uncertainty")
    require(0 <= locked_at <= unlocked_at <= last_input_at <= resumed_at <= elapsed <= 7200,
            "Independent stopwatch marks are out of order")
    locked_seconds = unlocked_at - locked_at
    expected = independent_active_time(elapsed, locked_at, unlocked_at, last_input_at, resumed_at)
    error = abs(measured - expected)
    print(f"Independent elapsed time: {elapsed:.1f} seconds")
    print(f"Independent expected active time: {expected:.1f} seconds")
    print(f"Independent locked time: {locked_seconds:.1f} seconds")
    print(f"Independent idle time excluded: {elapsed - locked_seconds - expected:.1f} seconds")
    print(f"Absolute error: {error:.1f} seconds")
    if reference_uncertainty:
        print(f"Independent reference error bound: {reference_uncertainty:.1f} seconds")
    require(abs(elapsed - 3600) + reference_uncertainty <= 30,
            "Independent stopwatch did not confirm a one-hour run")
    planned_lock_overlap = max(0, min(1200, unlocked_at) - max(900, locked_at))
    require(planned_lock_overlap - reference_uncertainty >= 240,
            "Stopwatch did not confirm the planned locked phase")
    require(locked_samples >= min(300, planned_lock_overlap + reference_uncertainty) - 10,
            "Windows did not report locked across the expected interval during minutes 15–20")
    require(long_idle_samples > 0,
            "No unlocked idle time over five minutes was observed during minutes 20–30")
    allowable_idle_tail = math.ceil(max(0.0, resumed_at - 1800) + reference_uncertainty)
    require(0 <= planned_idle_tail_samples <= allowable_idle_tail,
            "The planned idle tail exceeds the independently recorded resume time")
    require(unexpected_idle_samples == planned_idle_tail_samples,
            "The active phases contained idle time over five minutes; the prescribed schedule was interrupted")
    require(error + reference_uncertainty <= 30,
            f"Live one-hour counter error plus reference uncertainty exceeded 30 seconds: "
            f"{error + reference_uncertainty:.1f}")
    print("TASK-045 live one-hour verification: PASS")


def independent_active_time(elapsed: float, locked_at: float, unlocked_at: float,
                            last_input_at: float, resumed_at: float) -> float:
    return elapsed - (unlocked_at - locked_at) - max(0.0, resumed_at - last_input_at - IDLE_TIMEOUT_SECONDS)


def verify_host_reference(path: Path) -> None:
    """Score guest totals against intervals observed on the host clock."""
    reference = json.loads(path.read_text(encoding="utf-8-sig"))
    midpoint = {}
    uncertainty_seconds = 0.0
    for mark in ("start", "lock", "unlock", "last_input", "resume", "finish"):
        earliest, latest = reference["host_marks_utc_ms"][mark]
        require(math.isfinite(earliest) and math.isfinite(latest) and 0 < earliest <= latest,
                f"Invalid independent host timestamp bounds for {mark}")
        midpoint[mark] = (earliest + latest) / 2
        uncertainty_seconds += (latest - earliest) / 2000

    def seconds_after_start(mark: str) -> float:
        return (midpoint[mark] - midpoint["start"]) / 1000

    counter = reference["guest_observations"]
    verify_hour_reference(
        measured=counter["measured_seconds"],
        locked_samples=counter["lock_phase_samples"],
        long_idle_samples=counter["idle_phase_long_samples"],
        unexpected_idle_samples=counter["active_phase_long_idle_samples"],
        planned_idle_tail_samples=counter.get("planned_idle_tail_samples", 0),
        elapsed=seconds_after_start("finish"), locked_at=seconds_after_start("lock"),
        unlocked_at=seconds_after_start("unlock"), last_input_at=seconds_after_start("last_input"),
        resumed_at=seconds_after_start("resume"), reference_uncertainty=uncertainty_seconds,
    )


def read_stopwatch_seconds(prompt: str, *, minimum: float = 0, maximum: float) -> float:
    while True:
        try:
            value = input(prompt.rstrip() + " (phút:giây hoặc số giây): ").strip().replace(",", ".")
            if ":" in value:
                minutes, remainder = value.split(":")
                part = float(remainder)
                if not minutes.isdecimal() or not 0 <= part < 60:
                    raise ValueError("invalid stopwatch time")
                seconds = int(minutes) * 60 + part
            else:
                seconds = float(value)
        except ValueError:
            seconds = -1
        if minimum <= seconds <= maximum:
            return seconds
        print(f"Nhập mốc trong khoảng {minimum:g}–{maximum:g} giây.")


def verify_activity_probe(seconds: int) -> None:
    if sys.platform != "win32":
        raise RuntimeError("--probe-seconds requires an interactive Windows session")
    from app.windows_activity import WindowsActivitySource

    print(f"Kiểm tra tín hiệu Windows trong {seconds} giây.")
    print("Có thể thao tác, khóa rồi mở lại VM để đối chiếu tín hiệu. Đây là bài kiểm tra ngắn.")
    source = WindowsActivitySource()
    counter = UsageCounter()
    start = time.monotonic()
    next_sample = start
    next_report = start
    locked_samples = 0
    long_idle_samples = 0
    previous_locked = None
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
        locked = signals["workstation_locked"]
        if now >= next_report or locked != previous_locked:
            print(
                f"t={now - start:.0f}s locked={signals['workstation_locked']} "
                f"idle={float(signals['idle_seconds']):.1f}s "
                f"counted={float(sample['total_active_seconds']):.1f}s",
                flush=True,
            )
            next_report = now + 10
        previous_locked = locked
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
    parser.add_argument("--preflight", action="store_true", help="run the short real Windows lock and idle check")
    parser.add_argument("--host-reference", type=Path, help="score one-hour VM evidence against recorded host timestamps")
    parser.add_argument(
        "--probe-seconds",
        type=int,
        metavar="N",
        help="print Windows lock/idle signals for N seconds without running the one-hour acceptance test",
    )
    args = parser.parse_args()
    if args.host_reference is not None:
        if args.preflight or args.live_hour or args.probe_seconds is not None:
            parser.error("--host-reference cannot be combined with a new live run")
        verify_host_reference(args.host_reference)
        return
    if args.preflight:
        if args.live_hour or args.probe_seconds is not None:
            parser.error("--preflight is mutually exclusive with --live-hour and --probe-seconds")
        verify_live_hour(preflight=True)
        return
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
