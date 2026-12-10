#!/usr/bin/env python3
"""SRS9: 70-lesson curriculum integration and narration-preference persistence.

    curriculum_prefs.py WORK USER

curriculum: every lesson in /student/curriculum.json must have a lesson circle in
            its main unit on the signed-in home page, and its bundle must be served
            (200); the circle count must equal the curriculum's lesson count.
            The first and last lesson of each main unit must open in the player.
preferences: in a lesson, turn English narration off, target-language narration
            off and mute on; after a reload, and after signing out and in again,
            the three settings must be unchanged.  A fresh browser for the same
            account is recorded (informational): these preferences are stored on
            the device, not in cloud progress.
Prints RESULT curriculum/preferences PASS or FAIL; exit 0 only if both pass.
"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import gl, browser as B
from playwright.sync_api import sync_playwright

work, user = sys.argv[1], sys.argv[2]
pw = gl.accounts(work)[user]
ok = {"curriculum": True, "preferences": True}

def check(part, cond, what):
    print(("ok   " if cond else "FAIL ") + what, flush=True)
    ok[part] = ok[part] and cond

st, b, _, _ = gl.req("GET", "/student/curriculum.json")
cur = gl.js(b)
lessons = [(u.get("mainUnitId"), l["id"], l.get("bundle") or l["id"]) for u in cur["units"] for l in u.get("lessons") or []]
check("curriculum", st == 200 and len(lessons) > 0, f"curriculum.json {st}: {len(lessons)} lessons in {len(cur['units'])} chapters")

def open_lesson(pg, lid):
    pg.goto(B.APP, wait_until="networkidle"); pg.wait_for_timeout(1500)
    sel = f'button.circle[data-lesson-id="{lid}"]'
    units = pg.locator(".unit-item")
    for i in range(units.count()):
        if pg.locator(sel).count():
            break
        units.nth(i).evaluate("e=>e.click()"); pg.wait_for_timeout(600)
    pg.evaluate("[...document.querySelectorAll('.chapter-lessons.hidden')].forEach(x=>x.classList.remove('hidden'))")
    pg.locator(sel).first.evaluate("e=>e.click()")
    for _ in range(60):
        fr = pg.frame(name="lesson-frame")
        if fr and fr.locator("#settings-btn").count() and fr.evaluate("document.readyState") == "complete":
            fr.wait_for_timeout(3000)      # the player applies stored settings during start-up
            return fr
        pg.wait_for_timeout(500)
    return None


def set_prefs(fr, wanted):
    """Change settings as a learner does: open the settings panel, click the visible switches, press Done."""
    fr.locator("#settings-btn").click()
    fr.locator("#settings").wait_for(state="visible")
    for tid, on in wanted.items():
        box = fr.locator("#" + tid)
        if box.is_checked() != on:
            box.click()
    fr.locator("#settings-done").click()

def prefs(fr):
    return fr.evaluate("""() => ({en: document.getElementById('narrate-instruction-toggle').checked,
        target: document.getElementById('narrate-target-toggle').checked, mute: document.getElementById('mute-toggle').checked})""")

with sync_playwright() as p:
    br, ctx = B.context(p, "desktop")
    pg = ctx.new_page()
    B.sign_in(pg, user, pw)
    seen = set()
    units = pg.locator(".unit-item")
    for i in range(units.count()):
        units.nth(i).evaluate("e=>e.click()"); pg.wait_for_timeout(800)
        seen |= set(pg.evaluate("[...document.querySelectorAll('button.circle[data-lesson-id]')].map(e=>e.dataset.lessonId)"))
    want = {l for _, l, _ in lessons}
    check("curriculum", seen == want, f"lesson circles across {units.count()} main units: {len(seen)} (missing {sorted(want - seen)[:5]}, extra {sorted(seen - want)[:5]})")
    bad = []
    for _, lid, bundle in lessons:
        st, _, _, _ = gl.req("GET", f"/bundles/{bundle}.glon")
        if st != 200:
            bad.append((lid, st))
    check("curriculum", not bad, f"bundles served for {len(lessons) - len(bad)} of {len(lessons)} lessons {bad[:5]}")
    by_main = {}
    for m, lid, _ in lessons:
        by_main.setdefault(m, []).append(lid)
    for m, ids in by_main.items():
        for lid in (ids[0], ids[-1]):
            fr = open_lesson(pg, lid)
            check("curriculum", fr is not None, f"{m} {lid} opens in the player")

    fr = open_lesson(pg, lessons[-1][1])
    before = prefs(fr)
    print("defaults", before)
    set_prefs(fr, {"narrate-instruction-toggle": False, "narrate-target-toggle": False, "mute-toggle": True})
    target = {"en": False, "target": False, "mute": True}
    check("preferences", prefs(fr) == target, f"settings changed in the lesson: {prefs(fr)}")
    pg.reload(wait_until="networkidle")
    fr = open_lesson(pg, lessons[-1][1])
    check("preferences", fr is not None and prefs(fr) == target, f"after reload: {prefs(fr) if fr else None}")
    B.sign_out(pg); B.sign_in(pg, user, pw)
    fr = open_lesson(pg, lessons[0][1])
    check("preferences", fr is not None and prefs(fr) == target, f"after sign-out and sign-in, other lesson: {prefs(fr) if fr else None}")
    br.close()

    br, ctx = B.context(p, "phone")
    pg = ctx.new_page()
    B.sign_in(pg, user, pw)
    fr = open_lesson(pg, lessons[-1][1])
    print(f"info fresh browser, same account: {prefs(fr) if fr else None} (device-local preferences; not carried by cloud progress)")
    br.close()

for part in ok:
    print(f"RESULT {part}: {'PASS' if ok[part] else 'FAIL'}")
sys.exit(0 if all(ok.values()) else 1)
