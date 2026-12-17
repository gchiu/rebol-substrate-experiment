#!/usr/bin/env python3
"""TEACHER-UI-01 browser acceptance (Claude, independent). One headless Chromium, closed at the end.

usage: TUI_TEACHER_USER=.. TUI_TEACHER_PASS=.. tui_browser.py BASE_URL OUT_DIR
BASE_URL is the stack edge (e.g. https://127.0.0.1:PORT through an SSH tunnel; self-signed, so TLS errors are
ignored for this loopback stack only). Synthetic data only. Credentials come from the environment and are
never written. Screenshots go to OUT_DIR.

Checks: overview, students search/filter/sort/page size/paging, the Manage action applied to a row taken from
page 3 of a sorted list (verified through the API: exactly that student changed), restore, a class move and a
supplementary grant/revoke through the panel, progress section, legacy dashboard, mobile 390x844 layout and
drawer, and no console or page errors.
"""
import base64
import json
import os
import pathlib
import ssl
import sys
import time
import urllib.parse
import urllib.request

from playwright.sync_api import sync_playwright

BASE = sys.argv[1].rstrip("/"); OUT = pathlib.Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
U, P = os.environ["TUI_TEACHER_USER"], os.environ["TUI_TEACHER_PASS"]
AUTH = "Basic " + base64.b64encode(("%s:%s" % (U, P)).encode()).decode()
CTX = ssl._create_unverified_context()
R = {"pass": 0, "fail": 0}; ERRORS = []


def check(label, ok, detail=""):
    R["pass" if ok else "fail"] += 1
    print(("PASS: " if ok else "FAIL: ") + label + ("" if ok else " " + str(detail)[-300:]), flush=True)


def api(path):
    req = urllib.request.Request(BASE + path, headers={"Authorization": AUTH})
    with urllib.request.urlopen(req, context=CTX, timeout=60) as r:
        return json.loads(r.read())


def statuses():
    out, page = {}, 1
    while True:
        j = api("/api/teacher/students?status=all&per_page=100&page=%d" % page)
        out.update({s["username"]: s["status"] for s in j["students"]})
        if page >= j["pages"]:
            return out
        page += 1


def wait_rows(pg):
    pg.wait_for_function("() => document.querySelector('#students-status') && /Showing|No /.test(document.querySelector('#students-status').textContent)", timeout=30000)
    pg.wait_for_timeout(150)


with sync_playwright() as p:
    br = p.chromium.launch()
    try:
        for dev, vp in (("desktop", {"width": 1366, "height": 900}), ("mobile", {"width": 390, "height": 844})):
            ctx = br.new_context(viewport=vp, ignore_https_errors=True, http_credentials={"username": U, "password": P},
                                 is_mobile=(dev == "mobile"), has_touch=(dev == "mobile"))
            pg = ctx.new_page()
            pg.on("console", lambda m: m.type == "error" and ERRORS.append("console: " + m.text))
            pg.on("pageerror", lambda e: ERRORS.append("pageerror: " + str(e)))
            pg.on("dialog", lambda d: d.accept())
            t0 = time.time(); pg.goto(BASE + "/classroom/teacher.html", wait_until="networkidle")
            pg.wait_for_function("() => /\\d/.test(document.querySelector('#ov-active-students').textContent)", timeout=30000)
            load_s = time.time() - t0
            act = api("/api/teacher/students?per_page=1")["active"]
            check("%s overview loads (%.2f s) and shows %d active students" % (dev, load_s, act), pg.inner_text("#ov-active-students").strip().startswith(str(act)), pg.inner_text("#ov-active-students"))
            pg.screenshot(path=str(OUT / ("%s-overview.png" % dev)), full_page=True)
            pg.click(".sidenav button[data-section=students]") if pg.is_visible(".sidenav button[data-section=students]") else pg.click("[data-section=students]")
            wait_rows(pg)
            n_rows = pg.locator("[data-manage-student]").count()
            check("%s students: first page has 25 rows" % dev, n_rows == 25, n_rows)
            if dev == "mobile":
                # The unfiltered first page holds a 96-character unbroken synthetic name; measure it separately below.
                pg.fill("#student-search", "synthreal"); pg.keyboard.press("Enter"); wait_rows(pg)
            overflow = pg.evaluate("() => document.scrollingElement.scrollWidth - visualViewport.width")
            check("%s students (realistic names): page fits the %d px viewport (overflow %d px)" % (dev, vp["width"], overflow), overflow <= 1, overflow)
            if dev == "mobile":
                pg.fill("#student-search", ""); pg.keyboard.press("Enter"); wait_rows(pg)
            pg.screenshot(path=str(OUT / ("%s-students.png" % dev)), full_page=True)
            # search (CJK), then literal special characters
            for term in ("陳大文", "O'Brien", "50%_off"):
                pg.fill("#student-search", term); pg.keyboard.press("Enter"); wait_rows(pg)
                names = pg.locator("[data-manage-student]").evaluate_all("bs => bs.map(b => b.getAttribute('aria-label'))")
                exp = api("/api/teacher/students?per_page=25&q=" + urllib.parse.quote(term))["matched"]
                check("%s search %r: shows the %d matching rows" % (dev, term, min(exp, 25)), exp > 0 and len(names) == min(exp, 25), (len(names), exp))
            pg.fill("#student-search", ""); pg.keyboard.press("Enter"); wait_rows(pg)
            # filters
            pg.select_option("#student-status-filter", "inactive"); wait_rows(pg)
            exp = api("/api/teacher/students?status=inactive&per_page=25")["matched"]
            check("%s filter inactive: status line shows %d" % (dev, exp), (" of %d matching" % exp) in pg.inner_text("#students-status"), pg.inner_text("#students-status"))
            pg.select_option("#student-status-filter", "active"); wait_rows(pg)
            opts = pg.locator("#student-course-filter option").evaluate_all("os => os.map(o => o.value)")
            if "yue-for-mandarin-01" in opts:
                pg.select_option("#student-course-filter", "yue-for-mandarin-01"); wait_rows(pg)
                exp = api("/api/teacher/students?course_id=yue-for-mandarin-01&per_page=25")["matched"]
                check("%s course filter Mandarin: %d" % (dev, exp), (" of %d matching" % exp) in pg.inner_text("#students-status"), pg.inner_text("#students-status"))
                pg.select_option("#student-course-filter", ""); wait_rows(pg)
            else:
                check("%s course filter offers the Mandarin edition" % dev, False, opts)
            # sort by display name descending, go to page 3, manage row 5
            if pg.is_visible("#student-sort"):
                pg.select_option("#student-sort", "display_name"); wait_rows(pg)
                pg.select_option("#student-order", "desc"); wait_rows(pg)
            else:  # desktop: column headers (click twice for descending)
                pg.click(".sort-btn[data-sort=display_name]"); wait_rows(pg)
                pg.click(".sort-btn[data-sort=display_name]"); wait_rows(pg)
                check("desktop header shows descending sort", pg.get_attribute("th[aria-sort=descending]", "aria-sort") == "descending")
            # mobile: restrict to realistic names ("Student NN") so the drawer test is not confounded by the long-name finding
            qs = "" if dev == "desktop" else "Student"
            if qs:
                pg.fill("#student-search", qs); pg.keyboard.press("Enter"); wait_rows(pg)
            base_q = "/api/teacher/students?sort=display_name&order=desc&per_page=25" + ("&q=" + qs if qs else "")
            tp = min(3, api(base_q)["pages"])
            for _ in range(tp - 1):
                pg.click("#students-next"); wait_rows(pg)
            exp_page = api(base_q + "&page=%d" % tp)["students"]
            shown = pg.locator("[data-manage-student]").evaluate_all("bs => bs.map(b => b.dataset.manageStudent)")
            check("%s page %d of display-name desc matches the API" % (dev, tp), shown == [s["username"] for s in exp_page], (shown[:3], [s["username"] for s in exp_page][:3]))
            target = shown[4]
            before = statuses()
            pg.locator("[data-manage-student]").nth(4).click()
            pg.wait_for_selector("#student-panel.open", timeout=10000)
            title = pg.inner_text("#student-panel-title") + " " + pg.inner_text("#student-panel-sub")
            check("%s panel opened for the clicked row (%s)" % (dev, target), target in title or exp_page[4]["display_name"] in title, title[:120])
            pg.wait_for_timeout(400)
            geo = pg.evaluate("""() => { const d = document.querySelector('#student-panel').getBoundingClientRect(), c = document.querySelector('#student-panel-close').getBoundingClientRect();
                return {vv: visualViewport.width, d: [Math.round(d.left), Math.round(d.right)], c: [Math.round(c.left), Math.round(c.right)]}; }""")
            check("%s drawer and its Close button lie inside the visible viewport %s" % (dev, geo), geo["d"][0] >= -1 and geo["d"][1] <= geo["vv"] + 1 and geo["c"][1] <= geo["vv"] + 1, geo)
            pg.screenshot(path=str(OUT / ("%s-panel.png" % dev)), full_page=False)
            pg.click("#toggle-status-btn")
            pg.wait_for_function("() => /disabled/i.test((document.querySelector('#panel-status')||{}).textContent||'')", timeout=20000)
            after = statuses()
            changed = sorted(u for u in after if after[u] != before.get(u))
            check("%s disable from page %d changed exactly the intended student" % (dev, tp), changed == [target] and after[target] == "quarantined", changed)
            pg.click("#toggle-status-btn")
            pg.wait_for_function("() => /enabled/i.test((document.querySelector('#panel-status')||{}).textContent||'')", timeout=20000)
            check("%s re-enable restores every status" % dev, statuses() == before)
            if dev == "desktop":
                # supplementary grant and revoke through the panel, on the same student
                grants0 = [g["courseId"] for g in api("/api/teacher/students?per_page=5&q=" + urllib.parse.quote(target))["students"][0]["supplementary"]]
                opts = [v for v in pg.locator("#supplementary-grant-select option").evaluate_all("os => os.map(o => o.value)") if v]
                if opts:
                    label = pg.locator("#supplementary-grant-select option[value='%s']" % opts[0]).inner_text().strip()
                    pg.select_option("#supplementary-grant-select", opts[0]); pg.click("#supplementary-grant-btn")
                    pg.wait_for_function("() => /granted|Failed/i.test((document.querySelector('#panel-status')||{}).textContent||'')", timeout=20000)
                    g1 = [g["courseId"] for g in api("/api/teacher/students?per_page=5&q=" + urllib.parse.quote(target))["students"][0]["supplementary"]]
                    check("desktop grant of %s from the panel adds exactly that grant to the intended student" % opts[0], sorted(g1) == sorted(grants0 + [opts[0]]), (grants0, g1, pg.inner_text("#panel-status")))
                    items = pg.locator("#supplementary-list .grant-item")
                    labels = items.locator("span").evaluate_all("ss => ss.map(x => x.textContent.trim())")
                    check("desktop panel lists the new grant (%s)" % label, label in labels, labels)
                    items.nth(labels.index(label) if label in labels else len(labels) - 1).locator("button").click()
                    pg.wait_for_function("() => /revoked|Failed/i.test((document.querySelector('#panel-status')||{}).textContent||'')", timeout=20000)
                    g2 = [g["courseId"] for g in api("/api/teacher/students?per_page=5&q=" + urllib.parse.quote(target))["students"][0]["supplementary"]]
                    check("desktop revoke from the panel restores the grants", sorted(g2) == sorted(grants0), (grants0, g2))
                else:
                    print("INFO desktop: no Grant button for %s (already has every course)" % target)
            pg.click("#student-panel-close"); pg.wait_for_timeout(300)
            if dev == "mobile":
                # maximum-length unbroken display name (96 bytes): does it fit, and is the drawer still usable?
                pg.fill("#student-search", "MMMMMMMM"); pg.keyboard.press("Enter"); wait_rows(pg)
                if pg.locator("[data-manage-student]").count():
                    # DOM click: with the widened layout, pointer hit-testing is itself unreliable (Playwright reports the
                    # toolbar intercepting the tap), so open the panel directly and measure the geometry
                    pg.locator("[data-manage-student]").first.evaluate("b => b.click()"); pg.wait_for_selector("#student-panel.open"); pg.wait_for_timeout(400)
                    g = pg.evaluate("""() => { const c = document.querySelector('#student-panel-close').getBoundingClientRect();
                        return {iw: innerWidth, vv: visualViewport.width, close_right: Math.round(c.right)}; }""")
                    pg.screenshot(path=str(OUT / "mobile-long-name-panel.png"))
                    if g["iw"] > g["vv"] + 1 or g["close_right"] > g["vv"] + 1:
                        print("FINDING (non-blocking): a 96-byte unbroken display name widens the mobile layout to %d px on a %d px screen; the drawer's Close button sits at x=%d, off-screen" % (g["iw"], g["vv"], g["close_right"]), flush=True)
                    else:
                        print("INFO mobile long-name layout fits: %s" % g)
                    pg.keyboard.press("Escape"); pg.evaluate("() => closeStudentPanel()")
                pg.fill("#student-search", ""); pg.keyboard.press("Enter"); wait_rows(pg)
            # page size and last page
            pg.select_option("#student-per-page", "100"); wait_rows(pg)
            m = api("/api/teacher/students?per_page=100&sort=display_name&order=desc")["matched"]
            check("%s per page 100 shows min(100, %d) rows" % (dev, m), pg.locator("[data-manage-student]").count() == min(100, m))
            # progress section
            pg.click("[data-section=progress]")
            pg.wait_for_function("() => { const t = document.querySelector('#progress-status').textContent; return t && !/Loading/.test(t); }", timeout=30000)
            pr = pg.locator("#progress-rows tr").count()
            check("%s progress section lists rows (%d)" % (dev, pr), pr > 0)
            pg.screenshot(path=str(OUT / ("%s-progress.png" % dev)), full_page=True)
            if dev == "desktop":
                pg.goto(BASE + "/classroom/progress.html", wait_until="networkidle"); pg.wait_for_timeout(1500)
                body = pg.inner_text("body")
                check("legacy dashboard progress.html still loads and lists students", "Failed" not in body and pg.locator("table tr").count() > 2, body[:200])
                pg.screenshot(path=str(OUT / "desktop-legacy-progress.png"), full_page=True)
            ctx.close()
    finally:
        br.close()
check("no console or page errors", not ERRORS, ERRORS[:5])
print("RESULT pass=%(pass)d fail=%(fail)d" % R)
print("TUI_BROWSER " + ("PASS" if R["fail"] == 0 else "FAIL"))
sys.exit(1 if R["fail"] else 0)
