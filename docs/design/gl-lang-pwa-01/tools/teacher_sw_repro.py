"""Teacher after the site service worker is installed: fresh profile, /student/ first, restart, /classroom/."""
import os, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright
W, TPASS = sys.argv[1], sys.argv[2]
pw = Path(TPASS).read_text().strip()
prof = Path(W) / ("profile-t-" + str(int(time.time())))
args = ["--headless=new", f"--proxy-server={os.environ['PROXY']}", "--proxy-bypass-list=<-loopback>", f"--ignore-certificate-errors-spki-list={os.environ['SPKI']}"]
with sync_playwright() as p:
    for step in (1, 2):
        ctx = p.chromium.launch_persistent_context(str(prof), headless=False, args=args)
        pg = ctx.pages[0] if ctx.pages else ctx.new_page()
        cdp = ctx.new_cdp_session(pg); prompts = []
        cdp.send("Fetch.enable", {"handleAuthRequests": True, "patterns": [{"urlPattern": "*"}]})
        cdp.on("Fetch.requestPaused", lambda e: cdp.send("Fetch.continueRequest", {"requestId": e["requestId"]}))
        def auth(e):
            prompts.append(e["request"]["url"].replace("https://learn.tungjung.nz", ""))
            cdp.send("Fetch.continueWithAuth", {"requestId": e["requestId"], "authChallengeResponse": {"response": "ProvideCredentials", "username": "teacher", "password": pw}})
        cdp.on("Fetch.authRequired", auth)
        if step == 1:
            pg.goto("https://learn.tungjung.nz/student/", wait_until="networkidle"); pg.wait_for_timeout(2500)
            print("step 1: /student/ service worker:", pg.evaluate("navigator.serviceWorker.ready.then(r => r.scope)"))
        try:
            r = pg.goto("https://learn.tungjung.nz/classroom/", wait_until="networkidle"); pg.wait_for_timeout(1500)
            print(f"step {step}: /classroom/ -> {r.status if r else None}; controlled by SW: {pg.evaluate('!!navigator.serviceWorker.controller')}; login boxes: {prompts}")
        except Exception as ex:
            print(f"step {step}: /classroom/ FAILED: {str(ex).splitlines()[0]}; login boxes: {prompts}")
        ctx.close()
