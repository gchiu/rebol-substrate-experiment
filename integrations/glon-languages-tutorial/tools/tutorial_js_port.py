"""Line-for-line Python port of tests/tutorial.js (class-enrolment-01 at 7185b9f), for environments
without Node. Same checks, thresholds and order as tutorial.js by default. For the separate Mandarin
tutorial the page path, section list and video-length bounds can be changed:
  TUTORIAL_PATH  (default /student/)  edition folder holding tutorial.html
  TUTORIAL_REQ   JSON list of required section texts (default: tutorial.js REQUIRED_TEXT)
  TUTORIAL_DUR   "min,max" seconds (default "60,120")"""
import os, re, sys, json
from playwright.sync_api import sync_playwright
BASE = os.environ.get("TUTORIAL_BASE", "http://127.0.0.1:9466").rstrip("/")
AUTH = {"username": os.environ["TUTORIAL_USER"], "password": os.environ.get("TUTORIAL_PASS", "")} if os.environ.get("TUTORIAL_USER") else None
REQ = ["Which site are you using?", "Quick start", "A short walkthrough", "Signing in", "Your password",
       "Changing your password", "If you forget your password", "Change temporary password",
       "Password change required before studying", "Devices that are offline", "Your class", "Supplementary course",
       "Learner profiles on the preview", "Choosing a lesson", "Listen, say it, then recall", "Audio preferences",
       "Display modes", "Words and characters", "Building sentences", "Daily review", "Saving your progress",
       "Reading the prompt", "On a phone"]
if os.environ.get("TUTORIAL_REQ"):
    REQ = json.loads(os.environ["TUTORIAL_REQ"])
PATH = os.environ.get("TUTORIAL_PATH", "/student/")
DMIN, DMAX = (float(x) for x in os.environ.get("TUTORIAL_DUR", "60,120").split(","))
res = []
def check(n, ok, d=None):
    res.append(bool(ok)); print(("PASS " if ok else "FAIL ") + n + ((" " + json.dumps(d)[:240]) if d else ""), flush=True)
def page_checks(br, name, opts):
    kw = dict(ignore_https_errors=True, **opts)
    if AUTH: kw["http_credentials"] = AUTH
    ctx = br.new_context(**kw); pg = ctx.new_page(); errs = []; bad = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    pg.on("response", lambda r: bad.append(f"{r.status} {r.url[-90:]}") if r.status >= 400 else None)
    pg.goto(BASE + PATH + "tutorial.html", wait_until="networkidle")
    pg.evaluate("[...document.images].forEach((i) => (i.loading = 'eager'))")
    pg.evaluate("window.scrollTo(0, document.body.scrollHeight)"); pg.wait_for_timeout(1200); pg.wait_for_load_state("networkidle")
    n = pg.locator("img").count()
    broken = pg.evaluate("() => [...document.images].filter((i) => !i.complete || i.naturalWidth === 0).map((i) => i.getAttribute('src'))")
    check(f"{name}: at least 30 tutorial images", n >= 30, {"imageCount": n})
    check(f"{name}: every image loads", not broken, {"brokenImages": broken[:5]})
    check(f"{name}: no failed asset requests", not bad, {"badResponses": bad[:5]})
    ov = pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
    check(f"{name}: no horizontal scrolling", ov <= 1, {"overflow": ov})
    body = pg.locator("body").inner_text(); miss = [t for t in REQ if t not in body]
    check(f"{name}: required guide sections", not miss, {"missingText": miss})
    ma = pg.evaluate("""() => [...document.querySelectorAll('a[href^="#"]')].map((a) => a.getAttribute('href').slice(1)).filter((id) => id && !document.getElementById(id))""")
    check(f"{name}: every in-page link resolves", not ma, {"missingAnchors": ma})
    leaks = re.findall(r"password\s*[:=]\s*\S+|demo\.[0-9a-f]{6}|uxcheck\.|\b[a-z]+:test\b|@[a-z0-9-]+\.[a-z.]+", pg.content(), re.I)
    check(f"{name}: no credentials or private names", not leaks, {"leaks": leaks[:5]})
    check(f"{name}: no page errors", not errs, {"pageErrors": errs[:3]})
    if name == "desktop":
        v = pg.evaluate("""() => new Promise((resolve) => { const v = document.querySelector('#tutorial-video');
          const done = () => resolve({duration: v.duration, width: v.videoWidth, height: v.videoHeight,
            cues: v.textTracks[0] ? ((v.textTracks[0].mode = 'showing'), v.textTracks[0].cues ? v.textTracks[0].cues.length : -1) : -2});
          if (v.readyState >= 1) setTimeout(done, 1200); else { v.addEventListener('loadedmetadata', () => setTimeout(done, 1200)); v.load(); } })""")
        check("video is the 1280x900 walkthrough", v["width"] == 1280 and v["height"] == 900, v)
        check("video duration is %g–%g s" % (DMIN, DMAX), DMIN <= v["duration"] <= DMAX, {"duration": v["duration"]})
        check("caption track has at least 20 cues", v["cues"] >= 20, {"cues": v["cues"]})
        pg.goto(BASE + PATH, wait_until="networkidle")
        h = pg.locator("a[href*='tutorial.html']").count()
        check("student header links to the tutorial", h > 0, {"headerLinks": h})
    ctx.close()
with sync_playwright() as p:
    br = p.chromium.launch(headless=True, args=["--no-sandbox"])
    page_checks(br, "desktop", {"viewport": {"width": 1280, "height": 900}})
    page_checks(br, "phone", p.devices["iPhone 13"])
    br.close()
print(f"\n{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
