#!/usr/bin/env python3
"""Pilot-07: the student service worker in a real browser (P06-B1 and upgrades).

usage: sw_probe.py WORK

A local proxy serves the classroom at http://localhost:8491 (a secure context,
so the worker runs without trusting the staging certificate) and forwards
every request unchanged to https://GLA_HOST:GLA_PORT, except that /sw.js can be
switched to one of the real earlier workers (pilot-04, pilot-06; copies in
tests/web-foundation/sw/fixtures) to put the browser in the state an existing
student's browser is in. Two disposable students are created through the
teacher API (same-origin teacher POSTs) and quarantined at the end.

  S1 fresh browser: the current worker controls the page, signing in and
     reloading shows the signed-in state (the P06-B1 failure), no /api/ entry
     in Cache Storage, lesson progress syncs
  S2/S3 upgrade from pilot-04 / pilot-06: the old worker poisons its cache
     with a signed-out /api/session (reproduced), then the current worker
     activates in the open tab; old caches deleted, no /api/ entry left,
     signing in and reloading shows the signed-in state
  S4 account switching in one browser: A signs in and saves, signs out, B
     signs in: B's /api/session and /api/sync are B's own, never A's; no /api/
     entry stored
  S5 offline: static pages reload from cache, /api/ requests fail as network
     errors (never a cached answer)
"""
import http.client
import http.server
import json
import os
import secrets
import shutil
import ssl
import sys
import tempfile
import threading
import time
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import gl  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

W = sys.argv[1]
os.makedirs(W, exist_ok=True)
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
FIX = os.path.join(REPO, "tests", "web-foundation", "sw", "fixtures")
PORT = 8491
BASE = f"http://localhost:{PORT}"
OWN = "https://" + gl.HOST + ("" if gl.PORT == 443 else ":%d" % gl.PORT)
SAME = {"Origin": OWN, "Sec-Fetch-Site": "same-origin", "Content-Type": "application/x-www-form-urlencoded"}
results = []


def check(name, ok, **d):
    results.append({"check": name, "ok": bool(ok), **d})
    print(("PASS " if ok else "FAIL ") + name + " " + json.dumps(d)[:260], flush=True)


# ---------------------------------------------------------------- proxy
HOP = {"connection", "keep-alive", "proxy-connection", "transfer-encoding", "te", "trailer", "upgrade", "host"}
CTX = ssl._create_unverified_context()
state = {"sw": None, "offline": False}


class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def go(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n) if n else None
        if state["offline"]:
            self.close_connection = True
            return
        if self.path.split("?")[0] == "/sw.js" and state["sw"]:
            data = open(state["sw"], "rb").read()
            self.send_response(200)
            self.send_header("Content-Type", "text/javascript")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        hdrs = {k: v for k, v in self.headers.items() if k.lower() not in HOP}
        hdrs["Host"] = f"{gl.HOST}:{gl.PORT}"
        if "Origin" in hdrs:            # the browser's origin is the proxy's; the site sees its own
            hdrs["Origin"] = OWN
        c = http.client.HTTPSConnection(gl.HOST, gl.PORT, context=CTX, timeout=60)
        try:
            c.request(self.command, self.path, body=body, headers=hdrs)
            r = c.getresponse()
            data = r.read()
            self.send_response_only(r.status, r.reason)
            for k, v in r.getheaders():
                if k.lower() in HOP or k.lower() == "content-length":
                    continue
                if k.lower() == "set-cookie":
                    v = v.replace("; Domain=" + gl.HOST, "")
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)
        finally:
            c.close()

    do_GET = do_POST = do_PUT = do_DELETE = do_HEAD = do_OPTIONS = go


srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), H)
srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()


# ---------------------------------------------------------------- accounts
def teacher(path, form):
    return gl.req("POST", path, urllib.parse.urlencode(form), SAME, auth=gl.TEACHER)


def create(prefix):
    u = prefix + secrets.token_hex(3)
    pw = "Ga-" + secrets.token_urlsafe(12)
    st, b, _, _ = teacher("/api/teacher/hash", {"password": pw})
    if st == 200:
        h = gl.js(b)
        st, b, _, _ = teacher("/api/teacher/students?" + urllib.parse.urlencode({"username": u, "display_name": "pilot07 sw probe"}),
                              {"salt": h["salt"], "hash": h["hash"]})
    return u, pw, st


created = []
ua, pa, sa = create("p07swa")
ub, pb, sb = create("p07swb")
created += [ua, ub]
check("two disposable students created", sa in (200, 201) and sb in (200, 201), a=sa, b=sb)
with open(os.path.join(W, "sw-accounts.json"), "w") as f:
    os.chmod(f.name, 0o600)
    json.dump({ua: pa, ub: pb}, f)


# ---------------------------------------------------------------- browser helpers
JS_API = """async ([path, opt]) => { try { const r = await fetch(path, Object.assign({credentials:'same-origin', cache:'no-store'}, opt||{}));
  return [r.status, await r.text()]; } catch (e) { return [-1, 'NETWORK-ERROR']; } }"""
JS_CACHES = """async () => { const out = []; for (const k of await caches.keys()) { const c = await caches.open(k);
  for (const r of await c.keys()) out.push(k + ' ' + new URL(r.url).pathname); } return out; }"""


def ctx_new(p, d):
    return p.chromium.launch_persistent_context(d, http_credentials={"username": gl.SITE[0], "password": gl.SITE[1]})


def student_page(ctx):
    pg = ctx.new_page()
    pg.goto(BASE + "/student/", wait_until="load")
    t0 = time.time()
    while time.time() - t0 < 15 and not pg.evaluate("!!(navigator.serviceWorker && navigator.serviceWorker.controller)"):
        time.sleep(0.2)
        if time.time() - t0 > 3:
            pg.reload(wait_until="load")
            t0 -= 3
    return pg


def sw_url(pg):
    return pg.evaluate("navigator.serviceWorker.controller ? navigator.serviceWorker.controller.scriptURL : null")


def status_text(pg, timeout=20):
    t0 = time.time()
    txt = ""
    while time.time() - t0 < timeout:
        txt = pg.evaluate("(() => { const e = document.querySelector('.cloud-status'); return e ? e.textContent : ''; })()")
        if txt and "…" not in txt and "Checking" not in txt:
            return txt
        time.sleep(0.3)
    return txt


def login_reload(pg, u, pw):
    st, body = pg.evaluate(JS_API, ["/api/login", {"method": "POST", "headers": {"Content-Type": "application/x-www-form-urlencoded"},
                                                    "body": urllib.parse.urlencode({"username": u, "password": pw})}])
    pg.reload(wait_until="load", timeout=90000)
    return st, status_text(pg)


def session_user(pg):
    st, body = pg.evaluate(JS_API, ["/api/session", {}])
    try:
        d = json.loads(body)
        return (d.get("student") or {}).get("username")
    except Exception:  # noqa: BLE001
        return body[:40]


def api_entries(pg):
    return [e for e in pg.evaluate(JS_CACHES) if " /api" in e]


def logout(pg):
    pg.evaluate("""async () => { const s = await (await fetch('/api/session', {cache:'no-store'})).json();
      await fetch('/api/logout', {method:'POST', headers:{'X-CSRF-Token': s.csrf || '', 'Content-Type':'application/x-www-form-urlencoded'}, body:''}); }""")


try:
    with sync_playwright() as p:
        # S1 fresh browser
        print("== S1 fresh browser")
        d = tempfile.mkdtemp(dir=W)
        state["sw"] = None
        ctx = ctx_new(p, d)
        pg = student_page(ctx)
        check("S1 current worker controls the page", (sw_url(pg) or "").endswith("/sw.js"), sw=sw_url(pg))
        check("S1 signed out at first", "Sign in" in status_text(pg), status=status_text(pg))
        time.sleep(3)
        st, txt = login_reload(pg, ua, pa)
        check("S1 after sign-in and reload: signed in (P06-B1)", st == 200 and "Sign in to sync" not in txt and session_user(pg) == ua, login=st, status=txt)
        check("S1 no /api/ entry in Cache Storage", not api_entries(pg), api=api_entries(pg))
        logout(pg)
        ctx.close()

        for old in ("pilot-04", "pilot-06"):
            tag = "S2" if old == "pilot-04" else "S3"
            print(f"== {tag} upgrade from {old}")
            d = tempfile.mkdtemp(dir=W)
            state["sw"] = os.path.join(FIX, old, "sw.js")
            ctx = ctx_new(p, d)
            pg = student_page(ctx)
            check(f"{tag} {old} worker controls the page", (sw_url(pg) or "").endswith("/sw.js"), sw=sw_url(pg))
            pg.evaluate(JS_API, ["/api/session", {}])
            pois = api_entries(pg)
            check(f"{tag} {old} worker caches /api/session (negative control)", any("/api/session" in e for e in pois), api=pois)
            time.sleep(6)  # let the page finish loading: an old worker with a request still in flight holds activation
            state["sw"] = None
            pg.evaluate("navigator.serviceWorker.getRegistration().then(r => r.update())")
            t0 = time.time()
            while time.time() - t0 < 60 and api_entries(pg):
                time.sleep(0.5)
            check(f"{tag} activation took", True, seconds=round(time.time() - t0, 1))
            keys = pg.evaluate("caches.keys()")
            check(f"{tag} current worker activated in the open tab, old caches deleted", not api_entries(pg) and all("pilot-07" in k for k in keys), caches=keys)
            st, txt = login_reload(pg, ua, pa)
            check(f"{tag} sign-in after upgrade shows signed in", st == 200 and "Sign in to sync" not in txt and session_user(pg) == ua, status=txt)
            check(f"{tag} still no /api/ entry", not api_entries(pg), api=api_entries(pg))
            logout(pg)
            ctx.close()

        print("== S4 account switching")
        d = tempfile.mkdtemp(dir=W)
        ctx = ctx_new(p, d)
        pg = student_page(ctx)
        login_reload(pg, ua, pa)
        sess = json.loads(pg.evaluate(JS_API, ["/api/session", {}])[1])
        mark = {"items": {"fsi-01-day-01:p07:secret-a": {"reading": {"interval": 1, "ease100": 250, "reps": 1, "due": 1, "lapses": 0}}}, "history": []}
        st, _ = pg.evaluate(JS_API, ["/api/lesson?" + urllib.parse.urlencode({"course": gl.COURSE, "lesson": "fsi-01-day-01", "version": 0, "started": 1, "completed": 0, "slide": 0}),
                                     {"method": "PUT", "headers": {"X-CSRF-Token": sess.get("csrf", ""), "Content-Type": "application/json"}, "body": json.dumps(mark)}])
        # pilot-09 requires the session's CSRF token on GET /api/sync (stale-tab fence); harmless before.
        a_sync = pg.evaluate(JS_API, ["/api/sync", {"headers": {"X-CSRF-Token": sess.get("csrf", "")}}])
        check("S4 A saved a marked row", st == 200 and "secret-a" in a_sync[1], put=st)
        logout(pg)
        pg.reload(wait_until="load")
        st, txt = login_reload(pg, ub, pb)
        b_csrf = json.loads(pg.evaluate(JS_API, ["/api/session", {}])[1]).get("csrf", "")
        b_sync = pg.evaluate(JS_API, ["/api/sync", {"headers": {"X-CSRF-Token": b_csrf}}])
        check("S4 B signed in sees B, never A", session_user(pg) == ub and b_sync[0] == 200 and "secret-a" not in b_sync[1],
              user=session_user(pg), status=txt, sync=b_sync[0])
        check("S4 no /api/ entry after switching", not api_entries(pg), api=api_entries(pg))
        logout(pg)

        print("== S5 offline")
        pg.goto(BASE + "/student/", wait_until="load")
        time.sleep(1)
        state["offline"] = True
        try:
            try:
                pg.reload(wait_until="load", timeout=15000)
                ok = pg.evaluate("document.body.innerText.length") > 100
            except Exception:  # noqa: BLE001
                ok = False
            check("S5 student page reloads offline from cache", ok)
            check("S5 offline /api/session is a network error, not a cached answer", pg.evaluate(JS_API, ["/api/session", {}])[0] == -1)
        finally:
            state["offline"] = False
        ctx.close()
finally:
    for u in created:
        for _ in range(3):  # retry a dropped connection; the account must end quarantined
            if gl.req("POST", "/api/teacher/manage?" + urllib.parse.urlencode({"username": u, "action": "disable"}), "", SAME, auth=gl.TEACHER)[0] != -1:
                break
    st, b, _, _ = gl.req("GET", "/api/teacher/students", auth=gl.TEACHER)
    lst = gl.js(b) or []
    lst = lst.get("students", lst) if isinstance(lst, dict) else lst
    q = {s["username"]: s.get("status") for s in lst if s["username"] in created}
    check("disposable students quarantined", all(v == "quarantined" for v in q.values()) and len(q) == 2, state=q)
    srv.shutdown()

json.dump(results, open(os.path.join(W, "sw-probe.json"), "w"), indent=1)
bad = [r for r in results if not r["ok"]]
print(f"\nPILOT07_SW {'PASS' if not bad else 'FAIL'}: {len(results) - len(bad)} ok, {len(bad)} failed")
sys.exit(1 if bad else 0)
