#!/usr/bin/env python3
"""GLON-WEB-FOUNDATION-01 WF-5: the reference service worker in real browsers.

A Glon server (sw_app.glon: web-auth accounts, a personal GET /api/progress,
--http-root with --http-static-cache revalidate) sits behind edge_proxy.py
(http://localhost:8480, a stand-in for Caddy), so browsers run service
workers without certificate trust.  The worker under test is
web/glon-sw/glon-sw.js with the manifest site/glon-sw-config.js; the starting
points are the real Glon Languages pilot-04 and pilot-06 workers (fixtures/).

Chromium desktop, Chromium with Pixel 7 and iPhone 13 emulation:
  A  negative control: each pilot worker serves one account's /api/progress
     to the next account in the same browser (finding B1 reproduced)
  B  upgrade in the open tab from that state: the pilot caches are purged, no
     API answer remains stored, the next account sees its own data without a
     reload, events queued offline under the pilot survive and are delivered
     under the right account
  C  two open tabs upgraded together; both controlled by the new worker and
     both see live data
  D  account switching with queued events: one account's pending events are
     never sent under another; they are sent when that account signs in again
  E  fresh browser: precache, offline lesson pages and fallback, explicit
     offline page for unlisted pages, API calls fail as network errors
     (nothing cached), offlineReady separate from serverReachable
  F  a listed path answered by Glon with no-store (personal JSON) is never
     stored; cross-origin and non-GET requests are not stored
  H  audio Range requests: a range miss stores the whole file; offline ranges
     are answered from it byte for byte
Firefox (Playwright's Firefox does not route new page loads through service
workers, so only cases on already-open, claimed pages run): A (pilot-06), B, F.
Chromium and Firefox:
  V  version transitions: an old page (v1) open while v2 activates is told,
     gets v2 assets (not stale v1), its API calls and queue keep working; an
     asset dropped from v2 is no longer served from a cache
Chromium:
  I  cache isolation: activation deletes only this app's old versions and the
     listed legacy prefix, never another app's caches on the same origin
     (glon-sw:other:*, glon-sw:wf5test-old:*, glon-worlds-static-*); a
     manifest with an invalid app name or sweeping purgeCaches is refused
  O  offline needs a populated cache: a first visit offline fails
  P  a protected static file (outside --http-static-public) listed in the
     manifest by mistake is still never stored
Finally, a server without --http-static-cache revalidate: the worker stores
nothing and reports why.

usage: sw_test.py --glon ./glon [--browsers chromium,firefox,pixel,iphone]
"""
import argparse, http.client, os, random, shutil, ssl, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, HERE)
from edge_proxy import EdgeProxy
from playwright.sync_api import sync_playwright

CERT = os.path.join(ROOT, "tests", "https-g1", ".cert", "server.pem")
BACK, EDGE = 8443, 8480
BASE = f"http://localhost:{EDGE}"
CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE
PW = "correct horse"
AUDIO = bytes(random.Random(5).randrange(256) for _ in range(65536))
passed = failed = 0
def check(c, m):
    global passed, failed
    if c: passed += 1; print("  ok: " + m)
    else: failed += 1; print("  FAIL: " + m)

def backend(method, path, body=None):
    c = http.client.HTTPSConnection("127.0.0.1", BACK, context=CTX, timeout=60)
    try:
        c.request(method, path, body=body); r = c.getresponse(); return r.status, r.read().decode()
    finally: c.close()

class Site:
    def __init__(self, td):
        self.root = os.path.join(td, "root")
        shutil.copytree(os.path.join(HERE, "site"), self.root)
        os.makedirs(os.path.join(self.root, "audio"))
        open(os.path.join(self.root, "audio", "a1.mp3"), "wb").write(AUDIO)
        shutil.copy(os.path.join(ROOT, "web", "glon-sw", "glon-sw-client.js"), self.root)
    MANIFEST = {
        "app": "wf5test", "version": "1",
        "precache": ["/student/index.html", "/student/app.js", "/student/style.css",
                     "/glon-sw-client.js", "/register-sw.js", "/lesson/1.html", "/student/version.txt"],
        "assets": ["/personal/config.json", "/protected/notes.txt"],
        "assetPrefixes": ["/audio/"],
        "navigateFallback": {"/student/": "/student/index.html"},
        "networkOnly": ["/api/"],
        "purgeCaches": ["glon-static-"],
    }
    def config(self, version="1", **over):
        """Write the manifest (site/glon-sw-config.js is the documented
        original of MANIFEST) with a version and replaced entries."""
        import json
        m = dict(self.MANIFEST, version=version, **over)
        open(os.path.join(self.root, "glon-sw-config.js"), "w").write("self.GLON_SW_CONFIG = " + json.dumps(m, indent=2) + ";\n")
    def write(self, rel, text):
        open(os.path.join(self.root, rel), "w").write(text)
    def install(self, which):
        if which == "ref":
            shutil.copy(os.path.join(ROOT, "web", "glon-sw", "glon-sw.js"), os.path.join(self.root, "sw.js"))
        else:
            for f in ("sw.js", "register-sw.js"):
                shutil.copy(os.path.join(HERE, "fixtures", which, f), os.path.join(self.root, f))

def start_server(glon, td, root, revalidate=True):
    for _ in range(100):
        s = __import__("socket").socket()
        try: s.connect(("127.0.0.1", BACK)); s.close(); time.sleep(0.1)
        except OSError: break
    args = [glon, "--http-bridge", "--host-bridge", "native", "--http-cert", CERT, "--http-root", root,
            "--http-trusted-proxy", "127.0.0.1", "--http-origin", BASE, "--io-root", td,
            "--allow-file-read", "--allow-file-write"]
    if revalidate:
        args += ["--http-static-cache", "revalidate"]
        for pub in ("/student/", "/lesson/", "/audio/", "/glon-sw-client.js", "/register-sw.js"):
            args += ["--http-static-public", pub]
    p = subprocess.Popen(args + [os.path.join(HERE, "sw_app.glon")], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    for _ in range(300):
        try: backend("GET", "/test/events?x"); break
        except OSError: time.sleep(0.05)
    for u in ("alice", "bob", "carol"): backend("POST", "/test/create", f"{u}\n{PW}")
    return p

def until(pg, js, what, timeout=10.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            if pg.evaluate(js): return True
        except Exception: pass
        time.sleep(0.1)
    return False

def open_student(ctx):
    pg = ctx.new_page(); pg.goto(BASE + "/student/index.html")
    ok = until(pg, "!!(navigator.serviceWorker && navigator.serviceWorker.controller)", "controller")
    return pg, ok

def upgrade(site, pg):
    site.install("ref")
    pg.evaluate("navigator.serviceWorker.getRegistration().then(r => r && r.update())")
    return until(pg, "T.events.some(e => e.type === 'glon-sw-activated')", "activated", 15)

def no_personal(entries):
    return not any(" /api/" in e or e.startswith("glon-static-") or "/personal/" in e for e in entries)

def case_a_b(ctx, site, proxy, pilot, tag, ff=False):
    print(f"== {tag}: A negative control and B upgrade in the open tab ({pilot})")
    site.install(pilot)
    pg, ok = open_student(ctx)
    check(ok, f"{tag}: the {pilot} worker controls the page")
    check(pg.evaluate("T.login('alice', %r)" % PW) == 200 and pg.evaluate("T.progress()").startswith("200:alice:"), f"{tag}: alice sees her progress")
    pg.evaluate("T.logout()")
    check(pg.evaluate("T.login('bob', %r)" % PW) == 200, f"{tag}: bob signs in in the same tab")
    leak = pg.evaluate("T.progress()")
    entries = pg.evaluate("T.cacheEntries()")
    check(leak.startswith("200:alice:") and any(" /api/progress" in e for e in entries),
          f"{tag}: negative control: {pilot} serves alice's progress to bob from its cache ({leak!r})")
    proxy.offline = True
    pg.evaluate("T.record({n: 1}); T.record({n: 2})")
    left = pg.evaluate("T.flush()")
    proxy.offline = False
    check(left["left"] == 2, f"{tag}: two events queued for bob while offline under the pilot worker")
    check(upgrade(site, pg), f"{tag}: the reference worker activates in the open tab (no reload)")
    ev = [e for e in pg.evaluate("T.events") if e["type"] == "glon-sw-activated"][-1]
    check(any(k.startswith("glon-static-") for k in ev["purged"]), f"{tag}: the pilot cache was purged ({ev['purged']})")
    check(pg.evaluate("T.controller()").endswith("/sw.js") and not ev["problems"], f"{tag}: manifest accepted without problems")
    entries = pg.evaluate("T.cacheEntries()")
    check(no_personal(entries), f"{tag}: no API or personal answer left in Cache Storage ({len(entries)} entries)")
    check(pg.evaluate("T.progress()").startswith("200:bob:"), f"{tag}: bob now sees his own progress")
    check(pg.evaluate("T.pending()") == 2, f"{tag}: bob's two offline events survived the upgrade")
    before = int(backend("GET", "/test/events?bob")[1]); alice0 = int(backend("GET", "/test/events?alice")[1])
    r = pg.evaluate("T.flush()")
    check(r["sent"] == 2 and int(backend("GET", "/test/events?bob")[1]) == before + 2 and int(backend("GET", "/test/events?alice")[1]) == alice0,
          f"{tag}: they are delivered under bob, none under alice")
    pg.evaluate("T.logout()")
    return pg

def case_c(ctx, site, tag):
    print(f"== {tag}: C two open tabs")
    site.install("pilot-06")
    t1, ok1 = open_student(ctx); t2, ok2 = open_student(ctx)
    check(ok1 and ok2, f"{tag}: both tabs controlled by the pilot worker")
    t1.evaluate("T.login('carol', %r)" % PW); t2.evaluate("T.whoami()")
    t1.evaluate("T.progress()")
    check(upgrade(site, t1), f"{tag}: upgrade started from tab 1")
    check(until(t2, "T.events.some(e => e.type === 'glon-sw-activated')", "t2", 10), f"{tag}: tab 2 is told too")
    check(t2.evaluate("T.controller()") == t1.evaluate("T.controller()") and t2.evaluate("T.progress()").startswith("200:carol:"),
          f"{tag}: tab 2 is controlled by the new worker and reads live data")
    check(no_personal(t1.evaluate("T.cacheEntries()")), f"{tag}: nothing personal stored")
    t1.evaluate("T.logout()"); t1.close(); t2.close()

def case_d(ctx, site, proxy, tag):
    print(f"== {tag}: D account switching with queued events")
    site.install("ref")
    pg, ok = open_student(ctx)
    a0, b0 = int(backend("GET", "/test/events?alice")[1]), int(backend("GET", "/test/events?bob")[1])
    pg.evaluate("T.login('alice', %r)" % PW); alice = pg.evaluate("T.acct()")
    proxy.offline = True
    pg.evaluate("T.record({n: 'a1'}); T.record({n: 'a2'}); T.record({n: 'a3'})")
    proxy.offline = False
    pg.evaluate("T.logout()")
    pg.evaluate("T.login('bob', %r)" % PW)
    r = pg.evaluate("T.flush()")
    check(r["sent"] == 0 and pg.evaluate(f"T.pending('{alice}')") == 3, f"{tag}: bob's flush sends none of alice's 3 pending events")
    check(int(backend("GET", "/test/events?bob")[1]) == b0, f"{tag}: nothing was recorded under bob")
    pg.evaluate("T.logout()"); pg.evaluate("T.login('alice', %r)" % PW)
    r = pg.evaluate("T.flush()")
    check(r["sent"] == 3 and int(backend("GET", "/test/events?alice")[1]) == a0 + 3, f"{tag}: alice's events are delivered when she signs in again")
    pg.evaluate("T.logout()"); pg.close()

def case_e_f_h(ctx, site, proxy, tag, nav=True):
    print(f"== {tag}: E fresh browser, F what is never stored, H audio ranges")
    site.install("ref")
    pg, ok = open_student(ctx)
    check(ok, f"{tag}: the reference worker controls a fresh browser")
    check(until(pg, "GlonSW.status().then(s => s.offlineReady)", "ready", 10), f"{tag}: offlineReady after precache")
    pg.evaluate("T.login('alice', %r)" % PW)
    check(pg.evaluate("T.personal()").find('"alice"') > 0, f"{tag}: personal JSON answered live")
    r = pg.evaluate("fetch('/audio/a1.mp3', {headers: {Range: 'bytes=0-15'}}).then(async r => [r.status, (await r.arrayBuffer()).byteLength])")
    check(r == [206, 16], f"{tag}: range request online: 206, 16 bytes")
    check(until(pg, "T.cacheEntries().then(e => e.some(x => x.endsWith(' /audio/a1.mp3')))", "fill", 10), f"{tag}: the whole audio file was stored after a range miss")
    pg.evaluate("fetch('" + f"http://127.0.0.1:{EDGE}" + "/student/style.css', {mode: 'no-cors'}).catch(() => 0)")
    pg.evaluate("fetch('/student/style.css', {method: 'POST', body: 'x'}).catch(() => 0)")
    entries = pg.evaluate("T.cacheEntries()")
    check(no_personal(entries) and not any("127.0.0.1" in e for e in entries), f"{tag}: no personal, API or cross-origin entry stored ({len(entries)} entries)")
    proxy.offline = True
    try:
        check(pg.evaluate("T.progress()") == "NETWORK-ERROR", f"{tag}: offline API call fails as a network error, not a cached answer")
        check(pg.evaluate("T.login('alice', %r)" % PW) == "NETWORK-ERROR", f"{tag}: offline login fails explicitly")
        st = pg.evaluate("GlonSW.status()"); reach = pg.evaluate("GlonSW.serverReachable('/api/session')")
        check(st["offlineReady"] and reach is False, f"{tag}: offline lessons ready, server not reachable (reported separately)")
        got = pg.evaluate("fetch('/audio/a1.mp3', {headers: {Range: 'bytes=100-199'}}).then(async r => [r.status, Array.from(new Uint8Array(await r.arrayBuffer()))])")
        check(got[0] == 206 and bytes(got[1]) == AUDIO[100:200], f"{tag}: offline range 100-199 answered from the stored file, byte for byte")
        if nav:
            pg.goto(BASE + "/lesson/1.html")
            check(pg.locator("#lesson").inner_text() == "Lesson 1: greetings", f"{tag}: lesson page loads offline")
            pg.goto(BASE + "/student/")
            check(pg.locator("#title").inner_text() == "Student", f"{tag}: /student/ falls back to the stored index offline")
            resp = pg.goto(BASE + "/not-listed.html")
            check(resp.status == 503 and resp.headers.get("x-glon-offline") == "1", f"{tag}: unlisted page offline: explicit offline page (503)")
    finally:
        proxy.offline = False
    pg.goto(BASE + "/student/index.html"); pg.evaluate("T.logout()"); pg.close()

def reset(site):
    site.config("1"); site.write("student/version.txt", "v1\n")
    shutil.copy(os.path.join(HERE, "site", "lesson", "1.html"), os.path.join(site.root, "lesson", "1.html"))

def case_v(ctx, site, proxy, tag, nav=True):
    print(f"== {tag}: V version transitions (old page, new worker)")
    reset(site); site.install("ref")
    pg, ok = open_student(ctx)
    check(ok and until(pg, "GlonSW.status().then(s => s.offlineReady && s.version === '1')", "v1", 10), f"{tag}: v1 controls the page, precache complete")
    check(pg.evaluate("fetch('/student/version.txt').then(r => r.text())").strip() == "v1", f"{tag}: page sees v1 asset")
    pg.evaluate("T.login('carol', %r)" % PW)
    pg.evaluate("T.events.length = 0")
    site.write("student/version.txt", "v2\n")
    site.config("2", precache=[x for x in site.MANIFEST["precache"] if x != "/lesson/1.html"])
    pg.evaluate("navigator.serviceWorker.getRegistration().then(r => r.update())")
    check(until(pg, "T.events.some(e => e.type === 'glon-sw-activated' && e.version === '2')", "v2", 15),
          f"{tag}: the open v1 page is told that v2 activated")
    ev = [e for e in pg.evaluate("T.events") if e["type"] == "glon-sw-activated"][-1]
    check("glon-sw:wf5test:1" in ev["purged"], f"{tag}: v1 cache deleted ({ev['purged']})")
    check(pg.evaluate("fetch('/student/version.txt').then(r => r.text())").strip() == "v2", f"{tag}: the old page now gets the v2 asset, not stale v1")
    keys = pg.evaluate("caches.keys()")
    check(keys == ["glon-sw:wf5test:2"], f"{tag}: one cache left: {keys}")
    check(pg.evaluate("T.progress()").startswith("200:carol:"), f"{tag}: the old page's API calls still work")
    c0 = int(backend("GET", "/test/events?carol")[1])
    pg.evaluate("T.record({v: 'old-page'})")
    r = pg.evaluate("T.flush()")
    check(r["sent"] == 1 and int(backend("GET", "/test/events?carol")[1]) == c0 + 1, f"{tag}: the old page's queue is delivered")
    entries = pg.evaluate("T.cacheEntries()")
    check(not any(e.endswith(" /lesson/1.html") for e in entries), f"{tag}: /lesson/1.html (dropped from v2 precache) is not in the v2 cache")
    if nav:
        site.write("lesson/1.html", "<!doctype html><h1 id=lesson>Lesson 1 v2</h1>")
        pg.goto(BASE + "/lesson/1.html")
        check(pg.locator("#lesson").inner_text() == "Lesson 1 v2", f"{tag}: navigation gets the live page, no stale v1 copy")
    pg.goto(BASE + "/student/index.html"); until(pg, "!!navigator.serviceWorker.controller", "c")
    pg.evaluate("T.logout()"); pg.close(); reset(site)

def case_i(ctx, site, tag):
    print(f"== {tag}: I cache isolation on a shared origin")
    reset(site); site.install("ref")
    pg = ctx.new_page(); pg.goto(BASE + "/student/style.css")
    others = ["glon-sw:other:1", "glon-sw:wf5test-old:3", "glon-worlds-static-w5.10", "glon-swx"]
    mine = ["glon-sw:wf5test:0", "glon-static-20261211-srs9-pilot-06"]
    pg.evaluate("names => Promise.all(names.map(n => caches.open(n).then(c => c.put('/x', new Response(n)))))", others + mine)
    pg.goto(BASE + "/student/index.html")
    check(until(pg, "T.events.some(e => e.type === 'glon-sw-activated')", "act", 15), f"{tag}: activated")
    keys = set(pg.evaluate("caches.keys()"))
    check(all(k in keys for k in others), f"{tag}: other apps' caches kept: {sorted(k for k in keys if k in others)}")
    check(not any(k in keys for k in mine), f"{tag}: own old version and listed legacy cache deleted")
    pg.close()

def case_i_bad(ctx, site, tag):
    print(f"== {tag}: I a manifest that could reach other apps is refused")
    reset(site); site.install("ref")
    site.config("1", app="wf5test:other", purgeCaches=["glon-", "glon-sw:", "g", "glon-sw:other:"])
    pg = ctx.new_page(); pg.goto(BASE + "/student/style.css")
    others = ["glon-sw:other:1", "glon-sw:wf5test:other:9", "glon-worlds-static-w5.10"]
    pg.evaluate("names => Promise.all(names.map(n => caches.open(n).then(c => c.put('/x', new Response(n)))))", others)
    pg.goto(BASE + "/student/index.html")
    check(until(pg, "T.events.some(e => e.type === 'glon-sw-activated')", "act", 15), f"{tag}: activated")
    ev = [e for e in pg.evaluate("T.events") if e["type"] == "glon-sw-activated"][-1]
    keys = set(pg.evaluate("caches.keys()"))
    check(set(others) <= keys and ev["purged"] == [], f"{tag}: nothing of other apps deleted (purged {ev['purged']})")
    check(sum(1 for x in ev["problems"] if x.startswith("purgeCaches: refused")) == 4 and any(x.startswith("app:") for x in ev["problems"]),
          f"{tag}: invalid app name and 4 sweeping purge prefixes reported")
    st = pg.evaluate("GlonSW.status()")
    check(st["cached"] == 0 and not st["offlineReady"] and keys == set(others), f"{tag}: nothing stored, no cache created")
    pg.close(); reset(site)

def case_o(ctx, site, proxy, tag):
    print(f"== {tag}: O offline needs a previously populated cache")
    reset(site); site.install("ref")
    pg = ctx.new_page(); proxy.offline = True
    try:
        try: pg.goto(BASE + "/student/index.html"); loaded = True
        except Exception: loaded = False
        check(not loaded, f"{tag}: a first visit while offline fails (no cache yet)")
    finally:
        proxy.offline = False
    pg.close()

def case_p(ctx, site, tag):
    print(f"== {tag}: P protected static file listed by mistake")
    reset(site); site.install("ref")
    pg, ok = open_student(ctx)
    t = pg.evaluate("fetch('/protected/notes.txt').then(async r => [r.status, r.headers.get('cache-control'), await r.text()])")
    check(t[0] == 200 and "no-store" in (t[1] or ""), f"{tag}: /protected/notes.txt served with {t[1]!r}")
    check(not any("/protected/" in e for e in pg.evaluate("T.cacheEntries()")), f"{tag}: and never stored, although listed")
    pg.close()

def run_browser(p, kind, site, proxy):
    with tempfile.TemporaryDirectory():
        if kind == "firefox":
            b = p.firefox.launch()
            make = lambda: b.new_context()
        else:
            b = p.chromium.launch()
            dev = {"pixel": "Pixel 7", "iphone": "iPhone 13"}.get(kind)
            opts = {k: v for k, v in p.devices[dev].items() if k != "default_browser_type"} if dev else {}
            make = lambda: b.new_context(**opts)
        try:
            if kind == "firefox":
                c = make(); case_a_b(c, site, proxy, "pilot-06", kind); c.close()
                c = make(); site.install("ref"); pg, ok = open_student(c)
                # Firefox: the page is controlled only once claimed; check F on it
                check(ok, f"{kind}: reference worker claims a fresh page")
                pg.evaluate("T.login('alice', %r)" % PW); pg.evaluate("T.personal(); T.progress()")
                check(no_personal(pg.evaluate("T.cacheEntries()")), f"{kind}: no personal or API answer stored")
                proxy.offline = True
                check(pg.evaluate("T.progress()") == "NETWORK-ERROR", f"{kind}: offline API call fails as a network error")
                proxy.offline = False
                pg.evaluate("T.logout()"); c.close()
                c = make(); case_v(c, site, proxy, kind, nav=False); c.close()
                return
            for pilot in (["pilot-04", "pilot-06"] if kind == "chromium" else ["pilot-06"]):
                c = make(); case_a_b(c, site, proxy, pilot, kind); c.close()
            c = make(); case_c(c, site, kind); c.close()
            if kind == "chromium": c = make(); case_d(c, site, proxy, kind); c.close()
            c = make(); case_e_f_h(c, site, proxy, kind); c.close()
            c = make(); case_v(c, site, proxy, kind); c.close()
            if kind == "chromium":
                c = make(); case_i(c, site, kind); c.close()
                c = make(); case_i_bad(c, site, kind); c.close()
                c = make(); case_o(c, site, proxy, kind); c.close()
                c = make(); case_p(c, site, kind); c.close()
        finally:
            b.close()

def unmarked(p, glon, td, site, proxy):
    print("== static files not marked storable (no --http-static-cache revalidate)")
    q = start_server(glon, os.path.join(td, "db2"), site.root, revalidate=False)
    try:
        b = p.chromium.launch(); c = b.new_context(); site.install("ref"); pg, ok = open_student(c)
        until(pg, "T.events.some(e => e.type === 'glon-sw-activated') || false", "act", 5)
        st = pg.evaluate("GlonSW.status()")
        check(ok and st["offlineReady"] is False and st["cached"] == 0 and len(st["missing"]) == 7,
              f"the worker stores nothing and reports the precache as missing ({len(st.get('missing', []))} of 7)")
        b.close()
    finally:
        backend("GET", "/stop"); q.communicate(timeout=30)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--glon", required=True)
    ap.add_argument("--browsers", default="chromium,pixel,iphone,firefox")
    a = ap.parse_args()
    glon = os.path.abspath(a.glon)
    with tempfile.TemporaryDirectory() as td:
        site = Site(td)
        os.makedirs(os.path.join(td, "db")); os.makedirs(os.path.join(td, "db2"))
        srv = start_server(glon, os.path.join(td, "db"), site.root)
        proxy = EdgeProxy(EDGE, BACK).start()
        try:
            with sync_playwright() as p:
                for kind in a.browsers.split(","):
                    run_browser(p, kind, site, proxy)
                backend("GET", "/stop"); srv.communicate(timeout=30); srv = None
                unmarked(p, glon, td, site, proxy)
        finally:
            proxy.stop()
            if srv and srv.poll() is None: srv.kill(); srv.wait()
    print(f"\nWEB_FOUNDATION_SW {'PASS' if not failed else 'FAIL'}: {passed} ok, {failed} failed")
    sys.exit(1 if failed else 0)

if __name__ == "__main__":
    main()
