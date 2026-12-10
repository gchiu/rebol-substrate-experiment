#!/usr/bin/env python3
"""Independent check of GL-LANGUAGES-PLAYER-UX-CORRECTIONS-02 (player-ux-02).

Usage: ux02_check.py preview|pilot     (same environment as ux_check.py:
UX_BASE, UX_USER/UX_PASS, UX_WORK; pilot also needs UX_TEACHER_HEADER=1 or
teacher credentials, as in ux_check.py)

Checks, in a real browser:
  1. the seven situational cards render the situation in a panel, with the
     instruction "Respond in Cantonese" and no large sentence;
  2. build cards show no encouragement; the FSI 25 example keeps its source
     encouragement;
  3. the word panel at 720x450 opens fast when the visible word is clicked by
     mouse coordinates (timed in the page, not by Playwright actionability);
  4. the character explorer at 720x450 shows the stroke stage and controls
     inside the viewport, clear of the navigation, and Next stroke advances;
  5. the same character-explorer check on a phone and at 1440x900.
Writes ux02-<target>.json and screenshots to UX_WORK.
"""
import json
import os
import re
import sys
import time

from playwright.sync_api import sync_playwright

import ux_check as u

SITUATIONAL = [("fsi-01-day-01", 10), ("fsi-01-day-01", 19), ("fsi-01-day-01", 20), ("fsi-01-day-02", 24),
               ("fsi-01-day-05", 10), ("fsi-03-day-05", 19), ("fsi-03-day-05", 20)]
TARGET = u.TARGET

SIT = """() => {
  const f = s => { const e = document.querySelector('#glon-root .card ' + s); if (!e || !e.offsetParent) return null;
    const c = getComputedStyle(e); return {text: e.innerText.trim(), size: parseFloat(c.fontSize), weight: c.fontWeight, bg: c.backgroundColor}; };
  return {instruction: f('.prompt-instruction'), situation: f('.prompt-situation'), sentence: f('.prompt-sentence'),
          encouragement: f('.prompt-encouragement')};
}"""

STROKE = """() => {
  const w = document.querySelector('.word-pop');
  const t = (w ? w.innerText : '');
  const m = t.match(/Stroke (\\d+)\\s*\\/\\s*(\\d+)/i) || t.match(/(\\d+)\\s*\\/\\s*(\\d+)/);
  const stage = w && w.querySelector('svg, canvas');
  const sr = stage ? stage.getBoundingClientRect() : null;
  const btn = [...(w ? w.querySelectorAll('button') : [])].find(b => /next stroke/i.test(b.innerText));
  const br = btn ? btn.getBoundingClientRect() : null;
  return {text: m ? m[0] : null, stage: sr ? {w: Math.round(sr.width), h: Math.round(sr.height), top: Math.round(sr.top), bottom: Math.round(sr.bottom)} : null,
          nextBtn: br ? {top: Math.round(br.top), bottom: Math.round(br.bottom), visible: br.bottom <= innerHeight && br.top >= 0} : null};
}"""


def start(p, vp, pre):
    br = p.chromium.launch()
    pg = br.new_context(**u.ctx_kw(p, vp)).new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)[:200]))
    if pre:
        pre(pg)
    else:
        pg.goto(u.BASE + "/student/", wait_until="networkidle")
        pg.wait_for_timeout(2000)
    return br, pg, errors


def situational(p, pre):
    br, pg, errors = start(p, {"viewport": {"width": 1440, "height": 900}}, pre)
    for lid, n in SITUATIONAL:
        u.open_lesson(pg, lid)
        fr = u.goto_slide(pg, n)
        pg.wait_for_timeout(800)
        r = fr.evaluate(SIT)
        pg.screenshot(path=os.path.join(u.WORK, "shots", f"{TARGET}-situational-{lid}-{n}.png"))
        ok = (r["instruction"] and r["instruction"]["text"] == "Respond in Cantonese" and r["situation"]
              and r["sentence"] is None and r["situation"]["size"] < 30)
        u.check(f"situational {lid} slide {n}: situation panel, no large sentence", ok, **r)
        fr.click("#exit-btn")
        pg.wait_for_timeout(1500)
    for lid, n, want in (("fsi-01-day-04", 8, False), ("fsi-01-day-04", 12, False), ("fsi-original-25-day-01", 5, True)):
        u.open_lesson(pg, lid)
        fr = u.goto_slide(pg, n)
        pg.wait_for_timeout(800)
        r = fr.evaluate(SIT)
        u.check(f"encouragement {lid} slide {n}: {'kept' if want else 'absent'}", bool(r["encouragement"]) == want, **r)
        fr.click("#exit-btn")
        pg.wait_for_timeout(1500)
    u.check("situational/encouragement pages: no page errors", not errors, errors=errors[:3])
    br.close()


def timed_word_click(fr, pg):
    """Click the visible word at its coordinates and time the panel in the page."""
    loc = fr.locator("#glon-root .card").locator("text=你好").first
    loc.scroll_into_view_if_needed()
    box = loc.bounding_box()
    fr.evaluate("""() => { window.__t0 = 0; window.__t1 = 0;
      document.addEventListener('pointerdown', () => { window.__t0 = performance.now(); }, {capture: true, once: true});
      const mo = new MutationObserver(() => { const w = document.querySelector('.word-pop');
        if (w && !w.hidden && getComputedStyle(w).display !== 'none' && w.getBoundingClientRect().height > 0 && !window.__t1) window.__t1 = performance.now(); });
      mo.observe(document.body, {subtree: true, childList: true, attributes: true}); }""")
    cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    # A real pointer arrives over the word before it clicks.  An instant
    # teleport-click as the first action after the reveal is an automation
    # artefact: no click event is dispatched (see README).
    pg.mouse.move(cx - 150, cy + 60)
    pg.wait_for_timeout(200)
    pg.mouse.move(cx, cy, steps=10)
    pg.wait_for_timeout(150)
    wall = time.time()
    pg.mouse.down()
    pg.mouse.up()
    for _ in range(40):
        pg.wait_for_timeout(100)
        t = fr.evaluate("({t0: window.__t0, t1: window.__t1})")
        if t["t1"]:
            break
    return {"inPageMs": round(t["t1"] - t["t0"], 1) if t["t1"] and t["t0"] else None,
            "wallMs": int((time.time() - wall) * 1000),
            "openedOnHover": bool(t["t1"]) and not t["t0"]}


def character(p, pre, name, vp):
    br, pg, errors = start(p, vp, pre)
    u.open_lesson(pg, u.LESSON)
    fr = u.goto_slide(pg, 6)
    fr.locator("button:visible", has_text="Show the answer").first.click()
    pg.wait_for_timeout(1000)
    t = timed_word_click(fr, pg)
    pg.wait_for_timeout(400)
    g = fr.evaluate(u.GEOM)
    u.check(f"{name}: word panel opens within 300 ms of hover-and-click (in page)", t["openedOnHover"] or (t["inPageMs"] is not None and t["inPageMs"] <= 300), **t)
    u.check(f"{name}: word panel inside viewport and clear of navigation", u.popup_ok(g), **g)
    st = fr.locator(".word-pop button:visible", has_text="Stroke order")
    if not st.count():
        u.check(f"{name}: stroke-order link present", False)
        br.close()
        return
    st.first.click()
    pg.wait_for_timeout(3000)
    g = fr.evaluate(u.GEOM)
    s1 = fr.evaluate(STROKE)
    pg.screenshot(path=os.path.join(u.WORK, "shots", f"{TARGET}-{name}-character.png"))
    u.check(f"{name}: character explorer inside viewport, clear of navigation", g.get("char") and g.get("shown") and g.get("inside") and g.get("overlap") == 0, **g)
    u.check(f"{name}: stroke stage visible inside the panel", bool(s1["stage"]) and s1["stage"]["h"] >= 80 and s1["stage"]["bottom"] <= g.get("vh", 0), **s1)
    nb = fr.locator(".word-pop button", has_text="Next stroke").first
    before = s1["text"]
    if nb.count():
        nb.scroll_into_view_if_needed()
        b = nb.bounding_box()
        pg.mouse.click(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2)
        pg.wait_for_timeout(1500)
    s2 = fr.evaluate(STROKE)

    def num(s):
        m = re.match(r".*?(\d+)\s*/\s*(\d+)", s or "")
        return int(m.group(1)) if m else None
    u.check(f"{name}: Next stroke advances", nb.count() > 0 and num(s2["text"]) is not None and num(before) is not None and num(s2["text"]) > num(before), before=before, after=s2["text"])
    pg.screenshot(path=os.path.join(u.WORK, "shots", f"{TARGET}-{name}-next-stroke.png"))
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(500)
    u.check(f"{name}: Escape closes the explorer", not fr.evaluate(u.GEOM).get("shown"))
    u.check(f"{name}: no page errors", not errors, errors=errors[:3])
    br.close()


def main():
    with sync_playwright() as p:
        pre = None
        if TARGET == "pilot":
            user, pw = u.demo_account(p)
            pre = u.signer(user, pw)
        situational(p, pre)
        for name, vp in (("720x450", {"viewport": {"width": 720, "height": 450}}),
                         ("1440x900", {"viewport": {"width": 1440, "height": 900}}),
                         ("iphone13", "iPhone 13")):
            try:
                character(p, pre, name, vp)
            except Exception as e:  # noqa: BLE001
                u.check(f"{name}: character suite ran", False, error=str(e)[:300])
    out = os.path.join(u.WORK, f"ux02-{TARGET}.json")
    with open(out, "w") as f:
        json.dump({"target": TARGET, "base": u.BASE, "results": u.results, "failures": u.failures,
                   "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, f, ensure_ascii=False, indent=1)
    print(f"{len(u.results) - len(u.failures)}/{len(u.results)} passed; results {out}")
    sys.exit(1 if u.failures else 0)


if __name__ == "__main__":
    main()
