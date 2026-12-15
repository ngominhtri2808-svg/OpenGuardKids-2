"""Deterministic daily and weekly aggregation for parent usage reports."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.models import FalseBlockReport, RequestDecision, UsageEvent


REPORT_TZ = timezone(timedelta(hours=7), name="ICT")
WEEKDAY_NAMES = ("Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật")


def format_duration(seconds: int) -> str:
    minutes = seconds // 60
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours} giờ {minutes} phút" if minutes else f"{hours} giờ"
    return f"{minutes} phút" if minutes else f"{seconds} giây"


TIME_EVENT_NAMES = {
    "quota_warning": "Nhắc sắp hết giờ",
    "locked": "Bắt đầu khoá",
    "override_granted": "Được cộng thêm giờ",
}
TIME_EVENT_SUBJECTS = {
    "daily_quota": "Hạn mức trong ngày",
    "weekly_schedule": "Ngoài khung giờ",
    "parent_lock": "Phụ huynh bấm khoá",
    "extra_time": "Yêu cầu thêm giờ",
    "reward_task": "Nhiệm vụ thưởng giờ",
}


def build_usage_report(session: Session, child_id: str, *, today: date | None = None) -> dict[str, object]:
    """Aggregate completed app sessions into seven local days and eight weeks."""
    report_day = today or datetime.now(REPORT_TZ).date()
    current_week_start = report_day - timedelta(days=report_day.weekday())
    first_week_start = current_week_start - timedelta(weeks=7)
    local_start = datetime.combine(first_week_start, time.min, tzinfo=REPORT_TZ)
    local_end = datetime.combine(report_day + timedelta(days=1), time.min, tzinfo=REPORT_TZ)

    rows = session.execute(
        select(UsageEvent.ts, UsageEvent.duration_sec).where(
            UsageEvent.child_id == child_id,
            UsageEvent.event_type == "app_stop",
            UsageEvent.duration_sec.is_not(None),
            UsageEvent.ts >= local_start.astimezone(timezone.utc),
            UsageEvent.ts < local_end.astimezone(timezone.utc),
        )
    ).all()

    daily_totals = {report_day - timedelta(days=offset): 0 for offset in range(6, -1, -1)}
    weekly_totals = {first_week_start + timedelta(weeks=offset): 0 for offset in range(8)}
    for event_ts, duration_sec in rows:
        if duration_sec is None:
            continue
        if event_ts.tzinfo is None or event_ts.utcoffset() is None:
            event_ts = event_ts.replace(tzinfo=timezone.utc)
        local_day = event_ts.astimezone(REPORT_TZ).date()
        if local_day in daily_totals:
            daily_totals[local_day] += duration_sec
        week_day = local_day - timedelta(days=local_day.weekday())
        if week_day in weekly_totals:
            weekly_totals[week_day] += duration_sec

    daily = [
        {
            "label": f"{WEEKDAY_NAMES[day.weekday()]} {day:%d/%m}",
            "date": day.isoformat(),
            "seconds": seconds,
            "duration": format_duration(seconds),
        }
        for day, seconds in daily_totals.items()
    ]
    weekly = [
        {
            "label": f"{week_start:%d/%m}–{(week_start + timedelta(days=6)):%d/%m}",
            "week_start": week_start.isoformat(),
            "seconds": seconds,
            "duration": format_duration(seconds),
        }
        for week_start, seconds in weekly_totals.items()
    ]
    for series in (daily, weekly):
        maximum = max((int(item["seconds"]) for item in series), default=0)
        for item in series:
            seconds = int(item["seconds"])
            item["width_percent"] = round(seconds * 100 / maximum) if maximum else 0

    return {
        "daily": daily,
        "weekly": weekly,
        "daily_total": format_duration(sum(int(item["seconds"]) for item in daily)),
        "weekly_total": format_duration(sum(int(item["seconds"]) for item in weekly)),
        "has_usage": any(int(item["seconds"]) for item in daily + weekly),
    }


def build_top_apps_report(
    session: Session,
    child_id: str,
    *,
    decode_subject: Callable[[bytes, bytes, str], str],
    today: date | None = None,
) -> dict[str, object]:
    """Rank app-stop durations in the same eight-week window as TASK-064."""
    report_day = today or datetime.now(REPORT_TZ).date()
    current_week_start = report_day - timedelta(days=report_day.weekday())
    first_week_start = current_week_start - timedelta(weeks=7)
    local_start = datetime.combine(first_week_start, time.min, tzinfo=REPORT_TZ)
    local_end = datetime.combine(report_day + timedelta(days=1), time.min, tzinfo=REPORT_TZ)
    rows = session.execute(
        select(
            UsageEvent.ts,
            UsageEvent.subject_ciphertext,
            UsageEvent.subject_nonce,
            UsageEvent.subject_key_id,
            UsageEvent.duration_sec,
        ).where(
            UsageEvent.child_id == child_id,
            UsageEvent.event_type == "app_stop",
            UsageEvent.duration_sec > 0,
            UsageEvent.ts >= local_start.astimezone(timezone.utc),
            UsageEvent.ts < local_end.astimezone(timezone.utc),
        ).order_by(UsageEvent.ts, UsageEvent.id)
    ).all()

    totals: dict[str, dict[str, object]] = {}
    for event_ts, ciphertext, nonce, key_id, duration_sec in rows:
        if event_ts.tzinfo is None or event_ts.utcoffset() is None:
            event_ts = event_ts.replace(tzinfo=timezone.utc)
        local_day = event_ts.astimezone(REPORT_TZ).date()
        if local_day < first_week_start or local_day > report_day or duration_sec is None:
            continue
        app_name = decode_subject(ciphertext, nonce, key_id)
        normalized_name = app_name.casefold()
        item = totals.setdefault(normalized_name, {"name": app_name, "seconds": 0})
        item["seconds"] = int(item["seconds"]) + duration_sec

    ranked = sorted(
        totals.values(),
        key=lambda item: (-int(item["seconds"]), str(item["name"]).casefold(), str(item["name"])),
    )
    top_apps = ranked[:10]
    maximum = max((int(item["seconds"]) for item in top_apps), default=0)
    for rank, item in enumerate(top_apps, start=1):
        seconds = int(item["seconds"])
        item["rank"] = rank
        item["duration"] = format_duration(seconds)
        item["width_percent"] = round(seconds * 100 / maximum) if maximum else 0

    return {
        "apps": top_apps,
        "has_usage": bool(top_apps),
        "total_apps": len(ranked),
        "window_start": first_week_start,
        "window_end": report_day,
        "top_total": format_duration(sum(int(item["seconds"]) for item in top_apps)),
    }


def build_top_domains_report(
    session: Session,
    child_id: str,
    *,
    decode_subject: Callable[[bytes, bytes, str], str],
    today: date | None = None,
) -> dict[str, object]:
    """Rank canonical queried domains by event count in the latest eight weeks."""
    report_day = today or datetime.now(REPORT_TZ).date()
    current_week_start = report_day - timedelta(days=report_day.weekday())
    first_week_start = current_week_start - timedelta(weeks=7)
    local_start = datetime.combine(first_week_start, time.min, tzinfo=REPORT_TZ)
    local_end = datetime.combine(report_day + timedelta(days=1), time.min, tzinfo=REPORT_TZ)
    rows = session.execute(
        select(
            UsageEvent.ts,
            UsageEvent.subject_ciphertext,
            UsageEvent.subject_nonce,
            UsageEvent.subject_key_id,
        ).where(
            UsageEvent.child_id == child_id,
            UsageEvent.event_type == "domain_query",
            UsageEvent.ts >= local_start.astimezone(timezone.utc),
            UsageEvent.ts < local_end.astimezone(timezone.utc),
        ).order_by(UsageEvent.ts, UsageEvent.id)
    ).all()

    totals: dict[str, int] = {}
    for event_ts, ciphertext, nonce, key_id in rows:
        if event_ts.tzinfo is None or event_ts.utcoffset() is None:
            event_ts = event_ts.replace(tzinfo=timezone.utc)
        local_day = event_ts.astimezone(REPORT_TZ).date()
        if local_day < first_week_start or local_day > report_day:
            continue
        domain = decode_subject(ciphertext, nonce, key_id).casefold()
        totals[domain] = totals.get(domain, 0) + 1

    ranked = sorted(totals.items(), key=lambda item: (-item[1], item[0]))
    top_domains = ranked[:10]
    maximum = max((count for _, count in top_domains), default=0)
    domains = [
        {
            "rank": rank,
            "domain": domain,
            "count": count,
            "width_percent": round(count * 100 / maximum) if maximum else 0,
        }
        for rank, (domain, count) in enumerate(top_domains, start=1)
    ]

    return {
        "domains": domains,
        "has_usage": bool(domains),
        "total_domains": len(ranked),
        "total_queries": sum(totals.values()),
        "top_queries": sum(count for _, count in top_domains),
        "window_start": first_week_start,
        "window_end": report_day,
    }


def build_block_request_report(
    session: Session,
    child_id: str,
    *,
    decode_subject: Callable[[bytes, bytes, str, str], str],
    today: date | None = None,
) -> dict[str, object]:
    """Return block totals/recent blocks and the child's recent request states."""
    report_day = today or datetime.now(REPORT_TZ).date()
    current_week_start = report_day - timedelta(days=report_day.weekday())
    first_week_start = current_week_start - timedelta(weeks=7)
    local_start = datetime.combine(first_week_start, time.min, tzinfo=REPORT_TZ)
    local_end = datetime.combine(report_day + timedelta(days=1), time.min, tzinfo=REPORT_TZ)
    start_utc = local_start.astimezone(timezone.utc)
    end_utc = local_end.astimezone(timezone.utc)

    count_rows = session.execute(
        select(UsageEvent.event_type, func.count())
        .where(
            UsageEvent.child_id == child_id,
            UsageEvent.event_type.in_(("blocked_app", "blocked_domain")),
            UsageEvent.ts >= start_utc,
            UsageEvent.ts < end_utc,
        )
        .group_by(UsageEvent.event_type)
    ).all()
    block_counts = {"blocked_app": 0, "blocked_domain": 0}
    for event_type, count in count_rows:
        block_counts[event_type] = count

    block_rows = session.execute(
        select(UsageEvent)
        .where(
            UsageEvent.child_id == child_id,
            UsageEvent.event_type.in_(("blocked_app", "blocked_domain")),
            UsageEvent.ts >= start_utc,
            UsageEvent.ts < end_utc,
        )
        .order_by(desc(UsageEvent.ts), desc(UsageEvent.id))
        .limit(100)
    ).scalars().all()
    blocks = []
    for event in block_rows:
        event_ts = event.ts
        if event_ts.tzinfo is None or event_ts.utcoffset() is None:
            event_ts = event_ts.replace(tzinfo=timezone.utc)
        blocks.append(
            {
                "kind": "Ứng dụng" if event.event_type == "blocked_app" else "Tên miền",
                "subject": decode_subject(
                    event.subject_ciphertext,
                    event.subject_nonce,
                    event.subject_key_id,
                    "usage_events.subject",
                ),
                "occurred_at": event_ts.astimezone(REPORT_TZ).strftime("%d/%m/%Y %H:%M:%S"),
                "device_id": event.device_id,
            }
        )

    time_rows = session.execute(
        select(UsageEvent)
        .where(
            UsageEvent.child_id == child_id,
            UsageEvent.event_type.in_(tuple(TIME_EVENT_NAMES)),
            UsageEvent.ts >= start_utc,
            UsageEvent.ts < end_utc,
        )
        .order_by(desc(UsageEvent.ts), desc(UsageEvent.id))
        .limit(50)
    ).scalars().all()
    time_events = []
    for event in time_rows:
        event_ts = event.ts if event.ts.tzinfo is not None else event.ts.replace(tzinfo=timezone.utc)
        subject = decode_subject(
            event.subject_ciphertext, event.subject_nonce, event.subject_key_id, "usage_events.subject",
        )
        duration = f" · {format_duration(event.duration_sec)}" if event.duration_sec else ""
        time_events.append({
            "title": TIME_EVENT_NAMES[event.event_type],
            "detail": TIME_EVENT_SUBJECTS.get(subject, subject) + duration,
            "occurred_at": event_ts.astimezone(REPORT_TZ).strftime("%d/%m/%Y %H:%M:%S"),
        })

    request_rows = session.execute(
        select(UsageEvent, RequestDecision.decision)
        .outerjoin(RequestDecision, RequestDecision.unlock_request_event_id == UsageEvent.id)
        .where(
            UsageEvent.child_id == child_id,
            UsageEvent.event_type == "unlock_request",
            UsageEvent.ts >= start_utc,
            UsageEvent.ts < end_utc,
        )
        .order_by(desc(UsageEvent.ts), desc(UsageEvent.id))
        .limit(100)
    ).all()
    requests = []
    for event, decision in request_rows:
        event_ts = event.ts
        if event_ts.tzinfo is None or event_ts.utcoffset() is None:
            event_ts = event_ts.replace(tzinfo=timezone.utc)
        subject = decode_subject(
            event.subject_ciphertext,
            event.subject_nonce,
            event.subject_key_id,
            "usage_events.subject",
        )
        is_extra_time = subject == "extra_time" and event.duration_sec == 900
        requests.append(
            {
                "kind": "Xin thêm 15 phút" if is_extra_time else "Yêu cầu thiết bị",
                "subject": "15 phút" if is_extra_time else subject,
                "status": decision or "pending",
                "requested_at": event_ts.astimezone(REPORT_TZ).strftime("%d/%m/%Y %H:%M:%S"),
                "device_id": event.device_id,
                "note_kind": "extra_time",
                "ref_id": str(event.id),
                "sort_at": event_ts,
            }
        )

    false_block_rows = session.execute(
        select(FalseBlockReport, RequestDecision.decision)
        .outerjoin(RequestDecision, RequestDecision.false_block_report_id == FalseBlockReport.id)
        .where(
            FalseBlockReport.child_id == child_id,
            FalseBlockReport.created_at >= start_utc,
            FalseBlockReport.created_at < end_utc,
        )
        .order_by(desc(FalseBlockReport.created_at), desc(FalseBlockReport.id))
        .limit(100)
    ).all()
    for report, decision in false_block_rows:
        created_at = report.created_at
        if created_at.tzinfo is None or created_at.utcoffset() is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        requests.append(
            {
                "kind": "Báo chặn nhầm",
                "subject": decode_subject(
                    report.domain_ciphertext,
                    report.domain_nonce,
                    report.domain_key_id,
                    "false_block_reports.domain",
                ),
                "status": decision or report.status,
                "requested_at": created_at.astimezone(REPORT_TZ).strftime("%d/%m/%Y %H:%M:%S"),
                "device_id": report.device_id,
                "note_kind": "false_block",
                "ref_id": report.id,
                "sort_at": created_at,
            }
        )

    # Keep the combined request list newest-first after merging two storage tables.
    requests.sort(key=lambda item: item["sort_at"], reverse=True)
    requests = requests[:100]
    for item in requests:
        item.pop("sort_at", None)
    return {
        "blocked_app_count": block_counts["blocked_app"],
        "blocked_domain_count": block_counts["blocked_domain"],
        "blocked_total": sum(block_counts.values()),
        "blocks": blocks,
        "time_events": time_events,
        "requests": requests,
        "has_blocks": bool(blocks),
        "has_requests": bool(requests),
        "window_start": first_week_start,
        "window_end": report_day,
    }


def daily_columns(daily: list[dict[str, object]], limits: dict[str, int | None]) -> list[dict[str, object]]:
    """Seven columns for the parent chart: use against the daily limit.

    ``limits`` maps each ISO date to that day's limit in seconds under the
    current policy (``None`` when no quota is set). Heights share one scale,
    the larger of the longest day and the highest limit, so the limit line
    and the bars can be compared directly.
    """
    scale = max(
        [int(item["seconds"]) for item in daily] + [limit for limit in limits.values() if limit],
        default=0,
    )
    columns = []
    for item in daily:
        seconds = int(item["seconds"])
        limit = limits.get(str(item["date"]))
        label = str(item["label"])
        weekday, _, day = label.rpartition(" ")
        columns.append({
            "weekday": "CN" if weekday == "Chủ nhật" else weekday.replace("Thứ ", "T"),
            "day": day,
            "duration": item["duration"],
            "short": _short_duration(seconds),
            "height_percent": round(seconds * 100 / scale) if scale else 0,
            "limit_percent": round(limit * 100 / scale) if limit and scale else None,
            "limit_text": format_duration(limit) if limit else None,
            "over": bool(limit) and seconds > int(limit or 0),
            "aria": (
                f"{label}: {item['duration']}"
                + (f", hạn mức {format_duration(limit)}" if limit else ", chưa đặt hạn mức")
                + (", vượt hạn mức" if limit and seconds > limit else "")
            ),
        })
    return columns


def _short_duration(seconds: int) -> str:
    """Compact label above a chart column, e.g. ``1g25`` or ``40p``."""
    minutes = seconds // 60
    if minutes >= 60:
        return f"{minutes // 60}g{minutes % 60:02d}"
    if minutes:
        return f"{minutes}p"
    return "<1p" if seconds else "0"
