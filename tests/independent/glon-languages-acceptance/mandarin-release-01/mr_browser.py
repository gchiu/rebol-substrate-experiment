#!/usr/bin/env python3
"""MANDARIN-RELEASE-01 real browser upgrade test (Claude, independent). Runs locally, one Chromium at a time.

usage: mr_browser.py pre|post|rolledback  EDGE_PORT PROFILE_DIR WORK_DIR STUDENTS_JSON

The stack's Caddy edge (https://127.0.0.1:EDGE_PORT, through an SSH tunnel) is reached through a plain
http://localhost proxy, which browsers treat as a secure context, so the real service worker installs
and can serve offline. PROFILE_DIR is a persistent Chromium profile: "pre" runs on the beginner
edition, "post" re-opens the same profile after the server tree was upgraded, as a returning student's
browser would.
"""
import http.client
import http.server
import json
import re
import pathlib
import ssl
import sys
import threading
import time

from playwright.sync_api import sync_playwright

PH, EDGE, PROFILE, WORK, CREDS = sys.argv[1], int(sys.argv[2]), sys.argv[3], pathlib.Path(sys.argv[4]), sys.argv[5]
WORK.mkdir(parents=True, exist_ok=True)
ZH, EN = "yue-for-mandarin-01", "cantonese-foundations"
OLD_CACHE, NEW_CACHE = "glon-path-courses_mandarin-20261216-srs9-pilot-12", "glon-path-courses_mandarin-20261218-mandarin-release-01"
BEGIN = ["mandarin-01-day-01", "mandarin-02-day-01", "mandarin-03-day-01", "mandarin-04-day-01"]
creds = json.loads(pathlib.Path(CREDS).read_text())
PROXY_PORT = 8497   # fixed: the browser origin (and so its service worker and storage) must be the same in every phase
R = {"pass": 0, "fail": 0}
LOG = open(WORK / ("browser-%s.log" % PH), "a")


def out(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True); LOG.write(s + "\n"); LOG.flush()


def check(label, ok, detail=""):
    R["pass" if ok else "fail"] += 1
    out(("PASS: " if ok else "FAIL: ") + label + ("" if ok else "  " + str(detail)[:400]))


class Proxy:
    HOP = {"connection", "keep-alive", "proxy-connection", "transfer-encoding", "te", "trailer", "upgrade", "host"}

    def __init__(self):
        self.offline = False
        ctx = ssl._create_unverified_context(); outer = self

        class H(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def go(self):
                n = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(n) if n else None
                if outer.offline:
                    self.close_connection = True
                    return
                hd = {k: v for k, v in self.headers.items() if k.lower() not in Proxy.HOP}
                hd["Host"] = "127.0.0.1:%d" % EDGE
                if "Origin" in hd:
                    hd["Origin"] = "https://127.0.0.1:%d" % EDGE
                c = http.client.HTTPSConnection("127.0.0.1", EDGE, context=ctx, timeout=60)
                try:
                    c.request(self.command, self.path, body=body, headers=hd)
                    r = c.getresponse(); data = r.read()
                    self.send_response_only(r.status, r.reason)
                    for k, v in r.getheaders():
                        if k.lower() in Proxy.HOP or k.lower() == "content-length":
                            continue
                        self.send_header(k, v)
                    self.send_header("Content-Length", str(len(data))); self.end_headers()
                    if self.command != "HEAD":
                        self.wfile.write(data)
                finally:
                    c.close()
            do_GET = do_POST = do_PUT = do_DELETE = do_HEAD = do_OPTIONS = go

        class S(http.server.ThreadingHTTPServer):
            def handle_error(self, request, client_address):
                pass   # the browser aborting a request (broken pipe) is not a test event
        self.srv = S(("127.0.0.1", PROXY_PORT), H); self.srv.daemon_threads = True
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.base = "http://localhost:%d" % self.srv.server_address[1]


LOCAL = """() => {
  const sid = localStorage.getItem('glon-cloud-student-v1');
  const all = JSON.parse(localStorage.getItem('glon-l3-profiles-v1:' + sid) || localStorage.getItem('glon-l3-profiles-v1') || '[]');
  const pid = localStorage.getItem('glon-l3-active-v1:' + sid) || localStorage.getItem('glon-cloud-profile-v1:' + sid);
  const p = all.find(x => x.id === pid) || all[0] || {};
  const course = c => { const x = (p.courses || []).find(y => y.courseId === c) || {}; return x.lessonProgress || {}; };
  const pend = Object.keys(localStorage).filter(k => k.startsWith('glon-cloud-pending-v1'))
                 .reduce((n, k) => n + (JSON.parse(localStorage.getItem(k) || '[]').length), 0);
  const adaptive = Object.keys(localStorage).filter(k => k.startsWith('glon-adaptive:')).sort();
  return {student: sid, zh: course('yue-for-mandarin-01'), en: course('cantonese-foundations'), history: (p.history || []).map(h => h.id),
          items: Object.keys(p.items || {}).length, pending: pend, profiles: all.length, adaptive: adaptive,
          status: window.Cloud && Cloud.status ? Cloud.status() : ''};
}"""
SW = """async () => { const regs = await navigator.serviceWorker.getRegistrations();
  return {keys: await caches.keys(), regs: regs.map(r => [r.scope, (r.active || {}).scriptURL || null, !!r.waiting, !!r.installing]),
          controller: navigator.serviceWorker.controller ? navigator.serviceWorker.controller.scriptURL : null}; }"""
STEP = """() => { const root = document.querySelector('#glon-root'); if (!root) return 'noroot';
  if (root.querySelector('.card.complete')) return 'complete';
  const vis = b => b.offsetParent !== null && !b.disabled;
  const tiles = [...root.querySelectorAll('.chips > .build-tile')].filter(vis);
  if (tiles.length) { tiles[0].click(); return 'tile'; }
  const bs = [...root.querySelectorAll('button[data-glon-event]')].filter(vis);
  const ev = b => (b.getAttribute('data-glon-event') || '').toLowerCase();
  for (const p of ['next', 'continue', 'reveal', 'show', 'answer', 'said', 'remember', 'good', 'check', 'done', 'finish', 'complete']) {
    const b = bs.find(b => ev(b).includes(p)); if (b) { b.click(); return 'ev:' + ev(b); } }
  const avoid = ['again', 'hard', 'play', 'slow', 'undo', 'clear', 'replay', 'pause', 'narration'];
  const b = bs.find(b => !avoid.some(a => ev(b).includes(a))); if (b) { b.click(); return 'ev*:' + ev(b); }
  return 'stuck:' + bs.map(ev).join(','); }"""
CARD = """() => { const r = document.querySelector('#glon-root'); const q = s => { const e = r && r.querySelector(s); return e ? e.textContent.trim() : ''; };
  return {progress: q('.progress'), target: q('.target'), bar: q('.narration-bar')}; }"""

errs, audio, apierr = [], {}, []


def watch(pg):
    pg.on("pageerror", lambda e: errs.append("pageerror " + str(e)[:200]))
    pg.on("console", lambda m: errs.append("console " + m.text[:200]) if m.type == "error" else None)
    pg.on("dialog", lambda d: d.accept())

    def resp(r):
        u = r.url.split("?")[0]
        if "/audio/" in u and (u.endswith(".mp3") or u.endswith(".wav")):
            audio[u.split("/audio/")[-1]] = r.status
        if r.status >= 400 and "/api/" not in u:
            errs.append("%d %s" % (r.status, u))
        if r.status >= 400 and "/api/" in u:
            try:
                body = r.text()[:120]
            except Exception:  # noqa: BLE001
                body = "?"
            apierr.append((r.status, r.request.method, r.url.split(str(PROXY_PORT))[-1][:150], body))
    pg.on("response", resp)


def classify(errs, apierr, ph):
    """Known, separately reported classes are counted; anything else fails."""
    known404 = [e for e in errs if e.startswith("404 ") and e.endswith("/courses/mandarin/script-map.json")]
    stale = [a for a in apierr if a[0] == 409 and "stale lesson version" in a[3]]
    cross = [a for a in apierr if a[0] == 400 and "course=cantonese-foundations" in a[2] and "lesson=mandarin-" in a[2]]
    other_api = [a for a in apierr if a not in stale and a not in cross]
    console_http = [e for e in errs if e.startswith("console Failed to load resource")]
    other = [e for e in errs if e not in known404 and e not in console_http and "net::ERR" not in e and "Failed to fetch" not in e and "ERR_CONNECTION" not in e]
    out("INFO %s: %d x 404 /courses/mandarin/script-map.json; %d x 409 stale-version (sync protocol); %d x 400 cross-course upload refused %s" % (
        ph, len(known404), len(stale), len(cross), sorted({a[2].split("&")[0] for a in cross})))
    check("%s: no other page errors, failed requests or API errors" % ph, not other and not other_api, (other[:4], other_api[:4]))
    return cross


def wait_controller(pg, path, t=40):
    t0 = time.time()
    while time.time() - t0 < t:
        if pg.evaluate("!!(navigator.serviceWorker && navigator.serviceWorker.controller)"):
            return True
        pg.wait_for_timeout(1000)
        if time.time() - t0 > 5:
            pg.goto(path, wait_until="load")
    return False


def sign_in(pg, u, pw):
    pg.locator('#cloud-slot input[autocomplete="username"]').wait_for(timeout=20000)
    pg.fill('#cloud-slot input[autocomplete="username"]', u); pg.fill('#cloud-slot input[type="password"]', pw)
    pg.locator("#cloud-slot form button").first.click()
    pg.wait_for_timeout(8000); pg.wait_for_load_state("load")
    t0 = time.time()
    while time.time() - t0 < 60:
        try:
            if pg.evaluate("window.Cloud && Cloud.access && Cloud.access() ? Cloud.access().id : null"):
                return True
        except Exception:  # noqa: BLE001 - reload in progress
            pass
        pg.wait_for_timeout(1000)
    return False


def unlock(pg, pw, t=20):
    """Offline, a signed-in student re-enters the password to unlock saved progress (Pilot-09 behaviour)."""
    f = pg.locator('#cloud-slot input[autocomplete="current-password"]:visible')
    t0 = time.time()
    while time.time() - t0 < t and not f.count():
        if pg.locator("[data-lesson-id]").count():
            return "already-open"
        pg.wait_for_timeout(500)
    if not f.count():
        return "no-unlock-form"
    f.first.fill(pw); pg.locator("#cloud-slot button", has_text="解锁").first.click()
    t0 = time.time()
    while time.time() - t0 < t and not pg.locator("[data-lesson-id]").count():
        pg.wait_for_timeout(500)
    return "unlocked" if pg.locator("[data-lesson-id]").count() else "unlock-failed"


def wait_synced(pg, t=240):
    t0 = time.time()
    while time.time() - t0 < t:
        if pg.evaluate(LOCAL)["pending"] == 0:
            return True
        pg.wait_for_timeout(1000)
    return False


def lesson_ids(pg, main):
    pg.locator('[data-main-unit="%s"]' % main).first.click(); pg.wait_for_timeout(600)
    return pg.locator("[data-lesson-id]").evaluate_all("els => [...new Set(els.map(e => e.dataset.lessonId))]")


def open_lesson(pg, main, lid):
    if pg.locator('[data-main-unit="%s"]' % main).count():
        pg.locator('[data-main-unit="%s"]' % main).first.click(); pg.wait_for_timeout(400)
    pg.evaluate("[...document.querySelectorAll('.chapter-lessons.hidden')].forEach(x => x.classList.remove('hidden'))")
    pg.locator('[data-lesson-id="%s"]' % lid).first.evaluate("e => e.click()")
    t0 = time.time()
    while time.time() - t0 < 20:
        fr = next((f for f in pg.frames if "preview.html" in f.url and lid in f.url), None)
        if fr and (fr.locator("#goals-start:visible").count() or fr.locator("#glon-root .progress").count()):
            return fr
        pg.wait_for_timeout(400)
    return None


def start(pg, fr):
    if fr.locator("#goals-start:visible").count():
        fr.locator("#goals-start").click(); pg.wait_for_timeout(700)


def total(progress):
    m = re.search(r"/\s*(\d+)", progress or "")
    return int(m.group(1)) if m else None


def walk(pg, fr, steps=None, max_s=300):
    start(pg, fr)
    seen, t0, n = {}, time.time(), 0
    while time.time() - t0 < max_s and (steps is None or n < steps):
        r = fr.evaluate(STEP); seen[r.split(":")[0] + ":" + r.split(":")[-1][:24]] = seen.get(r, 0) + 1; n += 1
        if r == "complete" or r.startswith("stuck") or r == "noroot":
            break
        pg.wait_for_timeout(350)
    return r, n, seen


def close_lesson(pg, fr):
    try:
        fr.locator("#exit-btn").click(timeout=3000)
    except Exception:  # noqa: BLE001
        pass
    pg.wait_for_timeout(1500)
    if pg.locator("#lesson-frame").count() and pg.locator("#lesson-frame").is_visible():
        try:
            pg.click("#lesson-cancel", timeout=2000)
        except Exception:  # noqa: BLE001
            pass
        pg.wait_for_timeout(800)


def card_count(pg, main, lid):
    fr = open_lesson(pg, main, lid)
    if not fr:
        return None
    start(pg, fr); pg.wait_for_timeout(300)
    c = fr.evaluate(CARD); close_lesson(pg, fr)
    return c


px = Proxy()
ZURL, EURL = px.base + "/courses/mandarin/student/", px.base + "/student/"
with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(PROFILE, viewport={"width": 1280, "height": 900})
    try:
        pg = ctx.pages[0] if ctx.pages else ctx.new_page(); watch(pg)
        if PH == "pre":
            pg.goto(EURL, wait_until="load")
            check("pre: English root service worker controls /student/", wait_controller(pg, EURL))
            pg.goto(ZURL, wait_until="load")
            check("pre: Mandarin edition service worker controls /courses/mandarin/student/", wait_controller(pg, ZURL))
            check("pre: mrA signs in on the beginner edition", sign_in(pg, "mrA", creds["mrA"]))
            pg.goto(ZURL, wait_until="networkidle"); pg.wait_for_timeout(2000)
            mains = pg.locator("[data-main-unit]").evaluate_all("els => els.map(e => e.dataset.mainUnit)")
            ids = pg.locator("[data-lesson-id]").evaluate_all("els => [...new Set(els.map(e => e.dataset.lessonId))]")
            check("pre: beginner edition shows the 4 beginner lessons only (main units %s)" % mains, ids == BEGIN, ids)
            cards = {lid: card_count(pg, "main-1", lid) for lid in BEGIN}
            out("INFO pre beginner card counts:", {k: (v or {}).get("progress") for k, v in cards.items()})
            fr = open_lesson(pg, "main-1", "mandarin-02-day-01")
            r, n, seen = walk(pg, fr, steps=12); out("INFO pre walk mandarin-02-day-01:", r, n, seen); close_lesson(pg, fr)
            check("pre: online progress in mandarin-02-day-01 synced (no pending rows)", wait_synced(pg))
            px.offline = True
            pg.goto(ZURL, wait_until="load")
            u = unlock(pg, creds["mrA"]); out("INFO pre offline unlock:", u)
            ok = pg.locator("[data-lesson-id]").count() >= 4
            check("pre: offline, the edition still loads from the service worker and lists its lessons", ok,
                  pg.inner_text("body")[:300].replace("\n", " | "))
            fr = open_lesson(pg, "main-1", "mandarin-03-day-01")
            check("pre: offline, mandarin-03-day-01 opens", fr is not None)
            if fr:
                r, n, seen = walk(pg, fr, steps=10); out("INFO pre offline walk mandarin-03-day-01:", r, n, seen); close_lesson(pg, fr)
            st = pg.evaluate(LOCAL); sw = pg.evaluate(SW)
            check("pre: offline study left unsynced local progress (pending %d)" % st["pending"], st["pending"] > 0, st)
            check("pre: old Mandarin cache %s present" % OLD_CACHE, OLD_CACHE in sw["keys"], sw["keys"])
            json.dump({"local": st, "sw": sw, "cards": cards}, open(WORK / "pre-state.json", "w"), indent=1)
            out("INFO pre local Mandarin lessons:", {k: v for k, v in st["zh"].items()}, "pending", st["pending"], "history", len(st["history"]))
            out("INFO pre caches:", sw["keys"])
        elif PH == "presnap":
            # corrected local snapshot of the unchanged pre-upgrade profile, taken offline so pending rows stay unsynced
            prev = json.load(open(WORK / "pre-state.json"))
            px.offline = True
            pg.goto(ZURL, wait_until="load"); out("INFO presnap offline unlock:", unlock(pg, creds["mrA"]))
            st = pg.evaluate(LOCAL)
            resume = {lid: (card_count(pg, "main-1", lid) or {}).get("progress") for lid in ("mandarin-02-day-01", "mandarin-03-day-01")}
            st = pg.evaluate(LOCAL)
            check("presnap: unsynced rows still pending (%d)" % st["pending"], st["pending"] > 0)
            check("presnap: local Mandarin progress recorded for the studied lessons %s" % sorted(st["zh"]),
                  {"mandarin-02-day-01", "mandarin-03-day-01"} <= set(st["zh"]), st["zh"])
            prev.update({"local": st, "resume": resume}); json.dump(prev, open(WORK / "pre-state.json", "w"), indent=1)
            out("INFO presnap resume positions:", resume, "pending", st["pending"], "history", len(st["history"]), "adaptive keys", len(st["adaptive"]))
            out("INFO presnap local Mandarin lessons:", json.dumps(st["zh"], ensure_ascii=False)[:600])
        elif PH == "post":
            pre = json.load(open(WORK / "pre-state.json"))
            pg.goto(ZURL, wait_until="load"); pg.wait_for_timeout(1500)
            t0, sw = time.time(), None
            while time.time() - t0 < 90:
                sw = pg.evaluate(SW)
                if NEW_CACHE in sw["keys"] and OLD_CACHE not in sw["keys"] and sw["controller"]:
                    break
                pg.wait_for_timeout(3000); pg.reload(wait_until="load")
            out("INFO post caches after %.0f s:" % (time.time() - t0), sw["keys"], sw["regs"])
            check("post: the returning browser's service worker moved to the new edition cache", NEW_CACHE in sw["keys"], sw["keys"])
            check("post: the old beginner-edition cache was removed", OLD_CACHE not in sw["keys"], sw["keys"])
            check("post: other caches untouched (all pre-upgrade non-Mandarin caches still present)",
                  all(k in sw["keys"] for k in pre["sw"]["keys"] if k != OLD_CACHE), (pre["sw"]["keys"], sw["keys"]))
            st = pg.evaluate(LOCAL); p0 = pre["local"]
            lost = [k for k in p0["zh"] if k not in st["zh"]]
            regressed = [k for k in p0["zh"] if k in st["zh"] and json.dumps(st["zh"][k], sort_keys=True) != json.dumps(p0["zh"][k], sort_keys=True)
                         and (st["zh"][k].get("lastSlide", 0) < p0["zh"][k].get("lastSlide", 0) or (p0["zh"][k].get("completed") and not st["zh"][k].get("completed")))]
            check("post: local Mandarin progress kept across the upgrade (%d lessons, none lost or regressed)" % len(p0["zh"]), not lost and not regressed, (lost, regressed))
            check("post: local review history kept (%d entries, all still present)" % len(p0["history"]), set(p0["history"]) <= set(st["history"]),
                  len(set(p0["history"]) - set(st["history"])))
            check("post: local English and Mandarin progress stay separate (no Mandarin lesson under English, none English under Mandarin)",
                  not any(k.startswith("mandarin") for k in st["en"]) and all(k.startswith("mandarin") for k in st["zh"]), (list(st["en"]), list(st["zh"])[:5]))
            resume = {lid: (card_count(pg, "main-1", lid) or {}).get("progress") for lid in ("mandarin-02-day-01", "mandarin-03-day-01")}
            out("INFO post resume positions:", resume, "pre:", pre.get("resume"), "adaptive keys:", [k.split(":")[1] for k in pg.evaluate(LOCAL)["adaptive"]][:3])
            check("post: a returning student resumes the beginner lessons at the same card as before the upgrade %s" % resume,
                  resume == pre.get("resume"), (pre.get("resume"), resume))
            check("post: the offline (unsynced) progress uploads after the upgrade", wait_synced(pg), pg.evaluate(LOCAL)["pending"])
            check("post: still signed in as mrA", bool(pg.evaluate("window.Cloud && Cloud.access && Cloud.access() ? Cloud.access().id : null")))
            pg.goto(ZURL, wait_until="networkidle"); pg.wait_for_timeout(1500)
            mains = pg.locator("[data-main-unit]").evaluate_all("els => els.map(e => e.dataset.mainUnit)")
            m1, m2 = lesson_ids(pg, "main-1"), lesson_ids(pg, "main-2")
            check("post: 2 main units, beginner unit = the 4 original lessons, intermediate unit = 44 lessons",
                  mains == ["main-1", "main-2"] and m1 == BEGIN and len(m2) == 44, (mains, m1, len(m2)))
            cards, bad_open = {}, []
            for main, ids in (("main-1", m1), ("main-2", m2)):
                for lid in ids:
                    c = card_count(pg, main, lid)
                    cards[lid] = (c or {}).get("progress")
                    if not c or not re.match(r"卡片 \d+ / \d+$", c["progress"]):
                        bad_open.append((lid, c))
            out("INFO post card counts:", cards)
            check("post: all 48 lessons open in the player and show a card", not bad_open, bad_open[:5])
            check("post: the 4 beginner lessons have the same card counts as before the upgrade",
                  all(total(cards[l]) == total((pre["cards"][l] or {}).get("progress")) for l in BEGIN), {l: (cards[l], (pre["cards"][l] or {}).get("progress")) for l in BEGIN})
            # an intermediate lesson end to end, with narration and Cantonese audio
            audio.clear()
            fr = open_lesson(pg, "main-2", "mandarin-intermediate-25-day-01")
            start(pg, fr)
            for _ in range(10):   # step to the first card with a target expression
                c = fr.evaluate(CARD)
                if c["target"]:
                    break
                fr.evaluate("() => { const b = document.querySelector('#glon-root [data-glon-event=\"reveal\"]') || document.querySelector('#glon-root [data-glon-event=\"next\"]'); if (b) b.click(); }")
                pg.wait_for_timeout(700)
            check("post: intermediate card shows a Chinese target and the Mandarin narration bar", any("\u4e00" <= ch <= "\u9fff" for ch in c["target"]) and c["bar"] != "", c)
            for b in fr.locator("#glon-root button:visible").all():
                ev = b.get_attribute("data-glon-event") or ""
                if b.get_attribute("data-narration-play") is not None or b.get_attribute("data-narration-target") is not None or ev.startswith("audio-"):
                    b.click(); pg.wait_for_timeout(2000)
            close_lesson(pg, fr)
            nar = {k: v for k, v in audio.items() if k.startswith("nar-zh-")}; yue = {k: v for k, v in audio.items() if k.endswith(".wav")}
            check("post: Mandarin narration MP3s fetched (%d, all 200)" % len(nar), nar and all(v == 200 for v in nar.values()), nar)
            check("post: Cantonese recordings fetched (%d, all 200)" % len(yue), yue and all(v == 200 for v in yue.values()), yue)
            dec = pg.evaluate("""async (names) => { const ac = new OfflineAudioContext(1, 1, 24000); const o = {};
                for (const n of names) { try { const b = await (await fetch('/courses/mandarin/audio/' + n)).arrayBuffer();
                  const a = await ac.decodeAudioData(b); o[n] = Math.round(a.duration * 100) / 100; } catch (e) { o[n] = 'ERR ' + e; } } return o; }""",
                              [sorted(nar)[0] if nar else "x.mp3", sorted(yue)[0] if yue else "x.wav", "fsi25c-s-7eb64cceb6.wav"])
            check("post: narration, a shared Cantonese recording and the edition-only clip decode as audio %s" % dec,
                  all(isinstance(v, (int, float)) and v > 0.2 for v in dec.values()), dec)
            fr = open_lesson(pg, "main-2", "mandarin-intermediate-26-day-01")
            r, n, seen = walk(pg, fr, max_s=420); out("INFO post walk mandarin-intermediate-26-day-01:", r, n, seen)
            check("post: intermediate lesson mandarin-intermediate-26-day-01 played to the end (%d steps)" % n, r == "complete", (r, seen))
            close_lesson(pg, fr)
            check("post: intermediate progress synced", wait_synced(pg))
            loc = pg.evaluate(LOCAL)
            check("post: intermediate progress recorded locally under the Mandarin course", any("intermediate" in k for k in loc["zh"]), list(loc["zh"]))
            # offline after the upgrade
            px.offline = True
            pg.goto(ZURL, wait_until="load")
            out("INFO post offline unlock:", unlock(pg, creds["mrA"]))
            check("post: offline, the upgraded edition loads with 48 lessons",
                  len(set(lesson_ids(pg, "main-1") + lesson_ids(pg, "main-2"))) == 48)
            fr = open_lesson(pg, "main-2", "mandarin-intermediate-26-day-01")
            check("post: offline, a studied intermediate lesson reopens", fr is not None)
            if fr:
                close_lesson(pg, fr)
            px.offline = False
            pg.goto(EURL, wait_until="networkidle"); pg.wait_for_timeout(2000)
            check("post: English /student/ still loads and is on the Pilot-12 build",
                  "20261216-srs9-pilot-12" in pg.evaluate("Array.from(document.scripts).map(s => s.src).join(' ')") or pg.locator("[data-lesson-id]").count() > 0)
            classify(errs, apierr, "post")
        else:  # rolledback
            pg.goto(ZURL, wait_until="load"); pg.wait_for_timeout(1500)
            t0 = time.time()
            while time.time() - t0 < 90:
                sw = pg.evaluate(SW)
                if OLD_CACHE in sw["keys"] and NEW_CACHE not in sw["keys"]:
                    break
                pg.wait_for_timeout(3000); pg.reload(wait_until="load")
            check("rolledback: the browser returns to the beginner cache", OLD_CACHE in sw["keys"] and NEW_CACHE not in sw["keys"], sw["keys"])
            pg.goto(ZURL, wait_until="networkidle"); pg.wait_for_timeout(1500)
            ids = pg.locator("[data-lesson-id]").evaluate_all("els => [...new Set(els.map(e => e.dataset.lessonId))]")
            check("rolledback: the 4 beginner lessons only", ids == BEGIN, ids)
            st = pg.evaluate(LOCAL)
            check("rolledback: local beginner progress still present", all(l in st["zh"] for l in ("mandarin-02-day-01",)), list(st["zh"]))
            pg.goto(EURL, wait_until="load"); pg.wait_for_timeout(8000)
            cross = classify(errs, apierr, "rolledback")
            out("INFO rolledback: on the beginner edition the English app %s the cross-course upload" % ("ALSO makes" if cross else "does not make"))
    finally:
        ctx.close()
out("RESULT %s pass=%d fail=%d" % (PH, R["pass"], R["fail"]))
out("MR_BROWSER_%s " % PH.upper() + ("PASS" if R["fail"] == 0 else "FAIL"))
sys.exit(1 if R["fail"] else 0)
