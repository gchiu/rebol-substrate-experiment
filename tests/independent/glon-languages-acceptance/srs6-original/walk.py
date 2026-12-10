import os
# Drive the real student app: sign in, complete lessons, grade reviews.
import sys, json, time, random, re
from playwright.sync_api import sync_playwright
W=sys.argv[1]; user=sys.argv[2]; pw=sys.argv[3]; lessons=sys.argv[4].split(",") if sys.argv[4] else []
target=int(sys.argv[5]); seed=int(sys.argv[6]); device=sys.argv[7] if len(sys.argv)>7 else "desktop"
U=("https://"+os.environ["GLA_HOST"]+":"+os.environ.get("GLA_PORT","443")+"/student/"); rnd=random.Random(seed)
log=open(f"{W}/logs/walk-{user}-{device}.log","a")
def P(*a):
    s=time.strftime("%H:%M:%S ")+" ".join(str(x) for x in a); print(s,flush=True); log.write(s+"\n"); log.flush()
puts=[]; errs=[]
with sync_playwright() as p:
    br=p.chromium.launch()
    dev=p.devices["iPhone 13"] if device=="phone" else {"viewport":{"width":1280,"height":900}}
    ctx=br.new_context(ignore_https_errors=True, http_credentials={"username":os.environ["GLA_SITE_USER"],"password":os.environ["GLA_SITE_PASS"]}, **dev)
    pg=ctx.new_page()
    pg.on("pageerror",lambda e: (errs.append(str(e)), P("PAGEERROR",e)))
    def onresp(r):
        if "/api/lesson" in r.url and r.request.method=="PUT":
            puts.append((time.time(),r.status))
            if r.status!=200: P("PUT",r.status,r.url[-80:])
    pg.on("response",onresp)
    pg.goto(U, wait_until="networkidle"); pg.wait_for_timeout(2500)
    if pg.locator("input[placeholder=Username]").count():
        pg.fill("input[placeholder=Username]",user); pg.fill("input[placeholder=Password]",pw)
        pg.locator("button",has_text="Sign in").first.click()
        pg.wait_for_timeout(5000); pg.wait_for_load_state("networkidle")
    P("cloud:",pg.evaluate("(document.querySelector('.cloud-status')||{}).textContent"))
    def open_lesson(lid):
        c=pg.locator(f'button.circle[data-lesson-id="{lid}"]')
        if not c.count(): P("no circle",lid); return False
        if not c.first.is_visible():
            pg.evaluate("[...document.querySelectorAll('.chapter-lessons.hidden')].forEach(x=>x.classList.remove('hidden'))")
        c.first.evaluate("e=>e.click()"); pg.wait_for_timeout(3000); return True
    def frame(): return pg.frame(name="lesson-frame")
    ORDER=["#goals-start","Show the answer","Show the text","Show the sentence","Show the meaning","I said it","Show answer","Check","I remembered it","Continue","Finish","Done","Next"]
    for lid in lessons:
        if not open_lesson(lid): continue
        t0=time.time(); clicks=0
        while time.time()-t0<240:
            fr=frame()
            try:
                cur=fr.evaluate("document.body.innerText")[:300]
            except Exception: cur=""
            if cur==globals().get('_last'): globals()['_same']=globals().get('_same',0)+1
            else: globals()['_same']=0; globals()['_last']=cur
            if globals()['_same']==15:
                P("STALL",lid,cur.replace("\n"," / ")[:300]); P("BUTTONS",fr.evaluate("[...document.querySelectorAll('button,[role=button],.tile,[data-tile]')].filter(b=>b.getClientRects().length).map(b=>b.tagName+'.'+b.className+'|'+b.innerText.slice(0,20)).join(' ;; ')")[:800]); pg.screenshot(path=f"{W}/logs/stall-{lid}.png")
            if fr is None or not pg.locator("#lesson-frame").is_visible(): break
            done=False
            # build cards: tap tiles in shown order if any tile buttons
            tiles=fr.locator(".chips > .build-tile:visible")
            if tiles.count():
                try: tiles.first.click(timeout=1500); clicks+=1; pg.wait_for_timeout(250); continue
                except Exception: pass
            for o in ORDER:
                loc=fr.locator(o) if o.startswith("#") else fr.locator("button:visible",has_text=o)
                try:
                    if loc.count() and loc.first.is_visible() and loc.first.is_enabled():
                        loc.first.click(timeout=2000); clicks+=1; done=True
                        if clicks%10==0 or clicks<4: P('click',clicks,o,'|',re.sub(r'\s+',' ',cur)[:140])
                        break
                except Exception: pass
            pg.wait_for_timeout(650 if done else 900)
            if not done and clicks>3:
                txt=fr.evaluate("document.body.innerText")[:200].replace("\n"," / ")
                P("stuck?",lid,txt);
                if "complete" in txt.lower(): break
        pg.wait_for_timeout(1500)
        P("lesson",lid,"clicks",clicks,"secs",round(time.time()-t0),"iframe-visible",pg.locator("#lesson-frame").is_visible())
        for _ in range(3):
            if not pg.locator("#lesson-frame").is_visible(): break
            try: frame().locator("button:visible",has_text="✕").first.click(timeout=2000)
            except Exception:
                try: pg.click("#lesson-cancel",timeout=2000)
                except Exception: pass
            pg.wait_for_timeout(1500)
        P("closed", not pg.locator("#lesson-frame").is_visible())
    # reviews
    grades=0; counts={0:0,1:0,2:0}
    pg.click("#tab-review"); pg.wait_for_timeout(800)
    try: pg.click("#review-start",timeout=3000)
    except Exception: pass
    idle=0
    while grades<target and idle<12:
        pg.wait_for_timeout(300)
        show=pg.locator("#review-show:visible")
        if show.count():
            try: show.click(timeout=3000)
            except Exception: idle+=1; continue
            pg.wait_for_timeout(250)
            r=rnd.choices([2,1,0],[0.6,0.15,0.25])[0]
            b=pg.locator(f'button[data-r="{r}"]:visible')
            if b.count():
                try: b.first.click(timeout=3000)
                except Exception: idle+=1; continue
                grades+=1; counts[r]+=1; idle=0
                pg.wait_for_timeout(rnd.randint(900,1500))
                continue
        again=pg.locator("#review-again:visible")
        if again.count():
            txt=pg.evaluate("(document.querySelector('.review-summary')||{}).innerText||''")
            if re.search(r"\b0 review items? remain", txt): P("nothing due:",txt.replace("\n"," / ")); break
            try: again.click(timeout=3000)
            except Exception: pass
            pg.wait_for_timeout(1200); continue
        try:
            st=pg.locator("#review-start:visible")
            if st.count(): st.click(timeout=3000); pg.wait_for_timeout(1200); idle+=1; continue
            if pg.locator("#tab-review:visible").count(): pg.click("#tab-review",timeout=3000); pg.wait_for_timeout(800); reloads=globals().get('reloads',0)+1; globals()['reloads']=reloads
        except Exception as e: P("recover",str(e)[:80])
        idle+=1; pg.wait_for_timeout(1000)
    pg.wait_for_timeout(8000)
    hist=pg.evaluate("""(()=>{const all=JSON.parse(localStorage.getItem('glon-l3-profiles-v1')||'[]'); const id=localStorage.getItem('glon-cloud-profile-v1');
      const p=all.find(x=>x.id===id)||all[0]||{}; return {n:(p.history||[]).length, ids:(p.history||[]).map(h=>h.id), items:Object.keys(p.items||{}).length,
        pending:localStorage.getItem('glon-cloud-pending-v1'), status:(document.querySelector('.cloud-status')||{}).textContent}})()""")
    P("reloads",globals().get("reloads",0),"grades",grades,counts,"puts",len(puts),"non200",sum(1 for _,s in puts if s!=200),"pageerrors",len(errs),"local-history",hist["n"],"items",hist["items"],"pending",hist["pending"],"status",hist["status"])
    json.dump({"user":user,"device":device,"grades":grades,"counts":counts,"puts":puts,"errs":errs,"hist_ids":hist["ids"],"items":hist["items"]},open(f"{W}/logs/result-{user}-{device}.json","w"))
    br.close()
