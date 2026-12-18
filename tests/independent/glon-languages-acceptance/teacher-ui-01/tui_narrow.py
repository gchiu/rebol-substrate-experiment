#!/usr/bin/env python3
"""TEACHER-UI-01 corrections: long names and the management panel at 320 px (Claude, independent).

usage: TUI_TEACHER_USER=.. TUI_TEACHER_PASS=.. tui_narrow.py BASE_URL OUT_DIR
One headless Chromium (closed at the end), 320x640 phone emulation. Synthetic stack only; the display
names it sets for the test are restored afterwards. Credentials come from the environment only.

For each 96-byte name (96 unbroken ASCII, 32 CJK, 20 CJK + 36 Latin, 24 emoji): search it, check the page
does not exceed the 320 px visual viewport, open Manage with a real tap, check the drawer, its Close
button and the bottom-most panel action (Grant access) lie inside the viewport and are the topmost
element at their centre, then close the drawer with a real tap.
"""
import base64
import json
import os
import pathlib
import ssl
import sys
import urllib.parse
import urllib.request

from playwright.sync_api import sync_playwright

BASE = sys.argv[1].rstrip("/"); OUT = pathlib.Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
U, P = os.environ["TUI_TEACHER_USER"], os.environ["TUI_TEACHER_PASS"]
AUTH = "Basic " + base64.b64encode(("%s:%s" % (U, P)).encode()).decode()
CTX = ssl._create_unverified_context()
R = {"pass": 0, "fail": 0}; ERRORS = []
W = 320


def check(label, ok, detail=""):
    R["pass" if ok else "fail"] += 1
    print(("PASS: " if ok else "FAIL: ") + label + ("" if ok else " " + str(detail)[-300:]), flush=True)


def api(path, form=None):
    h = {"Authorization": AUTH}
    data = None
    if form is not None:
        data = urllib.parse.urlencode(form).encode()
        h.update({"Origin": BASE, "Sec-Fetch-Site": "same-origin", "Content-Type": "application/x-www-form-urlencoded"})
    req = urllib.request.Request(BASE + path, data=data, headers=h, method="POST" if form is not None else "GET")
    with urllib.request.urlopen(req, context=CTX, timeout=60) as r:
        return json.loads(r.read())


def student(username):
    for s in api("/api/teacher/students?status=all&per_page=25&q=" + urllib.parse.quote(username))["students"]:
        if s["username"] == username:
            return s


def set_name(username, name):
    # the edit handler reads new_username and display_name from the query string (as teacher.html sends them)
    api("/api/teacher/manage?" + urllib.parse.urlencode({"username": username, "action": "edit", "new_username": username, "display_name": name}), {})


NAMES = [("96 unbroken ASCII", "M" * 96), ("32 CJK", "界" * 32), ("20 CJK + 36 Latin", "界" * 20 + "X" * 36), ("24 emoji", "😀" * 24)]
SLUG = {"96 unbroken ASCII": "ascii96", "32 CJK": "cjk32", "20 CJK + 36 Latin": "cjk20-latin36", "24 emoji": "emoji24"}
for label, n in NAMES:
    assert len(n.encode()) == 96, label

# targets: two active synthetic students (tui*), names saved for restoration
actives = [s for s in api("/api/teacher/students?status=active&per_page=100&sort=username")["students"] if s["username"].startswith("tui0")]
targets = actives[:len(NAMES)]
saved = {s["username"]: s["display_name"] for s in targets}

GEO = """() => {
  const vv = visualViewport.width, d = document.querySelector('#student-panel').getBoundingClientRect();
  const c = document.querySelector('#student-panel-close').getBoundingClientRect();
  const hit = (el) => { if (!el) return false; const r = el.getBoundingClientRect(); const e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return e === el || el.contains(e); };
  return {vv, iw: innerWidth, sw: document.scrollingElement.scrollWidth, drawer: [Math.round(d.left), Math.round(d.right)],
          close: [Math.round(c.left), Math.round(c.right), Math.round(c.top)], close_hit: hit(document.querySelector('#student-panel-close')),
          title_overflow: (() => { const t = document.querySelector('#student-panel-title'); return t.scrollWidth - t.clientWidth; })()}; }"""
try:
    for (label, n), t in zip(NAMES, targets):
        set_name(t["username"], n)
    with sync_playwright() as p:
        br = p.chromium.launch()
        try:
            ctx = br.new_context(viewport={"width": W, "height": 640}, ignore_https_errors=True, http_credentials={"username": U, "password": P},
                                 is_mobile=True, has_touch=True)
            pg = ctx.new_page()
            pg.on("console", lambda m: m.type == "error" and ERRORS.append("console: " + m.text))
            pg.on("pageerror", lambda e: ERRORS.append("pageerror: " + str(e)))
            pg.on("dialog", lambda d: d.dismiss())   # nothing is changed through the panel in this test
            pg.goto(BASE + "/classroom/teacher.html", wait_until="networkidle")
            pg.click("[data-section=students]"); pg.wait_for_selector("[data-manage-student]"); pg.wait_for_timeout(1200)
            ov = pg.evaluate("() => document.scrollingElement.scrollWidth - visualViewport.width")
            check("320 px students page 1 (all four long names present in the data): no horizontal overflow (%d px)" % ov, ov <= 1, ov)
            for (label, n), t in zip(NAMES, targets):
                u = t["username"]
                pg.fill("#student-search", u); pg.keyboard.press("Enter")
                pg.wait_for_function("u => [...document.querySelectorAll('[data-manage-student]')].some(b => b.dataset.manageStudent === u)", arg=u, timeout=20000)
                pg.wait_for_timeout(300)
                row = pg.evaluate("""u => { const b = [...document.querySelectorAll('[data-manage-student]')].find(x => x.dataset.manageStudent === u);
                    const tr = b.closest('tr').getBoundingClientRect(); return {sw: document.scrollingElement.scrollWidth, vv: visualViewport.width, right: Math.round(tr.right)}; }""", u)
                check("320 px %s: list row fits (row right %d, page width %d, viewport %d)" % (label, row["right"], row["sw"], row["vv"]),
                      row["sw"] <= row["vv"] + 1 and row["right"] <= row["vv"] + 1, row)
                pg.screenshot(path=str(OUT / ("320-%s-list.png" % SLUG[label])))
                pg.locator("[data-manage-student='%s']" % u).tap()        # real pointer/touch tap
                pg.wait_for_selector("#student-panel.open", timeout=10000); pg.wait_for_timeout(400)
                g = pg.evaluate(GEO)
                check("320 px %s: drawer inside the viewport %s, Close at %s and tappable" % (label, g["drawer"], g["close"][:2]),
                      g["drawer"][0] >= -1 and g["drawer"][1] <= g["vv"] + 1 and g["close"][1] <= g["vv"] + 1 and g["close"][2] >= 0 and g["close_hit"], g)
                check("320 px %s: drawer title wraps (no hidden overflow)" % label, g["title_overflow"] <= 1, g["title_overflow"])
                check("320 px %s: drawer shows this student" % label, u in pg.inner_text("#student-panel-sub"), pg.inner_text("#student-panel-sub")[:80])
                # bottom-most panel action: scroll the drawer body to the end and check Grant access is reachable
                pg.evaluate("() => { const b = document.querySelector('#student-panel-body'); b.scrollTop = b.scrollHeight; }")
                pg.wait_for_timeout(200)
                grant = pg.locator("#supplementary-grant-btn")
                gb = grant.bounding_box() if grant.count() else None
                ok = bool(gb) and gb["x"] >= 0 and gb["x"] + gb["width"] <= W + 1 and 0 <= gb["y"] and gb["y"] + gb["height"] <= 640 + 1
                hit = pg.evaluate("() => { const el = document.querySelector('#supplementary-grant-btn'); if (!el) return false; const r = el.getBoundingClientRect(); const e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return e === el; }")
                check("320 px %s: bottom action 'Grant access' reachable after scrolling the drawer (%s)" % (label, gb and [round(gb["x"]), round(gb["x"] + gb["width"]), round(gb["y"])]), ok and hit, (gb, hit))
                pg.screenshot(path=str(OUT / ("320-%s-panel.png" % SLUG[label])))
                pg.evaluate("() => { const b = document.querySelector('#student-panel-body'); b.scrollTop = 0; }")
                pg.locator("#student-panel-close").tap()
                pg.wait_for_function("() => !document.querySelector('#student-panel').classList.contains('open')", timeout=5000)
                check("320 px %s: Close tap closes the drawer" % label, True)
            ctx.close()
        finally:
            br.close()
finally:
    for u, name in saved.items():
        set_name(u, name)
restored = all(student(u)["display_name"] == name for u, name in saved.items())
check("test display names restored (%d students)" % len(saved), restored)
check("no console or page errors", not ERRORS, ERRORS[:5])
print("RESULT pass=%(pass)d fail=%(fail)d" % R)
print("TUI_NARROW " + ("PASS" if R["fail"] == 0 else "FAIL"))
sys.exit(1 if R["fail"] else 0)
