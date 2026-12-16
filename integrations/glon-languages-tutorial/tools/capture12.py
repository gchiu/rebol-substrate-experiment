#!/usr/bin/env python3
"""Pilot-12 tutorial captures: class/supplementary screens for the English tutorial
(d39-d44) and the complete Simplified-Chinese Mandarin edition tutorial (z01-z36).

Runs real Chromium against a running Pilot-12 classroom. Demonstration accounts are
created through the teacher API (all named "Demo Student"); passwords stay in TUT_WORK.

Environment: TUT_BASE, TUT_TEACHER_USER, TUT_TEACHER_PASS (teacher basic auth on the
site), TUT_WORK (scratch, outside Git). Optional TUT_OUT_EN / TUT_OUT_ZH image folders.
Writes TUT_WORK/capture12.json and TUT_WORK/frames-zh.json (Mandarin video frames).
"""
import base64
import hashlib
import json
import os
import re
import secrets
import ssl
import sys
import time
import traceback
import urllib.parse
import urllib.request

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.environ.get("TUT_BASE", "https://127.0.0.1:9455").rstrip("/")
WORK = os.environ["TUT_WORK"]
OUT_EN = os.environ.get("TUT_OUT_EN", os.path.join(HERE, "..", "site", "student", "tutorial", "img"))
OUT_ZH = os.environ.get("TUT_OUT_ZH", os.path.join(HERE, "..", "site-mandarin", "courses", "mandarin", "student", "tutorial", "img"))
TEACH = (os.environ["TUT_TEACHER_USER"], os.environ["TUT_TEACHER_PASS"])
EN, ZH = "cantonese-foundations", "yue-for-mandarin-01"
ZPATH = "/courses/mandarin/student/"
LESSON1 = "mandarin-01-day-01"
DESKTOP = {"viewport": {"width": 1280, "height": 900}}
CTX = ssl._create_unverified_context()
os.makedirs(OUT_EN, exist_ok=True); os.makedirs(OUT_ZH, exist_ok=True)
shots, missing, frames_zh = [], [], []


# ------------------------------------------------------------------ teacher API
def api(method, path, body=None):
    h = {"Authorization": "Basic " + base64.b64encode(("%s:%s" % TEACH).encode()).decode(), "Origin": BASE}
    data = b"" if method == "POST" else None
    if body is not None:
        data = urllib.parse.urlencode(body).encode(); h["Content-Type"] = "application/x-www-form-urlencoded"
    r = urllib.request.Request(BASE + path, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(r, context=CTX, timeout=30) as f:
            return f.status, json.loads(f.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def hash_pw(pw):
    st, j = api("POST", "/api/teacher/hash", {"password": pw})
    assert st == 200, (st, j)
    return j["salt"], j["hash"]


def class_id(course):
    st, j = api("GET", "/api/teacher/classes")
    return [c["id"] for c in j["classes"] if c["course_id"] == course and c.get("status") == "active"][0]


def demo(course=EN, tag="demo"):
    name = "demo." + secrets.token_hex(3); pw = secrets.token_urlsafe(14)
    salt, h = hash_pw(pw)
    q = {"username": name, "display_name": "Demo Student", "class_id": class_id(course)}
    st, j = api("POST", "/api/teacher/students?" + urllib.parse.urlencode(q), {"salt": salt, "hash": h})
    assert st in (200, 201), (st, j)
    rec = os.path.join(WORK, "accounts12.json")
    d = json.load(open(rec)) if os.path.exists(rec) else {}
    d[tag] = {"username": name, "password": pw}; json.dump(d, open(rec, "w")); os.chmod(rec, 0o600)
    print("demo", tag, name, flush=True)
    return name, pw


def supp(action, user, course=ZH):
    return api("POST", "/api/teacher/supplementary?" + urllib.parse.urlencode({"action": action, "username": user, "course_id": course}))[0]


# ------------------------------------------------------------------ browser helpers
def shot(pg, out, name, **kw):
    pg.wait_for_timeout(500)
    pg.screenshot(path=os.path.join(out, name + ".png"), **kw)
    shots.append(name); print("shot", name, flush=True)
    return os.path.join(out, name + ".png")


def el_shot(pg, out, sel, name):
    pg.wait_for_timeout(500)
    pg.locator(sel).first.screenshot(path=os.path.join(out, name + ".png"))
    shots.append(name); print("shot", name, flush=True)
    return os.path.join(out, name + ".png")


def zframe(pg, path, text):
    frames_zh.append({"file": path, "text": text})


def try_block(label, fn):
    try:
        fn()
    except Exception:  # noqa: BLE001 - report and continue so other screens are still captured
        missing.append(label); print("MISSING", label); traceback.print_exc()


def wait_cloud(pg):
    pg.wait_for_function("() => window.Cloud && Cloud.access", timeout=20000)


def sign_in(pg, path, user, pw, signed=True):
    pg.goto(BASE + path, wait_until="networkidle"); wait_cloud(pg); pg.wait_for_timeout(1200)
    pg.locator('#cloud-slot input[autocomplete="username"]').fill(user)
    pg.locator('#cloud-slot input[type="password"]').fill(pw)
    try:
        with pg.expect_navigation(wait_until="load", timeout=8000):
            pg.locator("#cloud-slot form button").first.click()
    except Exception:  # noqa: BLE001 - some states do not navigate
        pass
    if signed:
        pg.wait_for_function("() => window.Cloud && Cloud.access && Cloud.access().signedIn === true", timeout=20000)
        for _ in range(60):
            st = pg.evaluate("window.Cloud ? Cloud.status() : ''")
            if any(w in st for w in ("已加载云端进度", "已同步", "Cloud progress loaded", "Synced")):
                break
            pg.wait_for_timeout(500)
    pg.wait_for_timeout(1500)


def lesson_frame(pg):
    for _ in range(60):
        fr = [f for f in pg.frames if "/courses/mandarin/preview.html" in f.url]
        if fr:
            try:
                fr[0].evaluate("document.body.innerText"); return fr[0]
            except Exception:  # noqa: BLE001
                pass
        pg.wait_for_timeout(250)
    raise RuntimeError("Mandarin lesson frame did not load")


def open_zlesson(pg, lid):
    pg.locator('[data-lesson-id="%s"]' % lid).first.click()
    pg.wait_for_timeout(1500)
    fr = lesson_frame(pg); fr.locator("#goals-screen").wait_for(timeout=15000)
    return fr


def info(fr):
    return fr.evaluate("""() => { const r = document.querySelector('#glon-root'); if (!r) return {};
        const q = s => ((r.querySelector(s)||{}).textContent||'').trim();
        return {progress: q('.progress'), teacher: q('.teacher'), target: q('.target'),
                ev: [...r.querySelectorAll('[data-glon-event]')].map(b => b.getAttribute('data-glon-event')),
                complete: !!r.querySelector('.card.complete'), tiles: r.querySelectorAll('.chips > .build-tile').length}; }""")


def card_no(fr):
    m = re.search(r"(\d+)\s*/\s*\d+", info(fr).get("progress", ""))
    return int(m.group(1)) if m else 0


def ev(fr, name):
    return fr.evaluate("(n) => { const b = document.querySelector('#glon-root [data-glon-event=\"' + n + '\"]'); if (b) { b.click(); return true; } return false; }", name)


def advance(pg, fr):
    i = info(fr)
    if i.get("complete"):
        return False
    if "next" in i.get("ev", []):
        ev(fr, "next")
    elif "reveal" in i.get("ev", []):
        ev(fr, "reveal"); pg.wait_for_timeout(200); ev(fr, "next")
    else:
        fr.evaluate("() => { const b = [...document.querySelectorAll('#glon-root button')].find(x => /继续/.test(x.textContent)); if (b) b.click(); }")
    pg.wait_for_timeout(500)
    return True


def assemble(pg, fr):
    for _ in range(12):
        t = fr.locator(".chips > .build-tile:visible")
        if not t.count():
            break
        want = fr.evaluate("""() => { const r = document.querySelector('#glon-root');
            const ans = (r.querySelector('[data-build-answer]')||{}).getAttribute ? r.querySelector('[data-build-answer]').getAttribute('data-build-answer') : ''; return ans || ''; }""")
        t.first.click(); pg.wait_for_timeout(250)


def build_tokens(fr):
    """Order the build tiles as the target sentence (the target is in the card data once revealed)."""
    return fr.evaluate("""() => [...document.querySelectorAll('#glon-root .chips > .build-tile')].map(t => t.textContent.trim())""")


# ------------------------------------------------------------------ English class screens
def english_classes(p):
    br = p.chromium.launch()
    u, pw = demo(EN, "en-supp")
    c = br.new_context(ignore_https_errors=True, **DESKTOP); pg = c.new_page()
    sign_in(pg, "/student/", u, pw)
    el_shot(pg, OUT_EN, "#cloud-slot", "d39-your-class")
    supp("grant", u)
    pg.reload(wait_until="networkidle"); wait_cloud(pg); pg.wait_for_timeout(2500)
    el_shot(pg, OUT_EN, "#cloud-slot", "d40-supplementary-link")
    pg.locator('#cloud-slot a[href*="/courses/mandarin/"]').first.click()
    pg.wait_for_load_state("networkidle"); wait_cloud(pg); pg.wait_for_timeout(2500)
    shot(pg, OUT_EN, "d41-mandarin-edition")
    supp("revoke", u)
    pg.reload(wait_until="networkidle"); wait_cloud(pg); pg.wait_for_timeout(2500)
    shot(pg, OUT_EN, "d44-supplementary-revoked")
    supp("grant", u)
    c.close(); br.close()


def english_locks(p):
    br = p.chromium.launch()
    z, zpw = demo(ZH, "en-lock")
    c = br.new_context(ignore_https_errors=True, **DESKTOP); pg = c.new_page()
    sign_in(pg, "/student/", z, zpw, signed=False); pg.wait_for_timeout(2500)
    shot(pg, OUT_EN, "d42-other-edition")
    c.close()
    n, npw = demo(EN, "en-noclass")
    api("POST", "/api/teacher/enrolments?" + urllib.parse.urlencode({"username": n, "action": "end"}))
    c = br.new_context(ignore_https_errors=True, **DESKTOP); pg = c.new_page()
    sign_in(pg, "/student/", n, npw, signed=False); pg.wait_for_timeout(2500)
    shot(pg, OUT_EN, "d43-no-class")
    c.close(); br.close()


# ------------------------------------------------------------------ Mandarin tutorial
def mandarin(p):
    br = p.chromium.launch()
    u, pw = demo(ZH, "zh-main")
    c = br.new_context(ignore_https_errors=True, **DESKTOP); pg = c.new_page()
    pg.goto(BASE + ZPATH, wait_until="networkidle"); wait_cloud(pg); pg.wait_for_timeout(2000)
    zframe(pg, shot(pg, OUT_ZH, "z01-signed-out"), "打开 /courses/mandarin/student/，用老师给你的用户名和密码登录。")
    sign_in(pg, ZPATH, u, pw)
    zframe(pg, shot(pg, OUT_ZH, "z02-signed-in"), "登录后，右上角显示你的名字和“已保存到你的账户”。左边是课程单元。")
    zframe(pg, el_shot(pg, OUT_ZH, "#cloud-slot", "z03-account-panel"), "账户面板显示你的班级、已授权课程和老师可以看到的学习进度。")
    fr = open_zlesson(pg, LESSON1)
    zframe(pg, shot(pg, OUT_ZH, "z04-goals"), "点一节课的圆圈打开课程。先看本课的会话目标和语法目标，然后点“开始”。")
    fr.locator("#goals-start").click(); pg.wait_for_timeout(2500)
    zframe(pg, shot(pg, OUT_ZH, "z05-narration"), "每张卡片都有普通话讲解。讲解栏可以“重听全部”。")
    advance(pg, fr); pg.wait_for_timeout(1500)
    zframe(pg, shot(pg, OUT_ZH, "z06-new-expression"), "新表达：大字是粤语，下面是粤拼。点“重听粤语”只听粤语录音。")
    # word popup and stroke order on the target
    try:
        fr.locator("#glon-root .target").first.click(); pg.wait_for_timeout(1200)
        zframe(pg, shot(pg, OUT_ZH, "z07-word"), "点粤语句子里的词语，可以看到读音、意思和字形。")
        b = fr.locator("button:visible", has_text=re.compile("笔顺|Stroke"))
        if b.count():
            b.first.click(); pg.wait_for_timeout(3000)
            zframe(pg, shot(pg, OUT_ZH, "z08-stroke"), "“笔顺”会一笔一笔地演示汉字的写法。")
        pg.keyboard.press("Escape"); pg.mouse.click(40, 400); pg.wait_for_timeout(600)
    except Exception:  # noqa: BLE001
        missing.append("z07/z08 word popup"); traceback.print_exc()
    # settings and display modes
    fr.click("#settings-btn"); pg.wait_for_timeout(600)
    zframe(pg, shot(pg, OUT_ZH, "z09-settings"), "设置里可以开关普通话讲解和粤语示范，改变字体大小、语速和显示方式。")
    modes = fr.evaluate("() => [...document.querySelectorAll('#mode option')].map(o => [o.value, o.textContent.trim()])")
    print("modes", modes)
    k = 10
    for val, label in modes:
        if val == "jyutping":
            continue
        fr.select_option("#mode", val); fr.click("#settings-done"); pg.wait_for_timeout(900)
        name = "z%02d-mode-%s" % (k, val); k += 1
        zframe(pg, shot(pg, OUT_ZH, name), "显示方式“%s”。" % label)
        fr.click("#settings-btn"); pg.wait_for_timeout(500)
    fr.select_option("#mode", "jyutping"); fr.click("#settings-done"); pg.wait_for_timeout(600)
    # walk the lesson: first two reveal cards with different labels (before/after), build cards
    seen, n_reveal, build_done = set(), 0, False
    for _ in range(80):
        i = info(fr)
        if i.get("complete"):
            break
        if "reveal" in i.get("ev", []) and i.get("teacher") not in seen and n_reveal < 2 and not i.get("tiles"):
            seen.add(i.get("teacher")); n_reveal += 1
            zframe(pg, shot(pg, OUT_ZH, "z%02d-recall-%d" % (20 + 2 * n_reveal - 2, n_reveal)),
                   "听力卡：先听粤语，再点“显示文字”看文字和意思。" if n_reveal == 1 else "回忆卡：先自己用粤语说出来。答案在你点“显示答案”之前是隐藏的。")
            ev(fr, "reveal"); pg.wait_for_timeout(1200)
            zframe(pg, shot(pg, OUT_ZH, "z%02d-revealed-%d" % (21 + 2 * n_reveal - 2, n_reveal)),
                   "显示答案后会播放粤语录音，可以用“重听答案”再听一遍。")
            ev(fr, "next"); pg.wait_for_timeout(600); continue
        if i.get("tiles") and not build_done:
            zframe(pg, shot(pg, OUT_ZH, "z24-build"), "组装句子：按正确的顺序点词块，组成粤语句子。")
            target = {19: ["我", "叫", "小明"], 26: ["我", "係", "香港人"], 33: ["我", "識講", "少少", "廣東話"]}.get(card_no(fr))
            if target:
                for w in target:
                    fr.locator(".chips > .build-tile:visible", has_text=w).first.click(); pg.wait_for_timeout(300)
                pg.wait_for_timeout(700)
                zframe(pg, shot(pg, OUT_ZH, "z25-build-correct"), "顺序正确时会显示“✓ 顺序正确。”")
                ev(fr, "reveal"); pg.wait_for_timeout(1000)
                zframe(pg, shot(pg, OUT_ZH, "z26-build-answer"), "显示句子后可以听完整的粤语句子。")
                build_done = True
        if card_no(fr) == 30 and not any(s == "z27-navigator" for s in shots):
            fr.click("#navigator-btn"); pg.wait_for_timeout(900)
            zframe(pg, shot(pg, OUT_ZH, "z27-navigator"), "卡片导航可以跳到本课的任何一张卡片。")
            fr.locator("#drawer-backdrop").click(position={"x": 1200, "y": 450}); pg.wait_for_timeout(600)
        tiles = fr.locator(".chips > .build-tile:visible")
        if tiles.count() and build_done and card_no(fr) != 19:
            tiles.first.click(); pg.wait_for_timeout(200)
            if fr.locator(".chips > .build-tile:visible").count():
                continue
        advance(pg, fr)
    for _ in range(10):
        if info(fr).get("complete"):
            break
        advance(pg, fr)
    zframe(pg, shot(pg, OUT_ZH, "z28-complete"), "完成一课后，课程会记入你的进度，生词进入复习。")
    fr.click("#exit-btn"); pg.wait_for_timeout(2000)
    # review
    try:
        b = pg.locator("button:visible", has_text=re.compile("^开始$"))
        b.first.click(); pg.wait_for_timeout(2500)
        zframe(pg, shot(pg, OUT_ZH, "z29-review"), "复习：到期的卡片会按间隔重复出现。根据记忆选择“再来”、“良好”等。")
        pg.goto(BASE + ZPATH, wait_until="networkidle"); wait_cloud(pg); pg.wait_for_timeout(1500)
    except Exception:  # noqa: BLE001
        missing.append("z29 review"); traceback.print_exc()
    c.close(); br.close()


def mandarin_b(p):
    br = p.chromium.launch()
    a = json.load(open(os.path.join(WORK, "accounts12.json")))["zh-main"]; u, pw = a["username"], a["password"]
    c = br.new_context(ignore_https_errors=True, **DESKTOP); pg = c.new_page()
    sign_in(pg, ZPATH, u, pw)
    # offline pending and synced: open the lesson online (offline needs a populated cache), then go offline
    fr = open_zlesson(pg, "mandarin-02-day-01"); fr.locator("#goals-start").click(); pg.wait_for_timeout(1500)
    c.set_offline(True); pg.wait_for_timeout(800)
    for _ in range(3):
        advance(pg, fr)
    fr.click("#exit-btn"); pg.wait_for_timeout(2500)
    zframe(pg, el_shot(pg, OUT_ZH, "#cloud-slot", "z30-offline-pending"), "离线学习也会保存在这台设备上，面板显示“云端保存等待中”，联网后会自动上传。")
    c.set_offline(False); pg.wait_for_timeout(1500)
    pg.evaluate("() => Cloud.syncNow && Cloud.syncNow()"); pg.wait_for_timeout(4000)
    zframe(pg, el_shot(pg, OUT_ZH, "#cloud-slot", "z31-synced"), "联网后显示“已同步”，进度已经保存到你的账户。")
    # account settings / password
    try:
        pg.locator("#cloud-slot button", has_text="账户设置").first.click(); pg.wait_for_timeout(1000)
        zframe(pg, el_shot(pg, OUT_ZH, "#cloud-slot", "z32-account-settings"), "“账户设置”里可以修改密码：输入当前密码和两次新密码。")
    except Exception:  # noqa: BLE001
        missing.append("z32 account settings"); traceback.print_exc()
    c.close()
    # fresh browser restores the progress
    c = br.new_context(ignore_https_errors=True, **DESKTOP); pg = c.new_page()
    sign_in(pg, ZPATH, u, pw)
    zframe(pg, shot(pg, OUT_ZH, "z33-restored"), "在另一台设备或新浏览器登录，已完成的课程和复习会从云端恢复。")
    c.close()
    # forced change after a teacher reset
    temp = "Temp-" + secrets.token_urlsafe(10); salt, h = hash_pw(temp)
    api("POST", "/api/teacher/manage?" + urllib.parse.urlencode({"username": u, "action": "reset"}), {"salt": salt, "hash": h})
    c = br.new_context(ignore_https_errors=True, **DESKTOP); pg = c.new_page()
    sign_in(pg, ZPATH, u, temp, signed=False); pg.wait_for_timeout(2000)
    zframe(pg, shot(pg, OUT_ZH, "z34-forced-change"), "如果老师给了你临时密码，登录后必须先修改密码，才能看到课程和进度。")
    c.close()
    # supplementary student on the Mandarin edition, and after revoke
    s2, s2pw = demo(EN, "zh-supp"); supp("grant", s2)
    c = br.new_context(ignore_https_errors=True, **DESKTOP); pg = c.new_page()
    sign_in(pg, ZPATH, s2, s2pw)
    zframe(pg, el_shot(pg, OUT_ZH, "#cloud-slot", "z35-supplementary"), "补充课程：主修英语班的学生，老师可以另外授权普通话版。两个版本用同一个账户，进度分开保存。")
    supp("revoke", s2)
    pg.reload(wait_until="networkidle"); wait_cloud(pg); pg.wait_for_timeout(2500)
    zframe(pg, shot(pg, OUT_ZH, "z36-revoked"), "老师取消补充课程后，这一页会锁定；本设备上的进度会保留，重新授权后可以继续。")
    c.close()
    n, npw = demo(ZH, "zh-noclass")
    api("POST", "/api/teacher/enrolments?" + urllib.parse.urlencode({"username": n, "action": "end"}))
    c = br.new_context(ignore_https_errors=True, **DESKTOP); pg = c.new_page()
    sign_in(pg, ZPATH, n, npw, signed=False); pg.wait_for_timeout(2500)
    zframe(pg, shot(pg, OUT_ZH, "z37-no-class"), "如果显示“未分配班级”，请联系老师把你加入班级。")
    c.close()
    # phone
    ph = p.devices["iPhone 13"]
    c = br.new_context(ignore_https_errors=True, **ph); pg = c.new_page()
    sign_in(pg, ZPATH, u, temp, signed=False)
    try:
        # the account still needs its password changed; change it on the phone
        new = "Demo-" + secrets.token_urlsafe(10)
        f = pg.locator("#cloud-slot form").first
        pws = f.locator('input[type="password"]')
        pws.nth(0).fill(temp); pws.nth(1).fill(new); pws.nth(2).fill(new)
        f.locator("button").first.click(); pg.wait_for_timeout(3000)
        pg.wait_for_function("() => Cloud.access().signedIn === true", timeout=20000); pg.wait_for_timeout(1500)
        zframe(pg, shot(pg, OUT_ZH, "z38-phone-home"), "手机上也一样：同一个账户，同样的课程和进度。")
        fr = open_zlesson(pg, LESSON1); fr.locator("#goals-start").click(); pg.wait_for_timeout(2000)
        advance(pg, fr); pg.wait_for_timeout(1500)
        zframe(pg, shot(pg, OUT_ZH, "z39-phone-card"), "手机上的卡片：大字粤语、粤拼和讲解栏。")
        fr.click("#settings-btn"); pg.wait_for_timeout(700)
        shot(pg, OUT_ZH, "z40-phone-settings")
    except Exception:  # noqa: BLE001
        missing.append("phone"); traceback.print_exc()
    c.close(); br.close()


def fix_z11(p):
    """Re-take the CantoFont (annotated) mode after the web font has loaded."""
    br = p.chromium.launch()
    u, pw = demo(ZH, "zh-font")
    c = br.new_context(ignore_https_errors=True, **DESKTOP); pg = c.new_page()
    sign_in(pg, ZPATH, u, pw)
    fr = open_zlesson(pg, LESSON1); fr.locator("#goals-start").click(); pg.wait_for_timeout(2000)
    advance(pg, fr); pg.wait_for_timeout(1500)
    fr.click("#settings-btn"); pg.wait_for_timeout(500)
    fr.select_option("#mode", "annotated"); fr.click("#settings-done")
    fr.evaluate("() => document.fonts.ready"); pg.wait_for_timeout(6000)
    print("fonts", fr.evaluate("() => [...document.fonts].map(f => f.family + ':' + f.status).join(', ')"))
    shot(pg, OUT_ZH, "z11-mode-annotated")
    fr.click("#settings-btn"); pg.wait_for_timeout(500)
    fr.select_option("#mode", "natural"); fr.click("#settings-done"); pg.wait_for_timeout(6000)
    shot(pg, OUT_ZH, "z12-mode-natural")
    c.close(); br.close()


PHASES = os.environ.get("TUT_PHASES", "english_classes,english_locks,mandarin,mandarin_b").split(",")
prev = os.path.join(WORK, "frames-zh.json")
if "mandarin" not in PHASES and os.path.exists(prev):
    frames_zh.extend(json.load(open(prev)))
with sync_playwright() as p:
    for ph in PHASES:
        try_block(ph, lambda: globals()[ph](p))
json.dump({"site": BASE, "shots": shots, "missing": missing, "captured_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())},
          open(os.path.join(WORK, "capture12.json"), "w"), indent=1)
json.dump(frames_zh, open(os.path.join(WORK, "frames-zh.json"), "w"), ensure_ascii=False, indent=1)
print("shots", len(shots), "missing", missing)
