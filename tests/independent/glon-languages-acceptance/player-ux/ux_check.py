#!/usr/bin/env python3
"""Independent UI check of the player-ux-01 refinements (structured prompts and
responsive word details).

Usage:
  ux_check.py preview   # curriculum preview, local learner profile
  ux_check.py pilot     # a classroom copy with the patch applied; signs in

Environment:
  UX_BASE                  site origin (required)
  UX_USER / UX_PASS        optional site basic auth (preview)
  UX_TEACHER_HEADER=1      local classroom copy only: create the demo account
                           through the teacher route without Caddy
  UX_WORK                  scratch folder for results and screenshots (required)

Exit status 0 when every check passes.  Results: UX_WORK/ux-<target>.json.
"""
import json
import os
import re
import secrets
import sys
import time
import urllib.request
import ssl

from playwright.sync_api import sync_playwright

TARGET = sys.argv[1] if len(sys.argv) > 1 else "preview"
BASE = os.environ["UX_BASE"].rstrip("/")
WORK = os.environ["UX_WORK"]
os.makedirs(os.path.join(WORK, "shots"), exist_ok=True)
LESSON, BUILD = "fsi-01-day-01", "fsi-01-day-04"
FSI25 = "fsi-original-25-day-01"
VIEWPORTS = [
    ("1440x900", {"viewport": {"width": 1440, "height": 900}}),
    ("1280x800", {"viewport": {"width": 1280, "height": 800}}),
    ("1024x768", {"viewport": {"width": 1024, "height": 768}}),
    ("768x1024", {"viewport": {"width": 768, "height": 1024}, "has_touch": True}),
    ("720x450", {"viewport": {"width": 720, "height": 450}}),
    ("iphone13", "iPhone 13"),
]
results, failures = [], []


def check(name, ok, **detail):
    results.append(dict(check=name, ok=bool(ok), **detail))
    if not ok:
        failures.append(name)
    print(("PASS " if ok else "FAIL ") + name, json.dumps(detail, ensure_ascii=False)[:300], flush=True)


def ctx_kw(p, vp, **extra):
    kw = p.devices[vp] if isinstance(vp, str) else dict(vp)
    kw = dict(kw, ignore_https_errors=True, **extra)
    if os.environ.get("UX_USER"):
        kw["http_credentials"] = {"username": os.environ["UX_USER"], "password": os.environ["UX_PASS"]}
    return kw


def frame(pg):
    for _ in range(80):
        fr = pg.frame(name="lesson-frame")
        if fr:
            try:
                fr.evaluate("document.body.innerText")
                return fr
            except Exception:  # noqa: BLE001
                pass
        pg.wait_for_timeout(250)
    raise RuntimeError("no lesson frame")


def slide_no(pg):
    m = re.search(r"Slide (\d+) of", frame(pg).evaluate("document.body.innerText"))
    return int(m.group(1)) if m else 0


def goto_slide(pg, n):
    for _ in range(150):
        fr = frame(pg)
        if slide_no(pg) == n:
            return fr
        if fr.locator("#goals-start:visible").count():
            fr.click("#goals-start")
        else:
            done = False
            for t in ("Continue", "Show the text", "Show the answer", "Show the sentence", "Show the meaning", "I said it"):
                loc = fr.locator("button:visible", has_text=t)
                if loc.count():
                    loc.first.click()
                    done = True
                    break
            if not done:
                pg.wait_for_timeout(300)
        pg.wait_for_timeout(350)
    raise RuntimeError(f"slide {n} not reached")


def open_lesson(pg, lid):
    pg.evaluate("[...document.querySelectorAll('.chapter-lessons.hidden')].forEach(x=>x.classList.remove('hidden'))")
    c = pg.locator(f'button.circle[data-lesson-id="{lid}"]')
    if not c.count():
        for u in pg.locator(".unit-item").all():
            u.click()
            pg.wait_for_timeout(600)
            pg.evaluate("[...document.querySelectorAll('.chapter-lessons.hidden')].forEach(x=>x.classList.remove('hidden'))")
            c = pg.locator(f'button.circle[data-lesson-id="{lid}"]')
            if c.count():
                break
    c.first.evaluate("e=>e.click()")
    pg.wait_for_timeout(2500)
    return frame(pg)


GEOM = """() => {
  const w = document.querySelector('.word-pop');
  const nav = document.querySelector('#glon-root .card .nav');
  if (!w) return {present:false};
  const cs = getComputedStyle(w), r = w.getBoundingClientRect();
  const shown = cs.display !== 'none' && cs.visibility !== 'hidden' && r.width > 0 && r.height > 0 && !w.hidden;
  const n = nav ? nav.getBoundingClientRect() : null;
  const mode = ['word-pop-lateral','word-pop-anchored','word-pop-sheet'].find(c => w.classList.contains(c)) || '';
  return {present:true, shown, mode, char: w.classList.contains('char-mode'),
    x:Math.round(r.left), y:Math.round(r.top), w:Math.round(r.width), h:Math.round(r.height),
    vw: innerWidth, vh: innerHeight, navTop: n ? Math.round(n.top) : null,
    overlap: n ? Math.max(0, Math.round(Math.min(r.bottom, n.bottom) - Math.max(r.top, n.top))) : 0,
    inside: r.left >= -1 && r.top >= -1 && r.right <= innerWidth + 1 && r.bottom <= innerHeight + 1,
    close: !!w.querySelector('.wp-close'),
    scrolls: getComputedStyle(w).overflowY === 'auto' || getComputedStyle(w).overflowY === 'scroll' || w.scrollHeight <= w.clientHeight + 1,
    audio: !!w.querySelector('button') && /audio/i.test(w.innerText)};
}"""


def popup_ok(g):
    return g.get("shown") and g.get("inside") and g.get("overlap", 1) == 0 and g.get("close")


def open_word(fr, pg):
    t0 = time.time()
    fr.locator("#glon-root .card").locator("text=你好").first.click()
    g = {}
    for _ in range(40):  # wait up to 10 s and record how long the panel took
        pg.wait_for_timeout(250)
        g = fr.evaluate(GEOM)
        if g.get("shown"):
            ms = int((time.time() - t0) * 1000)
            pg.wait_for_timeout(400)
            g = fr.evaluate(GEOM)
            g["openMs"] = ms
            return g
    return g


def popup_suite(p, name, vp, pre=None):
    br = p.chromium.launch()
    ctx = br.new_context(**ctx_kw(p, vp))
    pg = ctx.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)[:200]))
    if pre:
        pre(pg)
    else:
        pg.goto(BASE + "/student/", wait_until="networkidle")
        pg.wait_for_timeout(2000)
    open_lesson(pg, LESSON)
    fr = goto_slide(pg, 6)
    fr.locator("button:visible", has_text="Show the answer").first.click()
    pg.wait_for_timeout(1000)
    g = open_word(fr, pg)
    pg.screenshot(path=os.path.join(WORK, "shots", f"{TARGET}-{name}-word.png"))
    check(f"{name}: word panel inside viewport, clear of navigation, close button", popup_ok(g), **g)
    check(f"{name}: word panel opens within 2 s of the tap", g.get("openMs", 99999) <= 2000, openMs=g.get("openMs"))
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(500)
    check(f"{name}: Escape closes word panel", not fr.evaluate(GEOM).get("shown"))
    g = open_word(fr, pg)
    fr.locator(".word-pop .wp-close").first.click() if g.get("close") else None
    pg.wait_for_timeout(500)
    check(f"{name}: close button closes word panel", g.get("close") and not fr.evaluate(GEOM).get("shown"))
    open_word(fr, pg)
    vw = pg.viewport_size or {"width": 390, "height": 844}
    pg.mouse.click(8, 120)
    pg.wait_for_timeout(500)
    check(f"{name}: outside click closes word panel", not fr.evaluate(GEOM).get("shown"))
    g = open_word(fr, pg)
    st = fr.locator(".word-pop button:visible", has_text="Stroke order")
    if st.count():
        st.first.click()
        pg.wait_for_timeout(2500)
        g = fr.evaluate(GEOM)
        pg.screenshot(path=os.path.join(WORK, "shots", f"{TARGET}-{name}-character.png"))
        check(f"{name}: character explorer inside viewport and clear of navigation", g.get("char") and g.get("shown") and g.get("inside") and g.get("overlap") == 0, **g)
        pg.keyboard.press("Escape")
    else:
        check(f"{name}: stroke-order link in word panel", False)
    check(f"{name}: no page errors", not errors, errors=errors[:3])
    br.close()


ROLE = """() => {
  const p = document.querySelector('#glon-root .card .prompt-en');
  const vis = s => { const e = document.querySelector(s); return !!(e && e.offsetParent && e.getBoundingClientRect().height > 0); };
  const heading = [...document.querySelectorAll('#glon-root .card .teacher')].filter(e => e.offsetParent).map(e => e.innerText.trim());
  const f = s => { const e = document.querySelector(s); if (!e) return null; const c = getComputedStyle(e); return {text: e.innerText.trim(), size: parseFloat(c.fontSize), weight: c.fontWeight}; };
  return {structured: !!(p && p.classList.contains('prompt-structured')), instruction: f('.prompt-instruction'), sentence: f('.prompt-sentence'), encouragement: f('.prompt-encouragement'), legacyHeading: heading};
}"""


def prompt_suite(p, pre=None):
    br = p.chromium.launch()
    ctx = br.new_context(**ctx_kw(p, {"viewport": {"width": 1440, "height": 900}}))
    pg = ctx.new_page()
    if pre:
        pre(pg)
    else:
        pg.goto(BASE + "/student/", wait_until="networkidle")
        pg.wait_for_timeout(2000)
    for lid, n, label in ((LESSON, 6, "recall"), (BUILD, 8, "build"), (FSI25, 5, "fsi25-example")):
        open_lesson(pg, lid)
        fr = goto_slide(pg, n)
        pg.wait_for_timeout(800)
        r = fr.evaluate(ROLE)
        pg.screenshot(path=os.path.join(WORK, "shots", f"{TARGET}-prompt-{label}.png"))
        ok = r["structured"] and r["instruction"] and (r["sentence"] or "standalone") and (not r["sentence"] or r["sentence"]["size"] > 1.6 * r["instruction"]["size"])
        check(f"prompt roles: {label}", ok, **r)
        if label == "build":
            tiles = fr.locator(".chips > .build-tile:visible")
            n0 = tiles.count()
            tiles.first.click()
            pg.wait_for_timeout(300)
            check("build tiles still respond under structured prompt", n0 > 0 and fr.locator(".chips > .build-tile:visible").count() == n0 - 1, before=n0)
        fr.click("#exit-btn")
        pg.wait_for_timeout(1500)
    br.close()


def sidecars():
    cur = json.loads(fetch(BASE + "/student/curriculum.json"))
    ids = [l["id"] for u in cur["units"] for l in u["lessons"]]
    bad = []
    for lid in ids:
        try:
            d = json.loads(fetch(BASE + f"/prompt-roles/{lid}.json"))
            if d.get("lessonId") != lid or not isinstance(d.get("cards"), list):
                bad.append(lid)
        except Exception as e:  # noqa: BLE001
            bad.append(f"{lid}:{e}")
    check("prompt-role sidecar for every curriculum lesson", not bad, lessons=len(ids), bad=bad[:5])


def fetch(url):
    req = urllib.request.Request(url)
    if os.environ.get("UX_USER"):
        import base64
        req.add_header("Authorization", "Basic " + base64.b64encode(f"{os.environ['UX_USER']}:{os.environ['UX_PASS']}".encode()).decode())
    return urllib.request.urlopen(req, context=ssl._create_unverified_context(), timeout=30).read()


# ------------------------------------------------------------ pilot only
def demo_account(p):
    name, pw = "uxcheck." + secrets.token_hex(3), secrets.token_urlsafe(14)
    br = p.chromium.launch()
    t = br.new_context(ignore_https_errors=True, extra_http_headers={"X-Glon-Teacher": "1"})
    pg = t.new_page()
    pg.goto(BASE + "/classroom/progress.html", wait_until="networkidle")
    pg.fill("input[name=username]", name)
    pg.fill("input[name=display_name]", "UX Check")
    pg.fill("input[name=password]", pw)
    pg.click("button[type=submit]")
    pg.wait_for_timeout(2000)
    br.close()
    return name, pw


def signer(user, pw):
    def pre(pg):
        pg.goto(BASE + "/student/", wait_until="networkidle")
        pg.wait_for_timeout(1500)
        if pg.locator("input[placeholder=Username]").count():
            pg.fill("input[placeholder=Username]", user)
            pg.fill("input[placeholder=Password]", pw)
            pg.locator("button", has_text="Sign in").first.click()
            pg.wait_for_timeout(6000)
            pg.wait_for_load_state("networkidle")
        for _ in range(120):
            st = pg.evaluate("window.Cloud ? Cloud.status() : ''")
            if st.startswith("Synced") or st.startswith("Cloud progress loaded"):
                break
            pg.wait_for_timeout(500)
    return pre


def persistence_suite(p, user, pw):
    """The patched player must still save and restore lessons and review through SRS9."""
    br = p.chromium.launch()
    ctx = br.new_context(**ctx_kw(p, {"viewport": {"width": 1280, "height": 900}}))
    pg = ctx.new_page()
    signer(user, pw)(pg)
    open_lesson(pg, LESSON)
    for _ in range(200):
        fr = frame(pg)
        if "Lesson complete" in fr.evaluate("document.body.innerText"):
            break
        if fr.locator("#goals-start:visible").count():
            fr.click("#goals-start")
        else:
            for t in ("Continue", "Show the text", "Show the answer", "Show the sentence"):
                loc = fr.locator("button:visible", has_text=t)
                if loc.count():
                    loc.first.click()
                    break
        pg.wait_for_timeout(300)
    fr.click("#exit-btn")
    pg.wait_for_timeout(2000)
    pg.click("#tab-review")
    pg.wait_for_timeout(1000)
    pg.click("#review-start")
    pg.wait_for_timeout(1200)
    graded = []
    for i in range(6):
        if pg.locator("#review-show:visible").count():
            pg.click("#review-show")
            pg.wait_for_timeout(500)
        r = "0" if i == 1 else "2"
        b = pg.locator(f'button[data-r="{r}"]:visible')
        if not b.count():
            break
        b.first.click()
        graded.append(r)
        pg.wait_for_timeout(800)
    pg.click("#tab-learn")
    st = ""
    for _ in range(120):
        st = pg.evaluate("Cloud.status()")
        if st.startswith("Synced"):
            break
        pg.wait_for_timeout(500)
    a = pg.evaluate("(() => { const s = window.__glonState(); const pr = s.profiles[s.current] || Object.values(s.profiles)[0]; return {hist: JSON.stringify(pr).length, due: document.querySelector('#tab-learn') ? document.body.innerText.match(/(\\d+)\\s*Cards due/)?.[1] : null, done: document.body.innerText.match(/(\\d+) of 6 completed/)?.[1]}; })()")
    check("patched player saves to the class server", st.startswith("Synced"), status=st, graded=len(graded))
    br.close()
    br = p.chromium.launch()
    ctx = br.new_context(**ctx_kw(p, {"viewport": {"width": 1280, "height": 900}}))
    pg = ctx.new_page()
    signer(user, pw)(pg)
    pg.wait_for_timeout(1500)
    b = pg.evaluate("(() => ({due: document.body.innerText.match(/(\\d+)\\s*Cards due/)?.[1], done: document.body.innerText.match(/(\\d+) of 6 completed/)?.[1]}))()")
    check("fresh browser restores lesson completion and review state", b["done"] == a["done"] == "1" and b["due"] == a["due"], first=a, fresh=b)
    br.close()


def main():
    with sync_playwright() as p:
        pre = None
        if TARGET == "pilot":
            user, pw = demo_account(p)
            pre = signer(user, pw)
        sidecars()
        prompt_suite(p, pre)
        for name, vp in VIEWPORTS:
            try:
                popup_suite(p, name, vp, pre)
            except Exception as e:  # noqa: BLE001
                check(f"{name}: popup suite ran", False, error=str(e)[:300])
        if TARGET == "pilot":
            persistence_suite(p, user, pw)
    out = os.path.join(WORK, f"ux-{TARGET}.json")
    with open(out, "w") as f:
        json.dump({"target": TARGET, "base": BASE, "results": results, "failures": failures,
                   "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, f, ensure_ascii=False, indent=1)
    print(f"{len(results) - len(failures)}/{len(results)} passed; results {out}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
