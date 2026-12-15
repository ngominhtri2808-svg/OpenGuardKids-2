"""Say what one rule change means for the child: only the parts that differ, in short rows.

A row is ``{"what", "now", "was", "app"}``. ``was`` is empty when there is nothing useful to
compare with; ``app`` marks ``what`` as a program name that the page shows with its usual name.
"""

from __future__ import annotations

from itertools import groupby

_DAYS = ("Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật")
_CATEGORIES = {
    "education": "Trang giáo dục", "entertainment": "Trang giải trí", "social": "Mạng xã hội",
    "games": "Trang trò chơi", "age_inappropriate": "Trang không hợp lứa tuổi",
}
_ACCESS = {"ALLOW": "được mở", "LIMIT": "mở trong giờ cho phép", "BLOCK": "bị chặn"}
_MAX_ROWS = 12


def _row(what: str, now: str, was: str = "", *, app: bool = False) -> dict[str, object]:
    return {"what": what, "now": now, "was": was, "app": app}


def _minutes(value: object) -> str:
    if value is None:
        return "không giới hạn"
    hours, minutes = divmod(int(value), 60)
    return " ".join(part for part in (f"{hours} giờ" if hours else "", f"{minutes} phút" if minutes or not hours else "")
                    if part)


def _hours(row: list[object]) -> str:
    ranges, position = [], 0
    for allowed, cells in groupby(row, key=bool):
        size = len(list(cells))
        if allowed:
            start, end = position * 30, (position + size) * 30
            ranges.append(f"{start // 60:02d}:{start % 60:02d} – {end // 60:02d}:{end % 60:02d}")
        position += size
    if ranges == ["00:00 – 24:00"]:
        return "cả ngày"
    return ", ".join(ranges) or "không dùng máy"


def _schedule_rows(before: dict, after: dict) -> list[dict[str, object]]:
    old, new = before.get("days") or [], after.get("days") or []
    changes = [
        (index, _hours(row), _hours(old[index]) if index < len(old) else "")
        for index, row in enumerate(new[:7])
    ]
    rows = []
    # Neighbouring days with the same change share one row.
    for (now, was), group in groupby(changes, key=lambda item: item[1:]):
        days = [index for index, _, _ in group]
        if now != was:
            name = _DAYS[days[0]] if len(days) == 1 else f"{_DAYS[days[0]]} đến {_DAYS[days[-1]]}"
            rows.append(_row(name, now, was))
    return rows


def _application_rows(before: dict, after: dict) -> list[dict[str, object]]:
    words = {"allow": "được dùng", "block": "bị chặn"}

    def rules(value: dict) -> dict[str, str]:
        return {str(rule.get("process_name")): words.get(str(rule.get("action")), "") for rule in value.get("rules") or []}

    old, new = rules(before), rules(after)
    rows = [_row(name, new.get(name, "theo luật chung"), old.get(name, ""), app=True)
            for name in [*new, *(name for name in old if name not in new)] if new.get(name) != old.get(name)]
    for key, label, default in (("study_limit_minutes", "Nhóm học tập mỗi ngày", None),
                                ("games_limit_minutes", "Nhóm trò chơi mỗi ngày", 45)):
        now, was = after.get(key, default), before.get(key, default)
        if now != was:
            rows.append(_row(label, _minutes(now), _minutes(was)))
    return rows


def _site_rows(before: dict, after: dict) -> list[dict[str, object]]:
    def sites(value: dict) -> dict[str, str]:
        return {**{site: "bị chặn" for site in value.get("blocked_domains") or []},
                **{site: "luôn mở được" for site in value.get("allowed_domains") or []}}

    old, new = sites(before), sites(after)
    return [_row(site, new.get(site, "theo luật chung"), old.get(site, ""))
            for site in [*new, *(site for site in old if site not in new)] if new.get(site) != old.get(site)]


def _protection_rows(before: dict, after: dict) -> list[dict[str, object]]:
    old, new = before.get("category_filter") or {}, after.get("category_filter") or {}
    rows = [
        _row(label, _ACCESS.get(new.get(code), "không lọc"), _ACCESS.get(old.get(code), ""))
        for code, label in _CATEGORIES.items() if new.get(code) != old.get(code)
    ]

    def always(value: dict) -> set[str]:
        safety = value.get("safety_exception_policy") or {}
        return {*safety.get("school_portal_domains", []), *safety.get("rescue_service_domains", [])}

    rows.extend(_row(site, "luôn mở được") for site in sorted(always(after) - always(before)))
    rows.extend(_row(site, "theo luật chung", "luôn mở được") for site in sorted(always(before) - always(after)))
    return rows


def change_rows(action: str, before: dict | None, after: dict | None) -> list[dict[str, object]]:
    """Rows for one audited change; empty when this kind has no finer description."""
    old, new = before or {}, after or {}
    if action == "child.manual_lock":
        return [_row("Trò chơi", "đang khoá" if new.get("locked") else "đã mở lại")]
    old_value, new_value = old.get("value") or {}, new.get("value") or {}
    if action == "policy.quota.update":
        rows = []
        for key, label in (("weekday_minutes", "Ngày thường"), ("weekend_minutes", "Cuối tuần")):
            if new_value.get(key) != old_value.get(key):
                rows.append(_row(label, _minutes(new_value[key]) if key in new_value else "không giới hạn",
                                 _minutes(old_value[key]) if key in old_value else ""))
    else:
        build = {"policy.weekly_schedule.update": _schedule_rows, "policy.applications.update": _application_rows,
                 "policy.domains.update": _site_rows, "policy.protection.update": _protection_rows}.get(action)
        rows = build(old_value, new_value) if build else []
    if len(rows) > _MAX_ROWS:
        rows = [*rows[:_MAX_ROWS], _row(f"và {len(rows) - _MAX_ROWS} mục khác", "")]
    return rows
