#!/usr/bin/env python3
"""Pilot-09: shared-device privacy of the student app (independent probe).

usage: privacy_probe.py WORK     (GLA_* environment as for the suite; teacher login needed)

Drives the real student page in Chromium with disposable accounts (created
through same-origin teacher POSTs, quarantined at the end) and asserts:

  P1 signed-out view hides everything (fresh browser, desktop and phone).
  P2 shared browser A -> sign out -> B -> A: after sign-out no name, lessons
     or progress are visible; B sees only its own profile and its server rows
     hold nothing of A's; A sees its lesson again.
  P3 unsynchronised progress at sign-out: A's saves are blocked (503), A
     completes a lesson and signs out with changes pending; B signs in: none
     of A's lesson reaches B; A's queue stays under A; A signs in again and
     the lesson reaches A.
  P4 two tabs with REAL pending changes: tab 1 (A) completes a lesson with
     saves blocked in every tab; in tab 2 A signs out and B signs in: tab 1 locks, shows
     nothing of A, keeps A's queue; stale tab requests with A's CSRF token
     under B's cookie are refused (GET /api/sync and PUT /api/lesson); A signs
     in again on tab 1: the lesson reaches A, tab 2 locks, B stays empty.
  P5 back navigation after sign-out does not reveal the previous page.
  P6 legacy migration with a poisoned shared binding: F (lower id) keeps the
     legacy profile, G gets a fresh one, the unbound guest profile is kept
     but hidden, the old global key is removed, G's server holds nothing.
  P7 offline unlock (through a local secure-context proxy so the service
     worker can serve the page offline): locked and anonymous offline; a wrong
     password and another student's password are refused; the right password
     unlocks; Sync after reconnecting reports Synced.
"""
import http.client
import http.server
import json
import os
import secrets
import ssl
import sys
import tempfile
import threading
import time
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import gl  # noqa: E402
import browser as B  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

W = sys.argv[1]
os.makedirs(W, exist_ok=True)
OWN = "https://" + gl.HOST + ("" if gl.PORT == 443 else ":%d" % gl.PORT)
SAME = {"Origin": OWN, "Sec-Fetch-Site": "same-origin", "Content-Type": "application/x-www-form-urlencoded"}
PREFIX = os.environ.get("GLA_PREFIX", "p09")
L1, L2, L3 = "fsi-01-day-01", "fsi-01-day-02", "fsi-01-day-03"
results = []


def check(name, ok, **d):
    results.append({"check": name, "ok": bool(ok), **d})
    print(("PASS " if ok else "FAIL ") + name + " " + json.dumps(d, ensure_ascii=False)[:300], flush=True)


def T(path, form):
    for _ in range(3):
        r = gl.req("POST", path, urllib.parse.urlencode(form), SAME, auth=gl.TEACHER)
        if r[0] != -1:
            return r
    return r


def create(tag):
    u = PREFIX + tag + secrets.token_hex(2)
    pw = "Ga-" + secrets.token_urlsafe(12)
    disp = "Probe" + tag.upper() + secrets.token_hex(2)
    st, b, _, _ = T("/api/teacher/hash", {"password": pw})
    h = gl.js(b) if st == 200 else {}
    st, b, _, _ = T("/api/teacher/students?" + urllib.parse.urlencode({"username": u, "display_name": disp}),
                    {"salt": h.get("salt", ""), "hash": h.get("hash", "")})
    return u, pw, disp, st


def students():
    for _ in range(3):
        st, b, _, _ = gl.req("GET", "/api/teacher/students", auth=gl.TEACHER)
        if st == 200:
            d = gl.js(b)
            return d.get("students", d) if isinstance(d, dict) else d
    return []


def server(u, pw):
    s = gl.Student(u, pw)
    s.login()
    st, rows = s.sync()
    sv = gl.server_summary(rows)
    return {"status": st, "completed": sv["completed"], "started": sorted(sv["lessons"]), "items": len(sv["items"]), "events": sv["events"]}


VIEW = """() => {
  const vis = e => !!(e && e.getClientRects().length);
  const s = window.__glonState ? window.__glonState() : null;
  const cur = s && s.current;
  const c = cur ? ((cur.courses || []).find(x => x.courseId === 'cantonese-foundations') || {}) : {};
  const done = Object.entries(c.lessonProgress || {}).filter(([k, v]) => v && v.completed).map(([k]) => k).sort();
  return {locked: vis(document.querySelector('.locked-note')),
          circles: [...document.querySelectorAll('[data-lesson-id]')].filter(vis).length,
          current: cur ? cur.name : null, currentId: cur ? cur.id : null, done,
          profiles: s ? (s.profiles || []).map(p => p.name) : null,
          cloud: ((document.querySelector('#cloud-slot') || {}).innerText || '').split('\\n')[0],
          status: (document.querySelector('.cloud-status') || {}).textContent || '',
          body: document.body.innerText};
}"""

STORE = """(sid) => {
  const keys = Object.keys(localStorage);
  const scoped = {}; keys.filter(k => k.startsWith('glon-l3-profiles-v1:')).forEach(k => {
    try { scoped[k] = (JSON.parse(localStorage.getItem(k)) || []).map(p => p.name); } catch (e) { scoped[k] = 'bad'; } });
  const pend = {}; keys.filter(k => k.startsWith('glon-cloud-pending-v1')).forEach(k => {
    try { pend[k] = (JSON.parse(localStorage.getItem(k)) || []).length; } catch (e) { pend[k] = -1; } });
  return {scoped, pending: pend, legacyGlobal: localStorage.getItem('glon-l3-profiles-v1'),
          mine: sid ? (pend['glon-cloud-pending-v1:' + sid] || 0) : null};
}"""

JS_API = """async ([path, opt]) => { try { const r = await fetch(path, Object.assign({credentials:'same-origin', cache:'no-store'}, opt||{}));
  return [r.status, (await r.text()).slice(0, 120)]; } catch (e) { return [-1, 'NETWORK-ERROR']; } }"""


def view(pg):
    return pg.evaluate(VIEW)


def store(pg, sid=None):
    return pg.evaluate(STORE, str(sid) if sid else None)


def leaks(v, *who):
    """Names/usernames of the given accounts that appear in the visible page text."""
    out = []
    for u, _, disp in who:
        if disp in v["body"] or u in v["body"]:
            out.append(disp)
    return out


def hidden(v):
    return v["locked"] and v["circles"] == 0 and v["current"] is None


def settle(pg, s=12):
    pg.wait_for_timeout(s * 1000)


def short(v):
    return {k: v[k] for k in ("locked", "circles", "current", "done", "profiles", "cloud")}


acct = {}
for tag in "ABCFG":
    u, pw, disp, st = create(tag.lower())
    acct[tag] = (u, pw, disp)
    check(f"account {tag} created", st in (200, 201), status=st)
ids = {s["username"]: s["id"] for s in students()}
sid = {t: ids.get(u) for t, (u, _, _) in acct.items()}
check("F has a lower id than G (migration owner rule)", sid["F"] is not None and sid["G"] is not None and int(sid["F"]) < int(sid["G"]), f=sid["F"], g=sid["G"])
with open(os.path.join(W, "accounts.json"), "w") as f:
    os.chmod(f.name, 0o600)
    json.dump({u: pw for u, pw, _ in acct.values()}, f)
log = lambda *a: print(" ", *a, flush=True)  # noqa: E731
A, Bb, C, F, G = (acct[t] for t in "ABCFG")
ALL = list(acct.values())

try:
    with sync_playwright() as p:
        # ---------------------------------------------------------- P1
        print("== P1 fresh browser, signed out", flush=True)
        for dev in ("desktop", "phone"):
            br, ctx = B.context(p, dev)
            pg = ctx.new_page()
            pg.goto(B.APP, wait_until="networkidle")
            pg.wait_for_timeout(2000)
            v = view(pg)
            check(f"P1 {dev}: signed-out view hides lessons and profile", hidden(v), view=short(v))
            check(f"P1 {dev}: sign-in form offered", pg.locator("#cloud-slot input[placeholder=Username]").count() > 0)
            br.close()

        # ---------------------------------------------------------- P2
        print("== P2 shared browser A -> B -> A (phone)", flush=True)
        br, ctx = B.context(p, "phone")
        pg = ctx.new_page()
        B.sign_in(pg, A[0], A[1])
        v = view(pg)
        check("P2 A signed in sees its own profile only", v["current"] == A[2] and v["profiles"] == [A[2]], view=short(v))
        check("P2 A lesson completed in browser", B.complete_lesson(pg, L1, log=log))
        settle(pg)
        a1 = server(A[0], A[1])
        check("P2 A lesson reached A", L1 in a1["completed"], server=a1)
        B.sign_out(pg)
        pg.wait_for_timeout(1500)
        v = view(pg)
        check("P2 after sign-out nothing is visible", hidden(v) and not leaks(v, A), view=short(v), leaks=leaks(v, A))
        B.sign_in(pg, Bb[0], Bb[1])
        settle(pg)
        v, b2 = view(pg), server(Bb[0], Bb[1])
        check("P2 B sees only B's profile", v["current"] == Bb[2] and v["profiles"] == [Bb[2]] and not v["done"] and not leaks(v, A), view=short(v))
        check("P2 B's server holds nothing of A", not b2["completed"] and not b2["started"] and b2["events"] == 0, server=b2)
        B.sign_out(pg)
        B.sign_in(pg, A[0], A[1])
        settle(pg, 5)
        v = view(pg)
        check("P2 A signs in again and sees its lesson", v["current"] == A[2] and L1 in v["done"] and not leaks(v, Bb), view=short(v))

        # ---------------------------------------------------------- P3
        print("== P3 unsynchronised progress at sign-out", flush=True)
        blocked = {"on": True, "n": 0}

        def block(route):
            if route.request.method == "PUT" and blocked["on"]:
                blocked["n"] += 1
                return route.fulfill(status=503, body="blocked by test")
            return route.continue_()
        ctx.route("**/api/lesson*", block)
        check("P3 A completes a lesson while saves fail", B.complete_lesson(pg, L2, log=log))
        settle(pg, 5)
        sa = store(pg, sid["A"])
        check("P3 A has pending changes", sa["mine"] > 0 and blocked["n"] > 0, pending=sa["pending"], blocked=blocked["n"])
        B.sign_out(pg)
        pg.wait_for_timeout(1500)
        v = view(pg)
        check("P3 signed out with pending changes: nothing visible", hidden(v) and not leaks(v, A), view=short(v))
        B.sign_in(pg, Bb[0], Bb[1])
        blocked["on"] = False
        settle(pg, 20)
        b3 = server(Bb[0], Bb[1])
        check("P3 none of A's pending lesson reached B", L2 not in b3["started"] and b3["events"] == 0, server=b3)
        sb = store(pg, sid["B"])
        check("P3 A's queue kept under A while B is signed in", sb["pending"].get(f"glon-cloud-pending-v1:{sid['A']}", 0) > 0, pending=sb["pending"])
        B.sign_out(pg)
        B.sign_in(pg, A[0], A[1])
        settle(pg, 20)
        a3 = server(A[0], A[1])
        check("P3 A's pending lesson reaches A on its next sign-in", L2 in a3["completed"], server=a3)
        check("P3 A's queue empties after it syncs", store(pg, sid["A"])["mine"] == 0, pending=store(pg, sid["A"])["pending"])
        ctx.unroute("**/api/lesson*")
        br.close()

        # ---------------------------------------------------------- P4
        print("== P4 two tabs with real pending changes", flush=True)
        br, ctx = B.context(p, "desktop")
        t1 = ctx.new_page()
        B.sign_in(t1, A[0], A[1])
        a_csrf =t1.evaluate("async () => (await (await fetch('/api/session', {cache:'no-store'})).json()).csrf || ''")
        check("P4 A's CSRF token captured in tab 1", bool(a_csrf))
        blk = {"n": 0}

        def block1(route):
            if route.request.method == "PUT":
                blk["n"] += 1
                return route.fulfill(status=503, body="blocked by test")
            return route.continue_()
        ctx.route("**/api/lesson*", block1)   # every tab: no tab may deliver A's queue early
        check("P4 tab 1 (A) completes a lesson while saves fail", B.complete_lesson(t1, L3, log=log))
        settle(t1, 4)
        p1 = store(t1, sid["A"])["mine"]
        check("P4 A has real pending changes in tab 1", p1 > 0 and blk["n"] > 0, pending=p1, blocked=blk["n"])
        t2 = ctx.new_page()
        t2.goto(B.APP, wait_until="networkidle")
        t2.wait_for_timeout(2000)
        B.sign_out(t2)
        B.sign_in(t2, Bb[0], Bb[1])
        t1.bring_to_front()
        t1.wait_for_timeout(4000)
        v1 = view(t1)
        check("P4 stale tab 1 locks after B signs in elsewhere", hidden(v1) and not leaks(v1, A, Bb), view=short(v1), leaks=leaks(v1, A, Bb))
        check("P4 A's queue survives in the locked tab", store(t1, sid["A"])["mine"] > 0, pending=store(t1)["pending"])
        a_mid = server(A[0], A[1])
        check("P4 A's queued lesson not delivered while A's tab is locked", L3 not in a_mid["completed"], server=a_mid)
        ctx.unroute("**/api/lesson*")
        r_sync = t1.evaluate(JS_API, ["/api/sync?after=&course=cantonese-foundations&history=auto", {"headers": {"X-CSRF-Token": a_csrf}}])
        r_none = t1.evaluate(JS_API, ["/api/sync?after=&course=cantonese-foundations&history=auto", {}])
        r_put = t1.evaluate(JS_API, ["/api/lesson?" + urllib.parse.urlencode({"lesson": L3, "course": "cantonese-foundations", "started": 1, "completed": 1, "slide": 0, "version": 0}),
                                     {"method": "PUT", "headers": {"X-CSRF-Token": a_csrf, "Content-Type": "application/json"}, "body": "{}"}])
        check("P4 stale A token under B's cookie: GET /api/sync refused", r_sync[0] == 403, got=r_sync)
        check("P4 no token under B's cookie: GET /api/sync refused", r_none[0] == 403, got=r_none)
        check("P4 stale A token under B's cookie: PUT /api/lesson refused", r_put[0] == 403, got=r_put)
        b4 = server(Bb[0], Bb[1])
        check("P4 nothing from the stale tab reached B", L3 not in b4["started"] and b4["events"] == 0, server=b4)
        t1.goto(B.APP, wait_until="networkidle")      # tab 1 now shows the browser's current session (B)
        t1.wait_for_timeout(2000)
        B.sign_out(t1)
        B.sign_in(t1, A[0], A[1])
        v1 = view(t1)
        check("P4 A signed in again on tab 1", v1["current"] == A[2], view=short(v1))
        settle(t1, 20)
        a4 = server(A[0], A[1])
        check("P4 A's pending lesson reaches A after A signs in again", L3 in a4["completed"], server=a4, pending=store(t1, sid["A"])["pending"])
        t2.bring_to_front()
        t2.wait_for_timeout(4000)
        v2 = view(t2)
        check("P4 tab 2 (B) locks after A signs in on tab 1", hidden(v2) and not leaks(v2, A, Bb), view=short(v2))
        check("P4 B still holds nothing", server(Bb[0], Bb[1])["events"] == 0)

        # ---------------------------------------------------------- P5
        print("== P5 back navigation after sign-out", flush=True)
        t1.bring_to_front()
        t1.goto(B.APP, wait_until="networkidle")
        t1.wait_for_timeout(2000)
        v = view(t1)
        check("P5 A signed in before navigating", v["current"] == A[2], view=short(v))
        t1.goto(gl.BASE + "/student/tutorial.html", wait_until="networkidle")
        # sign out from the tutorial page's origin (same cookie), as another tab would
        t1.evaluate("""async () => { const s = await (await fetch('/api/session', {cache:'no-store'})).json();
          await fetch('/api/logout', {method:'POST', headers:{'X-CSRF-Token': s.csrf || '', 'Content-Type':'application/x-www-form-urlencoded'}, body:''}); }""")
        t1.go_back(wait_until="networkidle")
        t1.wait_for_timeout(3000)
        v = view(t1)
        check("P5 Back after sign-out shows nothing of A", hidden(v) and not leaks(v, A), view=short(v))
        br.close()

        # ---------------------------------------------------------- P6
        print("== P6 legacy migration with a poisoned shared binding", flush=True)
        br, ctx = B.context(p, "phone")
        pg = ctx.new_page()
        pg.goto(gl.BASE + "/version.js")
        guest_name = "GuestLegacy" + secrets.token_hex(2)
        pg.evaluate("""([f, g, gname]) => {
          const legacy = [
            {id:'learner-legacyF', name:'LegacyF', courses:[{courseId:'cantonese-foundations', enrolled:true,
              lessonProgress:{'fsi-01-day-01':{started:true, completed:true, lastSlide:3}}}], items:{}, history:[], prefs:{}},
            {id:'learner-guestX', name:gname, courses:[], items:{}, history:[], prefs:{}}];
          localStorage.setItem('glon-l3-profiles-v1', JSON.stringify(legacy));
          localStorage.setItem('glon-l3-active-v1', 'learner-legacyF');
          localStorage.setItem('glon-cloud-profile-v1:' + f, 'learner-legacyF');
          localStorage.setItem('glon-cloud-profile-v1:' + g, 'learner-legacyF');
          ['glon-l3-storage-v2', 'glon-cloud-session-v1', 'glon-last-account-v1'].forEach(k => localStorage.removeItem(k));
        }""", [str(sid["F"]), str(sid["G"]), guest_name])
        pg.goto(B.APP, wait_until="networkidle")
        pg.wait_for_timeout(2000)
        v, s0 = view(pg), store(pg)
        check("P6 after migration, signed out: nothing visible (legacy and guest hidden)",
              hidden(v) and "LegacyF" not in v["body"] and guest_name not in v["body"], view=short(v))
        check("P6 guest profile kept in the guest scope", guest_name in (s0["scoped"].get("glon-l3-profiles-v1:guest") or []), scoped=s0["scoped"])
        check("P6 old global profile key removed", s0["legacyGlobal"] is None, legacy=(s0["legacyGlobal"] or "")[:60])
        B.sign_in(pg, F[0], F[1])
        settle(pg, 8)
        v = view(pg)
        check("P6 F (lower id) keeps the legacy profile", v["currentId"] == "learner-legacyF" and L1 in v["done"] and guest_name not in v["body"], view=short(v))
        B.sign_out(pg)
        B.sign_in(pg, G[0], G[1])
        settle(pg, 8)
        v, g6 = view(pg), server(G[0], G[1])
        check("P6 G gets a fresh profile, nothing of F's", v["currentId"] not in (None, "learner-legacyF") and not v["done"] and "LegacyF" not in (v["profiles"] or []) and guest_name not in v["body"], view=short(v))
        check("P6 G's server holds nothing", not g6["completed"] and g6["events"] == 0, server=g6)
        br.close()

        # ---------------------------------------------------------- P7
        print("== P7 offline unlock through a local secure-context proxy", flush=True)
        PORT = 8492
        PBASE = f"http://localhost:{PORT}"
        HOP = {"connection", "keep-alive", "proxy-connection", "transfer-encoding", "te", "trailer", "upgrade", "host"}
        SCTX = ssl._create_unverified_context()
        pstate = {"offline": False}

        class H(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def go(self):
                n = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(n) if n else None
                if pstate["offline"]:
                    self.close_connection = True
                    return
                hdrs = {k: v for k, v in self.headers.items() if k.lower() not in HOP}
                hdrs["Host"] = f"{gl.HOST}:{gl.PORT}"
                if "Origin" in hdrs:
                    hdrs["Origin"] = OWN
                c = http.client.HTTPSConnection(gl.HOST, gl.PORT, context=SCTX, timeout=60)
                try:
                    c.request(self.command, self.path, body=body, headers=hdrs)
                    r = c.getresponse()
                    data = r.read()
                    self.send_response_only(r.status, r.reason)
                    for k, val in r.getheaders():
                        if k.lower() in HOP or k.lower() == "content-length":
                            continue
                        self.send_header(k, val)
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
        d = tempfile.mkdtemp(dir=W)
        ctx = p.chromium.launch_persistent_context(d, http_credentials={"username": gl.SITE[0], "password": gl.SITE[1]})
        pg = ctx.new_page()
        pg.goto(PBASE + "/student/", wait_until="load")
        t0 = time.time()
        while time.time() - t0 < 30 and not pg.evaluate("!!(navigator.serviceWorker && navigator.serviceWorker.controller)"):
            pg.wait_for_timeout(1000)
            if time.time() - t0 > 4:
                pg.reload(wait_until="load")
        check("P7 service worker controls the page", pg.evaluate("!!(navigator.serviceWorker && navigator.serviceWorker.controller)"))
        pg.fill("#cloud-slot input[placeholder=Username]", C[0])
        pg.fill("#cloud-slot input[placeholder=Password]", C[1])
        pg.locator("#cloud-slot button", has_text="Sign in").first.click()
        pg.wait_for_timeout(9000)
        pg.wait_for_load_state("load")
        v = view(pg)
        check("P7 C signed in through the proxy", v["current"] == C[2], view=short(v))
        check("P7 C completes a lesson online", B.complete_lesson(pg, L1, log=log))
        settle(pg, 10)
        has_ver = pg.evaluate(f"!!localStorage.getItem('glon-offline-auth-v1:{sid['C']}')")
        stored = pg.evaluate(f"localStorage.getItem('glon-offline-auth-v1:{sid['C']}') || ''")
        check("P7 offline verifier stored, password itself not stored", has_ver and C[1] not in json.dumps(dict(pg.evaluate("Object.fromEntries(Object.entries(localStorage))"))),
              verifier_fields=sorted((json.loads(stored) if stored else {}).keys()))
        pg.close()
        pstate["offline"] = True
        ctx.set_offline(True)
        pg = ctx.new_page()
        try:
            pg.goto(PBASE + "/student/", wait_until="domcontentloaded", timeout=30000)
        except Exception as e:  # noqa: BLE001
            log("offline goto", str(e)[:120])
        pg.wait_for_timeout(3000)
        v = view(pg)
        check("P7 offline: page loads, locked, anonymous", hidden(v) and not leaks(v, C), view=short(v))
        check("P7 offline: unlock form offered", pg.locator("#cloud-slot button", has_text="Unlock").count() > 0, cloud=v["cloud"])

        def unlock(pw):
            pg.fill("#cloud-slot input[placeholder=Password]", pw)
            pg.locator("#cloud-slot button", has_text="Unlock").first.click()
            pg.wait_for_timeout(3000)
            return view(pg)
        v = unlock("wrong-password-" + secrets.token_hex(3))
        check("P7 wrong password refused", hidden(v) and not leaks(v, C), view=short(v), status=v["status"])
        v = unlock(A[1])
        check("P7 another student's password refused", hidden(v) and not leaks(v, C), view=short(v))
        v = unlock(C[1])
        check("P7 correct password unlocks C's progress", v["current"] == C[2] and L1 in v["done"], view=short(v))
        pstate["offline"] = False
        ctx.set_offline(False)
        pg.locator("#cloud-slot button", has_text="Sync").first.click()
        pg.wait_for_timeout(5000)
        st_txt = view(pg)["status"]
        check("P7 Sync after reconnecting reports Synced.", st_txt.strip() == "Synced.", status=st_txt)
        c7 = server(C[0], C[1])
        check("P7 C's lesson is on the server", L1 in c7["completed"], server=c7)
        ctx.close()
        srv.shutdown()
finally:
    for tag, (u, _, _) in acct.items():
        T("/api/teacher/manage?" + urllib.parse.urlencode({"username": u, "action": "disable"}), {})
    names = {u for u, _, _ in acct.values()}
    q = {s["username"]: s.get("status") for s in students() if s["username"] in names}
    check("disposable accounts quarantined", len(q) == len(names) and all(v == "quarantined" for v in q.values()), state=q)

json.dump(results, open(os.path.join(W, "privacy-probe.json"), "w"), indent=1, ensure_ascii=False)
bad = [r for r in results if not r["ok"]]
print(f"\nPILOT09_PRIVACY {'PASS' if not bad else 'FAIL'}: {len(results) - len(bad)} ok, {len(bad)} failed")
sys.exit(1 if bad else 0)
