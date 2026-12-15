#!/usr/bin/env python3
"""GL-LANGUAGES-ACCOUNT-MANAGEMENT-01: independent browser acceptance (Claude).

usage: am01_browser.py WORK     (GLA_* environment as for the suite; teacher login needed)

Part U is a check-for-check Python port of the candidate's
tests/account-management-01/browser.js (no Node.js is available here); its
assertions are kept, in the same order.

Part X adds the cases the candidate's tests do not cover:
  X1 another device after a self-service change: its old session is
     revoked, its offline verifier still unlocks with the OLD password while
     offline (recorded as a finding), progress studied offline there stays
     queued, and reaches the account after signing in with the new password;
  X2 a teacher reset while the student's device has unsynchronised progress:
     the queue survives the revoked session and the forced change, and is
     uploaded afterwards;
  X3 the forced-change screen on a phone.
Disposable accounts are created through same-origin teacher POSTs and
quarantined at the end.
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
PREFIX = os.environ.get("GLA_PREFIX", "am1")
L1, L2 = "fsi-01-day-01", "fsi-01-day-02"
results = []
created = []
log = lambda *a: print(" ", *a, flush=True)  # noqa: E731


def check(name, ok, **d):
    results.append({"check": name, "ok": bool(ok), **d})
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " " + json.dumps(d, ensure_ascii=False, default=str)[:600]), flush=True)
    return ok


def finding(name, **d):
    results.append({"check": name, "ok": True, "finding": True, **d})
    print("FINDING " + name + " " + json.dumps(d, ensure_ascii=False, default=str)[:400], flush=True)


def T(path, form=None, extra=None):
    h = dict(SAME, **(extra or {}))
    st, b, _, _ = gl.req("POST", path, urllib.parse.urlencode(form or {}), h, auth=gl.TEACHER)
    return st, b


def create(tag, display):
    u = PREFIX + tag + secrets.token_hex(2)
    pw = "Am-" + secrets.token_urlsafe(10) + "!"
    st, b = T("/api/teacher/hash", {"password": pw})
    d = gl.js(b)
    st, b = T("/api/teacher/students?" + urllib.parse.urlencode({"username": u, "display_name": display}),
              {"salt": d["salt"], "hash": d["hash"]})
    if st != 201:
        raise SystemExit("create %s: %s %r" % (u, st, b[:80]))
    created.append(u)
    return u, pw


def reset(u, temp):
    st, b = T("/api/teacher/hash", {"password": temp})
    d = gl.js(b)
    return T("/api/teacher/manage?" + urllib.parse.urlencode({"username": u, "action": "reset"}),
             {"salt": d["salt"], "hash": d["hash"]})


def api_login(u, pw):
    s = gl.Student(u, pw)
    st, _, _ = s.login()
    return st, s


SEED = """async (lesson) => {
  const s = await fetch('/api/session', {credentials:'same-origin', cache:'no-store'}).then(r => r.json());
  if (!s || !s.csrf) return {status: 0, error: 'no session csrf'};
  const state = {prefs: {dailyNew: 10},
    items: {[lesson + ':vocab:v1:0']: {reading: {interval: 1, ease100: 250, reps: 1, due: 1790000000, lapses: 0,
            history: [{ts: 1790000000, rating: 3}]}}},
    history: [{ts: 1790000000, itemKey: lesson + ':vocab:v1', modality: 'reading', rating: 3, interval: 1, due: 1790000000}],
    lesson: {best: null, reviewEnrolled: true}};
  const q = new URLSearchParams({lesson, course: 'cantonese-foundations', started: 1, completed: 0, slide: 4, version: 0});
  const r = await fetch('/api/lesson?' + q.toString(), {method: 'PUT', credentials: 'same-origin', cache: 'no-store',
    headers: {'Content-Type': 'application/json', 'X-CSRF-Token': s.csrf}, body: JSON.stringify(state)});
  return {status: r.status, text: await r.text()};
}"""

SYNC = """async () => {
  const s = await fetch('/api/session', {credentials:'same-origin', cache:'no-store'}).then(r => r.json());
  const r = await fetch('/api/sync?after=', {credentials:'same-origin', cache:'no-store', headers: {'X-CSRF-Token': (s && s.csrf) || ''}});
  return {status: r.status, text: await r.text(), flag: s && s.student && s.student.must_change_password};
}"""

PENDING = """(sid) => { try { return (JSON.parse(localStorage.getItem('glon-cloud-pending-v1:' + sid)) || []).length; } catch (e) { return -1; } }"""


def wait_cloud(pg, want, timeout=20000):
    pg.wait_for_function("(w) => window.Cloud && window.Cloud.access && window.Cloud.access().signedIn === w", arg=want, timeout=timeout)


def student_login(pg, u, pw, base=None):
    pg.goto((base or OWN) + "/student/", wait_until="networkidle")
    pg.wait_for_selector('#cloud-ui input[placeholder="Username"]', timeout=20000)
    pg.fill('#cloud-ui input[placeholder="Username"]', u)
    pg.fill('#cloud-ui input[placeholder="Password"]', pw)
    pg.click('#cloud-ui button:has-text("Sign in")')


def status_has(pg, pattern, timeout=15000):
    pg.wait_for_function("(p) => new RegExp(p, 'i').test((document.querySelector('.cloud-status') || {}).textContent || '')",
                         arg=pattern, timeout=timeout)


def pw_message(pg):
    return pg.locator(".pw-message").inner_text()


def submit_pw(pg, cur=None, new=None, conf=None):
    if cur is not None:
        pg.fill("#cloud-current-password", cur)
    if new is not None:
        pg.fill("#cloud-new-password", new)
    if conf is not None:
        pg.fill("#cloud-confirm-password", conf)
    pg.click('.cloud-password-form button[type="submit"]')
    pg.wait_for_timeout(400)


def ctx_plain(p, device="desktop", teacher=False):
    br = p.chromium.launch(args=["--no-sandbox"])
    dev = p.devices["iPhone 13"] if device == "phone" else {"viewport": {"width": 1280, "height": 900}}
    kw = dict(ignore_https_errors=True, **dev)
    if teacher:
        kw["http_credentials"] = {"username": gl.TEACH[0], "password": gl.TEACH[1]}
    return br, br.new_context(**kw)


class Proxy:
    """A local http://localhost proxy: a secure context in which the service worker can serve the page offline."""
    HOP = {"connection", "keep-alive", "proxy-connection", "transfer-encoding", "te", "trailer", "upgrade", "host"}

    def __init__(self, port):
        self.port, self.offline = port, False
        sctx = ssl._create_unverified_context()
        outer = self

        class H(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def go(self):
                n = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(n) if n else None
                if outer.offline:
                    self.close_connection = True
                    return
                hdrs = {k: v for k, v in self.headers.items() if k.lower() not in Proxy.HOP}
                hdrs["Host"] = "%s:%d" % (gl.HOST, gl.PORT)
                if "Origin" in hdrs:
                    hdrs["Origin"] = OWN
                c = http.client.HTTPSConnection(gl.HOST, gl.PORT, context=sctx, timeout=60)
                try:
                    c.request(self.command, self.path, body=body, headers=hdrs)
                    r = c.getresponse()
                    data = r.read()
                    self.send_response_only(r.status, r.reason)
                    for k, val in r.getheaders():
                        if k.lower() in Proxy.HOP or k.lower() == "content-length":
                            continue
                        self.send_header(k, val)
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    if self.command != "HEAD":
                        self.wfile.write(data)
                finally:
                    c.close()
            do_GET = do_POST = do_PUT = do_DELETE = do_HEAD = do_OPTIONS = go

        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), H)
        self.srv.daemon_threads = True
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.base = "http://localhost:%d" % port


def sid_of(pg):
    return pg.evaluate("window.Cloud && window.Cloud.access ? window.Cloud.access().id : null")


try:
    with sync_playwright() as p:
        # =============================================================== U
        print("== U. port of the candidate's browser.js", flush=True)
        stamp = secrets.token_hex(3)
        nu, npw = create("n", "UI Normal " + stamp)
        ru, rpw = create("r", "UI Reset " + stamp)
        ou, opw = create("o", "UI Other " + stamp)
        new_npw, temp_r, final_r = "NewPass-" + stamp + "!", "TempPass-" + stamp + "!", "FinalPass-" + stamp + "!"
        br, sctx = ctx_plain(p)
        sp = sctx.new_page()
        perr = []
        sp.on("pageerror", lambda e: perr.append("PAGEERR " + str(e)))
        student_login(sp, nu, npw)
        sp.wait_for_selector("#account-badge.state-synced", timeout=20000)
        wait_cloud(sp, True)
        normal_id = sid_of(sp)
        check("U student signed in", bool(normal_id))
        out = sp.evaluate(SEED, "ui-lesson-normal-" + stamp)
        check("U seed progress", out["status"] == 200, out=out)
        s0 = sp.evaluate(SYNC)
        check("U progress visible", s0["status"] == 200 and ("ui-lesson-normal-" + stamp) in s0["text"], status=s0["status"])
        sp.click("#cloud-settings-btn")
        sp.wait_for_selector("#cloud-current-password", timeout=5000)
        check("U account settings shows Change password", "Change password" in sp.locator(".cloud-password-panel").inner_text())
        submit_pw(sp)
        check("U empty form: 'Enter your current password'", "Enter your current password" in pw_message(sp), msg=pw_message(sp))
        submit_pw(sp, npw, "short", "short")
        check("U short password: '8-128 bytes'", "8-128 bytes" in pw_message(sp), msg=pw_message(sp))
        submit_pw(sp, None, new_npw, new_npw + "x")
        check("U mismatch: 'do not match'", "do not match" in pw_message(sp), msg=pw_message(sp))
        submit_pw(sp, None, npw, npw)
        check("U same password: 'different from your current password'", "different from your current password" in pw_message(sp), msg=pw_message(sp))
        submit_pw(sp, None, new_npw, new_npw)
        status_has(sp, "Password changed")
        check("U badge still names the student", ("UI Normal " + stamp) in sp.locator("#account-badge").inner_text())
        wait_cloud(sp, True)
        s1 = sp.evaluate(SYNC)
        check("U session and progress kept after the change", s1["status"] == 200 and ("ui-lesson-normal-" + stamp) in s1["text"], status=s1["status"])
        off = sp.evaluate("(id) => localStorage.getItem('glon-offline-auth-v1:' + id)", normal_id)
        check("U offline verifier removed after the change", off is None, verifier=bool(off))
        sp.click('#cloud-ui button:has-text("Sign out")')
        sp.wait_for_selector('#cloud-ui input[placeholder="Username"]', timeout=10000)
        check("U signed out: 'Sign in to study'", "Sign in to study" in sp.locator("#main-panel").inner_text())
        check("U signed out: name not visible", ("UI Normal " + stamp) not in sp.locator("body").inner_text())
        sp.fill('#cloud-ui input[placeholder="Username"]', nu)
        sp.fill('#cloud-ui input[placeholder="Password"]', npw)
        sp.click('#cloud-ui button:has-text("Sign in")')
        status_has(sp, "invalid username or password", 10000)
        check("U old password refused in the UI", True)
        sp.fill('#cloud-ui input[placeholder="Password"]', new_npw)
        sp.click('#cloud-ui button:has-text("Sign in")')
        sp.wait_for_selector("#account-badge.state-synced", timeout=20000)
        wait_cloud(sp, True)
        check("U new password signs in", True)
        sp.click('#cloud-ui button:has-text("Sign out")')
        sp.wait_for_selector('#cloud-ui input[placeholder="Username"]', timeout=10000)
        sp.fill('#cloud-ui input[placeholder="Username"]', ou)
        sp.fill('#cloud-ui input[placeholder="Password"]', opw)
        sp.click('#cloud-ui button:has-text("Sign in")')
        sp.wait_for_selector("#account-badge.state-synced", timeout=20000)
        wait_cloud(sp, True)
        check("U second student sees nothing of the first", ("UI Normal " + stamp) not in sp.locator("body").inner_text())
        keys = sp.evaluate("Object.keys(localStorage)")
        check("U first student's local scope kept separately", ("glon-l3-profiles-v1:%s" % normal_id) in keys, keys=keys)
        check("U no page errors (student)", not [x for x in perr if "PAGEERR" in x], errors=perr)

        rctx = br.new_context(ignore_https_errors=True, viewport={"width": 1280, "height": 900})
        rp = rctx.new_page()
        rerr = []
        rp.on("pageerror", lambda e: rerr.append("PAGEERR " + str(e)))
        student_login(rp, ru, rpw)
        rp.wait_for_selector("#account-badge.state-synced", timeout=20000)
        wait_cloud(rp, True)
        out = rp.evaluate(SEED, "ui-lesson-reset-" + stamp)
        check("U reset student progress seeded", out["status"] == 200, out=out)
        reset_id = sid_of(rp)
        tbr, tctx = ctx_plain(p, teacher=True)
        tp = tctx.new_page()
        tp.goto(OWN + "/classroom/progress.html", wait_until="networkidle")
        tp.wait_for_function("() => /Showing|active|Loading/.test(document.getElementById('manage-status').textContent || '')", timeout=15000)
        disp = "UI Reset " + stamp
        tp.wait_for_function("(d) => Array.from(document.querySelectorAll('#manage-rows tr')).some(tr => tr.innerText.includes(d))", arg=disp, timeout=15000)
        row = tp.locator("#manage-rows tr", has_text=disp)
        check("U teacher row shows active", "active" in row.inner_text())
        prompt = {}

        def on_dialog(d):
            prompt["text"] = d.message
            d.accept(temp_r)
        tp.once("dialog", on_dialog)
        row.locator("button", has_text="Reset password").click()
        tp.wait_for_function("() => /Temporary password set/.test(document.getElementById('manage-status').textContent || '')", timeout=15000)
        check("U teacher prompt asks for a temporary password", "Temporary password" in prompt.get("text", ""), prompt=prompt.get("text", "")[:120])
        import re
        check("U teacher status: sessions revoked, must change", re.search(r"revoked.*must change", tp.locator("#manage-status").inner_text(), re.I) is not None,
              status=tp.locator("#manage-status").inner_text())
        body = tp.locator("body").inner_text()
        check("U teacher page shows neither password", rpw not in body and temp_r not in body)
        rp.reload(wait_until="networkidle")
        rp.wait_for_selector('#cloud-ui input[placeholder="Username"]', timeout=15000)
        check("U old tab locked after the reset", "Sign in to study" in rp.locator("#main-panel").inner_text())
        student_login(rp, ru, temp_r)
        rp.wait_for_selector("#cloud-current-password", timeout=20000)
        wait_cloud(rp, False)
        check("U forced change: mustChangePassword", rp.evaluate("Cloud.access().mustChangePassword") is True)
        check("U forced change panel", "Change temporary password" in rp.locator(".cloud-password-panel").inner_text())
        check("U forced change hides progress", "Sign in to study" in rp.locator("#main-panel").inner_text() and rp.locator("#unit-list").inner_text().strip() == "")
        check("U forced change: no 'Saved to your account'", "Saved to your account" not in rp.locator("#cloud-ui").inner_text())
        fa = rp.evaluate(SYNC)
        check("U forced change: sync refused 403 'password change required'", fa["status"] == 403 and "password change required" in fa["text"] and fa["flag"] in (1, True), api=fa)
        submit_pw(rp, temp_r, final_r, final_r + "x")
        check("U forced form: mismatch message", "do not match" in pw_message(rp), msg=pw_message(rp))
        submit_pw(rp, None, None, final_r)
        rp.wait_for_selector("#account-badge.state-synced", timeout=20000)
        wait_cloud(rp, True)
        check("U forced change cleared", rp.evaluate("Cloud.access().mustChangePassword") is False)
        check("U progress view back", "Sign in to study" not in rp.locator("#main-panel").inner_text())
        s2 = rp.evaluate(SYNC)
        check("U progress kept after forced change", s2["status"] == 200 and ("ui-lesson-reset-" + stamp) in s2["text"])
        check("U no offline verifier after forced change", rp.evaluate("(id) => localStorage.getItem('glon-offline-auth-v1:' + id)", reset_id) is None)
        check("U temporary password no longer works", api_login(ru, temp_r)[0] == 401)
        check("U final password works", api_login(ru, final_r)[0] == 200)
        check("U no page errors (reset)", not [x for x in rerr if "PAGEERR" in x], errors=rerr)
        tbr.close()
        br.close()

        # =============================================================== X1
        print("== X1 another device after a self-service change", flush=True)
        xu, xpw = create("x", "X One " + stamp)
        x_new = "XNew-" + stamp + "!"
        px = Proxy(8494)
        d = tempfile.mkdtemp(dir=W)
        xctx = p.chromium.launch_persistent_context(d)
        xp = xctx.new_page()
        xp.goto(px.base + "/student/", wait_until="load")
        t0 = time.time()
        while time.time() - t0 < 30 and not xp.evaluate("!!(navigator.serviceWorker && navigator.serviceWorker.controller)"):
            xp.wait_for_timeout(1000)
            if time.time() - t0 > 4:
                xp.reload(wait_until="load")
        check("X1 device X: service worker controls the page", xp.evaluate("!!(navigator.serviceWorker && navigator.serviceWorker.controller)"))
        xp.fill("#cloud-slot input[placeholder=Username]", xu)
        xp.fill("#cloud-slot input[placeholder=Password]", xpw)
        xp.locator("#cloud-slot button", has_text="Sign in").first.click()
        xp.wait_for_timeout(9000)
        xp.wait_for_load_state("load")
        x_sid = sid_of(xp)
        check("X1 device X signed in", bool(x_sid))
        check("X1 device X completes a lesson online", B.complete_lesson(xp, L1, log=log))
        xp.wait_for_timeout(8000)
        check("X1 device X holds an offline verifier", bool(xp.evaluate("(id) => localStorage.getItem('glon-offline-auth-v1:' + id)", x_sid)))
        # device Y changes the password
        br, yctx = ctx_plain(p)
        yp = yctx.new_page()
        student_login(yp, xu, xpw)
        yp.wait_for_selector("#account-badge.state-synced", timeout=20000)
        yp.click("#cloud-settings-btn")
        yp.wait_for_selector("#cloud-current-password", timeout=5000)
        submit_pw(yp, xpw, x_new, x_new)
        status_has(yp, "Password changed")
        check("X1 device Y changed the password", True)
        br.close()
        # device X goes offline
        xp.close()
        px.offline = True
        xctx.set_offline(True)
        xp = xctx.new_page()
        try:
            xp.goto(px.base + "/student/", wait_until="domcontentloaded", timeout=30000)
        except Exception as e:  # noqa: BLE001
            log("offline goto", str(e)[:120])
        xp.wait_for_timeout(3000)
        unl = xp.locator("#cloud-slot button", has_text="Unlock").count() > 0
        check("X1 device X offline: unlock form offered", unl)

        def unlock(pw):
            xp.fill("#cloud-slot input[placeholder=Password]", pw)
            xp.locator("#cloud-slot button", has_text="Unlock").first.click()
            xp.wait_for_timeout(3000)
            return xp.evaluate("window.Cloud && window.Cloud.access ? window.Cloud.access() : null")
        a_new = unlock(x_new) if unl else None
        new_unlocked = bool(a_new and (a_new.get("signedIn") or a_new.get("offline")))
        log("unlock with the NEW password on device X:", a_new)
        a_old = None
        if not new_unlocked and unl:
            a_old = unlock(xpw)
            log("unlock with the OLD password on device X:", a_old)
        old_unlocked = bool(a_old and (a_old.get("signedIn") or a_old.get("offline")))
        if old_unlocked:
            finding("X1 limitation: after a password change on another device, device X still unlocks offline with the OLD password "
                    "(its verifier cannot be revoked until it reconnects); the new password does not unlock it",
                    new_unlocks=new_unlocked, old_unlocks=old_unlocked)
        studied = False
        if old_unlocked:
            finished = B.complete_lesson(xp, L2, max_s=90, log=log)
            xp.wait_for_timeout(3000)
            # An uncached lesson cannot always be finished offline (its media are not cached); what matters
            # here is that the progress studied offline is queued and later reaches the account.
            log("offline lesson finished:", finished)
            studied = xp.evaluate(PENDING, x_sid) > 0
            check("X1 device X studied offline and queued the progress", studied, pending=xp.evaluate(PENDING, x_sid))
        # back online
        px.offline = False
        xctx.set_offline(False)
        xp.reload(wait_until="load")
        xp.wait_for_timeout(8000)
        acc = xp.evaluate("window.Cloud && window.Cloud.access ? window.Cloud.access() : null")
        st_txt = xp.evaluate("(document.querySelector('.cloud-status') || {}).textContent || ''")
        log("device X back online:", acc, st_txt)
        check("X1 device X back online: revoked session is not treated as signed in", not (acc and acc.get("signedIn")), access=acc)
        check("X1 device X never claims Synced. with a revoked session", st_txt.strip() != "Synced.", status=st_txt)
        check("X1 device X keeps the offline queue while signed out", (xp.evaluate(PENDING, x_sid) > 0) if studied else True,
              pending=xp.evaluate(PENDING, x_sid))
        ver_after = xp.evaluate("(id) => localStorage.getItem('glon-offline-auth-v1:' + id)", x_sid)
        if ver_after:
            finding("X1 limitation: device X keeps the stale offline verifier after reconnecting with a revoked session (until it next signs in)")
        if xp.locator("#cloud-slot input[placeholder=Username]").count():
            xp.fill("#cloud-slot input[placeholder=Username]", xu)
        xp.fill("#cloud-slot input[placeholder=Password]", x_new)
        xp.locator("#cloud-slot button", has_text="Sign in").first.click()
        xp.wait_for_timeout(12000)
        xp.wait_for_load_state("load")
        xp.wait_for_timeout(8000)
        st, s = api_login(xu, x_new)
        st2, rows = s.sync()
        sv = gl.server_summary(rows)
        check("X1 lesson completed before the change is on the server", L1 in sv["completed"], server=sv["completed"])
        if studied:
            check("X1 progress studied offline on device X reaches the account after signing in with the new password",
                  L2 in sv["lessons"], server=sorted(sv["lessons"]))
            check("X1 device X queue empties", xp.evaluate(PENDING, x_sid) == 0, pending=xp.evaluate(PENDING, x_sid))
        old_ver = xp.evaluate("(id) => localStorage.getItem('glon-offline-auth-v1:' + id)", x_sid)
        log("device X verifier after signing in again:", bool(old_ver))
        xctx.close()
        px.srv.shutdown()

        # =============================================================== X2
        print("== X2 teacher reset while the device has unsynchronised progress", flush=True)
        zu, zpw = create("z", "Z Two " + stamp)
        ztemp, zfinal = "ZTemp-" + stamp + "!", "ZFinal-" + stamp + "!"
        br, zctx = ctx_plain(p)
        zp = zctx.new_page()
        student_login(zp, zu, zpw)
        zp.wait_for_selector("#account-badge.state-synced", timeout=20000)
        wait_cloud(zp, True)
        z_sid = sid_of(zp)
        blocked = {"on": True, "n": 0}

        def block(route):
            if route.request.method == "PUT" and blocked["on"]:
                blocked["n"] += 1
                return route.fulfill(status=503, body="blocked by test")
            return route.continue_()
        zctx.route("**/api/lesson*", block)
        check("X2 lesson completed while saves fail", B.complete_lesson(zp, L1, log=log))
        zp.wait_for_timeout(4000)
        q0 = zp.evaluate(PENDING, z_sid)
        check("X2 device has queued changes", q0 > 0 and blocked["n"] > 0, pending=q0, blocked=blocked["n"])
        st, b = reset(zu, ztemp)
        check("X2 teacher reset", st == 200, status=st)
        blocked["on"] = False
        zctx.unroute("**/api/lesson*")
        zp.reload(wait_until="networkidle")
        zp.wait_for_timeout(5000)
        acc = zp.evaluate("window.Cloud.access()")
        check("X2 after reset the device is signed out", not acc.get("signedIn"), access=acc)
        check("X2 queue kept after the revoked session", zp.evaluate(PENDING, z_sid) > 0, pending=zp.evaluate(PENDING, z_sid))
        student_login(zp, zu, ztemp)
        zp.wait_for_selector("#cloud-current-password", timeout=20000)
        check("X2 forced change screen", zp.evaluate("Cloud.access().mustChangePassword") is True)
        check("X2 queue kept during the forced change", zp.evaluate(PENDING, z_sid) > 0, pending=zp.evaluate(PENDING, z_sid))
        submit_pw(zp, ztemp, zfinal, zfinal)
        zp.wait_for_selector("#account-badge.state-synced", timeout=30000)
        zp.wait_for_timeout(10000)
        st, s = api_login(zu, zfinal)
        st2, rows = s.sync()
        sv = gl.server_summary(rows)
        check("X2 the queued lesson reaches the account after the forced change", L1 in sv["completed"], server=sv["completed"])
        check("X2 queue empties", zp.evaluate(PENDING, z_sid) == 0, pending=zp.evaluate(PENDING, z_sid))
        br.close()

        # =============================================================== X3
        print("== X3 forced change on a phone", flush=True)
        pu, ppw = create("p", "P Three " + stamp)
        ptemp, pfinal = "PTemp-" + stamp + "!", "PFinal-" + stamp + "!"
        reset(pu, ptemp)
        br, pctx = ctx_plain(p, "phone")
        pp = pctx.new_page()
        student_login(pp, pu, ptemp)
        pp.wait_for_selector("#cloud-current-password", timeout=20000)
        box = pp.locator(".cloud-password-form button[type='submit']").bounding_box()
        vw = pp.viewport_size["width"]
        check("X3 phone: forced-change form fits the screen", box and box["x"] >= 0 and box["x"] + box["width"] <= vw, box=box, width=vw)
        pp.screenshot(path=os.path.join(W, "x3-phone-forced-change.png"))
        submit_pw(pp, ptemp, pfinal, pfinal)
        pp.wait_for_selector("#account-badge.state-synced", timeout=30000)
        check("X3 phone: forced change completes", pp.evaluate("Cloud.access().mustChangePassword") is False)
        br.close()
finally:
    for u in created:
        T("/api/teacher/manage?" + urllib.parse.urlencode({"username": u, "action": "disable"}))
    st, b, _, _ = gl.req("GET", "/api/teacher/students?status=all", None, {}, auth=gl.TEACHER)
    q = {s["username"]: s.get("status") for s in (gl.js(b) or {}).get("students", []) if s["username"] in created}
    check("disposable accounts quarantined", len(q) == len(created) and all(v == "quarantined" for v in q.values()), state=q)

json.dump(results, open(os.path.join(W, "am01-browser.json"), "w"), indent=1, ensure_ascii=False)
bad = [r for r in results if not r["ok"]]
fnd = [r for r in results if r.get("finding")]
print(f"\nAM01_BROWSER {'PASS' if not bad else 'FAIL'}: {len(results) - len(bad) - len(fnd)} ok, {len(bad)} failed, {len(fnd)} findings")
sys.exit(1 if bad else 0)
