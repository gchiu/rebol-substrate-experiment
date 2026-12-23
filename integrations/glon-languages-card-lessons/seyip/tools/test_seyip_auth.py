#!/usr/bin/env python3
"""Login-prompt check for the dedicated Seyip login (GL-LANG-SEYIP-03).

Opens a fresh Chromium profile that knows only one login (GLON_PREVIEW_USER,
GLON_PREVIEW_PASSWORD_FILE). Playwright answers a 401 challenge with it, as a
browser answers from its cached login, but sends nothing pre-emptively. A
request that still ends in 401 is one where a real browser would ask for the
password again.

The walk: the recording studio; the three lessons (opening the card navigator
and settings, playing audio); the tutorial; the About page; every directory
address with and without its trailing slash; reloads under the service worker.
Every response is captured, including service-worker fetches and redirects.
The check fails on any 401, any 4xx/5xx other than expected aborts, and any
request outside taishanese-01/ and seyip-recorder/.

Prints URLs and status codes only, never a credential or a URL containing one.

  test_seyip_auth.py [BASE]   (default https://preview.canto.tungjung.nz)
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from playwright.sync_api import sync_playwright


def clean(url: str) -> str:
    u = urlsplit(url)
    return f"{u.scheme}://{u.hostname}{u.path}"   # drops any user:password@ and query


def main() -> int:
    base = (sys.argv[1] if len(sys.argv) > 1 else "https://preview.canto.tungjung.nz").rstrip("/")
    exp = base + "/experimental/vocabulary-01/"
    allowed = re.compile(re.escape(exp) + r"(taishanese-01|seyip-recorder)(/|$)")
    user = os.environ["GLON_PREVIEW_USER"]
    pw = Path(os.environ["GLON_PREVIEW_PASSWORD_FILE"]).read_text().strip()
    log, fails = [], []

    def on_resp(r):
        try:
            realm = r.headers.get("www-authenticate", "")
        except Exception:
            realm = ""
        kind = "service-worker" if r.request.service_worker else r.request.resource_type
        log.append((r.status, kind, clean(r.url), realm, clean(urljoin(r.url, r.headers.get("location", "") or "")) if r.status in (301, 302, 307, 308) else ""))

    with sync_playwright() as p:
        b = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])
        ctx = b.new_context(http_credentials={"username": user, "password": pw}, service_workers="allow",
                            permissions=["microphone"])
        ctx.on("response", on_resp)
        ctx.on("requestfailed", lambda r: log.append(("FAILED", r.resource_type, clean(r.url), r.failure or "", "")))
        pg = ctx.new_page()

        landed = {}

        def go(path, wait=1500):
            resp = pg.goto(exp + path, wait_until="networkidle")
            pg.wait_for_timeout(wait)
            landed[exp + path] = (clean(pg.url), resp.status if resp else None)
            if not allowed.match(pg.url) or not resp or resp.status != 200:
                fails.append(f"{path}: ended at {clean(pg.url)} with {resp.status if resp else 'no response'}")

        go("seyip-recorder/", 2500)
        pg.reload(wait_until="networkidle")
        go("taishanese-01/student/", 3000)
        pg.reload(wait_until="networkidle")      # now controlled by the service worker
        pg.wait_for_timeout(2000)
        for les in ("taishanese-dli-01", "taishanese-dli-02", "taishanese-dli-03"):
            go(f"taishanese-01/student/?lesson={les}&track=normal&card=3", 2500)
            fr = next((f for f in pg.frames if "preview.html" in f.url), None)
            if not fr:
                fails.append(f"{les}: lesson player did not open")
                continue
            for name in ("Cards", "Settings"):
                try:
                    fr.get_by_role("button", name=name).first.click(timeout=3000)
                    pg.wait_for_timeout(500)
                    pg.keyboard.press("Escape")
                except Exception:
                    pass
            try:
                fr.get_by_role("button", name=re.compile("Play")).first.click(timeout=3000)
                pg.wait_for_timeout(800)
            except Exception:
                pass
        for path in ("taishanese-01/student/tutorial.html", "taishanese-01/evaluation/", "taishanese-01/",
                     "taishanese-01", "taishanese-01/student", "taishanese-01/evaluation", "seyip-recorder",
                     "seyip-recorder/"):
            go(path)
        workers = [clean(w.url) for w in ctx.service_workers]
        b.close()

    for st, kind, url, realm, loc in log:
        if st == 401:
            fails.append(f"401 {kind} {url} ({realm})")
        elif st == "FAILED":
            benign = "ERR_ABORTED" in realm and (
                kind == "media"                                          # a video cancelling its own range request
                or (kind == "fetch" and landed.get(url, ("", 0)) == (url + "/", 200)))   # the service worker's copy of
            if not benign:                                               # a no-slash navigation that was redirected
                fails.append(f"failed {kind} {url}: {realm}")
        elif isinstance(st, int) and st >= 400:
            fails.append(f"{st} {kind} {url}")
        if url.startswith(base) and not allowed.match(url):
            fails.append(f"outside the Seyip paths: {st} {url}")
        if loc and not allowed.match(loc):
            fails.append(f"redirect from {url} leaves the Seyip paths: {loc}")
    redirects = [(u, l) for st, _, u, _, l in log if l]
    print(f"{len(log)} responses ({sum(1 for x in log if x[1] == 'service-worker')} by the service worker); "
          f"service workers {workers}")
    for u, l in redirects:
        print(f"redirect {u} -> {l}")
    for u, (final, st) in landed.items():
        if not u.endswith("/"):
            print(f"no-slash {u} -> {final} ({st})")
    for f in fails:
        print("FAIL", f)
    print("SEYIP_AUTH_OK" if not fails else f"SEYIP_AUTH_FAILED ({len(fails)})")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
