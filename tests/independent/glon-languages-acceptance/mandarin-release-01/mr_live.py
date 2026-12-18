#!/usr/bin/env python3
"""MANDARIN-RELEASE-01 live check on learn.tungjung.nz after deployment (Claude).

usage: mr_live.py OUT.json      (teacher login from ~/.config/glon/learn-teacher.env, read into memory only)

The Mandarin student page lists lessons only after sign-in (Pilot-09 shared-device privacy), so one
disposable student is created: primary Cantonese class plus a Mandarin supplementary grant, as genuine
students have. Its password is random and held in memory only. One headless Chromium signs in on
/courses/mandarin/student/ and opens the first beginner lesson and the first and last intermediate lessons,
recording every script-map.json response and every error. Afterwards the grant is revoked, the account is
disabled (quarantined, sessions revoked) and the old session is shown to be signed out. Genuine accounts
are only read (the active list is compared before and after).
"""
import base64
import http.client
import json
import pathlib
import secrets
import ssl
import sys
import time
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "pilot12"))
import p12lib as L  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

HOST = "learn.tungjung.nz"; B = "https://" + HOST
env = dict(l.strip().split("=", 1) for l in (pathlib.Path.home() / ".config/glon/learn-teacher.env").read_text().splitlines() if "=" in l)
R = {"pass": 0, "fail": 0}; OUT = {"checks": []}
LESSONS = ("mandarin-01-day-01", "mandarin-intermediate-25-day-01", "mandarin-intermediate-30-day-07")


def check(label, ok, detail=""):
    R["pass" if ok else "fail"] += 1
    OUT["checks"].append([("PASS" if ok else "FAIL"), label])
    print(("PASS: " if ok else "FAIL: ") + label + ("" if ok else " " + str(detail)[:300]), flush=True)


class Live(L.Stack):
    def __init__(self):
        self.tauth = "Basic " + base64.b64encode(("%s:%s" % (env["GLA_TEACHER_USER"], env["GLA_TEACHER_PASS"])).encode()).decode()
        self.origin = B
        self.port = 443

    def raw(self, method, path, body=None, headers=None, port=None):
        c = http.client.HTTPSConnection(HOST, 443, context=ssl.create_default_context(), timeout=60)
        if isinstance(body, str):
            body = body.encode()
        c.request(method, path, body=body, headers=headers or {})
        r = c.getresponse(); data = r.read(); hdrs = r.getheaders(); c.close()
        try:
            j = json.loads(data) if data else None
        except ValueError:
            j = None
        return r.status, j, data, hdrs


def browse(u, pw):
    errs, smap, api, res = [], [], [], {}

    def resp(r):
        p = r.url.split("?")[0]
        if p.endswith("script-map.json"):
            smap.append((r.status, p[len(B):]))
        if r.status >= 400:
            (api if "/api/" in p else errs).append("%d %s %s" % (r.status, r.request.method, p[len(B):]))
    with sync_playwright() as pwr:
        b = pwr.chromium.launch(headless=True); ctx = b.new_context(service_workers="block"); pg = ctx.new_page()
        pg.on("response", resp); pg.on("pageerror", lambda e: errs.append("pageerror " + str(e)[:160]))
        pg.on("console", lambda m: errs.append("console " + m.text[:160]) if m.type == "error" else None)
        try:
            pg.goto(B + "/courses/mandarin/student/", wait_until="load")
            pg.locator('#cloud-slot input[autocomplete="username"]').wait_for(timeout=20000)
            pg.fill('#cloud-slot input[autocomplete="username"]', u); pg.fill('#cloud-slot input[type="password"]', pw)
            pg.locator("#cloud-slot form button").first.click(); pg.wait_for_timeout(8000); pg.wait_for_load_state("load")
            res["build"] = pg.evaluate("window.__GLON_BUILD__ || null")
            for lid in LESSONS:
                pg.goto(B + "/courses/mandarin/student/", wait_until="load")
                mu = pg.locator("[data-main-unit]"); mu.first.wait_for(timeout=20000); pg.wait_for_timeout(1500)
                res.setdefault("main_units", mu.count())
                mu.nth(0 if lid.startswith("mandarin-0") else mu.count() - 1).click(); pg.wait_for_timeout(600)
                pg.evaluate("[...document.querySelectorAll('.chapter-lessons.hidden')].forEach(x => x.classList.remove('hidden'))")
                loc = pg.locator('[data-lesson-id="%s"]' % lid)
                if not loc.count():
                    res[lid] = "not listed"; continue
                loc.first.evaluate("e => e.click()"); fr = None; t0 = time.time()
                while time.time() - t0 < 25 and not fr:
                    f = next((f for f in pg.frames if "preview.html" in f.url and lid in f.url), None)
                    if f and (f.locator("#goals-start:visible").count() or f.locator("#glon-root .progress").count()):
                        fr = f
                    pg.wait_for_timeout(400)
                if not fr:
                    res[lid] = "did not open"; continue
                if fr.locator("#goals-start:visible").count():
                    fr.locator("#goals-start").click(); pg.wait_for_timeout(1500)
                prog = fr.locator("#glon-root .progress").first.text_content() if fr.locator("#glon-root .progress").count() else ""
                res[lid] = {"opened": True, "progress": (prog or "").strip()[:40]}
                pg.wait_for_timeout(1500)
        finally:
            ctx.close(); b.close()
    return res, smap, errs, api


s = Live()
st, a = s.teacher("GET", "/api/teacher/students?per_page=25")
active0 = [x["username"] for x in a["students"]]
check("teacher API reachable; %d active students before" % len(active0), st == 200 and len(active0) == 5, (st, len(active0)))
cl = s.teacher("GET", "/api/teacher/classes")[1]
cen = next((c for c in cl["classes"] if c["status"] == "active" and c["course_id"] == L.EN), None)
check("an active Cantonese class exists", cen is not None)
u = "mrlive-%s" % secrets.token_hex(2); pw = secrets.token_urlsafe(18); made = False; stu = None
OUT["disposable"] = u
try:
    st, j = s.create_student(u, "Mandarin release live check", pw, cen["id"])
    made = st in (200, 201); check("create disposable %s in %s" % (u, cen["name"]), made, (st, j))
    st, j = s.supp("grant", username=u, course=L.ZH)
    check("grant %s Mandarin supplementary access" % u, st in (200, 201), (st, j))
    stu = s.student(u, pw)
    res, smap, errs, api = browse(u, pw)
    OUT.update(browser=res, script_map=smap, non_api_errors=errs, api_errors=api)
    check("Mandarin page shows build 20261218-mandarin-release-01", res.get("build") == "20261218-mandarin-release-01", res.get("build"))
    check("two main units listed", res.get("main_units") == 2, res.get("main_units"))
    for lid in LESSONS:
        check("lesson %s opens with a card" % lid, isinstance(res.get(lid), dict) and res[lid].get("opened"), res.get(lid))
    check("script-map.json requested and always 200", smap and all(x[0] == 200 for x in smap), smap)
    check("no non-API error (404, page or console error)", not errs, errs)
    check("no API error", not api, api)
finally:
    if made:
        st, j = s.supp("revoke", username=u, course=L.ZH); check("revoke the disposable Mandarin grant", st == 200, (st, j))
        st, j = s.manage(u, "disable"); check("disable (quarantine) %s" % u, st == 200, (st, j))
        st, sj = stu.session(); check("old session signed out after disable", st == 200 and (sj or {}).get("student") is None, (st, str(sj)[:120]))
        check("sign-in refused after disable", stu.login()[0] in (401, 403))
st, a2 = s.teacher("GET", "/api/teacher/students?per_page=25")
check("active student list unchanged (%d)" % len(active0), st == 200 and [x["username"] for x in a2["students"]] == active0)
OUT["result"] = R
pathlib.Path(sys.argv[1]).write_text(json.dumps(OUT, indent=1, ensure_ascii=False))
print("RESULT pass=%(pass)d fail=%(fail)d" % R)
print("MR_LIVE " + ("PASS" if R["fail"] == 0 else "FAIL"))
sys.exit(1 if R["fail"] else 0)
