import os
import sys,json
from playwright.sync_api import sync_playwright
W=sys.argv[1]; user=sys.argv[2]; pw=sys.argv[3]
with sync_playwright() as p:
    br=p.chromium.launch(); ctx=br.new_context(ignore_https_errors=True, http_credentials={"username":os.environ["GLA_SITE_USER"],"password":os.environ["GLA_SITE_PASS"]}, viewport={"width":1280,"height":900})
    pg=ctx.new_page(); pg.goto(("https://"+os.environ["GLA_HOST"]+":"+os.environ.get("GLA_PORT","443")+"/student/"), wait_until="networkidle"); pg.wait_for_timeout(2500)
    if pg.locator("input[placeholder=Username]").count():
        pg.fill("input[placeholder=Username]",user); pg.fill("input[placeholder=Password]",pw); pg.locator("button",has_text="Sign in").first.click(); pg.wait_for_timeout(6000)
    print("tabs:",pg.evaluate("[...document.querySelectorAll('button')].filter(b=>b.getClientRects().length).map(b=>b.id+'|'+b.innerText.slice(0,25)).join(' ;; ')")[:1500])
    c=pg.locator('button.circle[data-lesson-id="fsi-01-day-01"]'); print("circle count",c.count(), c.first.is_visible() if c.count() else None)
    c.first.evaluate("e=>e.click()"); pg.wait_for_timeout(4000)
    print("iframes:",pg.evaluate("[...document.querySelectorAll('iframe')].map(f=>f.name+'|'+f.id+'|'+f.src.slice(-60)+'|'+(f.getClientRects().length>0)).join(' ;; ')"))
    print("frames:",[f.name for f in pg.frames])
    pg.screenshot(path=f"{W}/logs/probe.png")
    br.close()
