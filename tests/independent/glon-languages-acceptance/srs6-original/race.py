import os
# Deterministic check of the flush race: add network latency, complete a lesson and grade quickly.
import sys, json, time
sys.path.insert(0, sys.argv[1]+"/t"); import gl
from playwright.sync_api import sync_playwright
W=sys.argv[1]; user=sys.argv[2]; latency=int(sys.argv[3]); acc=json.load(open(W+"/t/accounts.json"))
LOC="""(()=>{const all=JSON.parse(localStorage.getItem('glon-l3-profiles-v1')||'[]'); const id=localStorage.getItem('glon-cloud-profile-v1');
  const p=all.find(x=>x.id===id)||all[0]||{}; const c=(p.courses||[]).find(x=>x.courseId==='cantonese-foundations')||{};
  return {ids:(p.history||[]).map(h=>h.id), lessons:Object.fromEntries(Object.entries(c.lessonProgress||{}).map(([k,v])=>[k,[!!v.completed,v.lastSlide]])),
  pending:localStorage.getItem('glon-cloud-pending-v1'), status:(document.querySelector('.cloud-status')||{}).textContent}})()"""
with sync_playwright() as p:
    br=p.chromium.launch(); ctx=br.new_context(ignore_https_errors=True, http_credentials={"username":os.environ["GLA_SITE_USER"],"password":os.environ["GLA_SITE_PASS"]}, viewport={"width":1280,"height":900})
    pg=ctx.new_page(); puts=[]; pg.on("response",lambda r: puts.append(r.status) if ("/api/lesson" in r.url and r.request.method=="PUT") else None)
    pg.goto(("https://"+os.environ["GLA_HOST"]+":"+os.environ.get("GLA_PORT","443")+"/student/"), wait_until="networkidle"); pg.wait_for_timeout(2500)
    pg.fill("input[placeholder=Username]",user); pg.fill("input[placeholder=Password]",acc[user]); pg.locator("button",has_text="Sign in").first.click()
    pg.wait_for_timeout(8000); pg.wait_for_load_state("networkidle")
    cdp=ctx.new_cdp_session(pg); cdp.send("Network.enable"); cdp.send("Network.emulateNetworkConditions",{"offline":False,"latency":latency,"downloadThroughput":-1,"uploadThroughput":-1})
    pg.evaluate("[...document.querySelectorAll('.chapter-lessons.hidden')].forEach(x=>x.classList.remove('hidden'))")
    pg.locator('button.circle[data-lesson-id="fsi-01-day-01"]').first.evaluate("e=>e.click()"); pg.wait_for_timeout(3000)
    fr=pg.frame(name="lesson-frame"); ORDER=["#goals-start","Show the answer","Show the text","Show the sentence","Show the meaning","I said it","I remembered it","Continue"]
    for _ in range(200):
        txt=fr.evaluate("document.body.innerText")
        if "Lesson complete" in txt: break
        tiles=fr.locator(".chips > .build-tile:visible")
        if tiles.count(): tiles.first.click(); pg.wait_for_timeout(200); continue
        for o in ORDER:
            loc=fr.locator(o) if o.startswith("#") else fr.locator("button:visible",has_text=o)
            if loc.count() and loc.first.is_visible(): loc.first.click(); break
        pg.wait_for_timeout(600)
    pg.wait_for_timeout(1000); fr.locator("button:visible",has_text="✕").first.click(); pg.wait_for_timeout(1500)
    pg.click("#tab-review"); pg.wait_for_timeout(500); pg.click("#review-start"); pg.wait_for_timeout(1500)
    for i in range(12):
        if not pg.locator("#review-show:visible").count(): break
        pg.click("#review-show"); pg.wait_for_timeout(200); pg.locator('button[data-r="2"]:visible').first.click(); pg.wait_for_timeout(900)
    pg.wait_for_timeout(25000)
    loc=pg.evaluate(LOC); br.close()
s=gl.Student(user,acc[user]); s.login(); st,rows=s.sync()
sid={h.get('id') for x in rows if x['lesson'].startswith('__srs_h') for h in x['state']['history']}
srvl={x['lesson']:(x.get('completed'),x.get('last_slide')) for x in rows if not x['lesson'].startswith('__')}
print(json.dumps({"latency_ms":latency,"puts":len(puts),"non200":[s for s in puts if s!=200],"status":loc["status"],"pending":loc["pending"],
  "local_events":len(loc["ids"]),"missing_on_server":len([i for i in loc["ids"] if i not in sid]),"local_lessons":loc["lessons"],"server_lessons":srvl}))
