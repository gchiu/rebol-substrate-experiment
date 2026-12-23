#!/usr/bin/env python3
"""Browser check of a built Seyip preview (GL-LANG-SEYIP-02).

Serve the built preview (the player runs in preview.html, an iframe of the\nstudent page) so that it answers at
  <base>/experimental/vocabulary-01/taishanese-01/
then run, with a Python that has Playwright and Chromium:

  test_seyip_preview.py <base-url> <web-dir> [--private-audio] [--mobile]

For every card of every lesson in student/curriculum.json it opens the direct
card URL in one headless Chromium page (sequentially) and checks:
  - the card counter reads "Card N of M", with M the lesson's card count;
  - no page error and no console error;
  - a narration bar appears on exactly the cards that have a narration sidecar
    entry, and "Replay all" plays inline MP3 narration;
  - with --private-audio, the Play button of the first DLI-backed card
    plays an inline WAV clip.
With --mobile the walk runs at phone size (390 x 844) and also checks that no
card scrolls sideways. A password-protected preview: set GLON_PREVIEW_USER and
GLON_PREVIEW_PASSWORD_FILE (a file holding only the password).
Prints one summary line per lesson and SEYIP_PREVIEW_OK when everything passes.
"""
import json
import os
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HOOK = """
window.__played = [];
const _play = HTMLMediaElement.prototype.play;
HTMLMediaElement.prototype.play = function () {
  window.__played.push(String(this.currentSrc || this.src).slice(0, 22));
  return _play.call(this).catch(() => {});
};
"""
CARD = re.compile(r'^\s*(introduce|recall|build|listen|explain|character|review)\b')


def player(page):
    """The lesson player runs in an iframe (preview.html) inside the student page."""
    for _ in range(100):
        for f in page.frames:
            if "preview.html" in f.url:
                return f
        page.wait_for_timeout(100)
    return page.main_frame


def main() -> int:
    base, web = sys.argv[1].rstrip("/"), Path(sys.argv[2])
    private = "--private-audio" in sys.argv
    mobile = "--mobile" in sys.argv
    user, pfile = os.environ.get("GLON_PREVIEW_USER"), os.environ.get("GLON_PREVIEW_PASSWORD_FILE")
    auth = {"username": user, "password": Path(pfile).read_text().strip()} if user and pfile else None
    root = base + "/experimental/vocabulary-01/taishanese-01/student/"
    cur = json.loads((web / "student" / "curriculum.json").read_text(encoding="utf-8"))
    lessons = [l for u in cur["units"] for l in u["lessons"]]
    failures = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 390, "height": 844} if mobile else {"width": 1100, "height": 900},
                                  http_credentials=auth, is_mobile=mobile, has_touch=mobile)
        ctx.add_init_script(HOOK)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
        page.on("console", lambda m: errors.append("console: " + m.text) if m.type == "error" else None)
        for les in lessons:
            lid = les["id"]
            src = (web / "bundles" / (les["bundle"] + ".glon")).read_text(encoding="utf-8")
            total = sum(1 for line in src.splitlines() if CARD.match(line))
            plan = json.loads((web / "narration" / (lid + ".json")).read_text(encoding="utf-8"))
            narrated = {c["slide"] for c in plan["cards"]}
            # only Lesson 1 has DLI-backed introduce cards with a Listen button
            needs_clip = private and 'introduce' in src and re.search(r'introduce "[^"]*" "[^"]*" "[^"]*" "ts-dli-', src)
            seen_bar, played_narr, listen_ok = set(), 0, not needs_clip
            for n in range(1, total + 1):
                errors.clear()
                page.goto(f"{root}?lesson={lid}&track=normal&card={n}", wait_until="networkidle")
                fr = player(page)
                fr.wait_for_function(
                    "(n) => document.body.innerText.includes('Card ' + n + ' of')", arg=n, timeout=15000)
                text = fr.inner_text("body")
                m = re.search(r"Card (\d+) of (\d+)", text)
                if not m or int(m.group(1)) != n or int(m.group(2)) != total:
                    failures.append(f"{lid} card {n}: counter {m.group(0) if m else 'missing'} (want of {total})")
                if mobile:
                    over = fr.evaluate("document.scrollingElement.scrollWidth - window.innerWidth")
                    if over > 0:
                        failures.append(f"{lid} card {n}: scrolls sideways by {over}px at phone width")
                bar = fr.locator("[data-narration-play]")
                if bar.count():
                    seen_bar.add(n)
                    fr.evaluate("window.__played = []")
                    bar.first.click()
                    page.wait_for_timeout(400)
                    if any(s.startswith("data:audio/mpeg") for s in fr.evaluate("window.__played")):
                        played_narr += 1
                if needs_clip and not listen_ok:
                    listen = fr.get_by_role("button", name=re.compile(r"^▶ Play$"))
                    if listen.count():
                        fr.evaluate("window.__played = []")
                        listen.first.click()
                        page.wait_for_timeout(300)
                        listen_ok = any(s.startswith("data:audio/wav")
                                        for s in fr.evaluate("window.__played"))
                for e in errors:
                    failures.append(f"{lid} card {n}: {e}")
            if seen_bar != narrated:
                failures.append(f"{lid}: narration bars on {sorted(seen_bar)}, sidecar {sorted(narrated)}")
            if played_narr != len(narrated):
                failures.append(f"{lid}: narration played on {played_narr} of {len(narrated)} cards")
            if not listen_ok:
                failures.append(f"{lid}: no inline WAV played from a Listen button")
            print(f"{lid}: {total} cards, narration on {sorted(seen_bar)}, "
                  f"narration played {played_narr}/{len(narrated)}"
                  + (f", DLI clip played {listen_ok}" if needs_clip else ""))
        ctx.close()
        browser.close()
    for f in failures:
        print("FAIL", f)
    print("SEYIP_PREVIEW_OK" if not failures else f"SEYIP_PREVIEW_FAILED ({len(failures)})")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
