#!/usr/bin/env python3
"""SRS8 probe: a copy of ../srs7/growth.py whose seeded events carry SRS8-format ids
(ev-<profile id>-...), the form the SRS8 app writes itself.  Run beside the
unchanged baseline (which seeds legacy ev-<uuid> ids) to separate the 10,000-review
result from the legacy-ownership defect (P2).

Long-term growth: give an account N accumulated reviews, then study, sync,
restore in a fresh browser and reconcile two devices.

usage: growth_s8ids.py WORK USER N SEED KEYSOURCE_USER [--latency MS]
The N historical events are written into the signed-in learner's local profile
through the app's own Learner API (window.Learner.saveProfiles), so the app's
own cloud.js uploads them exactly as it would after offline study.  Item keys
are the course's real SRS keys, taken from KEYSOURCE_USER's server rows (an
account that completed every lesson).  Nothing in the app is changed.
"""
import argparse, json, os, random, sys, time, uuid
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import gl, browser as B

ap = argparse.ArgumentParser()
ap.add_argument("work"); ap.add_argument("user"); ap.add_argument("n", type=int); ap.add_argument("seed", type=int)
ap.add_argument("keysource"); ap.add_argument("--latency", type=int, default=0)
ap.add_argument("--keyfile", default="", help="JSON list of item keys to use instead of the key-source account's")
ap.add_argument("--max-days", type=int, default=3650)
a = ap.parse_args()
acc = gl.accounts(a.work)
log = B.logger(os.path.join(a.work, f"growth-{a.user}.log"))
rnd = random.Random(a.seed)
ks = gl.Student(a.keysource, acc[a.keysource]); ks.login(); _, rows = ks.sync()
keys = json.load(open(a.keyfile)) if a.keyfile else sorted(gl.server_summary(rows)["items"])
log("real item keys", len(keys), "longest bytes", max(len(k.encode()) for k in keys))

# Due-driven history generated in the page with the app's own scheduler
# (window.__schedule): every card is reviewed only on or after its due day,
# up to 60 reviews a day; ratings 70% remembered, 15% hard, 15% again, and an
# "again" card is seen once more that day.  The history then ends today.
SIM = """([keys, n, seed, maxDays, st, maxCalls]) => {
  // st carries the simulation between page loads: the page's scheduler halts
  // after 4,083 calls, so the generator reloads the page every maxCalls calls.
  let x = st ? st.x : (seed >>> 0); const rnd = () => ((x = (Math.imul(x, 1664525) + 1013904223) >>> 0) / 4294967296);
  const cards = st ? st.cards : []; if (!st) for (const k of keys) for (const m of ['reading', 'listening', 'recall']) cards.push({k, m, s: [0, 250, 0, 0]});
  const ev = []; let day = st ? st.day : 0; let overflow = 0; let calls = 0; let made = st ? st.made : 0; let pos = st ? st.pos : 0;
  const hex = () => { let h = ''; for (let i = 0; i < 32; i++) h += Math.floor(rnd() * 16).toString(16); return h; };
  while (made < n && day < maxDays && calls < maxCalls) {
    const due = cards.filter(c => c.s[3] <= day);
    let today = pos;
    for (const c of due.slice(pos)) {
      if (made >= n || today >= 60 || calls >= maxCalls) break;
      const u = rnd(); const r = u < 0.70 ? 2 : u < 0.85 ? 1 : 0;
      for (const g of (r === 0 ? [0, 2] : [r])) {
        try { c.s = window.__schedule(c.s, g, day); } catch (e) { overflow++; break; }
        calls++; made++;
        ev.push({id: 'ev-' + hex(), ts: day, itemKey: c.k, modality: c.m, rating: g, interval: c.s[0], due: c.s[3]});
      }
      today++;
    }
    if (calls >= maxCalls && made < n) { pos = today; break; }
    pos = 0; day++;
  }
  return {events: ev, days: day, overflow, state: {x, cards, day, made, pos}};
}"""
led = B.Ledger(os.path.join(a.work, "ledger.jsonl"), a.user, "growth")
res = {"user": a.user, "n": a.n, "latency": a.latency}

INJECT = """([evs, items]) => {
  const L = window.Learner;
  const all = L.loadProfiles();
  const sid = Object.keys(localStorage).find(k => k.startsWith('glon-cloud-profile-v1:'));
  const p = all.find(x => x.id === localStorage.getItem(sid));
  for (const e of evs) e.id = 'ev-' + p.id + '-' + e.id.slice(3);   // SRS8 own-event id format
  p.history = (p.history || []).concat(evs);
  p.items = p.items || {};
  // Final card states come from the generator, so injecting makes no scheduler calls.
  for (const [k, mods] of Object.entries(items)) { p.items[k] = p.items[k] || {}; for (const [m, s] of Object.entries(mods)) p.items[k][m] = s; }
  L.ensureItemHistories(p);
  const t = performance.now();
  L.saveProfiles(all);
  return {ms: performance.now() - t, history: p.history.length};
}"""

with B.sync_playwright() as p:
    # Device 1: sign in, receive the accumulated history, upload it.
    br, ctx = B.context(p, "desktop")
    pg = ctx.new_page()
    puts = []
    pg.on("response", lambda r: puts.append((r.status, r.request.post_data and len(r.request.post_data.encode()) or 0))
          if ("/api/lesson" in r.url and r.request.method == "PUT") else None)
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    B.sign_in(pg, a.user, acc[a.user])
    events, st, fails = [], None, 0
    while True:
        sim = pg.evaluate(SIM, [keys, a.n, a.seed, a.max_days, st, 3500])
        events += sim["events"]; st = sim["state"]; fails += sim["overflow"]
        if len(events) >= a.n or sim["days"] >= a.max_days or not sim["events"]:
            break
        pg.reload(wait_until="networkidle"); pg.wait_for_timeout(4000)   # fresh scheduler instance
    sim["overflow"] = fails
    today = int(time.time() // 86400); shift = today - (sim["days"] - 1)
    for e in events:
        e["ts"] += shift; e["due"] += shift
    again = sum(1 for e in events if e["rating"] == 0)
    per = {}
    for e in events:
        per[e["itemKey"] + "/" + e["modality"]] = per.get(e["itemKey"] + "/" + e["modality"], 0) + 1
    res.update(scheduler_failures=sim["overflow"], days_of_study=sim["days"], cards=len(per), max_events_per_card=max(per.values()), again=again)
    log(f"generated {len(events)} due-driven events over {sim['days']} days; again {again}; max per card {max(per.values())}")
    seeded = json.load(open(os.path.join(a.work, "seeded.json"))) if os.path.exists(os.path.join(a.work, "seeded.json")) else {}
    seeded[a.user] = {"events": len(events), "again": again}
    json.dump(seeded, open(os.path.join(a.work, "seeded.json"), "w"))
    items = {}
    for c in st["cards"]:
        s0 = c["s"]
        items.setdefault(c["k"], {})[c["m"]] = {"interval": s0[0], "ease100": s0[1], "reps": s0[2], "due": s0[3] + shift,
                                                "lapses": sum(1 for e in events if e["itemKey"] == c["k"] and e["modality"] == c["m"] and e["rating"] == 0), "history": []}
    items = {k: v for k, v in items.items() if any(e["itemKey"] == k for e in events)}
    pg.reload(wait_until="networkidle"); pg.wait_for_timeout(5000)
    t0 = time.time()
    inj = pg.evaluate(INJECT, [events, items])
    w = B.wait_synced(pg, 1800)
    res["upload_s"] = round(time.time() - t0, 1); res["upload_wait"] = w
    res["upload_puts"] = len(puts); res["upload_non200"] = [s for s, _ in puts if s != 200]
    res["largest_put_body"] = max((b for _, b in puts), default=0)
    res["inject_save_ms"] = round(inj["ms"])
    st = B.local_state(pg); res["upload_status"] = st["status"]; res["storage_chars"] = st["storageChars"]
    log("upload", json.dumps({k: res[k] for k in ("upload_s", "upload_puts", "upload_non200", "largest_put_body", "upload_status", "storage_chars")}))
    s = gl.Student(a.user, acc[a.user]); s.login(); t = time.time(); _, rows = s.sync()
    sm = gl.server_summary(rows)
    res.update(server_events_after_upload=sm["events"], server_rows=sm["rows"], sync_pages=s.pages,
               api_full_sync_s=round(time.time() - t, 2), max_row_bytes=sm["max_row_bytes"])
    log("server", sm["events"], "events", sm["rows"], "rows", s.pages, "pages", res["api_full_sync_s"], "s; max row", sm["max_row_bytes"])
    br.close()

    # Device 2: fresh browser restore, optional latency, then study 20 cards.
    br2, ctx2 = B.context(p, "phone")
    pg2 = ctx2.new_page()
    pg2.on("pageerror", lambda e: errs.append(str(e)))
    B.latency(ctx2, pg2, a.latency)
    t = time.time()
    B.sign_in(pg2, a.user, acc[a.user], wait_ms=1000)
    pg2.wait_for_timeout(3000)
    while time.time() - t < 900:
        try:
            s2 = B.local_state(pg2)
        except Exception:  # noqa: BLE001 - the app reloads itself once after sign-in
            pg2.wait_for_timeout(1000); continue
        if s2["status"].startswith("Cloud progress loaded") or s2["status"] == "Synced.":
            break
        pg2.wait_for_timeout(500)
    res["restore_s"] = round(time.time() - t, 1); res["restore_status"] = s2["status"]
    res["restored_events"] = len(s2["ids"]); res["restored_unique"] = len(set(s2["ids"]))
    log("restore", res["restore_s"], "s", s2["status"], res["restored_events"], "events")
    res["scheduler_after_restore"] = pg2.evaluate("() => { try { window.__schedule([0,250,0,0], 2, 1); return 'working'; } catch (e) { return 'FAILED: ' + String(e).slice(0, 60); } }")
    log("scheduler after restore:", res["scheduler_after_restore"])
    gstart = time.time()
    n, g = B.review(pg2, 20, rnd, led, pace=(400, 700), log=log)
    res["study_grades"] = n; res["study_s"] = round(time.time() - gstart, 1)
    t = time.time(); res["study_sync_wait"] = B.wait_synced(pg2, 900)
    s2 = B.local_state(pg2); res["study_status"] = s2["status"]
    log("study", n, "grades in", res["study_s"], "s; synced after", res["study_sync_wait"], s2["status"])
    json.dump(ctx2.storage_state(), open(os.path.join(a.work, f"growth-{a.user}-state.json"), "w"))
    br2.close()

    # Two devices grading at the same time (device 1 reopened from scratch, device 2 from its storage).
    import threading
    out = {}
    def dev(name, state, seed):
        with B.sync_playwright() as q:
            b, c = B.context(q, "desktop", storage_state=state)
            pgx = c.new_page()
            if not state:
                B.sign_in(pgx, a.user, acc[a.user])
            else:
                pgx.goto(B.APP, wait_until="networkidle", timeout=180000); pgx.wait_for_timeout(4000)
            lx = B.Ledger(os.path.join(a.work, "ledger.jsonl"), a.user, name)
            nn, _ = B.review(pgx, 15, random.Random(seed), lx, pace=(300, 600), log=log)
            out[name] = (nn, B.wait_synced(pgx, 900), B.local_state(pgx)["status"])
            b.close()
    th = [threading.Thread(target=dev, args=("devA", None, a.seed + 1)),
          threading.Thread(target=dev, args=("devB", os.path.join(a.work, f"growth-{a.user}-state.json"), a.seed + 2))]
    [x.start() for x in th]; [x.join() for x in th]
    res["two_devices"] = out
    log("two devices", out)
res["page_errors"] = errs[:5]
json.dump(res, open(os.path.join(a.work, f"growth-{a.user}.json"), "w"), indent=1)
log("GROWTH", json.dumps(res))
