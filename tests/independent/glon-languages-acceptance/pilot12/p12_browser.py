#!/usr/bin/env python3
"""Independent Pilot-12 browser checks (Claude), Chromium via Playwright.

usage: p12_browser.py LOCAL_STACK_DIR OUT_DIR
LOCAL_STACK_DIR holds edge.port (a local tunnel to the stack's edge), backend.port
(unused here) and stack.priv (teacher basic-auth credential). Accounts are created
through the teacher API with p12lib; prefix p12w.
"""
import json
import pathlib
import re
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import p12lib as L  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

S = L.Stack(sys.argv[1]); OUT = pathlib.Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
BASE = S.origin; EN, ZH = L.EN, L.ZH
R = {"pass": 0, "fail": 0, "finding": 0}
STAMP = time.strftime("%H%M%S")


def check(label, cond, detail=""):
    R["pass" if cond else "fail"] += 1
    print(("PASS: " if cond else "FAIL: ") + label + ("" if cond else " " + str(detail)[:300]), flush=True)


def finding(m):
    R["finding"] += 1
    print("FINDING:", m, flush=True)


def mk(u, pw, cls=None):
    st, j = S.create_student(u, u, pw, class_id=cls)
    assert st in (200, 201), (u, st, j)


def class_id(course):
    return [c["id"] for c in S.classes()["classes"] if c["course_id"] == course and c.get("status") == "active"][0]


def wait_cloud(p):
    p.wait_for_function("() => window.Cloud && window.Cloud.access", timeout=20000)


def login(p, path, u, pw, signed=True):
    p.goto(BASE + path, wait_until="load"); wait_cloud(p)
    if p.evaluate("() => Cloud.access().signedIn"):
        return
    p.locator('#cloud-slot input[autocomplete="username"]').fill(u)
    p.locator('#cloud-slot input[type="password"]').fill(pw)
    try:
        with p.expect_navigation(wait_until="load", timeout=8000):
            p.locator("#cloud-slot form button").first.click()
    except Exception:
        pass
    if not signed:
        p.wait_for_timeout(3000); return
    p.wait_for_function("() => window.Cloud && Cloud.access && (Cloud.access().signedIn === true || Cloud.access().mustChangePassword === true)", timeout=20000)
    if signed:
        p.wait_for_function("() => window.Cloud && Cloud.access && Cloud.access().signedIn === true", timeout=20000)
    p.wait_for_timeout(1200)


def main_text(p):
    return p.locator("#main-panel").inner_text() if p.locator("#main-panel").count() else p.locator("body").inner_text()


def shot(p, name):
    p.screenshot(path=str(OUT / (name + ".png")), full_page=True)


def server_sync(p, course):
    return p.evaluate("""async (c) => { const s = await fetch('/api/session', {credentials: 'same-origin', cache: 'no-store'}).then(r => r.json());
        const r = await fetch('/api/sync?after=&course=' + encodeURIComponent(c), {headers: {'X-CSRF-Token': s.csrf || ''}, credentials: 'same-origin', cache: 'no-store'});
        return {status: r.status, text: await r.text()}; }""", course)


DEF, ZHC = class_id(EN), class_id(ZH)
with sync_playwright() as pw_:
    br = pw_.chromium.launch()

    # ---------------- A: forced-change wording (English edition)
    u = "p12wa" + STAMP; mk(u, "p12-start-pass-1", DEF)
    st, _ = S.reset(u, "p12-temp-pass-1"); assert st == 200
    ctx = br.new_context(ignore_https_errors=True); p = ctx.new_page()
    login(p, "/student/", u, "p12-temp-pass-1", signed=False)
    t = main_text(p)
    check("A forced change: main panel says 'Change temporary password'", "Change temporary password" in t, t[:300])
    check("A forced change: main panel says the student is signed in", re.search(r"(?i)you are signed in", t) is not None, t[:300])
    check("A forced change: no 'Sign in to study' (N5 fixed)", "Sign in to study" not in t, t[:300])
    check("A forced change: lessons hidden", p.locator("#unit-list").count() == 0 or p.locator("#unit-list").inner_text().strip() == "")
    shot(p, "a-forced-change")
    ctx.close()

    # ---------------- B: supplementary navigation and single sign-in
    s1 = "p12ws" + STAMP; mk(s1, "p12-supp-pass-1", DEF)
    st, _ = S.supp("grant", s1, ZH); assert st in (200, 201)
    ctx = br.new_context(ignore_https_errors=True); p = ctx.new_page()
    reqs = []; p.on("request", lambda r: reqs.append(r.url))
    failed = []; p.on("requestfailed", lambda r: failed.append(r.url))
    login(p, "/student/", s1, "p12-supp-pass-1")
    cu = p.locator("#cloud-slot").inner_text()
    check("B English page lists both authorised courses", "Authorised courses: 2" in cu or ("Primary class" in cu and "Supplementary" in cu), cu[:300])
    link = p.locator('#cloud-slot a[href*="/courses/mandarin/"]')
    check("B link to the Mandarin edition shown", link.count() >= 1, cu[:300])
    check("B no course/language selector on the English page", p.locator("#cloud-slot select").count() == 0)
    shot(p, "b-english-two-courses")
    link.first.click(); p.wait_for_load_state("load"); wait_cloud(p); p.wait_for_timeout(1500)
    check("B Mandarin edition opens signed in without a second login", p.evaluate("() => Cloud.access().signedIn") is True
          and p.locator('#cloud-slot input[type="password"]').count() == 0)
    zt = p.locator("body").inner_text()
    check("B Mandarin edition UI is Simplified Chinese", "退出登录" in zt or "已登录" in zt, zt[:200])
    shot(p, "b-mandarin-home")

    # ---------------- C: narration, Cantonese-only replay, answer concealment
    p.locator('[data-lesson-id="mandarin-01-day-01"]').first.click(); p.wait_for_timeout(1500)
    fr = [f for f in p.frames if "/courses/mandarin/preview.html" in f.url and "mandarin-01-day-01" in f.url]
    check("C Mandarin lesson 1 opens in the lesson frame", len(fr) == 1, [f.url for f in p.frames])
    f = fr[0]
    f.locator("#goals-screen").wait_for(timeout=15000)
    n0 = len([x for x in reqs if "/courses/mandarin/audio/nar-zh-" in x])
    f.locator("#goals-start").click(); p.wait_for_timeout(2500)
    bar = f.locator("#glon-root .narration-bar").inner_text() if f.locator("#glon-root .narration-bar").count() else ""
    check("C card 1 shows the Simplified narration bar", "重听全部" in bar, bar)
    n1 = len([x for x in reqs if "/courses/mandarin/audio/nar-zh-" in x])
    check("C card 1 plays Mandarin narration (nar-zh request)", n1 > n0, (n0, n1))

    def info():
        return f.evaluate("""() => { const r = document.querySelector('#glon-root'); const q = s => (r.querySelector(s)||{}).textContent||'';
            return {progress: q('.progress').trim(), target: q('.target').trim(), text: r.innerText,
                    ev: [...r.querySelectorAll('button')].map(b => b.getAttribute('data-glon-event')),
                    tgt: !!r.querySelector('[data-narration-target]')}; }""")

    def advance():
        i = info()
        if "next" in i["ev"]:
            f.evaluate("() => document.querySelector('#glon-root [data-glon-event=\"next\"]').click()")
        elif "reveal" in i["ev"]:
            f.evaluate("() => document.querySelector('#glon-root [data-glon-event=\"reveal\"]').click()"); p.wait_for_timeout(150)
            f.evaluate("() => document.querySelector('#glon-root [data-glon-event=\"next\"]').click()")
        else:
            f.evaluate("() => { const b = [...document.querySelectorAll('#glon-root button')].find(x => /继续/.test(x.textContent)); if (b) b.click(); }")
        p.wait_for_timeout(700)

    advance()
    i = info()
    check("C card 2 is 你好 with a Cantonese-only replay control", i["target"] == "你好" and i["tgt"], i)
    nz = len([x for x in reqs if "/courses/mandarin/audio/nar-zh-" in x]); before = len(reqs)
    f.evaluate("""() => { window.__plays = []; const orig = HTMLMediaElement.prototype.play;
        HTMLMediaElement.prototype.play = function () { window.__plays.push(this.currentSrc || this.src); return orig.apply(this, arguments); }; }""")
    f.locator("#glon-root [data-narration-target]").click(); p.wait_for_timeout(1500)
    plays = f.evaluate("() => window.__plays")
    print("INFO Cantonese-only replay play() calls:", plays)
    check("C Cantonese-only replay calls play() only on Cantonese audio", plays and all("nar-zh-" not in x for x in plays), plays)
    new = reqs[before:]
    check("C Cantonese-only replay requests no Mandarin narration", len([x for x in reqs if "/courses/mandarin/audio/nar-zh-" in x]) == nz, new)
    # concealment: walk to the first recall card (has a reveal control) and check the answer is not shown/played before reveal
    seen_recall = False
    for _ in range(12):
        advance(); i = info()
        if "reveal" in i["ev"] and not seen_recall:
            seen_recall = True
            before = len(reqs); p.wait_for_timeout(2500)
            target_audio = [x for x in reqs[before:] if "nar-zh-" not in x and re.search(r"\.(wav|mp3)$", x)]
            check("C recall card %s: Cantonese answer not visible before reveal" % i["progress"], i["target"] == "" or "答案" not in i["text"], i)
            check("C recall card %s: no Cantonese answer audio before reveal" % i["progress"], target_audio == [], target_audio)
            shot(p, "c-recall-before-reveal")
            break
    check("C a recall card was reached", seen_recall)

    # ---------------- D: offline audio replay from the service-worker cache
    p.wait_for_timeout(1500)
    ctx.set_offline(True)
    fails0 = len(failed)
    try:
        f.evaluate("() => document.querySelector('#glon-root [data-glon-event=\"reveal\"]') && document.querySelector('#glon-root [data-glon-event=\"reveal\"]').click()")
        p.wait_for_timeout(1500)
        played = f.evaluate("""() => { const a = window.currentAudio || [...document.querySelectorAll('audio')].pop(); return a ? {src: a.currentSrc || a.src, err: a.error && a.error.code, rs: a.readyState} : null; }""")
    finally:
        ctx.set_offline(False)
    audio_fail = [x for x in failed[fails0:] if re.search(r"\.(wav|mp3)", x)]
    check("D offline: revealed answer audio did not fail to load", audio_fail == [] and (played is None or not played.get("err")), (audio_fail, played))
    p.wait_for_timeout(1500)

    # ---------------- E: separate server progress per course
    p.evaluate("() => Cloud.syncNow && Cloud.syncNow()"); p.wait_for_timeout(2500)
    zs = server_sync(p, ZH); es = server_sync(p, EN)
    check("E Mandarin study saved to the Mandarin course", zs["status"] == 200 and "mandarin-01-day-01" in zs["text"], zs["status"])
    check("E English course has no Mandarin lesson", es["status"] == 200 and "mandarin-01-day-01" not in es["text"], es["status"])

    # ---------------- F: revoke while open, then regrant
    gid = [g for g in S.students()[1]["students"] if g["username"].lower() == s1.lower()][0].get("supplementary", [{}])
    st, _ = S.supp("revoke", s1, ZH)
    check("F teacher revokes Mandarin", st == 200, st)
    p.goto(BASE + "/courses/mandarin/student/", wait_until="load"); wait_cloud(p); p.wait_for_timeout(2000)
    a = p.evaluate("() => Cloud.access()")
    t = p.locator("body").inner_text()
    check("F revoked: Mandarin page locked", a.get("locked") or a.get("signedIn") is False or "无权" in t or "未授权" in t or "没有" in t, (a, t[:200]))
    check("F revoked: server refuses Mandarin read", server_sync(p, ZH)["status"] in (401, 403))
    local = p.evaluate("""() => { const pr = window.Learner && Learner.getActive && Learner.getActive(); const c = pr && (pr.courses||[]).find(x => x.courseId === 'yue-for-mandarin-01');
        return !!(c && c.lessonProgress && c.lessonProgress['mandarin-01-day-01']); }""")
    check("F revoked: local Mandarin progress kept on the device", local is True, local)
    shot(p, "f-revoked")
    st, _ = S.supp("grant", s1, ZH)
    p.goto(BASE + "/courses/mandarin/student/", wait_until="load"); wait_cloud(p); p.wait_for_timeout(2500)
    check("F regrant: Mandarin page unlocked and server progress back", p.evaluate("() => Cloud.access().signedIn") is True and "mandarin-01-day-01" in server_sync(p, ZH)["text"])

    # ---------------- I: sign out on one edition clears the other
    p.locator("#cloud-slot button", has_text=re.compile("退出登录|Sign out")).first.click()
    p.wait_for_function("() => window.Cloud && Cloud.access && Cloud.access().signedIn === false", timeout=15000)
    p.goto(BASE + "/student/", wait_until="load"); wait_cloud(p); p.wait_for_timeout(1500)
    check("I signed out on Mandarin -> English page signed out too", p.evaluate("() => Cloud.access().signedIn") is False)
    check("I signed out: English page shows no lessons/progress", p.locator("#unit-list").count() == 0 or p.locator("#unit-list").inner_text().strip() == "")
    ctx.close()

    # ---------------- G: Mandarin-primary student on the English URL
    g = "p12wg" + STAMP; mk(g, "p12-zh-pass-1", ZHC)
    ctx = br.new_context(ignore_https_errors=True); p = ctx.new_page()
    login(p, "/student/", g, "p12-zh-pass-1", signed=False)
    t = main_text(p) + p.locator("#cloud-slot").inner_text()
    check("G Mandarin-primary student on /student/ sees the edition lock with its path", "/courses/mandarin/" in t, t[:300])
    check("G no course selector offered", p.locator("select").count() == 0 or "course" not in (p.locator("select").first.get_attribute("id") or ""))
    check("G English lessons not shown", p.locator("#unit-list").count() == 0 or p.locator("#unit-list").inner_text().strip() == "")
    shot(p, "g-edition-lock")
    ctx.close()

    # ---------------- H: unassigned student
    h = "p12wh" + STAMP; mk(h, "p12-un-pass-1", DEF)
    S.enrol(h, "end")
    ctx = br.new_context(ignore_https_errors=True); p = ctx.new_page()
    login(p, "/student/", h, "p12-un-pass-1", signed=False)
    t = main_text(p) + p.locator("#cloud-slot").inner_text()
    check("H unassigned student sees 'No class assigned'", "No class assigned" in t, t[:300])
    shot(p, "h-unassigned")
    ctx.close()
    br.close()

for u in ["p12wa", "p12ws", "p12wg", "p12wh"]:
    S.manage(u + STAMP, "disable")
print("RESULT pass=%(pass)d fail=%(fail)d findings=%(finding)d" % R)
print("P12_BROWSER " + ("PASS" if R["fail"] == 0 else "FAIL"))
sys.exit(1 if R["fail"] else 0)
