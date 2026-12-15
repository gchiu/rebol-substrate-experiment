"""Browser checks (Chromium, desktop and phone) for TEACHER-PROGRESS-02.
usage: browser_test.py OUT_DIR   (environment: see tpcfg.py; run seed.py first)"""
import sys, os, json, time
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tpcfg
L = sys.argv[1]; B = tpcfg.BASE
os.makedirs(L + "/shots", exist_ok=True)
teacher_pw = tpcfg.TEACHER[1]
students = json.load(open(tpcfg.env("TP_STUDENTS")))
SITE = {"username": tpcfg.env("TP_SITE_USER"), "password": tpcfg.env("TP_SITE_PASS")}
res = []
def check(name, ok, detail=""):
    res.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name + (" — " + str(detail) if detail else ""), flush=True)

with sync_playwright() as p:
    br = p.chromium.launch()
    # ---------------- teacher dashboard ----------------
    # Expected counts come from the server, so extra test accounts don't break the checks.
    import base64, ssl, urllib.request
    _rq = urllib.request.Request(B + "/api/teacher/students?status=all", headers={"Authorization": "Basic " + base64.b64encode(("%s:%s" % tpcfg.TEACHER).encode()).decode()})
    _every = json.load(urllib.request.urlopen(_rq, context=ssl._create_unverified_context()))["students"]
    TOTAL = len(_every); ACTIVE = sum(1 for x in _every if x["status"] == "active"); INACTIVE = TOTAL - ACTIVE
    print("candidate holds %d accounts, %d active" % (TOTAL, ACTIVE), flush=True)
    for label, vp in (("desktop", {"width": 1280, "height": 900}), ("mobile", {"width": 390, "height": 844})):
        ctx = br.new_context(ignore_https_errors=True, viewport=vp, http_credentials={"username": tpcfg.TEACHER[0], "password": teacher_pw})
        pg = ctx.new_page(); log = []
        pg.on("request", lambda r: log.append(("start", r.url, time.time())) if "/api/teacher/" in r.url else None)
        pg.on("requestfinished", lambda r: log.append(("end", r.url, time.time())) if "/api/teacher/" in r.url else None)
        pg.goto(B + "/classroom/progress.html", wait_until="networkidle")
        pg.wait_for_function("document.getElementById('manage-status').textContent.startsWith('Showing')", timeout=20000)
        st = pg.inner_text("#status"); ms = pg.inner_text("#manage-status"); body = pg.inner_text("body")
        if label == "desktop":
            check("progress table loads", st == "%d active students" % ACTIVE, st)
            check("student list defaults to active", ms.startswith("Showing %d active of %d accounts (%d active)" % (ACTIVE, TOTAL, ACTIVE)), ms)
            check("no Caddy/basic-auth developer text", "Caddy" not in body and "basic-auth" not in body)
            starts = [x for x in log if x[0] == "start"]; ends = {x[1]: x[2] for x in log if x[0] == "end"}
            prog_end = next(t for u, t in ends.items() if "/progress" in u)
            list_start = next(t for k, u, t in starts if "/students" in u)
            check("requests are sequential (list starts after progress ends)", list_start >= prog_end, "gap %.3fs" % (list_start - prog_end))
            pg.select_option("#manage-filter", "inactive")
            pg.wait_for_function("document.getElementById('manage-status').textContent.startsWith('Showing %d ')" % INACTIVE, timeout=30000)
            check("archived accounts load on request", True, pg.inner_text("#manage-status"))
            pg.screenshot(path=f"{L}/shots/dashboard-inactive.png", full_page=False)
        else:
            check("mobile dashboard loads", st == "%d active students" % ACTIVE and ms.startswith("Showing %d active" % ACTIVE), ms)
        pg.screenshot(path=f"{L}/shots/dashboard-{label}.png", full_page=True)
        ctx.close()
    # simulated failures
    ctx = br.new_context(ignore_https_errors=True, http_credentials={"username": tpcfg.TEACHER[0], "password": teacher_pw})
    pg = ctx.new_page()
    pg.route("**/api/teacher/progress", lambda r: r.fulfill(status=503, content_type="text/plain; charset=utf-8", body="timed out waiting for the Glon evaluator"))
    pg.goto(B + "/classroom/progress.html", wait_until="networkidle")
    pg.wait_for_function("document.querySelector('#status button')", timeout=20000)
    st = pg.inner_text("#status")
    check("503 text/plain gives a readable busy message", "server is busy" in st and "Unexpected token" not in st, st)
    check("student list still loads after the progress failure", pg.inner_text("#manage-status").startswith("Showing %d active" % ACTIVE))
    pg.screenshot(path=f"{L}/shots/dashboard-503.png")
    pg.unroute("**/api/teacher/progress")
    pg.click("#status button")
    pg.wait_for_function("document.getElementById('status').textContent === '%d active students'" % ACTIVE, timeout=20000)
    check("Try again recovers", pg.locator("#rows tr").count() == ACTIVE)
    pg.route("**/api/teacher/students*", lambda r: r.abort("failed"))
    pg.select_option("#manage-filter", "all")
    pg.wait_for_function("document.querySelector('#manage-status button')", timeout=20000)
    check("network failure message", "Cannot reach the server" in pg.inner_text("#manage-status"), pg.inner_text("#manage-status"))
    pg.unroute("**/api/teacher/students*")
    pg.route("**/api/teacher/students*", lambda r: r.fulfill(status=200, content_type="text/html", body="<html>login</html>"))
    pg.click("#manage-status button")
    pg.wait_for_function("document.querySelector('#manage-status button')", timeout=20000)
    check("non-JSON 200 reply handled", "unexpected reply" in pg.inner_text("#manage-status"), pg.inner_text("#manage-status"))
    ctx.close()
    # ---------------- student identity and save state ----------------
    for label, vp in (("desktop", {"width": 1280, "height": 900}), ("mobile", {"width": 390, "height": 844})):
        ctx = br.new_context(ignore_https_errors=True, viewport=vp, http_credentials=SITE)
        pg = ctx.new_page(); errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(B + "/student/", wait_until="networkidle")
        pg.wait_for_function("document.querySelector('#account-badge .account-who')", timeout=20000)
        who = pg.inner_text("#account-badge .account-who"); where = pg.inner_text("#account-badge .account-where")
        check(f"{label}: signed out badge", who == "Not signed in" and "Nothing is saved" in where, where)
        pg.screenshot(path=f"{L}/shots/student-{label}-signed-out.png")
        user = "cand01" if label == "desktop" else "cand02"
        pg.fill("#cloud-ui input[autocomplete=username]", user)
        pg.fill("#cloud-ui input[type=password]", students[user])
        pg.click("#cloud-ui button:has-text('Sign in')")
        pg.wait_for_load_state("networkidle")
        pg.wait_for_function("document.querySelector('#account-badge.state-synced')", timeout=30000)
        who = pg.inner_text("#account-badge .account-who"); where = pg.inner_text("#account-badge .account-where")
        n = "1" if user == "cand01" else "2"
        check(f"{label}: identity shown prominently", who == f"Signed in as Candidate Student {n}", who)
        check(f"{label}: synced state", "Saved to your account" in where, where)
        box = pg.locator("#account-badge").bounding_box()
        check(f"{label}: badge visible at top without scrolling", box and box["y"] < 200 and box["height"] > 30, box)
        pg.screenshot(path=f"{L}/shots/student-{label}-synced.png")
        if label == "desktop":
            # hold the upload: the badge must say the change is only on this device
            held = []
            pg.route("**/api/lesson*", lambda r: held.append(r))
            lesson_id = pg.evaluate("""async () => { const cur = await (await fetch('curriculum.json')).json();
                let found = null; (function walk(o) { if (found || !o || typeof o !== 'object') return;
                  if (Array.isArray(o)) { o.forEach(walk); return; }
                  if (o.id && (o.file || o.bundle || o.src || o.path)) { found = o.id; return; }
                  Object.values(o).forEach(walk); })(cur); return found; }""")
            print("test lesson id:", lesson_id, flush=True)
            pg.evaluate("""(lid) => { const L = window.Learner; const ps = L.loadProfiles(); const p = ps.find(x => x.id === L.activeId()) || ps[0];
                const cid = window.__GLON_COURSE_ID || 'cantonese-foundations';
                let c = (p.courses || []).find(x => x && (x.id === cid || x.courseId === cid)) || p.courses[0];
                c.lessonProgress = c.lessonProgress || {};
                c.lessonProgress[lid] = Object.assign({}, c.lessonProgress[lid] || {}, { started: true, lastSlide: 1, updated: Date.now() });
                L.saveProfile(p); }""", lesson_id)
            pg.wait_for_function("document.querySelector('#account-badge.state-local')", timeout=15000)
            where = pg.inner_text("#account-badge .account-where")
            check("pending change shows 'on this device, not yet in your account'", "not yet in your account" in where, where)
            check("cloud status never says Synced while pending", pg.evaluate("Cloud.pendingCount()") == 0 or "Synced" not in pg.inner_text("#cloud-ui .cloud-status"), pg.inner_text("#cloud-ui .cloud-status"))
            pg.screenshot(path=f"{L}/shots/student-desktop-pending.png")
            pg.unroute("**/api/lesson*")
            for r in held:
                try: r.continue_()
                except Exception: pass
            pg.click("#cloud-ui button:has-text('Sync')")
            pg.wait_for_function("document.querySelector('#account-badge.state-synced')", timeout=30000)
            where = pg.inner_text("#account-badge .account-where")
            check("after upload the badge returns to saved-to-account", "Saved to your account" in where and pg.evaluate("Cloud.pendingCount()") == 0, where)
            pg.screenshot(path=f"{L}/shots/student-desktop-resynced.png")
            pg.click("#cloud-ui button:has-text('Sign out')")
            pg.wait_for_function("document.querySelector('#account-badge.state-none')", timeout=15000)
            check("sign out returns to Not signed in", pg.inner_text("#account-badge .account-who") == "Not signed in")
        check(f"{label}: no page errors", not errors, errors[:2])
        ctx.close()
    br.close()
print("RESULT %d/%d" % (sum(res), len(res)))
sys.exit(0 if all(res) else 1)
