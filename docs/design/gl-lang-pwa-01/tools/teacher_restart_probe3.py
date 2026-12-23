"""Restarted teacher profile: unregister all service workers first, then /classroom/; and a no-SW profile across a restart."""
import os, sys, time, glob
from pathlib import Path
from playwright.sync_api import sync_playwright
W, TPASS = sys.argv[1], sys.argv[2]
pw = Path(TPASS).read_text().strip()
args = ["--headless=new", f"--proxy-server={os.environ['PROXY']}", "--proxy-bypass-list=<-loopback>", f"--ignore-certificate-errors-spki-list={os.environ['SPKI']}"]
def run(prof, label, before=None, block_sw=False):
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(prof, headless=False, args=args, http_credentials={"username": "teacher", "password": pw},
                                                   service_workers="block" if block_sw else "allow")
        pg = ctx.pages[0] if ctx.pages else ctx.new_page()
        if before: before(pg)
        try:
            r = pg.goto("https://learn.tungjung.nz/classroom/", wait_until="networkidle"); res = r.status if r else None
        except Exception as ex:
            res = "FAILED " + str(ex).splitlines()[0][:60]
        print(f"{label}: {res}")
        ctx.close()
def unregister(pg):
    pg.goto("https://learn.tungjung.nz/student/", wait_until="networkidle")
    n = pg.evaluate("navigator.serviceWorker.getRegistrations().then(rs => Promise.all(rs.map(r => r.unregister())).then(x => x.length))")
    print(f"  unregistered {n} worker(s)")
prof = sorted(glob.glob(W + "/profile-r-*"))[-1]
run(prof, "restarted profile, workers unregistered first", before=unregister)
nosw = str(Path(W) / ("profile-n-" + str(int(time.time()))))
run(nosw, "no-worker profile, first launch", block_sw=True)
run(nosw, "no-worker profile, after restart", block_sw=True)
