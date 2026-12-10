import os
# Failed saves (network abort, then 503) during reviews with repeated Again; close; reopen; check recovery.
import sys, json, time
sys.path.insert(0, sys.argv[1]+"/t"); import gl
from playwright.sync_api import sync_playwright
W=sys.argv[1]; user=sys.argv[2]; acc=json.load(open(W+"/t/accounts.json")); U=("https://"+os.environ["GLA_HOST"]+":"+os.environ.get("GLA_PORT","443")+"/student/")
LOC="""(()=>{const all=JSON.parse(localStorage.getItem('glon-l3-profiles-v1')||'[]'); const id=localStorage.getItem('glon-cloud-profile-v1');
  const p=all.find(x=>x.id===id)||all[0]||{}; return {ids:(p.history||[]).map(h=>h.id), again:(p.history||[]).filter(h=>h.rating===0).length,
  pending:localStorage.getItem('glon-cloud-pending-v1'), status:(document.querySelector('.cloud-status')||{}).textContent}})()"""
out={}
with sync_playwright() as p:
    br=p.chromium.launch()
    ctx=br.new_context(ignore_https_errors=True, http_credentials={"username":os.environ["GLA_SITE_USER"],"password":os.environ["GLA_SITE_PASS"]}, viewport={"width":1280,"height":900})
    pg=ctx.new_page(); errs=[]; pg.on("pageerror",lambda e: errs.append(str(e)))
    mode={"m":"abort"}; blocked=[]
    def route(r):
        if r.request.method!="PUT": return r.continue_()
        blocked.append(mode["m"])
        if mode["m"]=="abort": r.abort()
        else: r.fulfill(status=503, body='{"error":"injected"}', content_type="application/json")
    pg.goto(U, wait_until="networkidle"); pg.wait_for_timeout(2500)
    pg.fill("input[placeholder=Username]",user); pg.fill("input[placeholder=Password]",acc[user]); pg.locator("button",has_text="Sign in").first.click()
    pg.wait_for_timeout(8000); pg.wait_for_load_state("networkidle")
    pg.route("**/api/lesson**", route)
    pg.click("#tab-review"); pg.wait_for_timeout(800); pg.click("#review-start"); pg.wait_for_timeout(1500)
    grades=[]
    for i in range(10):
        if i==5: mode["m"]="503"
        pg.click("#review-show"); pg.wait_for_timeout(300)
        r=0 if i%2==0 else 2
        pg.locator(f'button[data-r="{r}"]:visible').first.click(); grades.append(r); pg.wait_for_timeout(1400)
    pg.wait_for_timeout(5000)
    out["during"]=pg.evaluate(LOC); out["blocked_puts"]={"abort":blocked.count("abort"),"503":blocked.count("503")}
    state=ctx.storage_state(); br.close()
    out["grades"]=grades
    # reopen with the same storage (same device), network healthy
    br=p.chromium.launch()
    ctx=br.new_context(ignore_https_errors=True, http_credentials={"username":os.environ["GLA_SITE_USER"],"password":os.environ["GLA_SITE_PASS"]}, viewport={"width":1280,"height":900}, storage_state=state)
    pg=ctx.new_page(); pg.on("pageerror",lambda e: errs.append(str(e))); puts=[]
    pg.on("response",lambda r: puts.append(r.status) if ("/api/lesson" in r.url and r.request.method=="PUT") else None)
    pg.goto(U, wait_until="networkidle"); pg.wait_for_timeout(20000)
    out["after_reopen"]=pg.evaluate(LOC); out["reopen_puts"]=puts; br.close()
s=gl.Student(user,acc[user]); s.login(); st,rows=s.sync()
srv=[h for r in rows if r["lesson"].startswith("__srs_h") for h in (r.get("state") or {}).get("history",[])]
sid=[h.get("id") for h in srv]
loc=out["after_reopen"]["ids"]
out["server_events"]=len(srv); out["server_again"]=sum(1 for h in srv if h.get("rating")==0)
out["local_missing_on_server"]=len(set(loc)-set(sid)); out["server_dupe_ids"]=len(sid)-len(set(sid)); out["pageerrors"]=errs
out["during"].pop("ids"); out["after_reopen"].pop("ids")
json.dump(out,open(f"{W}/logs/failsave-{user}.json","w"),indent=1); print(json.dumps(out))
