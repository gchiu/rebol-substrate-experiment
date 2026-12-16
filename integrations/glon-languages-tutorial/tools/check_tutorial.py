#!/usr/bin/env python3
"""Check the student tutorial as served by a player site.

Usage: check_tutorial.py BASE OUT_DIR
  BASE     site origin whose /student/tutorial.html is the new guide
  OUT_DIR  where page screenshots and results.json go

Environment: CHK_USER / CHK_PASS for site basic auth (preview); CHK_PATH edition folder
(default /student/; /courses/mandarin/student/ for the Mandarin tutorial).

Checks: every referenced image, video, caption and stylesheet returns 200;
no horizontal scrolling on desktop or phone; the header still links to the
tutorial; the video's metadata and caption track load; no page errors; and no
password-like or private strings in the page.  Exit 0 when all pass.
"""
import json
import os
import re
import sys

from playwright.sync_api import sync_playwright

BASE, OUT = sys.argv[1].rstrip("/"), sys.argv[2]
PATH = os.environ.get("CHK_PATH", "/student/")
os.makedirs(OUT, exist_ok=True)
res, bad = [], []


def check(name, ok, **d):
    res.append(dict(check=name, ok=bool(ok), **d))
    if not ok:
        bad.append(name)
    print(("PASS " if ok else "FAIL ") + name, json.dumps(d)[:240], flush=True)


def kw(dev):
    k = dict(dev, ignore_https_errors=True)
    if os.environ.get("CHK_USER"):
        k["http_credentials"] = {"username": os.environ["CHK_USER"], "password": os.environ["CHK_PASS"]}
    return k


with sync_playwright() as p:
    for name, dev in (("desktop", {"viewport": {"width": 1280, "height": 900}}), ("phone", p.devices["iPhone 13"])):
        br = p.chromium.launch()
        ctx = br.new_context(**kw(dev))
        pg = ctx.new_page()
        errors, failed = [], []
        pg.on("pageerror", lambda e: errors.append(str(e)[:200]))
        pg.on("response", lambda r: failed.append(f"{r.status} {r.url[-80:]}") if r.status >= 400 else None)
        pg.goto(BASE + PATH + "tutorial.html", wait_until="networkidle")
        pg.evaluate("[...document.images].forEach(i => i.loading = 'eager')")
        pg.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        pg.wait_for_timeout(2500)
        pg.wait_for_load_state("networkidle")
        broken = pg.evaluate("[...document.images].filter(i => !i.complete || i.naturalWidth === 0).map(i => i.getAttribute('src'))")
        check(f"{name}: all images load", not broken, broken=broken[:5], count=pg.evaluate("document.images.length"))
        check(f"{name}: no failed requests", not failed, failed=failed[:5])
        over = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check(f"{name}: no horizontal scrolling", over <= 1, overflow=over)
        pg.evaluate("window.scrollTo(0, 0)")
        pg.screenshot(path=os.path.join(OUT, f"tutorial-{name}.png"), full_page=True)
        if name == "desktop":
            v = pg.evaluate("""() => new Promise(r => { const v = document.querySelector('video');
                const done = () => r({dur: v.duration, w: v.videoWidth, h: v.videoHeight,
                  cues: v.textTracks[0] ? (v.textTracks[0].mode = 'showing', v.textTracks[0].cues ? v.textTracks[0].cues.length : -1) : -2});
                if (v.readyState >= 1) setTimeout(done, 1500); else { v.addEventListener('loadedmetadata', () => setTimeout(done, 1500)); v.load(); } })""")
            check("video metadata and captions load", v["dur"] > 30 and v["w"] == 1280 and v["cues"] > 10, **v)
            html = pg.content()
            leaks = re.findall(r"(password\s*[:=]\s*\S+|demo\.[0-9a-f]{6}|uxcheck\.|\b[a-z]+:test\b|@[a-z0-9-]+\.[a-z.]+)", html, re.I)
            check("no credentials or private names in the page", not leaks, leaks=leaks[:5])
            ids = pg.evaluate("[...document.querySelectorAll('a[href^=\"#\"]')].map(a => a.getAttribute('href').slice(1)).filter(id => !document.getElementById(id))")
            check("every in-page link has a target", not ids, missing=ids)
            pg.goto(BASE + PATH, wait_until="networkidle")
            check("student header links to the tutorial", pg.locator("a[href*='tutorial.html']").count() > 0)
        check(f"{name}: no page errors", not errors, errors=errors[:3])
        br.close()

json.dump({"base": BASE, "results": res, "failures": bad}, open(os.path.join(OUT, "results.json"), "w"), indent=1)
print(f"{len(res) - len(bad)}/{len(res)} passed")
sys.exit(1 if bad else 0)
