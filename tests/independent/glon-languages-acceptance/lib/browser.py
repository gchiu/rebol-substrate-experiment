# Browser helpers: drive the real student app as a learner would.
# Every grade and every observed "Lesson complete" screen is written to an
# independent JSONL ledger, so persisted server data can be checked against
# what the test actually did rather than against the app's own local state.
import json, os, random, re, time

from playwright.sync_api import sync_playwright  # noqa: F401  (re-exported for scripts)

import gl

APP = gl.BASE + "/student/"

# Polls the visible cloud status and this student's pending set every 100 ms.
# A violation is a sample where the UI says "Synced." while changes are pending.
STATUS_PROBE = """
(() => {
  window.__gla = {samples: 0, violations: 0, maxPending: 0, worst: '', streak: 0, maxStreak: 0};
  setInterval(() => {
    try {
      const el = document.querySelector('.cloud-status');
      const text = el ? el.textContent : '';
      let pending = 0;
      for (let i = 0; i < localStorage.length; i++) {
        const k = localStorage.key(i);
        if (k && k.startsWith('glon-cloud-pending-v1:')) {
          try { pending += (JSON.parse(localStorage.getItem(k)) || []).length; } catch (e) {}
        }
      }
      window.__gla.samples++;
      if (pending > window.__gla.maxPending) window.__gla.maxPending = pending;
      if (text.trim() === 'Synced.' && pending > 0) { window.__gla.violations++; window.__gla.worst = pending + ' pending'; window.__gla.streak++; if (window.__gla.streak > window.__gla.maxStreak) window.__gla.maxStreak = window.__gla.streak; } else { window.__gla.streak = 0; }
    } catch (e) {}
  }, 100);
})();
"""

LOCAL_STATE = """(() => {
  const all = JSON.parse(localStorage.getItem('glon-l3-profiles-v1') || '[]');
  const sid = Object.keys(localStorage).find(k => k.startsWith('glon-cloud-profile-v1:'));
  const id = sid ? localStorage.getItem(sid) : localStorage.getItem('glon-cloud-profile-v1');
  const p = all.find(x => x.id === id) || all[0] || {};
  const c = (p.courses || []).find(x => x.courseId === 'cantonese-foundations') || {};
  const pend = Object.keys(localStorage).filter(k => k.startsWith('glon-cloud-pending-v1:'))
                 .reduce((n, k) => n + (JSON.parse(localStorage.getItem(k) || '[]').length), 0);
  let bytes = 0; for (let i = 0; i < localStorage.length; i++) { const k = localStorage.key(i); bytes += k.length + (localStorage.getItem(k) || '').length; }
  return {ids: (p.history || []).map(h => h.id || null), again: (p.history || []).filter(h => h.rating === 0).length,
          items: p.items || {}, lessons: c.lessonProgress || {}, pending: pend, storageChars: bytes,
          status: (document.querySelector('.cloud-status') || {}).textContent || '',
          probe: window.__gla || null};
})()"""


class Ledger:
    def __init__(self, path, user, device):
        self.f = open(path, "a")
        self.user, self.device = user, device

    def add(self, kind, **kw):
        rec = {"t": time.time(), "user": self.user, "device": self.device, "kind": kind}
        rec.update(kw)
        self.f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        self.f.flush()


def context(p, device="desktop", storage_state=None):
    br = p.chromium.launch()
    dev = p.devices["iPhone 13"] if device == "phone" else {"viewport": {"width": 1280, "height": 900}}
    kw = dict(ignore_https_errors=os.environ.get("GLA_VERIFY_TLS") != "1", http_credentials={"username": gl.SITE[0], "password": gl.SITE[1]}, **dev)
    if storage_state:
        kw["storage_state"] = storage_state
    ctx = br.new_context(**kw)
    ctx.add_init_script(STATUS_PROBE)
    return br, ctx


def latency(ctx, page, ms):
    if not ms:
        return
    cdp = ctx.new_cdp_session(page)
    cdp.send("Network.enable")
    cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": ms, "downloadThroughput": -1, "uploadThroughput": -1})


def sign_in(pg, user, password, wait_ms=9000):
    pg.goto(APP, wait_until="networkidle")
    pg.wait_for_timeout(2000)
    if pg.locator("input[placeholder=Username]").count():
        pg.fill("input[placeholder=Username]", user)
        pg.fill("input[placeholder=Password]", password)
        pg.locator("button", has_text="Sign in").first.click()
        pg.wait_for_timeout(wait_ms)
        # The app reloads itself once after signing in; wait for the reloaded page to finish loading cloud progress.
        t0 = time.time()
        while time.time() - t0 < 300:
            try:
                st = pg.evaluate("window.Cloud ? window.Cloud.status() : ''")
                if st.startswith("Cloud progress loaded") or st in ("Synced.", "Syncing…") or st.startswith("Cloud save pending"):
                    break
            except Exception:  # noqa: BLE001 - navigation in progress
                pass
            pg.wait_for_timeout(1000)
        pg.wait_for_load_state("networkidle")


def sign_out(pg):
    b = pg.locator("button:visible", has_text="Sign out")
    if b.count():
        b.first.click()
        pg.wait_for_timeout(1500)


ORDER = ["#goals-start", "Show the answer", "Show the text", "Show the sentence", "Show the meaning",
         "I said it", "I remembered it", "Continue"]


def complete_lesson(pg, lid, ledger=None, max_s=240, log=print):
    """Walk a lesson to its 'Lesson complete' screen. Returns True when that screen was seen."""
    c = pg.locator(f'button.circle[data-lesson-id="{lid}"]')
    if not c.count():
        log("no lesson circle", lid)
        return False
    pg.evaluate("[...document.querySelectorAll('.chapter-lessons.hidden')].forEach(x=>x.classList.remove('hidden'))")
    c.first.evaluate("e=>e.click()")
    pg.wait_for_timeout(3000)
    t0, done = time.time(), False
    while time.time() - t0 < max_s:
        fr = pg.frame(name="lesson-frame")
        if fr is None:
            pg.wait_for_timeout(500)
            continue
        try:
            txt = fr.evaluate("document.body.innerText")
        except Exception:  # noqa: BLE001 - frame navigating
            pg.wait_for_timeout(500)
            continue
        if "Lesson complete" in txt:
            done = True
            break
        tiles = fr.locator(".chips > .build-tile:visible")
        if tiles.count():
            try:
                tiles.first.click(timeout=1500)
            except Exception:  # noqa: BLE001
                pass
            pg.wait_for_timeout(200)
            continue
        for o in ORDER:
            loc = fr.locator(o) if o.startswith("#") else fr.locator("button:visible", has_text=o)
            try:
                if loc.count() and loc.first.is_visible():
                    loc.first.click(timeout=2000)
                    break
            except Exception:  # noqa: BLE001
                pass
        pg.wait_for_timeout(600)
    pg.wait_for_timeout(1200)
    if done and ledger:
        ledger.add("complete", lesson=lid)
    for _ in range(3):
        if not pg.locator("#lesson-frame").is_visible():
            break
        try:
            pg.frame(name="lesson-frame").locator("button:visible", has_text="✕").first.click(timeout=2000)
        except Exception:  # noqa: BLE001
            try:
                pg.click("#lesson-cancel", timeout=2000)
            except Exception:  # noqa: BLE001
                pass
        pg.wait_for_timeout(1500)
    log("lesson", lid, "complete" if done else "NOT-COMPLETE", round(time.time() - t0), "s")
    return done


def review(pg, target, rnd, ledger=None, weights=(0.6, 0.15, 0.25), pace=(900, 1500), log=print, stop_at=None):
    """Grade up to `target` review cards: ratings 2 (remembered), 1 (hard), 0 (again)."""
    grades = {0: 0, 1: 0, 2: 0}
    n, idle = 0, 0
    try:
        pg.click("#tab-review", timeout=5000)
        pg.wait_for_timeout(800)
        pg.click("#review-start", timeout=3000)
    except Exception:  # noqa: BLE001
        pass
    while n < target and idle < 40 and not (stop_at and time.time() > stop_at):
        pg.wait_for_timeout(300)
        show = pg.locator("#review-show:visible")
        if show.count():
            try:
                card = pg.evaluate("(document.querySelector('.review-card')||{}).innerText||''")[:80].replace("\n", " / ")
                show.click(timeout=3000)
            except Exception:  # noqa: BLE001
                idle += 1
                continue
            pg.wait_for_timeout(250)
            r = rnd.choices([2, 1, 0], weights)[0]
            b = pg.locator(f'button[data-r="{r}"]:visible')
            if b.count():
                try:
                    b.first.click(timeout=3000)
                except Exception:  # noqa: BLE001
                    idle += 1
                    continue
                n += 1
                grades[r] += 1
                idle = 0
                if ledger:
                    ledger.add("grade", rating=r, card=card)
                pg.wait_for_timeout(rnd.randint(*pace))
                continue
        again = pg.locator("#review-again:visible")
        if again.count():
            txt = pg.evaluate("(document.querySelector('.review-summary')||{}).innerText||''")
            if re.search(r"\b0 review items? remain", txt):
                log("nothing due")
                break
            try:
                again.click(timeout=3000)
            except Exception:  # noqa: BLE001
                pass
            pg.wait_for_timeout(1200)
            continue
        try:
            st = pg.locator("#review-start:visible")
            if st.count():
                st.click(timeout=3000)
                pg.wait_for_timeout(1200)
                idle += 1
                continue
            if pg.locator("#tab-review:visible").count():
                pg.click("#tab-review", timeout=3000)
                pg.wait_for_timeout(800)
        except Exception:  # noqa: BLE001
            pass
        idle += 1
        pg.wait_for_timeout(1000)
    return n, grades


def wait_synced(pg, timeout_s=120):
    """Wait until this device has no pending rows. Returns seconds waited, or None on timeout."""
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        s = pg.evaluate(LOCAL_STATE)
        if s["pending"] == 0:
            return round(time.time() - t0, 1)
        pg.wait_for_timeout(1000)
    return None


def local_state(pg):
    return pg.evaluate(LOCAL_STATE)


def logger(path):
    f = open(path, "a")

    def log(*a):
        s = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a)
        print(s, flush=True)
        f.write(s + "\n")
        f.flush()
    return log
