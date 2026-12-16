#!/usr/bin/env python3
"""Regenerate the Glon Languages student-tutorial screenshots and walkthrough video.

Runs real browsers (Playwright Chromium) against a running classroom player and
writes PNG screenshots plus a silent walkthrough recording with a caption
timeline.  Nothing here changes the player; it only clicks through it as a
student would, using a disposable demonstration account that this script asks
the teacher route to create.

Configuration (environment):
  TUT_BASE            Classroom site origin. Default https://127.0.0.1:9455 (a
                      local copy started by tools/serve-local.sh).
  TUT_TEACHER_HEADER  "1": send X-Glon-Teacher directly.  Only for a local copy
                      with no Caddy in front; never use against a real site.
  TUT_TEACHER_USER / TUT_TEACHER_PASS
                      Teacher basic-auth login for a real classroom site.
  TUT_PREVIEW_BASE    Optional curriculum-preview origin for the preview shot.
  TUT_PREVIEW_USER / TUT_PREVIEW_PASS
                      Optional basic auth for the preview.
  TUT_OUT             Screenshot folder.  Default ../site/student/tutorial/img.
  TUT_WORK            Scratch folder for the raw recording, caption timeline and
                      the demo password (kept out of Git).  Required.
  TUT_SITE_USER / TUT_SITE_PASS
                      Optional shared site basic auth in front of the student
                      pages (a staging candidate).  The teacher login, when
                      given, is used instead for the teacher dashboard.
  TUT_VERIFY_TLS      "1" to require trusted certificates.
  TUT_SKIP_VIDEO      "1" to capture screenshots only.
  TUT_ONLY_VIDEO      "1" to re-record only the video (with a new demo account).

The demo account name is printed; its password stays in TUT_WORK.
"""
import json
import os
import re
import secrets
import sys
import time

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.environ.get("TUT_BASE", "https://127.0.0.1:9455").rstrip("/")
OUT = os.environ.get("TUT_OUT", os.path.join(HERE, "..", "site", "student", "tutorial", "img"))
WORK = os.environ.get("TUT_WORK")
VERIFY = os.environ.get("TUT_VERIFY_TLS") == "1"
DESKTOP = {"viewport": {"width": 1280, "height": 900}}
LESSON = "fsi-01-day-01"        # Hello and goodbye
BUILD_LESSON = "fsi-01-day-04"  # Who am I? (sentence-building cards)
NARRATED = "narration-pilot-01"

if not WORK:
    sys.exit("TUT_WORK must name a scratch folder outside Git")
os.makedirs(OUT, exist_ok=True)
os.makedirs(WORK, exist_ok=True)
shots = []


def shot(pg, name, **kw):
    pg.wait_for_timeout(400)
    pg.screenshot(path=os.path.join(OUT, name + ".png"), **kw)
    shots.append(name)
    print("shot", name, flush=True)


def ctx_kw(device=None, **extra):
    kw = dict(ignore_https_errors=not VERIFY, **(device or DESKTOP))
    if os.environ.get("TUT_SITE_USER"):
        kw["http_credentials"] = {"username": os.environ["TUT_SITE_USER"], "password": os.environ.get("TUT_SITE_PASS", "")}
    kw.update(extra)
    return kw


def frame(pg):
    for _ in range(60):
        fr = pg.frame(name="lesson-frame")
        if fr:
            try:
                fr.evaluate("document.body.innerText")
                return fr
            except Exception:  # noqa: BLE001 - navigating
                pass
        pg.wait_for_timeout(250)
    raise RuntimeError("lesson frame did not load")


def ftext(pg):
    return frame(pg).evaluate("document.body.innerText")


def click_text(fr, text):
    loc = fr.locator("button:visible", has_text=text)
    if loc.count():
        loc.first.click()
        return True
    return False


def slide_no(pg):
    m = re.search(r"Slide (\d+) of", ftext(pg))
    return int(m.group(1)) if m else 0


def goto_slide(pg, n, max_steps=120):
    """Advance as a student would (Start, reveal, Continue) until slide n shows, unrevealed."""
    for _ in range(max_steps):
        fr = frame(pg)
        if slide_no(pg) == n:
            return fr
        if fr.locator("#goals-start:visible").count():
            fr.click("#goals-start")
        elif not click_text(fr, "Continue"):
            for t in ("Show the text", "Show the answer", "Show the sentence", "Show the meaning", "I said it"):
                if click_text(fr, t):
                    break
        pg.wait_for_timeout(450)
    raise RuntimeError(f"slide {n} not reached")


def open_lesson(pg, lid):
    pg.evaluate("[...document.querySelectorAll('.chapter-lessons.hidden')].forEach(x=>x.classList.remove('hidden'))")
    c = pg.locator(f'button.circle[data-lesson-id="{lid}"]')
    if not c.count():
        raise RuntimeError("lesson circle missing: " + lid)
    c.first.evaluate("e=>e.click()")
    pg.wait_for_timeout(2500)
    # A slow server can leave the lesson on "Loading…"; never capture that.
    for _ in range(60):
        try:
            if "Loading" not in frame(pg).evaluate("document.body.innerText"):
                break
        except Exception:  # noqa: BLE001 - frame navigating
            pass
        pg.wait_for_timeout(500)
    return frame(pg)


def close_lesson(pg):
    for _ in range(3):
        if not pg.locator("#lesson-frame").is_visible():
            return
        try:
            frame(pg).click("#exit-btn", timeout=2000)
        except Exception:  # noqa: BLE001
            pass
        pg.wait_for_timeout(1500)


def finish_lesson(pg):
    for _ in range(200):
        fr = frame(pg)
        if "Lesson complete" in ftext(pg):
            return fr
        tiles = fr.locator(".chips > .build-tile:visible")
        if tiles.count():
            tiles.first.click()
            pg.wait_for_timeout(200)
            continue
        if fr.locator("#goals-start:visible").count():
            fr.click("#goals-start")
        elif not click_text(fr, "Continue"):
            for t in ("Show the text", "Show the answer", "Show the sentence", "Show the meaning", "I said it"):
                if click_text(fr, t):
                    break
        pg.wait_for_timeout(350)
    raise RuntimeError("lesson did not complete")


def wait_cloud(pg, want=("Synced.", "Cloud progress loaded."), timeout=90):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            st = pg.evaluate("window.Cloud ? Cloud.status() : ''")
            if any(st.startswith(w) for w in want):
                return st
        except Exception:  # noqa: BLE001
            pass
        pg.wait_for_timeout(500)
    return pg.evaluate("window.Cloud ? Cloud.status() : ''")


def create_demo(p, record="demo-account.json"):
    name = "demo." + secrets.token_hex(3)
    pw = secrets.token_urlsafe(14)
    extra = {}
    if os.environ.get("TUT_TEACHER_HEADER") == "1":
        extra["extra_http_headers"] = {"X-Glon-Teacher": "1"}
    elif os.environ.get("TUT_TEACHER_USER"):
        extra["http_credentials"] = {"username": os.environ["TUT_TEACHER_USER"], "password": os.environ["TUT_TEACHER_PASS"]}
    else:
        sys.exit("set TUT_TEACHER_HEADER=1 (local copy) or TUT_TEACHER_USER/TUT_TEACHER_PASS")
    br = p.chromium.launch()
    t = br.new_context(**ctx_kw(**extra))
    pg = t.new_page()
    pg.goto(BASE + "/classroom/progress.html", wait_until="networkidle")
    pg.fill("#create-student input[name=username]", name)
    pg.fill("#create-student input[name=display_name]", "Demo Student")
    pg.fill("#create-student input[name=password]", pw)
    # Pilot-12: every new student is created in a class (default: the English class).
    sel = "#create-student select[name=class_id]"
    if pg.locator(sel).count():
        want = os.environ.get("TUT_CLASS_COURSE", "cantonese-foundations")
        val = pg.evaluate("([s, w]) => { const o = [...document.querySelectorAll(s + ' option')].find(o => o.value && o.textContent.includes('(' + w + ')')); return o ? o.value : ''; }", [sel, want])
        pg.select_option(sel, val)
    pg.click("#create-student button[type=submit]")
    pg.wait_for_timeout(2500)
    if "Created" not in pg.inner_text("body"):
        sys.exit("teacher dashboard did not confirm the demo account")
    br.close()
    with open(os.path.join(WORK, record), "w") as f:
        json.dump({"username": name, "password": pw, "site": BASE}, f)
    os.chmod(os.path.join(WORK, record), 0o600)
    print("demo account", name, flush=True)
    return name, pw


def sign_in(pg, user, pw):
    pg.goto(BASE + "/student/", wait_until="networkidle")
    pg.wait_for_timeout(1500)
    pg.fill("input[placeholder=Username]", user)
    pg.fill("input[placeholder=Password]", pw)
    pg.locator("button", has_text="Sign in").first.click()
    pg.wait_for_timeout(6000)
    pg.wait_for_load_state("networkidle")
    return wait_cloud(pg)


def settings(fr, **changes):
    fr.click("#settings-btn")
    fr.page.wait_for_timeout(500)
    for sel, val in changes.items():
        if isinstance(val, bool):
            box = fr.locator("#" + sel)
            if box.is_checked() != val:
                box.click()
        else:
            fr.select_option("#" + sel, val)
    fr.page.wait_for_timeout(500)


def badge_shot(pg, name):
    """Close-up of the account indicator at the top of the page (pilot-10)."""
    b = pg.locator("#account-badge").bounding_box()
    if not b:
        print("no account badge for", name)
        return
    x = max(0, b["x"] - 16)
    shot(pg, name, clip={"x": x, "y": 0, "width": min(1280 - x, b["width"] + 32), "height": b["y"] + b["height"] + 12})


def el_shot(pg, sel, name):
    """Screenshot of one element (scrolled into view), e.g. the Cloud account panel."""
    pg.wait_for_timeout(400)
    loc = pg.locator(sel).first
    loc.scroll_into_view_if_needed()
    loc.screenshot(path=os.path.join(OUT, name + ".png"))
    shots.append(name)
    print("shot", name, flush=True)


def teacher_reset(p, user, temp):
    """The teacher's Reset password button on the dashboard (pilot-11), with a temporary password."""
    extra = {}
    if os.environ.get("TUT_TEACHER_HEADER") == "1":
        extra["extra_http_headers"] = {"X-Glon-Teacher": "1"}
    else:
        extra["http_credentials"] = {"username": os.environ["TUT_TEACHER_USER"], "password": os.environ["TUT_TEACHER_PASS"]}
    br = p.chromium.launch()
    pg = br.new_context(**ctx_kw(**extra)).new_page()
    pg.goto(BASE + "/classroom/progress.html", wait_until="networkidle")
    pg.wait_for_selector("#manage-rows tr", timeout=20000)
    # Rows show display names only (all demo accounts are "Demo Student"); the
    # reset prompt names the username, so accept only the prompt for `user`.
    hit = {"ok": False}

    def on_dialog(d):
        if (" " + user + " ") in d.message:
            hit["ok"] = True
            d.accept(temp)
        else:
            d.dismiss()
    pg.on("dialog", on_dialog)
    buttons = pg.locator("#manage-rows tr button", has_text="Reset password")
    for i in range(buttons.count()):
        buttons.nth(i).click()
        pg.wait_for_timeout(300)
        if hit["ok"]:
            break
    if not hit["ok"]:
        sys.exit("no dashboard row for " + user)
    pg.wait_for_function("(u) => (document.getElementById('manage-status').textContent || '').includes('Temporary password set for ' + u)", arg=user, timeout=20000)
    br.close()


def change_password(pg, current, new):
    """Fill the Change password form in the Cloud account panel and wait for the result."""
    if current is not None:
        pg.fill("#cloud-current-password", current)
    pg.fill("#cloud-new-password", new)
    pg.fill("#cloud-confirm-password", new)
    pg.click(".cloud-password-form button[type=submit]")
    pg.wait_for_timeout(3000)


def account(p, user, pw):
    """Account settings, changing a password, and a teacher reset with the forced change (pilot-11)."""
    br = p.chromium.launch()
    pg = br.new_context(**ctx_kw()).new_page()
    sign_in(pg, user, pw)
    pg.click("#cloud-settings-btn")
    pg.wait_for_selector("#cloud-current-password")
    el_shot(pg, "#cloud-ui", "d34-account-settings")
    new = secrets.token_urlsafe(14)
    change_password(pg, pw, new)
    if "Password changed" not in pg.locator("#cloud-ui").inner_text():
        sys.exit("password change was not confirmed")
    el_shot(pg, "#cloud-ui", "d35-password-changed")
    br.close()
    with open(os.path.join(WORK, "demo-account.json"), "w") as f:
        json.dump({"username": user, "password": new, "site": BASE}, f)
    temp = secrets.token_urlsafe(10)
    teacher_reset(p, user, temp)
    br = p.chromium.launch()
    pg = br.new_context(**ctx_kw()).new_page()
    sign_in(pg, user, temp)
    pg.wait_for_selector("#cloud-current-password", timeout=20000)
    shot(pg, "d36-forced-change")
    el_shot(pg, "#cloud-ui", "d37-forced-change-panel")
    final = secrets.token_urlsafe(14)
    change_password(pg, temp, final)
    pg.wait_for_selector("#account-badge.state-synced", timeout=30000)
    pg.wait_for_timeout(1500)
    shot(pg, "d38-after-forced-change")
    br.close()
    # The same screen on a phone, after a second reset.
    temp2 = secrets.token_urlsafe(10)
    teacher_reset(p, user, temp2)
    br = p.chromium.launch()
    pg = br.new_context(**ctx_kw(p.devices["iPhone 13"])).new_page()
    sign_in(pg, user, temp2)
    pg.wait_for_selector("#cloud-current-password", timeout=20000)
    pg.locator("#cloud-current-password").scroll_into_view_if_needed()
    shot(pg, "m06-forced-change")
    change_password(pg, temp2, final + "x")
    br.close()
    with open(os.path.join(WORK, "demo-account.json"), "w") as f:
        json.dump({"username": user, "password": final + "x", "site": BASE}, f)
    os.chmod(os.path.join(WORK, "demo-account.json"), 0o600)


def desktop(p, user, pw):
    br = p.chromium.launch()
    ctx = br.new_context(**ctx_kw())
    pg = ctx.new_page()
    pg.goto(BASE + "/student/", wait_until="networkidle")
    pg.wait_for_timeout(2500)
    shot(pg, "d01-signed-out")
    print("status", sign_in(pg, user, pw))
    shot(pg, "d02-signed-in")
    pg.locator(".unit-item", has_text="Upper-Intermediate").first.click()
    pg.wait_for_timeout(1200)
    shot(pg, "d03-unit-2")
    pg.locator(".unit-item", has_text="Foundations").first.click()
    pg.wait_for_timeout(1000)

    fr = open_lesson(pg, LESSON)
    shot(pg, "d04-goals")
    fr = goto_slide(pg, 3)
    shot(pg, "d05-introduce")
    fr = goto_slide(pg, 5)
    shot(pg, "d06-listen")
    click_text(fr, "Show the text")
    pg.wait_for_timeout(900)
    shot(pg, "d07-listen-revealed")
    fr = goto_slide(pg, 6)
    shot(pg, "d08-recall")
    click_text(fr, "Show the answer")
    pg.wait_for_timeout(900)
    shot(pg, "d09-recall-answer")

    settings(fr)
    shot(pg, "d10-settings")
    fr.select_option("#mode", "ordinary")
    fr.click("#settings-done")
    shot(pg, "d11-mode-chinese-only")
    settings(fr, mode="annotated")
    fr.click("#settings-done")
    shot(pg, "d12-mode-cantofont")
    settings(fr, mode="natural")
    fr.click("#settings-done")
    shot(pg, "d13-mode-natural")
    settings(fr, mode="jyutping")
    fr.click("#settings-done")

    fr = goto_slide(pg, 14)
    fr.locator("text=你好").first.click()
    pg.wait_for_timeout(1200)
    shot(pg, "d14-word")
    fr.locator("button:visible", has_text="Stroke order").first.click()
    pg.wait_for_timeout(3000)
    shot(pg, "d15-stroke")
    pg.keyboard.press("Escape")
    pg.mouse.click(40, 400)
    pg.wait_for_timeout(600)
    fr.click("#navigator-btn")
    pg.wait_for_timeout(900)
    shot(pg, "d16-navigator")
    fr.locator("#drawer-backdrop").click(position={"x": 1200, "y": 450})
    pg.wait_for_timeout(600)
    if fr.locator("#goals-start:visible").count():
        fr.click("#goals-start")
    fr = finish_lesson(pg)
    shot(pg, "d17-complete")
    close_lesson(pg)

    fr = open_lesson(pg, BUILD_LESSON)
    fr = goto_slide(pg, 8)
    shot(pg, "d18-build")
    for w in ("我", "係", "陳小姐"):
        fr.locator(".chips > .build-tile:visible", has_text=w).first.click()
        pg.wait_for_timeout(250)
    pg.wait_for_timeout(600)
    shot(pg, "d19-build-correct")
    click_text(fr, "Show the sentence")
    pg.wait_for_timeout(900)
    shot(pg, "d20-build-answer")
    close_lesson(pg)

    pg.locator(".unit-item", has_text="Upper-Intermediate").first.click()
    pg.wait_for_timeout(800)
    fr = open_lesson(pg, NARRATED)
    fr = goto_slide(pg, 1)
    pg.wait_for_timeout(4000)
    shot(pg, "d21-narration")
    close_lesson(pg)
    pg.locator(".unit-item", has_text="Foundations").first.click()
    pg.wait_for_timeout(800)

    print("status after lessons", wait_cloud(pg, ("Synced.",)))
    pg.click("#tab-review")
    pg.wait_for_timeout(1200)
    shot(pg, "d22-review-start")
    pg.click("#review-start")
    pg.wait_for_timeout(1500)
    seen = set()
    for _ in range(30):
        head = pg.inner_text(".review-card") if pg.locator(".review-card").count() else ""
        kind = "listening" if "listening" in head else "reading" if "reading" in head else "recall" if "recall" in head else ""
        if kind and kind not in seen:
            if kind == "listening":
                shot(pg, "d23-review-listening")
            pg.click("#review-show") if pg.locator("#review-show:visible").count() else None
            pg.wait_for_timeout(900)
            shot(pg, {"reading": "d24-review-reading", "listening": "d25-review-listening-answer", "recall": "d26-review-recall"}[kind])
            seen.add(kind)
        elif pg.locator("#review-show:visible").count():
            pg.click("#review-show")
            pg.wait_for_timeout(500)
        if seen >= {"reading", "listening", "recall"}:
            break
        b = pg.locator('button[data-r="2"]:visible')
        if not b.count():
            break
        b.first.click()
        pg.wait_for_timeout(900)

    # Cloud save: grade one card offline, show the pending message, reconnect.
    ctx.set_offline(True)
    if pg.locator("#review-show:visible").count():
        pg.click("#review-show")
        pg.wait_for_timeout(500)
    b = pg.locator('button[data-r="2"]:visible')
    if b.count():
        b.first.click()
    pg.wait_for_timeout(2500)
    pg.click("#tab-learn")
    pg.wait_for_timeout(1500)
    print("offline status", pg.evaluate("Cloud.status()"))
    shot(pg, "d27-sync-pending", clip={"x": 0, "y": 420, "width": 330, "height": 480})
    badge_shot(pg, "d32-badge-pending")
    ctx.set_offline(False)
    pg.locator("button:visible", has_text="Sync").first.click()
    print("online status", wait_cloud(pg, ("Synced.",)))
    shot(pg, "d28-synced", clip={"x": 0, "y": 420, "width": 330, "height": 480})
    badge_shot(pg, "d33-badge-saved")
    ctx.storage_state(path=os.path.join(WORK, "desktop-state.json"))
    br.close()


def fresh_browser(p, user, pw):
    """A second browser: progress comes back from the class server after sign-in."""
    br = p.chromium.launch()
    ctx = br.new_context(**ctx_kw())
    pg = ctx.new_page()
    st = sign_in(pg, user, pw)
    print("fresh browser status", st)
    shot(pg, "d29-restored")
    br.close()


def mobile(p, user, pw):
    br = p.chromium.launch()
    ctx = br.new_context(**ctx_kw(p.devices["iPhone 13"]))
    pg = ctx.new_page()
    # Signed in: since pilot-09 the signed-out page shows only "Sign in to
    # study" (d01-signed-out), so the phone Learn page is captured after sign-in.
    sign_in(pg, user, pw)
    pg.wait_for_timeout(1500)
    shot(pg, "m01-home")
    fr = open_lesson(pg, LESSON)
    fr = goto_slide(pg, 6)
    click_text(fr, "Show the answer")
    pg.wait_for_timeout(900)
    shot(pg, "m02-recall-answer")
    fr.locator("text=你好").first.click()
    pg.wait_for_timeout(1200)
    shot(pg, "m03-word")
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(500)
    settings(fr)
    shot(pg, "m04-settings")
    fr.click("#settings-done")
    close_lesson(pg)
    pg.click("#tab-review")
    pg.wait_for_timeout(1000)
    if pg.locator("#review-start:visible").count():
        pg.click("#review-start")
        pg.wait_for_timeout(1500)
        if pg.locator("#review-show:visible").count():
            pg.click("#review-show")
            pg.wait_for_timeout(800)
    shot(pg, "m05-review")
    br.close()


def preview(p):
    base = os.environ.get("TUT_PREVIEW_BASE")
    if not base:
        return
    extra = {}
    if os.environ.get("TUT_PREVIEW_USER"):
        extra["http_credentials"] = {"username": os.environ["TUT_PREVIEW_USER"], "password": os.environ["TUT_PREVIEW_PASS"]}
    br = p.chromium.launch()
    ctx = br.new_context(**ctx_kw(**extra))
    pg = ctx.new_page()
    pg.goto(base.rstrip("/") + "/student/", wait_until="networkidle")
    pg.wait_for_timeout(2500)
    build = pg.evaluate("window.__GLON_BUILD__ || ''")
    print("preview build", build)
    shot(pg, "p01-preview-profiles", clip={"x": 0, "y": 0, "width": 640, "height": 900})
    with open(os.path.join(WORK, "preview-build.txt"), "w") as f:
        f.write(build + "\n")
    br.close()



def prompts(p, user, pw):
    """Classroom: a structured prompt (instruction, sentence, encouragement) on an FSI 25 card.
    Signs in first: since pilot-09 the signed-out Learn page hides the units."""
    br = p.chromium.launch()
    pg = br.new_context(**ctx_kw()).new_page()
    print("prompts status", sign_in(pg, user, pw))
    pg.wait_for_timeout(1000)
    pg.locator(".unit-item", has_text="Upper-Intermediate").first.click()
    pg.wait_for_timeout(800)
    open_lesson(pg, "fsi-original-25-day-01")
    goto_slide(pg, 5)
    pg.wait_for_timeout(1500)
    shot(pg, "d30-prompt-roles")
    close_lesson(pg)
    pg.locator(".unit-item", has_text="Foundations").first.click()
    pg.wait_for_timeout(800)
    open_lesson(pg, LESSON)
    goto_slide(pg, 10)
    pg.wait_for_timeout(1500)
    shot(pg, "d31-situational")
    br.close()


# ---------------------------------------------------------------- video

def video(p, user, pw):
    """Silent captioned walkthrough built from screenshots, one or more per caption (see make_video.py)."""
    rec = os.path.join(WORK, "video")
    os.makedirs(rec, exist_ok=True)
    # Unrecorded preparation: finish lesson 2 so review has cards due, while
    # lesson 1 stays new for the recording.
    br = p.chromium.launch()
    pg = br.new_context(**ctx_kw()).new_page()
    sign_in(pg, user, pw)
    open_lesson(pg, "fsi-01-day-02")
    finish_lesson(pg)
    close_lesson(pg)
    print("video account prepared:", wait_cloud(pg, ("Synced.",)), flush=True)
    br.close()
    br = p.chromium.launch()
    ctx = br.new_context(**ctx_kw())
    pg = ctx.new_page()
    frames = []
    frames_page = [pg]

    def say(text, hold=3.5, burst=0):
        """One caption: a screenshot held for `hold` seconds (or a short burst of frames)."""
        frames_page[0].wait_for_timeout(500)
        n = max(1, burst)
        for k in range(n):
            f = os.path.join(rec, f"{len(frames):03d}.png")
            frames_page[0].screenshot(path=f)
            frames.append({"file": f, "dur": hold / n, "text": text if k == 0 else None})
            if k < n - 1:
                frames_page[0].wait_for_timeout(int(hold * 1000 / n))

    pg.goto(BASE + "/student/", wait_until="networkidle")
    pg.wait_for_timeout(1500)
    say("Sign in with the username and password your teacher gave you.", 2.5)
    pg.fill("input[placeholder=Username]", user)
    pg.fill("input[placeholder=Password]", pw)
    say("Your teacher creates your account; there is no sign-up form.", 2.5)
    pg.locator("button", has_text="Sign in").first.click()
    pg.wait_for_timeout(6000)
    wait_cloud(pg)
    say("Signed in: your name is at the top. Your progress is saved to the class server.", 3)
    say("Main units are on the left. Chapters and lessons are on the right.", 3)
    open_lesson(pg, LESSON)
    say("Each lesson starts with its goals. Press Start.", 3)
    fr = goto_slide(pg, 3)
    say("A new expression: the Chinese, its Jyutping pronunciation and the English meaning.", 3)
    click_text(fr, "▶ Play")
    say("Press Play to hear it, or Slow to hear it at 0.75 speed.", 3.5)
    fr = goto_slide(pg, 5)
    say("Listening cards hide the text. Listen first, then reveal it.", 3.5)
    click_text(fr, "Show the text")
    say("Then say it aloud yourself.", 2.5)
    fr = goto_slide(pg, 6)
    say("Recall cards give an English cue. Say the Cantonese before you reveal the answer.", 4)
    click_text(fr, "Show the answer")
    say("The answer plays automatically. Compare it with what you said.", 3.5)
    fr.click("#settings-btn")
    say("The gear button opens settings: display mode, Jyutping, English, speed, script and audio preferences.", 5)
    fr.select_option("#mode", "ordinary")
    fr.locator("#settings-done").evaluate("e => e.click()")
    pg.wait_for_timeout(600)
    say("Display mode Chinese only hides the Jyutping line, to test your reading.", 3.5)
    fr.click("#settings-btn")
    fr.select_option("#mode", "jyutping")
    fr.locator("#settings-done").evaluate("e => e.click()")
    fr = goto_slide(pg, 14)
    fr.locator("text=你好").first.click()
    say("Tap any Chinese word for its pronunciation, meaning and audio.", 3.5)
    fr.locator("button:visible", has_text="Stroke order").first.click()
    pg.wait_for_timeout(1500)
    say("Stroke order shows how each character is written.", 4, burst=8)
    pg.keyboard.press("Escape")
    pg.mouse.click(40, 400)
    close_lesson(pg)
    open_lesson(pg, BUILD_LESSON)
    fr = goto_slide(pg, 8)
    say("Build cards: tap the word tiles in order to make the sentence.", 3)
    for w in ("我", "係", "陳小姐"):
        fr.locator(".chips > .build-tile:visible", has_text=w).first.click()
        pg.wait_for_timeout(600)
    say("The app tells you whether the order is right.", 3)
    click_text(fr, "Show the sentence")
    say("Then hear the model sentence and say it aloud.", 3)
    close_lesson(pg)
    pg.click("#tab-review")
    pg.wait_for_timeout(800)
    say("Review brings back what you have studied, a few minutes each day.", 3)
    if pg.locator("#review-start:visible").count():
        pg.click("#review-start")
        pg.wait_for_timeout(1000)
    say("Answer in your head or aloud, then show the answer.", 3)
    if pg.locator("#review-show:visible").count():
        pg.click("#review-show")
    say("Rate yourself honestly: I remembered, Hard or Again.", 3.5)
    b = pg.locator('button[data-r="2"]:visible')
    if b.count():
        b.first.click()
    say("A session ends after 30 cards or five minutes. Again cards come back a few cards later.", 4.5)
    pg.click("#tab-learn")
    wait_cloud(pg, ("Synced.",))
    say("When the box at the top says ✓ Saved to your account, everything is on the class server.", 4)
    pg.click("#cloud-settings-btn")
    pg.wait_for_selector("#cloud-current-password")
    pg.locator("#cloud-ui").scroll_into_view_if_needed()
    say("Account settings: change your password at any time. You need your current password.", 4)
    br.close()
    temp = secrets.token_urlsafe(10)
    teacher_reset(p, user, temp)
    br = p.chromium.launch()
    pg = br.new_context(**ctx_kw()).new_page()
    frames_page[0] = pg
    pg.goto(BASE + "/student/", wait_until="networkidle")
    pg.wait_for_timeout(1500)
    pg.fill("input[placeholder=Username]", user)
    pg.fill("input[placeholder=Password]", temp)
    pg.locator("button", has_text="Sign in").first.click()
    pg.wait_for_selector("#cloud-current-password", timeout=20000)
    pg.locator("#cloud-ui").scroll_into_view_if_needed()
    say("If you forget it, your teacher gives you a temporary password. Sign in with it, then choose a new one.", 4.5)
    pg.fill("#cloud-current-password", temp)
    final = secrets.token_urlsafe(14)
    pg.fill("#cloud-new-password", final)
    pg.fill("#cloud-confirm-password", final)
    pg.click(".cloud-password-form button[type=submit]")
    pg.wait_for_selector("#account-badge.state-synced", timeout=30000)
    pg.wait_for_timeout(1500)
    say("Your lessons and progress come back as soon as the new password is set.", 3.5)
    br.close()
    with open(os.path.join(WORK, "frames.json"), "w") as f:
        json.dump(frames, f, ensure_ascii=False, indent=1)
    print("video frames", len(frames), "captions", sum(1 for x in frames if x["text"]), flush=True)


def main():
    with sync_playwright() as p:
        if os.environ.get("TUT_ONLY_VIDEO") == "1":  # re-record the video only
            video(p, *create_demo(p, "demo-account-video.json"))
            return
        if os.environ.get("TUT_RESUME") == "prompts":  # continue an interrupted run with its demo account
            d = json.load(open(os.path.join(WORK, "demo-account.json")))
            user, pw = d["username"], d["password"]
        else:
            user, pw = create_demo(p)
            desktop(p, user, pw)
            fresh_browser(p, user, pw)
            mobile(p, user, pw)
        prompts(p, user, pw)
        account(p, user, pw)
        preview(p)
        if os.environ.get("TUT_SKIP_VIDEO") != "1":
            # A second, untouched account, so the video starts from a new learner.
            video(p, *create_demo(p, "demo-account-video.json"))
        br = p.chromium.launch()
        pg = br.new_context(**ctx_kw()).new_page()
        pg.goto(BASE + "/student/", wait_until="networkidle")
        build = pg.evaluate("window.__GLON_BUILD__ || ''")
        br.close()
    with open(os.path.join(WORK, "capture.json"), "w") as f:
        json.dump({"site": BASE, "build": build, "demo_user": user, "shots": shots,
                   "captured_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, f, indent=1)
    print("build", build, "shots", len(shots))


if __name__ == "__main__":
    main()
