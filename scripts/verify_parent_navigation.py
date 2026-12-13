"""Verify the shared parent sidebar and the weekly schedule helpers.

Renders every parent page through the isolated demo app (synthetic data only)
and checks that each page carries the shared sidebar, marks exactly one active
entry, scopes child links to the page's own child, and that the schedule page
keeps its 7 x 48 matrix with presets, day totals and the phone day picker.
Also checks the real audit route now passes the child's name to the sidebar.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import asyncio

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.dashboard_demo import app  # noqa: E402

PAGES = {
    "/quota-preview": "/parent/children/demo-child-1/quota",
    "/schedule-preview": "/parent/children/demo-child-1/schedule",
    "/applications-preview": "/parent/children/demo-child-1/applications",
    "/domains-preview": "/parent/children/demo-child-1/domains",
    "/usage-preview": "/parent/children/demo-child-1/usage",
    "/top-apps-preview": "/parent/children/demo-child-1/usage/apps",
    "/top-domains-preview": "/parent/children/demo-child-1/usage/domains",
    "/blocks-requests-preview": "/parent/children/demo-child-1/reports/blocks",
    "/extra-time-preview": "/parent/children/demo-child-1/requests",
    "/false-block-preview": "/parent/children/demo-child-1/requests",
    "/audit-preview": "/parent/children/demo-child-1/audit",
    "/parent/children/demo-child-1/reward-tasks/page": "/parent/children/demo-child-1/reward-tasks/page",
    "/install-preview": "/parent/children/demo-child-1/install",
    "/totp-preview": "/auth/totp",
}


def check(ok: bool, message: str) -> None:
    if not ok:
        raise AssertionError(message)


class _Client:
    """Minimal in-process ASGI GET (the runtime ships without httpx)."""

    def get(self, path: str) -> SimpleNamespace:
        return asyncio.run(self._get(path))

    async def _get(self, path: str) -> SimpleNamespace:
        scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "GET",
                 "scheme": "http", "path": path, "raw_path": path.encode(), "query_string": b"",
                 "root_path": "", "headers": [(b"host", b"127.0.0.1:8765")],
                 "client": ("127.0.0.1", 50000), "server": ("127.0.0.1", 8765)}
        status, chunks = 0, []

        async def receive() -> dict:
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message: dict) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            elif message["type"] == "http.response.body":
                chunks.append(message.get("body", b""))

        await app(scope, receive, send)
        check(status == 200, f"{path}: HTTP {status}")
        text = b"".join(chunks).decode("utf-8")
        return SimpleNamespace(text=text, status_code=status, json=lambda: json.loads(text))


def main() -> None:
    client = _Client()
    tokens = (PROJECT_ROOT / "static/css/tokens.css").read_text(encoding="utf-8")
    parent_css = (PROJECT_ROOT / "static/css/parent.css").read_text(encoding="utf-8")
    for page, active_href in PAGES.items():
        html = client.get(page).text
        check('<body class="with-sidebar">' in html and 'class="og-sidebar"' in html, f"{page}: sidebar missing")
        active = re.findall(r'<a href="([^"]+)" class="active" aria-current="page">', html)
        check(active == [active_href], f"{page}: active entry {active} != {active_href}")
        child_links = set(re.findall(r'href="/parent/children/([^/"]+)/', html))
        check(child_links <= {"demo-child-1"}, f"{page}: links to another child {child_links}")
        check("/static/css/tokens.css?v=" in html and "/static/css/parent.css?v=" in html, f"{page}: theme missing")
    print(f"Shared sidebar on {len(PAGES)} parent pages, one active entry, child-scoped links: PASS")

    # /auth/totp is served without Jinja, so its copy of the shell must stay plain and current.
    from app.dashboard_demo import templates
    page = templates.env.from_string('{% extends "_parent_base.html" %}{% set nav_active = "security" %}').render()
    raw = (PROJECT_ROOT / "templates/parent_totp.html").read_text(encoding="utf-8")
    check("{%" not in raw and "{{" not in raw, "parent_totp.html is served without Jinja")
    for part in (r"<aside.*?</aside>", r'<nav class="og-tabbar".*?</nav>'):
        check(re.search(part, page, re.S).group(0) == re.search(part, raw, re.S).group(0), "parent_totp.html menu differs from the shared menu")
    used = set()
    for source in [*(PROJECT_ROOT / "templates").glob("*.html"), *(PROJECT_ROOT / "static/js").glob("*.js")]:
        used |= set(re.findall(r"icons\.svg#([a-z-]+)", source.read_text(encoding="utf-8")))
    for path in [*PAGES, "/parent-preview", "/child-report-preview", "/child-history-preview", "/"]:
        used |= set(re.findall(r"icons\.svg#([a-z-]+)", client.get(path).text))
    sprite = set(re.findall(r'<symbol id="([a-z-]+)"', (PROJECT_ROOT / "static/icons.svg").read_text(encoding="utf-8")))
    check(used <= sprite, f"icons missing from icons.svg: {used - sprite}")
    print("Static two-step page repeats the shared menu exactly; every icon exists: PASS")

    html = client.get("/audit-preview").text
    check('<span class="og-child-name">Minh Anh</span>' in html, "audit sidebar lacks child name")
    source = (PROJECT_ROOT / "app/routes/parent_audit.py").read_text(encoding="utf-8")
    check('"child_name": child_name' in source and 'purpose="children.display_name"' in source,
          "real audit route does not pass the decrypted child name")
    print("Audit page shows the child's name in the sidebar: PASS")

    html = client.get("/schedule-preview").text
    check(html.count('type="checkbox" data-slot=') == 7 * 48, "schedule matrix is not 7 x 48")
    for preset in ("all", "after-school", "daytime", "none", "copy-monday"):
        check(f'data-preset="{preset}"' in html, f"preset {preset} missing")
    check(html.count('class="day-total"') == 7 and html.count("data-show-day=") == 7, "day totals or phone tabs missing")
    check('aria-label="Thứ Hai, 17:00–17:30"' in html and 'aria-label="Chủ Nhật, 23:30–00:00"' in html,
          "cells lack readable time labels")
    check("body: {days}" in html, "save payload changed")
    print("Schedule: 7x48 matrix, 5 presets, day totals, phone day picker, readable cell labels: PASS")

    # The allowed colour must not be the red used for blocking, and the first allowed hour must be visible.
    check("--allowed: var(--c-primary)" in parent_css and "--c-primary: #0b6e69" in tokens and "reveal();" in html and html.count('class="hour" scope="colgroup"') == 24,
          "schedule colour, hour header or first-hour scroll missing")
    print("Schedule: teal means allowed, 24 hour headers, opens at the first allowed hour: PASS")

    check('id="time-from"' in html and 'id="time-to"' in html and html.count('data-range="') == 3
          and '<option value="48">24:00</option>' in html and html.count('class="day-ranges"') == 7,
          "from-to time picker missing")
    print("Schedule: from-to picker with allow-only, add and block, per-day range summary: PASS")

    def bottom_bar(page: str) -> str:
        found = re.search(r'<nav class="og-tabbar".*?</nav>', client.get(page).text, re.S)
        check(found is not None and found.group(0).count('class="og-tab') >= 3, f"{page}: phone bottom bar missing")
        return found.group(0)

    for page in PAGES:
        bottom_bar(page)
    for path in ("requests", "schedule", "usage"):
        check(f'href="/parent/children/demo-child-1/{path}"' in bottom_bar("/schedule-preview"), f"bottom bar lacks {path}")
    bar = bottom_bar("/parent-preview")
    check('href="#quick-review"' in bar and "demo-child-1/schedule" in bar and "demo-child-2/schedule" in bar,
          "dashboard bottom bar must open quick review and let the parent choose the child")
    print("Phone bottom bar on every parent page; several children open a chooser: PASS")

    html = client.get("/extra-time-preview").text
    waiting, decided = html.split("Đã xử lý</h2>")
    check("Chờ bạn duyệt</h2>" in waiting and waiting.count('<article class="card request" data-kind=') == 3
          and all(f'<article class="card request" data-kind="{kind}"' in waiting for kind in ("extra_time", "false_block", "reward"))
          and decided.count("card request done") == 5, "requests page must list all three kinds, waiting ones first")
    for base in ("requests/extra-time/101/", "requests/false-block/205/", "reward-tasks/demo-task-1/"):
        check(f'data-url="/parent/children/demo-child-1/{base}"' in waiting, f"decision address {base} missing")
    check(html.count('type="button" data-kind="') == 4 and html.count("data-decision=") >= 6, "request filter missing")
    print("Requests: extra time, false blocks and rewards on one page, waiting first, filter by kind: PASS")

    names = client.get("/parent/child-names").json()["children"]
    check([set(child) for child in names] == [{"id", "name", "pending"}] * 2, "child switcher data changed")
    check(all(client.get(page).text.count('data-child-switch="demo-child-1" hidden') == 1
              for page in PAGES if page != "/totp-preview"), "child switcher missing")
    check('data-unsaved="tbody input"' in client.get("/schedule-preview").text
          and 'data-unsaved="input"' in client.get("/quota-preview").text
          and 'data-unsaved=".app-id' in client.get("/applications-preview").text
          and 'id="protection-form" data-unsaved=' in client.get("/domains-preview").text, "unsaved notice missing")
    html = client.get("/schedule-preview").text
    check(0 < html.index('id="time-from"') < html.index('<details class="presets"') < html.index('data-preset="all"'),
          "time picker must come before the foldable presets")
    print("Child switcher on child pages; every settings form says when changes are not saved: PASS")

    for page in list(PAGES) + ["/parent-preview"]:
        check(client.get(page).text.count("data-tools-toggle") == 1, f"{page}: phone menu button missing")
    for name in ("parent_requests", "parent_false_block_reports", "parent_dashboard_real"):
        source = (PROJECT_ROOT / f"templates/{name}.html").read_text(encoding="utf-8")
        check("toLocale" not in source, f"{name}: dates must be written by ui.js")
        check(name == "parent_dashboard_real" or 'class="local-time"' in source, f"{name}: times are not formatted")
    # The pairing code's expiry time moved from dashboard.js to the shared pairing.js.
    check("toLocale" not in (PROJECT_ROOT / "static/js/dashboard.js").read_text(encoding="utf-8"), "dashboard.js formats its own dates")
    for name in ("ui", "pairing"):
        source = (PROJECT_ROOT / f"static/js/{name}.js").read_text(encoding="utf-8")
        check("toLocaleString()" not in source and "toLocaleTimeString()" not in source and '"vi-VN"' in source,
              f"{name}.js: dates depend on the browser language")
    from app.schemas.events import _MULTI_LABEL_PUBLIC_SUFFIXES
    html = client.get("/domains-preview").text
    in_page = set(re.search(r'const suffixes=new Set\("([^"]+)"', html).group(1).split())
    check(in_page == _MULTI_LABEL_PUBLIC_SUFFIXES, "website page and server disagree on multi-label suffixes")
    check('id="new-site"' in html and 'data-add="blocked"' in html and 'data-add="allowed"' in html
          and "body: {blocked_domains,allowed_domains}" in html, "website list editor or payload changed")
    for template in (PROJECT_ROOT / "templates").glob("*.html"):
        check("tên miền" not in template.read_text(encoding="utf-8").lower(), f"{template.name}: jargon 'tên miền'")
    print("Phone menu, Vietnamese dates, website list editor and plain wording: PASS")

    html = client.get("/parent-preview").text
    check('href="#child-demo-child-1"' in html and 'id="child-demo-child-1"' in html, "dashboard child anchors missing")
    check(html.count('class="setting-group ') == 2 * 3, "dashboard setting groups missing")
    print("Dashboard: child anchors and grouped settings for every child: PASS")
    html = client.get("/parent-preview").text
    more = html[html.index('<div class="more-links">'):html.index('<div class="danger-zone">')]
    check("delete-button" not in more and html.count('<div class="danger-zone">') == 2, "delete button not separated")
    print("Delete-data button sits alone in a danger zone below profile links: PASS")

    pages = list(PAGES) + ["/parent-preview", "/login-preview", "/register-preview"]
    for page in pages:
        check('<script src="/static/js/ui.js?v=' in client.get(page).text, f"{page}: ui.js missing")
    for page in list(PAGES) + ["/parent-preview"]:
        check("data-theme-toggle" in client.get(page).text, f"{page}: theme toggle missing")
    script = (PROJECT_ROOT / "static/js/ui.js").read_text(encoding="utf-8")
    check('const KEY = "ogk-theme"' in script and "localStorage.setItem(KEY, next)" in script, "theme not persisted")
    check(script.count("localStorage.setItem") == 1, "ui.js stores more than the theme")
    check('stack.setAttribute("aria-hidden", "true")' in script and script.count("fetch(") == 1
          and 'credentials: "same-origin"' in script and "XMLHttpRequest" not in script,
          "toasts must not duplicate announcements; OGK.api is the only sender")
    check('html[data-theme="dark"]' in tokens and ".og-toast-error" in parent_css, "dark/toast CSS missing")
    print(f"Toast + dark-mode script on {len(pages)} pages, toggle on every sidebar, only theme stored locally: PASS")

    html = client.get("/register-preview").text
    check('class="art-panel"' in html and 'class="family-art"' in html, "register illustration missing")
    for needle in ('id="registration-form"', 'id="email"', 'id="password"', 'id="password-confirmation"',
                   'id="message" role="status"', 'api("/auth/csrf"', 'api("/auth/register"', "Email chưa được xác minh"):
        check(needle in html, f"register page lost {needle}")
    print("Register page has the family illustration and keeps its form, CSRF and lab notice: PASS")

    # Item 5: the demo answers the sign-in calls, so its pages log no 404/401.
    session = client.get("/auth/session")
    check(session.status_code == 200 and session.json() == {"authenticated": False}, "demo /auth/session")
    check(client.get("/auth/csrf").json() == {"csrf_token": "demo"}, "demo /auth/csrf")
    login = (PROJECT_ROOT / "templates/parent_login.html").read_text(encoding="utf-8")
    check(".authenticated !== false" in login, "login page must stay on the form when the demo says signed out")
    print("Demo sign-in endpoints answer without errors; login stays on the form: PASS")

    # Item 6: lab wording follows OGK_ENVIRONMENT (lab by default).
    import os
    from app.deployment import environment, render_static_page
    raw = (PROJECT_ROOT / "templates/parent_register.html").read_text(encoding="utf-8")
    saved = os.environ.pop("OGK_ENVIRONMENT", None)
    try:
        check(environment() == "lab", "default environment must be lab")
        lab = render_static_page(raw)
        check("bản lab" in lab and "máy lab" in lab and "ogk:" not in lab, "lab wording missing in lab mode")
        check("Môi trường lab" in client.get("/parent-preview").text, "lab pill missing in lab mode")
        os.environ["OGK_ENVIRONMENT"] = "production"
        prod = render_static_page(raw)
        check("lab" not in prod.replace("label", "").replace("aria-labelledby", "") and "ogk:" not in prod, "lab wording left in production")
        check("Email chưa được xác minh" in prod and "máy chủ" in prod, "production wording missing")
        check("Môi trường lab" not in client.get("/parent-preview").text, "lab pill shown in production")
        os.environ["OGK_ENVIRONMENT"] = "anything-else"
        check(environment() == "lab", "unknown value must fall back to lab")
    finally:
        os.environ.pop("OGK_ENVIRONMENT", None)
        if saved is not None:
            os.environ["OGK_ENVIRONMENT"] = saved
    print("Lab wording follows OGK_ENVIRONMENT (default lab, production hides it): PASS")

    # Item 7: opt-in browser notice, counts only.
    for page in list(PAGES) + ["/parent-preview"]:
        html = client.get(page).text
        check("data-notify-toggle" in html and "/static/js/notify.js?v=" in html, f"{page}: notify toggle/script missing")
        check(re.search(r"data-notify-toggle[^>]*hidden", html) is not None, f"{page}: notify toggle must start hidden")
    notify = (PROJECT_ROOT / "static/js/notify.js").read_text(encoding="utf-8")
    check('fetch("/parent/pending-summary"' in notify and notify.count("fetch(") == 1, "notify.js may only read the count")
    check("Notification.requestPermission()" in notify and 'read(ON_KEY) === "on"' in notify, "notice must be opt-in")
    check("previous !== null" in notify, "first answer must only set the baseline")
    summary = client.get("/parent/pending-summary").json()
    check(set(summary) == {"extra_time", "false_block", "reward", "total"}, "pending summary must hold counts only")
    check("[hidden] { display: none !important; }" in parent_css, "hidden toggle must not show")
    print("Opt-in request notice on every parent page, counts only, first poll sets baseline: PASS")

    # Item 8: 7-day columns against the daily limit.
    from app.services.usage_reports import daily_columns
    cols = daily_columns(
        [{"label": "T2 07/12", "date": "2026-12-07", "seconds": 7200, "duration": "2 giờ"},
         {"label": "T3 08/12", "date": "2026-12-08", "seconds": 1800, "duration": "30 phút"},
         {"label": "T4 09/12", "date": "2026-12-09", "seconds": 0, "duration": "0 giây"}],
        {"2026-12-07": 5400, "2026-12-08": 5400, "2026-12-09": None},
    )
    check([c["height_percent"] for c in cols] == [100, 25, 0], "column heights")
    check([c["limit_percent"] for c in cols] == [75, 75, None], "limit line positions")
    check([c["over"] for c in cols] == [True, False, False], "over-limit flags")
    check([c["short"] for c in cols] == ["2g00", "30p", "0"], "short labels")
    check("vượt hạn mức" in cols[0]["aria"] and "chưa đặt hạn mức" in cols[2]["aria"], "column aria text")
    html = client.get("/usage-preview").text
    check(html.count('class="col') >= 7 and "col-limit" in html and "Hạn mức hằng ngày" in html, "usage column chart missing")
    print("Usage page: 7 columns on one scale with the daily-limit line and over-limit colour: PASS")
    print("Parent navigation verification: PASS (demo data only)")


if __name__ == "__main__":
    main()
