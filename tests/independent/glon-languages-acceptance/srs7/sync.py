#!/usr/bin/env python3
"""Extended synchronisation scenarios (one fresh account per scenario).

usage: sync.py WORK SCENARIO [SCENARIO ...]
  three      three devices grading the same account at once
  offline    a device studies 40 cards offline (and is closed/reopened offline), then returns
  clocks     devices whose clocks are 3 days ahead and 2 days behind, plus same-day ties
  lostack    the server commits a save but the response is lost (several times)
  legacy     id-less legacy events (including identical repeats) survive restore and further study
  slide      last_slide merging versus revisiting earlier slides
  stale      two open devices: does a merged-in event survive the other device's next save
Each scenario prints PASS/FAIL lines and writes WORK/sync-SCENARIO.json.
"""
import json, os, random, sys, threading, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
import gl, browser as B

work = sys.argv[1]
LESSON = "fsi-01-day-01"
results = {}


PREFIX = os.environ.get("GLA_PREFIX", "s7") + "z"


def account(name):
    acc = gl.new_accounts(work, [name], PREFIX)
    return PREFIX + name, acc[PREFIX + name]


def items_equal(a, b):
    strip = lambda d: {k: {m: {f: v for f, v in s.items() if f != "history"} for m, s in mods.items()} for k, mods in d.items()}
    return strip(a) == strip(b)


def fresh_restore(p, user, pw):
    br, ctx = B.context(p, "desktop"); pg = ctx.new_page()
    B.sign_in(pg, user, pw); st = B.local_state(pg); br.close()
    return st


def device(p, user, pw, name, log, grades, seed, offset_days=0, storage=None, latency=0, lesson=None):
    br, ctx = B.context(p, "desktop" if seed % 2 else "phone", storage_state=storage)
    if offset_days:
        ctx.add_init_script("(() => { const o = %d * 86400000; const N = Date.now.bind(Date); Date.now = () => N() + o; })();" % offset_days)
    pg = ctx.new_page()
    if storage:
        pg.goto(B.APP, wait_until="networkidle"); pg.wait_for_timeout(4000)
    else:
        B.sign_in(pg, user, pw)
    B.latency(ctx, pg, latency)
    led = B.Ledger(os.path.join(work, "ledger.jsonl"), user, name)
    if lesson:
        B.complete_lesson(pg, lesson, led, log=log)
    n, _ = B.review(pg, grades, random.Random(seed), led, pace=(200, 500), log=log)
    w = B.wait_synced(pg, 300)
    st = B.local_state(pg)
    br.close()
    return n, w, st


def reconcile(user):
    import subprocess
    out = subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "reconcile.py"), work, user],
                         capture_output=True, text=True).stdout
    return out.splitlines()[0] if out else "no output"


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name, detail, flush=True)
    results.setdefault("checks", []).append((name, bool(cond), str(detail)[:300]))
    return cond


def s_three(p, log):
    u, pw = account("three")
    br, ctx = B.context(p, "desktop"); pg = ctx.new_page(); B.sign_in(pg, u, pw)
    led = B.Ledger(os.path.join(work, "ledger.jsonl"), u, "setup")
    B.complete_lesson(pg, LESSON, led, log=log); B.complete_lesson(pg, "fsi-01-day-02", led, log=log)
    B.wait_synced(pg); state = ctx.storage_state(); br.close()
    out = {}
    def run(i):
        with B.sync_playwright() as q:
            out[i] = device(q, u, pw, f"dev{i}", log, 25, 300 + i, storage=state if i == 0 else None, latency=1500 if i == 1 else 0)
    th = [threading.Thread(target=run, args=(i,)) for i in range(3)]
    [t.start() for t in th]; [t.join() for t in th]
    for i, (n, w, st) in out.items():
        check(f"three/dev{i} settled", w is not None and st["probe"]["violations"] == 0, f"graded {n} wait {w} status {st['status']} probe {st['probe']}")
    rec = reconcile(u); check("three/reconcile", rec.startswith("PASS"), rec)
    fr = fresh_restore(p, u, pw)
    s = gl.Student(u, pw); s.login(); _, rows = s.sync(); sm = gl.server_summary(rows)
    check("three/fresh restore matches server", len(fr["ids"]) == sm["events"] and sorted(fr["ids"]) == sorted(sm["ids"]), f"{len(fr['ids'])} vs {sm['events']}")


def s_offline(p, log):
    u, pw = account("offline")
    br, ctx = B.context(p, "phone"); pg = ctx.new_page(); B.sign_in(pg, u, pw)
    led = B.Ledger(os.path.join(work, "ledger.jsonl"), u, "offline-dev")
    for l in ("fsi-01-day-01", "fsi-01-day-02", "fsi-01-day-03"):
        B.complete_lesson(pg, l, led, log=log)
    B.wait_synced(pg)
    ctx.set_offline(True)
    n1, _ = B.review(pg, 20, random.Random(41), led, pace=(200, 400), log=log)
    st = B.local_state(pg)
    check("offline/no Synced. while offline", st["probe"]["violations"] == 0 and st["pending"] > 0, f"pending {st['pending']} status {st['status']!r}")
    path = os.path.join(work, "offline-state.json"); json.dump(ctx.storage_state(), open(path, "w")); br.close()
    # Meanwhile another device studies online.
    n_other, w_other, _ = device(p, u, pw, "online-dev", log, 15, 43)
    # Reopen the offline device still offline and keep studying, then go online.
    br, ctx = B.context(p, "phone", storage_state=path); ctx.set_offline(True); pg = ctx.new_page()
    try:
        pg.goto(B.APP, wait_until="load", timeout=15000)
        reopened = True
    except Exception as e:  # noqa: BLE001
        reopened = False; log("offline reopen failed (no service worker cache)", str(e)[:80])
    if not reopened:
        ctx.set_offline(False); pg.goto(B.APP, wait_until="networkidle"); pg.wait_for_timeout(1500); ctx.set_offline(True)
    pg.wait_for_timeout(3000)
    n2, _ = B.review(pg, 20, random.Random(42), led, pace=(200, 400), log=log)
    ctx.set_offline(False)
    pg.wait_for_timeout(2000)
    w = B.wait_synced(pg, 300); st = B.local_state(pg); br.close()
    check("offline/returns and syncs", w is not None, f"offline grades {n1}+{n2}, other {n_other}, wait {w}, status {st['status']!r}, reopened offline: {reopened}")
    rec = reconcile(u); check("offline/reconcile", rec.startswith("PASS"), rec)


def s_clocks(p, log):
    u, pw = account("clocks")
    br, ctx = B.context(p, "desktop"); pg = ctx.new_page(); B.sign_in(pg, u, pw)
    led = B.Ledger(os.path.join(work, "ledger.jsonl"), u, "setup")
    B.complete_lesson(pg, LESSON, led, log=log); B.wait_synced(pg); state = ctx.storage_state(); br.close()
    out = {}
    def run(i, off):
        with B.sync_playwright() as q:
            out[i] = device(q, u, pw, f"clock{off:+d}", log, 15, 500 + i, offset_days=off, storage=state if i == 0 else None)
    th = [threading.Thread(target=run, args=(i, off)) for i, off in enumerate((0, 3, -2))]
    [t.start() for t in th]; [t.join() for t in th]
    rec = reconcile(u); check("clocks/reconcile", rec.startswith("PASS"), rec)
    s = gl.Student(u, pw); s.login(); _, rows = s.sync(); sm = gl.server_summary(rows)
    days = sorted({h["ts"] for h in sm["hist"]}); today = int(time.time() // 86400)
    ties = {}
    for h in sm["hist"]:
        ties[(h["itemKey"], h["modality"], h["ts"])] = ties.get((h["itemKey"], h["modality"], h["ts"]), 0) + 1
    check("clocks/event days recorded as each device saw them", set(days) >= {today}, f"days relative to today: {[d - today for d in days]}; same-day ties on one item/modality: {sum(1 for v in ties.values() if v > 1)}")
    a, b = fresh_restore(p, u, pw), fresh_restore(p, u, pw)
    check("clocks/two fresh restores derive identical item states", items_equal(a["items"], b["items"]), "")
    check("clocks/fresh restore item states equal server item rows", items_equal(a["items"], {k: v for k, v in a["items"].items() if k in sm["items"]}) and items_equal({k: a["items"][k] for k in sm["items"] if k in a["items"]}, sm["items"]),
          "differences mean the server rows hold a state other than the replay")


def s_lostack(p, log):
    u, pw = account("lostack")
    br, ctx = B.context(p, "desktop"); pg = ctx.new_page(); B.sign_in(pg, u, pw)
    led = B.Ledger(os.path.join(work, "ledger.jsonl"), u, "lostack")
    B.complete_lesson(pg, LESSON, led, log=log); B.wait_synced(pg)
    lost = {"n": 0}
    def handler(route):
        if route.request.method == "PUT" and lost["n"] < 6 and random.random() < 0.5:
            resp = route.fetch()            # the server commits the write ...
            lost["n"] += 1
            log("lost ack after server status", resp.status)
            route.abort("connectionreset")  # ... but the browser never sees the answer
        else:
            route.continue_()
    pg.route("**/api/lesson?*", handler)
    n, _ = B.review(pg, 25, random.Random(61), led, pace=(300, 600), log=log)
    w = B.wait_synced(pg, 300); st = B.local_state(pg)
    check("lostack/converges", w is not None and st["probe"]["violations"] == 0, f"lost acks {lost['n']}, graded {n}, wait {w}, status {st['status']!r}, probe {st['probe']}")
    br.close()
    rec = reconcile(u); check("lostack/no duplicates or loss", rec.startswith("PASS"), rec)


def s_legacy(p, log):
    u, pw = account("legacy")
    br, ctx = B.context(p, "desktop"); pg = ctx.new_page(); B.sign_in(pg, u, pw)
    led = B.Ledger(os.path.join(work, "ledger.jsonl"), u, "legacy")
    B.complete_lesson(pg, LESSON, led, log=log); B.wait_synced(pg); br.close()
    s = gl.Student(u, pw); s.login(); _, rows = s.sync()
    srs_items = [r for r in rows if r["lesson"].startswith("__srs_") and not r["lesson"].startswith("__srs_h")]
    key = sorted(srs_items[0]["state"]["items"])[0]; rid = srs_items[0]["lesson"].replace("__srs_", "__srs_h_") + "_0"
    today = int(time.time() // 86400)
    legacy = [{"ts": today - 3, "itemKey": key, "modality": "reading", "rating": 2, "interval": 1, "due": today - 2}] * 2 + \
             [{"ts": today - 2, "itemKey": key, "modality": "reading", "rating": 0, "interval": 0, "due": today - 2}]
    existing = [r for r in rows if r["lesson"] == rid]
    st, b, _, _ = s.put(rid, {"items": {}, "history": legacy}, version=existing[0]["version"] if existing else 0, started=0)
    check("legacy/server accepts id-less events", st == 200, f"{st} {b[:80]!r}")
    seeded = json.load(open(os.path.join(work, "seeded.json"))) if os.path.exists(os.path.join(work, "seeded.json")) else {}
    seeded[u] = {"events": 3, "again": 1}; json.dump(seeded, open(os.path.join(work, "seeded.json"), "w"))
    n, w, st2 = device(p, u, pw, "legacy-dev", log, 12, 71)
    _, rows = s.sync(); sm = gl.server_summary(rows)
    check("legacy/identical repeats kept", sum(1 for h in sm["hist"] if not h.get("id") and h["rating"] == 2) == 2, f"null-id events on server {sm['null_ids']}")
    rec = reconcile(u); check("legacy/reconcile", rec.startswith("PASS"), rec)
    fr = fresh_restore(p, u, pw)
    check("legacy/fresh restore keeps them", sum(1 for i in fr["ids"] if i is None) == 3, f"null ids restored {sum(1 for i in fr['ids'] if i is None)}")


def s_slide(p, log):
    u, pw = account("slide")
    s = gl.Student(u, pw); s.login()
    st, b, _, _ = s.put("fsi-01-day-02", {"items": {}, "history": []}, version=0, slide=9)
    v = gl.js(b)["version"]
    st, b, _, _ = s.put("fsi-01-day-02", {"items": {}, "history": []}, version=v, slide=2)
    _, rows = s.sync(); r = [x for x in rows if x["lesson"] == "fsi-01-day-02"][0]
    check("slide/server keeps the furthest slide (revisit to 2 does not move it back)", r["last_slide"] == 9, f"after saving 9 then 2: last_slide {r['last_slide']}")
    br, ctx = B.context(p, "desktop"); pg = ctx.new_page(); B.sign_in(pg, u, pw)
    lp = B.local_state(pg)["lessons"].get("fsi-01-day-02", {})
    check("slide/new device resumes from furthest slide", lp.get("lastSlide") == 9, json.dumps(lp))
    br.close()


def s_stale(p, log):
    """Two devices open at the same time; A studies and syncs, then B studies.
    B's first conflict merges A's events into storage; does B's next save keep them?"""
    u, pw = account("stale")
    br, ctx = B.context(p, "desktop"); pg = ctx.new_page(); B.sign_in(pg, u, pw)
    led = B.Ledger(os.path.join(work, "ledger.jsonl"), u, "setup")
    B.complete_lesson(pg, LESSON, led, log=log); B.wait_synced(pg); state = ctx.storage_state(); br.close()
    bA, cA = B.context(p, "desktop", storage_state=state); pA = cA.new_page(); pA.goto(B.APP, wait_until="networkidle")
    bB, cB = B.context(p, "phone"); pB = cB.new_page(); B.sign_in(pB, u, pw)
    pA.wait_for_timeout(3000)
    lA = B.Ledger(os.path.join(work, "ledger.jsonl"), u, "devA"); lB = B.Ledger(os.path.join(work, "ledger.jsonl"), u, "devB")
    nA, _ = B.review(pA, 10, random.Random(81), lA, pace=(300, 500), log=log); wA = B.wait_synced(pA)
    sA = B.local_state(pA)
    nB, _ = B.review(pB, 10, random.Random(82), lB, pace=(300, 500), log=log); wB = B.wait_synced(pB)
    sB = B.local_state(pB)
    s = gl.Student(u, pw); s.login(); _, rows = s.sync(); sm = gl.server_summary(rows)
    lostA = set(i for i in sA["ids"] if i) - set(sm["ids"])
    check("stale/device A events survive device B studying", not lostA,
          f"A graded {nA} (synced after {wA}s, status {sA['status']!r}), B graded {nB} (synced after {wB}s, status {sB['status']!r}); "
          f"A's events missing on server: {len(lostA)}; B local events {len(sB['ids'])}")
    bA.close(); bB.close()
    rec = reconcile(u); check("stale/reconcile", rec.startswith("PASS"), rec)


SC = {"three": s_three, "offline": s_offline, "clocks": s_clocks, "lostack": s_lostack, "legacy": s_legacy, "slide": s_slide, "stale": s_stale}
with B.sync_playwright() as p:
    for name in sys.argv[2:]:
        results = {}
        log = B.logger(os.path.join(work, f"sync-{name}.log"))
        try:
            SC[name](p, log)
        except Exception as e:  # noqa: BLE001
            import traceback; traceback.print_exc()
            check(f"{name}/completed without exception", False, repr(e))
        json.dump(results, open(os.path.join(work, f"sync-{name}.json"), "w"), indent=1)
