#!/usr/bin/env python3
"""GL-LANG-PWA-01 acceptance test: one installable Glon Languages app.

  FULL=1 PROXY=http://127.0.0.1:PORT SPKI=HASH[,HASH] test_pwa_unified.py BASE SLIPS_HTML TEACHER_PASS_FILE WORKDIR

BASE is the production origin https://learn.tungjung.nz. For a replica, PROXY is
map_proxy.py (CONNECT learn.tungjung.nz:443 -> replica edge) and SPKI pins the
replica certificate so Chrome treats the origin as secure, as production is. Students are synthetic accounts from a
roster slip; the teacher login is the replica's own. Run with the full Chromium
(FULL=1, new headless mode): unlike the headless shell it fetches favicons and
other resources a desktop browser fetches by itself.

Login prompts are observed the way a person meets them: no Playwright
credentials, so Chrome's own login cache decides; DevTools Fetch.authRequired
fires where a login box would appear and is answered as the person would.

Checks: manifest identity (same app from the Cantonese, Mandarin-edition and
teacher pages), Chromium installability, icons, automatic fetches (no 401),
prompts (students none, teacher one), sign-in, compulsory password change,
relaunch from the same profile, audio playback in both editions, the class
edition link, teacher-only API, and that no /api/ response is cached.
Prints no password.
"""
import html, json, os, re, secrets, string, sys, time
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

BASE, SLIPS, TPASS, WORK = sys.argv[1:5]
HOST = urlsplit(BASE).hostname
WANT = {"name": "Glon Languages", "id": BASE + "/student/", "scope": BASE + "/", "start": BASE + "/student/"}
results = []

def check(name, ok, detail=""):
    results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name + (("  " + str(detail)[:260]) if detail else ""), flush=True)

cells = re.findall(r'<td class="mono">([^<]*)</td>', open(SLIPS).read())
accounts = {html.unescape(cells[i]): html.unescape(cells[i + 1]) for i in range(0, len(cells) - 1, 2)}
pwfile = Path(WORK) / "student-passwords.json"          # synthetic, replica only, 0600
newpw = json.loads(pwfile.read_text()) if pwfile.exists() else {}
teacher_pw = Path(TPASS).read_text().strip()
short = lambda u: u.replace(BASE, "")[:90] if not u.startswith("data:") else "data:"

def launch(p, profile):
    return p.chromium.launch_persistent_context(
        str(Path(WORK) / profile), headless=False,
        args=["--headless=new", "--autoplay-policy=no-user-gesture-required"]
             + ([f"--proxy-server={os.environ['PROXY']}", "--proxy-bypass-list=<-loopback>"] if os.environ.get("PROXY") else [])
             + ([f"--ignore-certificate-errors-spki-list={os.environ['SPKI']}"] if os.environ.get("SPKI") else []),
        viewport={"width": 1100, "height": 900})

def watch(ctx, page, who, creds=None):
    """Record every response and every point where a login box would appear."""
    log = {"prompts": [], "resp": []}
    cdp = ctx.new_cdp_session(page)
    cdp.send("Network.enable")
    cdp.send("Fetch.enable", {"handleAuthRequests": True, "patterns": [{"urlPattern": "*"}]})
    cdp.on("Fetch.requestPaused", lambda e: cdp.send("Fetch.continueRequest", {"requestId": e["requestId"]}))
    def auth(e):
        log["prompts"].append((e.get("resourceType"), short(e["request"]["url"])))
        again = sum(1 for x in log["prompts"] if x[1] == short(e["request"]["url"])) > 2
        r = ({"response": "ProvideCredentials", "username": creds[0], "password": creds[1]} if creds and not again
             else {"response": "CancelAuth"})
        cdp.send("Fetch.continueWithAuth", {"requestId": e["requestId"], "authChallengeResponse": r})
    cdp.on("Fetch.authRequired", auth)
    types = {}
    cdp.on("Network.requestWillBeSent", lambda e: types.__setitem__(e["requestId"], (e.get("type"), short(e["request"]["url"]))))
    cdp.on("Network.responseReceived", lambda e: log["resp"].append((e["response"]["status"], *types.get(e["requestId"], ("?", short(e["response"]["url"]))))))
    log["cdp"] = cdp
    return log

def manifest_check(page, cdp, label):
    m = cdp.send("Page.getAppManifest")
    errs = [e.get("message") for e in m.get("errors", [])]
    parsed = m.get("manifest") or {}
    if not parsed and m.get("data"):
        d = json.loads(m["data"]); parsed = {"name": d.get("name"), "id": BASE + d.get("id", ""), "scope": BASE + d.get("scope", ""), "startUrl": BASE + d.get("start_url", "")}
    try:
        inst = [e.get("errorId") for e in cdp.send("Page.getInstallabilityErrors").get("installabilityErrors", [])]
    except Exception as ex:
        inst = ["unavailable: " + str(ex)[:60]]
    got = {"name": parsed.get("name"), "id": parsed.get("id"), "scope": parsed.get("scope"), "start": parsed.get("startUrl")}
    check(f"{label}: manifest {short(m.get('url',''))} parses without errors", m.get("url") and not errs, errs)
    check(f"{label}: one identity (name, id, scope, start URL)", got == WANT, got)
    check(f"{label}: Chromium reports installable", not inst, inst)
    return got

def api(page, method, path, form=None, csrf=None):
    return page.evaluate("""async ([m, p, f, c]) => {
        const h = {}; if (f) h["Content-Type"] = "application/x-www-form-urlencoded"; if (c) h["X-CSRF-Token"] = c;
        const r = await fetch(p, {method: m, headers: h, body: f ? new URLSearchParams(f).toString() : undefined, credentials: "same-origin", cache: "no-store"});
        let j = null; try { j = await r.json(); } catch (e) {}
        return {status: r.status, json: j}; }""", [method, path, form, csrf])

def who(r):
    st = (r.get("json") or {}).get("student") or {}
    return st.get("username")

def sign_in(page, user):
    pw = newpw.get(user) or accounts[user]
    r = api(page, "POST", "/api/login", {"username": user, "password": pw})
    if r["status"] != 200: return r
    csrf = (r["json"] or {}).get("csrf")
    if (r["json"] or {}).get("must_change_password") or (r["json"] or {}).get("mustChangePassword") or user not in newpw:
        npw = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(20))
        c = api(page, "POST", "/api/account/password", {"current_password": pw, "new_password": npw, "confirm_password": npw}, csrf)
        check(f"{user}: compulsory password change accepted", c["status"] == 200, c["status"])
        if c["status"] == 200:
            newpw[user] = npw; pwfile.write_text(json.dumps(newpw)); os.chmod(pwfile, 0o600)
    return r

def play(page, url, label):
    res = page.evaluate("""async (u) => { const a = new Audio(u); a.muted = true;
        try { await a.play(); await new Promise(r => setTimeout(r, 1200)); const t = a.currentTime; a.pause(); return {t, err: a.error && a.error.code}; }
        catch (e) { return {t: 0, err: String(e)}; } }""", url)
    check(f"{label}: audio plays ({short(url)})", res["t"] > 0.3 and not res["err"], res)

def first_audio(page, manifest_path):
    return page.evaluate("""async (p) => { const r = await fetch(p, {cache: "no-store"}); if (!r.ok) return null;
        const d = await r.json(); const e = (d.entries || d.items || []).find(x => x.url && !x.url.startsWith("data:")) || (d.entries || [])[0];
        if (!e) return null; return new URL(e.url || e.file, location.origin + p.replace(/audio\/manifest\.json$/, "")).href; }""", manifest_path)

def no_api_cached(page, label):
    keys = page.evaluate("""async () => { const out = []; for (const n of await caches.keys()) { const c = await caches.open(n);
        for (const r of await c.keys()) out.push(new URL(r.url).pathname); } return out; }""")
    check(f"{label}: Cache Storage holds no /api/ response ({len(keys)} cached assets)", not any(k.startswith("/api") for k in keys), [k for k in keys if k.startswith("/api")][:3])

def unexpected_401(log, label, allow=()):
    bad = [r for r in log["resp"] if r[0] == 401 and r[2] not in allow]
    check(f"{label}: no 401 on any automatic or page request ({len(log['resp'])} responses)", not bad, bad[:4])

APP_MODE_A = """(() => { const real = window.matchMedia.bind(window);
    window.matchMedia = (q) => /display-mode:\\s*standalone/.test(q) ? {matches: true, media: q, addListener() {}, removeListener() {}, addEventListener() {}, removeEventListener() {}} : real(q); })();"""

with sync_playwright() as p:
    # ---- A: Cantonese student, fresh profile, then relaunch -----------------------------
    user_a = next(u for u in accounts if "canto" in u)
    ctx = launch(p, "profile-a"); page = ctx.pages[0] if ctx.pages else ctx.new_page(); log = watch(ctx, page, user_a)
    page.goto(BASE + "/student/", wait_until="networkidle"); page.wait_for_timeout(2500)
    sw = page.evaluate("navigator.serviceWorker.ready.then(r => r.scope).catch(e => 'none: ' + e)")
    page.reload(wait_until="networkidle"); page.wait_for_timeout(1500)
    check("A: service worker controls /student/", page.evaluate("!!navigator.serviceWorker.controller"), sw)
    manifest_check(page, log["cdp"], "A /student/")
    for path in ("/favicon.ico", "/apple-touch-icon.png", "/apple-touch-icon-precomposed.png"):
        r = page.evaluate("""async (u) => { const r = await fetch(u, {credentials: "omit", cache: "no-store"}); return [r.status, r.headers.get("content-type")]; }""", path)
        check(f"automatic {path}: 200 without any login", r[0] == 200 and (r[1] or "").startswith("image/"), r)
    icons = page.evaluate("""async () => { const m = await (await fetch(document.querySelector('link[rel=manifest]').href)).json();
        const out = []; for (const i of m.icons.concat(...(m.shortcuts || []).map(s => s.icons || []))) {
          const r = await fetch(i.src, {credentials: "omit"}); const b = r.ok ? await createImageBitmap(await r.blob()) : null;
          out.push([i.src.split('?')[0], r.status, i.sizes, b ? b.width + 'x' + b.height : null]); } return out; }""")
    check("manifest icons: all 200 without credentials, sizes as declared", all(s == 200 and d == z for _, s, z, d in icons), icons)
    r = sign_in(page, user_a); check(f"A: {user_a} signs in", r["status"] == 200, r["status"])
    page.goto(BASE + "/student/", wait_until="networkidle"); page.wait_for_timeout(2000)
    s1 = api(page, "GET", "/api/session")
    check("A: signed in on /student/", s1["status"] == 200 and who(s1) == user_a, who(s1))
    au = first_audio(page, "/audio/manifest.json")
    if au: play(page, au, "A Cantonese")
    else: check("A Cantonese: audio manifest has an entry", False)
    no_api_cached(page, "A")
    unexpected_401(log, "A")
    check("A: no login box for a student", not log["prompts"], log["prompts"])
    cookies = [c for c in ctx.cookies() if c["domain"].endswith(HOST)]
    check("A: session cookie Secure and HttpOnly", cookies and all(c["secure"] and c["httpOnly"] for c in cookies), [(c["name"], c["expires"], c["sameSite"]) for c in cookies])
    ctx.close()
    ctx = launch(p, "profile-a"); page = ctx.pages[0] if ctx.pages else ctx.new_page(); log = watch(ctx, page, user_a)
    page.goto(BASE + "/student/", wait_until="networkidle"); page.wait_for_timeout(1500)
    s2 = api(page, "GET", "/api/session")
    check("A relaunch: still signed in after closing and reopening the browser", s2["status"] == 200 and who(s2) == user_a, who(s2))
    check("A relaunch: no login box", not log["prompts"], log["prompts"])
    ctx.close()
    ctx = launch(p, "profile-a"); ctx.add_init_script(APP_MODE_A); page = ctx.pages[0] if ctx.pages else ctx.new_page(); log = watch(ctx, page, user_a)
    page.goto(BASE + "/courses/mandarin/student/", wait_until="networkidle"); page.wait_for_timeout(4000)
    check("A installed app: a Cantonese-class student on the Mandarin page is taken to /student/", page.url.endswith("/student/") and "/courses/" not in page.url, page.url)
    page.goto(BASE + "/student/", wait_until="networkidle"); page.wait_for_timeout(3000)
    check("A installed app: stays on /student/ (its own edition)", page.url == BASE + "/student/", page.url)
    ctx.close()

    # ---- B: student whose class uses the Mandarin-speakers edition ----------------------
    user_b = next(u for u in accounts if "zh" in u)
    ctx = launch(p, "profile-b"); page = ctx.pages[0] if ctx.pages else ctx.new_page(); log = watch(ctx, page, user_b)
    APP_MODE = """(() => { const real = window.matchMedia.bind(window);
        window.matchMedia = (q) => /display-mode:\\s*standalone/.test(q) ? {matches: true, media: q, addListener() {}, removeListener() {}, addEventListener() {}, removeEventListener() {}} : real(q); })();"""
    page.goto(BASE + "/student/", wait_until="networkidle"); page.wait_for_timeout(1500)
    r = sign_in(page, user_b); check(f"B: {user_b} signs in", r["status"] == 200, r["status"])
    page.goto(BASE + "/student/", wait_until="networkidle"); page.wait_for_timeout(3000)
    status = page.evaluate("(document.querySelector('.cloud-status') || {}).textContent || ''")
    check("B browser: unchanged: /student/ stays and names the class edition", page.url.endswith("/student/") and "/courses/mandarin/" in status, (page.url, status[:90]))
    ctx.close()
    # The same profile as the installed app: Chromium's headless mode cannot open an app window, so
    # display-mode: standalone is forced in the page (tests the app's own decision, not the OS window).
    ctx = launch(p, "profile-b"); ctx.add_init_script(APP_MODE); page = ctx.pages[0] if ctx.pages else ctx.new_page(); log = watch(ctx, page, user_b)
    page.goto(BASE + "/student/", wait_until="networkidle"); page.wait_for_timeout(4000)
    check("B installed app: launch at /student/ opens the class edition", "/courses/mandarin/student/" in page.url, page.url)
    page.goto(BASE + "/courses/mandarin/student/", wait_until="networkidle"); page.wait_for_timeout(2500)
    page.reload(wait_until="networkidle"); page.wait_for_timeout(1500)
    manifest_check(page, log["cdp"], "B /courses/mandarin/student/")
    check("B: Mandarin edition is inside the app scope", page.url.startswith(WANT["scope"]), page.url)
    s3 = api(page, "GET", "/api/session")
    check("B: same sign-in on the Mandarin edition", who(s3) == user_b, who(s3))
    au = first_audio(page, "/courses/mandarin/audio/manifest.json")
    if au: play(page, au, "B Mandarin edition")
    else: check("B Mandarin edition: audio manifest has an entry", False)
    no_api_cached(page, "B")
    unexpected_401(log, "B")
    check("B: no login box for a student", not log["prompts"], log["prompts"])
    ctx.close()

    # ---- C: teacher --------------------------------------------------------------------
    ctx = launch(p, "profile-c-" + str(int(time.time()))); page = ctx.pages[0] if ctx.pages else ctx.new_page(); log = watch(ctx, page, "teacher", ("teacher", teacher_pw))
    page.goto(BASE + "/classroom/", wait_until="networkidle"); page.wait_for_timeout(3000)
    manifest_check(page, log["cdp"], "C /classroom/")
    t = api(page, "GET", "/api/teacher/classes")
    names = [c.get("name") for c in ((t["json"] or {}).get("classes") or [])]
    check("C: teacher API works in the classroom (classes listed)", t["status"] == 200 and "PWA Test Cantonese" in names, (t["status"], names))
    for sub in ("progress.html", "teacher.html", "review.html"):
        page.goto(BASE + "/classroom/" + sub, wait_until="networkidle"); page.wait_for_timeout(800)
    page.goto(BASE + "/student/", wait_until="networkidle"); page.wait_for_timeout(1000)
    page.goto(BASE + "/classroom/", wait_until="networkidle"); page.wait_for_timeout(1000)
    check("C: teacher sees exactly one login box (first visit)", len(log["prompts"]) == 1, log["prompts"])
    unexpected_401(log, "C", allow=("/classroom/",))
    ctx.close()

fails = [n for ok, n in results if not ok]
print(f"\n{len(results) - len(fails)}/{len(results)} checks passed")
print("PWA_UNIFIED_OK" if not fails else "PWA_UNIFIED_FAILED: " + "; ".join(fails))
