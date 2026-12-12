#!/usr/bin/env python3
"""Pilot-08: PWA manifest, icons, installability and worker update.

usage: pwa_probe.py WORK [OLD_SW_JS]

Uses the local proxy of pilot07/sw_probe.py (http://localhost:8491, a secure
context, forwarding to https://GLA_HOST:GLA_PORT) so Chromium treats the
candidate as installable without trusting its certificate.

  M  manifest: served type, name, id, start_url, scope, display, colours,
     icons (192 and 512, any and maskable), each icon a PNG of its declared
     size; index.html links the manifest, theme colour, Apple metadata
  C  Chromium: Page.getAppManifest parses without errors;
     Page.getInstallabilityErrors is empty once the worker controls the page
  U  update: with OLD_SW_JS (e.g. the real pilot-07 worker) served first, the
     candidate worker replaces it in an open tab and deletes its cache
This checks what Chromium reports; it is not an installed-window or iOS test.
"""
import json
import os
import struct
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SWP = os.path.join(HERE, "..", "pilot07", "sw_probe.py")
src = open(SWP).read()
head = src[:src.index("# ---------------------------------------------------------------- accounts")]
head += src[src.index("# ---------------------------------------------------------------- browser helpers"):src.index("try:\n    with sync_playwright")]
g = {"__name__": "pwa_probe_proxy", "__file__": SWP}
exec(compile(head, SWP, "exec"), g)          # starts the proxy on 8491; defines helpers
gl, state, BASE, check, results = g["gl"], g["state"], g["BASE"], g["check"], g["results"]
W = sys.argv[1]
OLD = sys.argv[2] if len(sys.argv) > 2 else None
BUILD = os.environ.get("GLA_BUILD", "pilot-08")   # candidate build name expected in version.js and cache names


def png_size(b):
    if b[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", b[16:24])


# ---------------------------------------------------------------- M
st, body, hdr, _ = gl.req("GET", "/student/manifest.webmanifest")
check("M manifest served", st == 200, status=st, type=hdr.get("content-type"))
check("M manifest content type", (hdr.get("content-type") or "").startswith("application/manifest+json"), type=hdr.get("content-type"))
m = gl.js(body) or {}
check("M name and short name", m.get("name") == "Glon Cantonese" and m.get("short_name") == "Glon Cantonese", app_name=m.get("name"), short=m.get("short_name"))
check("M id, start_url, scope are /student/", m.get("id") in ("/student/", "./") and (m.get("start_url") or "").startswith("/student/") and m.get("scope") == "/student/",
      id=m.get("id"), start=m.get("start_url"), scope=m.get("scope"))
check("M display standalone", m.get("display") == "standalone", display=m.get("display"), override=m.get("display_override"))
check("M colours", bool(m.get("theme_color")) and bool(m.get("background_color")), theme=m.get("theme_color"), bg=m.get("background_color"))
icons = m.get("icons") or []
need = {("192x192", "any"), ("512x512", "any"), ("192x192", "maskable"), ("512x512", "maskable")}
have = {(i.get("sizes"), p) for i in icons for p in (i.get("purpose") or "any").split()}
check("M icons 192/512, any and maskable", need <= have, have=sorted(have))
for i in icons:
    url = "/student/" + i["src"] if not i["src"].startswith("/") else i["src"]
    s, b, h, _ = gl.req("GET", url)
    w, hh = (png_size(b) or (0, 0))
    want = tuple(int(x) for x in i.get("sizes", "0x0").split("x"))
    check(f"M icon {i['src']} is a {i.get('sizes')} PNG", s == 200 and (h.get("content-type") or "").startswith("image/png") and (w, hh) == want,
          status=s, type=h.get("content-type"), size=[w, hh])
st, html, _, _ = gl.req("GET", "/student/")
html = html.decode("utf-8", "replace")
for label, needle in [("manifest link", 'rel="manifest"'), ("theme-color", 'name="theme-color"'), ("apple-touch-icon", "apple-touch-icon"),
                      ("apple-mobile-web-app-capable", "apple-mobile-web-app-capable"), ("apple title", "apple-mobile-web-app-title")]:
    check(f"M index.html has {label}", needle in html)
for extra in ("/student/icons/apple-touch-icon.png", "/student/icons/favicon.ico", "/student/icons/favicon-32.png"):
    s, b, h, _ = gl.req("GET", extra)
    check(f"M {extra} served", s == 200 and len(b) > 100, status=s, type=h.get("content-type"))

# ---------------------------------------------------------------- C and U
with g["sync_playwright"]() as p:
    d = tempfile.mkdtemp(dir=W)
    state["sw"] = OLD
    ctx = g["ctx_new"](p, d)
    pg = g["student_page"](ctx)
    if OLD:
        for _ in range(30):  # the old worker creates its cache on the first fetches it serves
            pg.evaluate("fetch('/student/style.css?probe=1').then(r => r.text()).catch(() => 0)")
            old_keys = pg.evaluate("caches.keys()")
            if old_keys:
                break
            time.sleep(0.5)
        check("U old worker controls the page and owns a cache", bool(old_keys), caches=old_keys)
        time.sleep(6)
        state["sw"] = None
        pg.evaluate("navigator.serviceWorker.getRegistration().then(r => r.update())")
        t0 = time.time()
        keys = []
        while time.time() - t0 < 60:
            keys = pg.evaluate("caches.keys()")
            if not any(k in keys for k in old_keys) or not old_keys:
                break
            time.sleep(0.5)
        check("U candidate worker replaced the old one in the open tab", not any(k in keys for k in old_keys),
              old=old_keys, now=keys, seconds=round(time.time() - t0, 1))
        pg.reload(wait_until="load", timeout=90000)
        time.sleep(3)
    ver = pg.evaluate("fetch('/version.js',{cache:'no-store'}).then(r=>r.text())")
    check("U page now runs the candidate build", BUILD in ver, version=ver[:120], build=BUILD)
    cdp = ctx.new_cdp_session(pg)
    am = cdp.send("Page.getAppManifest")
    check("C Chromium parses the manifest without errors", not am.get("errors") and am.get("url", "").split("?")[0].endswith("/student/manifest.webmanifest"),
          errors=am.get("errors"), url=am.get("url"))
    ie = {}
    for _ in range(10):
        ie = cdp.send("Page.getInstallabilityErrors")
        if not ie.get("installabilityErrors"):
            break
        time.sleep(1)
    check("C Chromium reports no installability errors", not ie.get("installabilityErrors"), errors=ie.get("installabilityErrors"))
    keys = pg.evaluate("caches.keys()")
    api = g["api_entries"](pg)
    check("C caches belong to the candidate build, no /api/ entries", all(BUILD in k for k in keys) and not api, caches=keys, api=api)
    ctx.close()

g["srv"].shutdown()
json.dump(results, open(os.path.join(W, "pwa-probe.json"), "w"), indent=1)
bad = [r for r in results if not r["ok"]]
print(f"\nPILOT08_PWA {'PASS' if not bad else 'FAIL'}: {len(results) - len(bad)} ok, {len(bad)} failed")
sys.exit(1 if bad else 0)
