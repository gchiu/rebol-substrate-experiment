#!/usr/bin/env python3
"""Screenshots for the teacher guide (Claude). One headless Chromium, closed at the end.

usage: TUI_TEACHER_USER=.. TUI_TEACHER_PASS=.. tui_guide_shots.py BASE_URL OUT_DIR
Runs against the disposable stack seeded by tui_guide_seed.py (fictional class). It performs the actions
the guide describes (a password reset, a class move, a supplementary grant) on fictional accounts, so the
screenshots show real results. Credentials come from the environment only.
"""
import os
import pathlib
import sys

from playwright.sync_api import sync_playwright

BASE = sys.argv[1].rstrip("/"); OUT = pathlib.Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
U, P = os.environ["TUI_TEACHER_USER"], os.environ["TUI_TEACHER_PASS"]
ERRORS = []


def rows(pg):
    pg.wait_for_function("() => /Showing|No /.test(document.querySelector('#students-status').textContent)", timeout=30000)
    pg.wait_for_timeout(250)


def status_is(pg, pattern):
    pg.wait_for_function("p => new RegExp(p, 'i').test((document.querySelector('#panel-status')||{}).textContent||'')", arg=pattern, timeout=20000)


def block(pg, title):
    return pg.locator("#student-panel .panel-block", has=pg.locator("h4", has_text=title))


with sync_playwright() as p:
    br = p.chromium.launch()
    try:
        ctx = br.new_context(viewport={"width": 1280, "height": 800}, ignore_https_errors=True, http_credentials={"username": U, "password": P})
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: ERRORS.append(str(e)))
        pg.on("dialog", lambda d: d.accept())
        pg.goto(BASE + "/classroom/teacher.html", wait_until="networkidle")
        pg.wait_for_function("() => /\\d/.test(document.querySelector('#ov-active-students').textContent)")
        pg.screenshot(path=str(OUT / "01-overview.png"))
        pg.click("[data-section=students]"); rows(pg)
        pg.screenshot(path=str(OUT / "02-students.png"))
        pg.fill("#student-search", "chan"); pg.keyboard.press("Enter"); rows(pg)
        pg.screenshot(path=str(OUT / "03-search.png"))
        pg.click("#student-clear-filters"); rows(pg)
        pg.select_option("#student-course-filter", "yue-for-mandarin-01"); rows(pg)
        pg.screenshot(path=str(OUT / "04-filter-course.png"))
        pg.click("#student-clear-filters"); rows(pg)
        pg.select_option("#student-status-filter", "inactive"); rows(pg)
        pg.screenshot(path=str(OUT / "05-filter-inactive.png"))
        pg.click("#student-clear-filters"); rows(pg)
        pg.click("#students-next"); rows(pg)
        pg.evaluate("() => window.scrollTo(0, document.body.scrollHeight)"); pg.wait_for_timeout(200)
        pg.screenshot(path=str(OUT / "06-pagination.png"))
        pg.click("#students-first"); rows(pg); pg.evaluate("() => window.scrollTo(0, 0)")
        # Manage: Felix Ho
        pg.fill("#student-search", "felix"); pg.keyboard.press("Enter"); rows(pg)
        pg.locator("[data-manage-student='felix.ho']").click(); pg.wait_for_selector("#student-panel.open"); pg.wait_for_timeout(400)
        pg.screenshot(path=str(OUT / "07-manage-panel.png"))
        b = block(pg, "Reset password"); b.scroll_into_view_if_needed()
        pg.fill("#reset-password", "Kowhai-2027-temp")
        pg.click("#reset-password-btn"); status_is(pg, "Temporary password set|Failed")
        pg.locator("#panel-status").scroll_into_view_if_needed()
        pg.locator("#student-panel").screenshot(path=str(OUT / "08-password-reset.png"))
        c = block(pg, "Primary class"); c.scroll_into_view_if_needed()
        val = pg.evaluate("() => [...document.querySelectorAll('#assign-class-select option')].find(o => o.textContent.includes('Thursday morning')).value")
        pg.select_option("#assign-class-select", val)
        c.screenshot(path=str(OUT / "09-primary-class.png"))
        c.locator("button", has_text="Assign").first.click(); status_is(pg, "class|Failed")
        g = block(pg, "Supplementary"); g.scroll_into_view_if_needed()
        opts = [v for v in pg.locator("#supplementary-grant-select option").evaluate_all("os => os.map(o => o.value)") if v]
        if "cantonese-foundations" in opts or "yue-for-mandarin-01" in opts:
            pg.select_option("#supplementary-grant-select", opts[0])
        g.screenshot(path=str(OUT / "10-supplementary.png"))
        pg.click("#student-panel-close"); pg.wait_for_timeout(300)
        pg.click("[data-section=progress]")
        pg.wait_for_function("() => { const t = document.querySelector('#progress-status').textContent; return t && !/Loading/.test(t); }")
        pg.screenshot(path=str(OUT / "11-progress.png"))
        ctx.close()
        m = br.new_context(viewport={"width": 390, "height": 844}, ignore_https_errors=True, http_credentials={"username": U, "password": P},
                           is_mobile=True, has_touch=True)
        pg = m.new_page(); pg.on("pageerror", lambda e: ERRORS.append(str(e))); pg.on("dialog", lambda d: d.dismiss())
        pg.goto(BASE + "/classroom/teacher.html", wait_until="networkidle")
        pg.click("[data-section=students]"); rows(pg)
        pg.fill("#student-search", "grace"); pg.keyboard.press("Enter"); rows(pg)
        pg.screenshot(path=str(OUT / "12-phone-students.png"))
        pg.locator("[data-manage-student='grace.tam']").tap(); pg.wait_for_selector("#student-panel.open"); pg.wait_for_timeout(400)
        pg.screenshot(path=str(OUT / "13-phone-manage.png"))
        m.close()
    finally:
        br.close()
print("screenshots:", sorted(x.name for x in OUT.glob("*.png")))
print("page errors:", ERRORS)
sys.exit(1 if ERRORS else 0)
