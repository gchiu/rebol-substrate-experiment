"""Scripted capture of the live Taishanese preview for the narrated demo.
Writes stills (1920x1080) and the recordings the app actually plays, in order,
to OUT/events.json. Learner state is a fresh browser profile (local only)."""
import sys, os, json, time, base64, hashlib, re
from playwright.sync_api import sync_playwright
OUT=sys.argv[1]
# Preview URL and HTTP basic-auth credentials come from the environment only;
# never write them into this file, Git or OpenViking.
U=os.environ["GLON_DEMO_URL"]
AUTH={"username":os.environ["GLON_DEMO_USER"],"password":os.environ["GLON_DEMO_PASS"]} if os.environ.get("GLON_DEMO_USER") else None
HOOK="""
window.__plays=[];
const op=HTMLMediaElement.prototype.play;
HTMLMediaElement.prototype.play=function(){const el=this;window.__plays.push({src:el.src||el.currentSrc,rid:(el.dataset&&el.dataset.rid)||'',rate:el.playbackRate,pp:el.preservesPitch});
 setTimeout(()=>{ if(window.__plays.length) window.__plays[window.__plays.length-1].rate2=el.playbackRate; },50);
 return op.apply(this,arguments);};
"""
events=[]; n=[0]
def text(fr): return fr.evaluate("document.body.innerText")
def drain(pg,fr):
    time.sleep(0.4)
    ps=fr.evaluate("window.__plays.splice(0)")
    out=[]
    for p in ps:
        src=p["src"]; m=re.match(r"data:([^;]+);base64,(.*)",src,re.S)
        if m:
            data=base64.b64decode(m.group(2)); ext={"audio/mpeg":"mp3","audio/ogg":"ogg","audio/wav":"wav","audio/mp4":"m4a"}.get(m.group(1),"bin")
        else:
            data=pg.request.get(src).body(); ext=src.split("?")[0].rsplit(".",1)[-1]
        h=hashlib.sha256(data).hexdigest()[:16]; fn=f"{OUT}/audio-{h}.{ext}"
        open(fn,"wb").write(data)
        out.append({"rid":p.get("rid",""),"file":fn,"rate":p.get("rate2",p["rate"]),"rate_at_play":p["rate"],"preservesPitch":p.get("pp"),"mime":m.group(1) if m else ext})
    return out
def shot(pg,fr,name,box=None,note=""):
    time.sleep(0.5)
    fn=f"{OUT}/{len(events):03d}-{name}.png"; pg.screenshot(path=fn)
    events.append({"kind":"shot","name":name,"file":fn,"tap":box,"note":note})
def tapbox(loc):
    b=loc.bounding_box(); return [ (b["x"]+b["width"]/2)*1.5, (b["y"]+b["height"]/2)*1.5 ] if b else None
def fbox(pg,fr,loc):
    # bounding box inside the iframe is already page-relative in Playwright
    return tapbox(loc)
def click(pg,fr,label,name,exact=False):
    loc=fr.locator("button:visible", has_text=label).first
    box=fbox(pg,fr,loc)
    shot(pg,fr,name+"-tap",box,f"tap {label}")
    loc.click(); time.sleep(0.3)
    for a in drain(pg,fr): events.append({"kind":"audio",**a,"after":name,"button":label})
def skip(pg,fr,until,limit=60):
    for _ in range(limit):
        if until(text(fr)): return
        for name in ["Start","Show the answer","Show the sentence","Show the text","Continue ▶"]:
            loc=fr.locator("button:visible", has_text=name)
            if loc.count(): loc.first.click(); break
        time.sleep(0.9); fr.evaluate("window.__plays.splice(0)")
    raise SystemExit("did not reach target")
with sync_playwright() as p:
    b=p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    ctx=b.new_context(viewport={"width":1280,"height":720},device_scale_factor=1.5,http_credentials=AUTH)
    ctx.add_init_script(HOOK)
    pg=ctx.new_page(); pg.goto(U, wait_until="networkidle"); time.sleep(1)
    pg.get_by_text("Continue learning").click()
    h=pg.wait_for_selector("iframe#lesson-frame", state="attached")
    for _ in range(60):
        fr=h.content_frame()
        if fr and "preview.html" in fr.url: break
        time.sleep(0.5)
    fr.wait_for_selector("button:visible", timeout=30000); time.sleep(1.5)
    shot(pg,fr,"goals")
    click(pg,fr,"Start","goals")
    shot(pg,fr,"provenance")
    click(pg,fr,"Continue","provenance")
    shot(pg,fr,"newwords-explain")
    click(pg,fr,"Continue","newwords-explain")
    shot(pg,fr,"word-morning")
    click(pg,fr,"▶ Play","word-morning-play")
    shot(pg,fr,"word-morning-playing")
    click(pg,fr,"Slow","word-morning-slow")
    shot(pg,fr,"word-morning-slowing")
    click(pg,fr,"Continue","word-morning-next")
    shot(pg,fr,"recall-morning-cue")
    click(pg,fr,"Show the answer","recall-morning")
    shot(pg,fr,"recall-morning-answer")
    click(pg,fr,"Continue","recall-morning-next")
    # goodbye: introduce then recall
    skip(pg,fr,lambda t: "Someone is leaving" in t and "Show the answer" in t)
    shot(pg,fr,"recall-goodbye-cue")
    click(pg,fr,"Show the answer","recall-goodbye")
    shot(pg,fr,"recall-goodbye-answer")
    click(pg,fr,"Continue","recall-goodbye-next")
    skip(pg,fr,lambda t: "BUILD THE SENTENCE" in t.upper() and "Is this chalk?" in t and "Show the sentence" in t)
    shot(pg,fr,"build-cue")
    for tile in ["該枝","係唔係","粉筆"]:
        loc=fr.locator("button:visible", has_text=tile).first
        # exact tile match
        for i in range(fr.locator("button:visible").count()):
            bl=fr.locator("button:visible").nth(i)
            if bl.inner_text().strip()==tile: loc=bl; break
        box=fbox(pg,fr,loc); shot(pg,fr,f"build-tap-{tile}",box,f"tap {tile}"); loc.click(); time.sleep(0.3)
        for a in drain(pg,fr): events.append({"kind":"audio",**a,"after":"tile","button":tile})
        shot(pg,fr,f"build-after-{tile}")
    click(pg,fr,"Show the sentence","build")
    shot(pg,fr,"build-result")
    click(pg,fr,"▶ Play","build-play")
    shot(pg,fr,"build-playing")
    click(pg,fr,"Continue","build-next")
    skip(pg,fr,lambda t: "LISTEN FIRST" in t.upper() and "I heard it" in t)
    # first listen card is "Is this chalk?" (already heard in the build example); take the second
    fr.locator("button:visible", has_text="Show the text").first.click(); time.sleep(0.9)
    fr.locator("button:visible", has_text="Continue").first.click(); time.sleep(0.9); fr.evaluate("window.__plays.splice(0)")
    skip(pg,fr,lambda t: "LISTEN FIRST" in t.upper() and "I heard it" in t)
    shot(pg,fr,"listen-cue")
    click(pg,fr,"▶ Play","listen-play")
    shot(pg,fr,"listen-playing")
    click(pg,fr,"Show the text","listen")
    shot(pg,fr,"listen-text")
    click(pg,fr,"Continue","listen-next")
    skip(pg,fr,lambda t: "Role-play" in t)
    shot(pg,fr,"roleplay-explain")
    click(pg,fr,"Continue","roleplay-explain")
    skip(pg,fr,lambda t: "Ask how they are" in t and "Show the answer" in t)
    shot(pg,fr,"roleplay-ask-cue")
    click(pg,fr,"Show the answer","roleplay-ask")
    shot(pg,fr,"roleplay-ask-answer")
    click(pg,fr,"Continue","roleplay-ask-next")
    skip(pg,fr,lambda t: "Say you are fine and ask about them" in t and "Show the answer" in t)
    shot(pg,fr,"roleplay-fine-cue")
    click(pg,fr,"Show the answer","roleplay-fine")
    shot(pg,fr,"roleplay-fine-answer")
    click(pg,fr,"Continue","roleplay-fine-next")
    skip(pg,fr,lambda t: "Start again" in t)
    shot(pg,fr,"complete")
    json.dump(events,open(f"{OUT}/events.json","w"),ensure_ascii=False,indent=1)
    b.close()
print(len(events),"events")
