import os
# Fresh browser: sign in, let the app restore, then compare local state with the server rows.
import sys, json, time
sys.path.insert(0, sys.argv[1]+"/t"); import gl
from playwright.sync_api import sync_playwright
W=sys.argv[1]; user=sys.argv[2]; tag=sys.argv[3]; device=sys.argv[4] if len(sys.argv)>4 else "desktop"
acc=json.load(open(W+"/t/accounts.json"))
s=gl.Student(user,acc[user]); s.login(); st,rows=s.sync()
srv_hist=[h for r in rows for h in ((r.get("state") or {}).get("history") or []) if r["lesson"].startswith("__srs_h")]
srv_items={}
for r in rows:
    if r["lesson"].startswith("__srs_") and not r["lesson"].startswith("__srs_h"):
        srv_items.update((r.get("state") or {}).get("items") or {})
srv_lessons={r["lesson"]:(r.get("completed"),r.get("last_slide")) for r in rows if not r["lesson"].startswith("__")}
ids=[h.get("id") for h in srv_hist]
with sync_playwright() as p:
    br=p.chromium.launch(); dev=p.devices["iPhone 13"] if device=="phone" else {"viewport":{"width":1280,"height":900}}
    ctx=br.new_context(ignore_https_errors=True, http_credentials={"username":os.environ["GLA_SITE_USER"],"password":os.environ["GLA_SITE_PASS"]}, **dev)
    pg=ctx.new_page(); errs=[]; pg.on("pageerror",lambda e: errs.append(str(e)))
    pg.goto(("https://"+os.environ["GLA_HOST"]+":"+os.environ.get("GLA_PORT","443")+"/student/"), wait_until="networkidle"); pg.wait_for_timeout(2500)
    pg.fill("input[placeholder=Username]",user); pg.fill("input[placeholder=Password]",acc[user]); pg.locator("button",has_text="Sign in").first.click()
    pg.wait_for_timeout(8000); pg.wait_for_load_state("networkidle"); pg.wait_for_timeout(3000)
    loc=pg.evaluate("""(()=>{const all=JSON.parse(localStorage.getItem('glon-l3-profiles-v1')||'[]'); const id=localStorage.getItem('glon-cloud-profile-v1');
      const p=all.find(x=>x.id===id)||all[0]||{}; const c=(p.courses||[]).find(x=>x.courseId==='cantonese-foundations')||{};
      const noHist=[]; for(const [k,m] of Object.entries(p.items||{})) for(const [mod,st] of Object.entries(m||{})) if(!Array.isArray(st.history)) noHist.push(k+'/'+mod);
      return {hist:(p.history||[]).map(h=>[h.id,h.itemKey,h.modality,h.rating,h.ts]), items:p.items||{}, lessons:c.lessonProgress||{}, noHist,
        status:(document.querySelector('.cloud-status')||{}).textContent, due:(document.getElementById('due-count')||{}).textContent}})()""")
    br.close()
lids=[h[0] for h in loc["hist"]]
res={"user":user,"tag":tag,"server_events":len(ids),"server_unique_ids":len(set(ids)),"server_null_ids":sum(1 for i in ids if not i),
     "local_events":len(lids),"local_unique":len(set(lids)),"missing_locally":len(set(ids)-set(lids)),"extra_locally":len(set(lids)-set(ids)),
     "server_items":len(srv_items),"local_course_items":sum(1 for k in loc["items"] if k.startswith("cantonese-foundations:")),
     "item_state_equal":all(json.dumps({m:{k:v for k,v in st.items() if k!="history"} for m,st in loc["items"].get(k,{}).items()},sort_keys=True)==json.dumps(srv_items[k],sort_keys=True) for k in srv_items),
     "items_without_history":len(loc["noHist"]),"lessons_server_completed":sorted(l for l,(c,_) in srv_lessons.items() if c),
     "lessons_local_completed":sorted(l for l,v in loc["lessons"].items() if v.get("completed")),"again_server":sum(1 for h in srv_hist if h.get("rating")==0),
     "again_local":sum(1 for h in loc["hist"] if h[3]==0),"status":loc["status"],"due":loc["due"],"pageerrors":errs}
prev=f"{W}/logs/result-{user}-{device}.json"
for f in sys.argv[5:]:
    d=json.load(open(f)); res["origin_"+d["device"]+"_events"]=len(d["hist_ids"]); res["origin_"+d["device"]+"_missing_on_server"]=len(set(d["hist_ids"])-set(ids))
json.dump(res,open(f"{W}/logs/verify-{tag}-{user}.json","w"),indent=1)
print(json.dumps(res))
