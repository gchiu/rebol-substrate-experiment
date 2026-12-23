"""Fresh profile that only visits /classroom/: before and after a restart; logs Authorization presence and status."""
import os, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright
W, TPASS = sys.argv[1], sys.argv[2]
pw = Path(TPASS).read_text().strip()
prof = str(Path(W) / ("profile-r-" + str(int(time.time()))))
args = ["--headless=new", f"--proxy-server={os.environ['PROXY']}", "--proxy-bypass-list=<-loopback>", f"--ignore-certificate-errors-spki-list={os.environ['SPKI']}"]
with sync_playwright() as p:
    for step in (1, 2):
        ctx = p.chromium.launch_persistent_context(prof, headless=False, args=args, http_credentials={"username": "teacher", "password": pw})
        pg = ctx.pages[0] if ctx.pages else ctx.new_page()
        cdp = ctx.new_cdp_session(pg); cdp.send("Network.enable"); seen = []
        cdp.on("Network.requestWillBeSentExtraInfo", lambda e: seen.append(("auth" if any(k.lower() == "authorization" for k in e["headers"]) else "no-auth", e.get("headers", {}).get(":path", "")[:40])))
        cdp.on("Network.responseReceivedExtraInfo", lambda e: seen.append(("status", e.get("statusCode"))))
        try:
            r = pg.goto("https://learn.tungjung.nz/classroom/", wait_until="networkidle"); res = r.status if r else None
        except Exception as ex:
            res = "FAILED " + str(ex).splitlines()[0][:70]
        print(f"step {step}: {res}; first exchanges: {seen[:6]}")
        ctx.close()
