"""Step 2 only, on the profile left by teacher_sw_repro.py: restart, then /classroom/ three ways."""
import os, sys, glob
from pathlib import Path
from playwright.sync_api import sync_playwright
W, TPASS = sys.argv[1], sys.argv[2]
pw = Path(TPASS).read_text().strip()
prof = sorted(glob.glob(W + "/profile-t-*"))[-1]
args = ["--headless=new", f"--proxy-server={os.environ['PROXY']}", "--proxy-bypass-list=<-loopback>", f"--ignore-certificate-errors-spki-list={os.environ['SPKI']}"]
def go(label, **kw):
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(prof, headless=False, args=args, **kw)
        pg = ctx.pages[0] if ctx.pages else ctx.new_page()
        sws = [w.url for w in ctx.service_workers]
        try:
            r = pg.goto("https://learn.tungjung.nz/classroom/", wait_until="networkidle")
            print(f"{label}: {r.status if r else None}; workers at start {sws}")
        except Exception as ex:
            print(f"{label}: FAILED {str(ex).splitlines()[0][:90]}; workers at start {sws}")
        ctx.close()
go("A Playwright answers challenges on every target", http_credentials={"username": "teacher", "password": pw})
go("B no answer at all (a person who presses Cancel)")
