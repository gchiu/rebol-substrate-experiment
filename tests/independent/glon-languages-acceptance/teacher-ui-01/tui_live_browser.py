#!/usr/bin/env python3
"""TEACHER-UI-01 live browser check (Claude): one Chromium, closed at the end. No screenshots are saved,
because the live pages show genuine students. Teacher login is read into memory from
~/.config/glon/learn-teacher.env. Read-only: nothing is clicked that changes data."""
import pathlib
import sys
from playwright.sync_api import sync_playwright

env = dict(l.strip().split("=", 1) for l in (pathlib.Path.home() / ".config/glon/learn-teacher.env").read_text().splitlines() if "=" in l)
BASE = "https://learn.tungjung.nz"
R = {"pass": 0, "fail": 0}


def check(label, ok, detail=""):
    R["pass" if ok else "fail"] += 1
    print(("PASS: " if ok else "FAIL: ") + label + ("" if ok else " " + str(detail)[:200]), flush=True)


with sync_playwright() as p:
    b = p.chromium.launch()
    try:
        for w, h, mob in ((1280, 800, False), (320, 640, True)):
            ctx = b.new_context(viewport={"width": w, "height": h}, is_mobile=mob, has_touch=mob,
                                http_credentials={"username": env["GLA_TEACHER_USER"], "password": env["GLA_TEACHER_PASS"]})
            pg = ctx.new_page(); errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            pg.on("response", lambda r: errs.append("%d %s" % (r.status, r.url)) if r.status >= 400 else None)
            pg.goto(BASE + "/classroom/teacher.html", wait_until="networkidle")
            body = pg.inner_text("body")
            check("%d px teacher.html: overview loads, no 'Failed'" % w, "Failed" not in body and "Overview" in body, body[:160])
            pg.get_by_role("button", name="Students").first.click(); pg.wait_for_load_state("networkidle"); pg.wait_for_timeout(500)
            rows = pg.locator("button.manage-btn:visible").count()
            check("%d px Students section lists the 5 active students" % w, rows == 5, rows)
            ow = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            check("%d px no horizontal overflow" % w, ow <= 0, ow)
            pg.locator("button.manage-btn:visible").first.tap() if mob else pg.locator("button.manage-btn:visible").first.click()
            pg.wait_for_selector("#student-panel.open"); pg.wait_for_timeout(400)
            box = pg.locator("#student-panel").bounding_box()
            check("%d px Manage panel opens within the viewport" % w, box is not None and box["x"] >= -1 and box["x"] + box["width"] <= w + 1, box)
            pg.keyboard.press("Escape")
            check("%d px teacher.html: no console errors or failed requests" % w, not errs, errs[:3])
            errs.clear()
            pg.goto(BASE + "/classroom/progress.html", wait_until="networkidle"); pg.wait_for_timeout(800)
            body = pg.inner_text("body")
            check("%d px classic progress.html loads without 'Failed'" % w, "Failed" not in body and len(body) > 200, body[:160])
            check("%d px progress.html: no console errors or failed requests" % w, not errs, errs[:3])
            ctx.close()
    finally:
        b.close()
print("RESULT pass=%(pass)d fail=%(fail)d" % R)
print("TUI_LIVE_BROWSER " + ("PASS" if R["fail"] == 0 else "FAIL"))
sys.exit(1 if R["fail"] else 0)
