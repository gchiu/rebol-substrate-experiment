#!/usr/bin/env python3
"""A learner whose history for one long sentence item reaches 40 events (row > 8,192 bytes):
does the rest of their study still upload?  usage: oversize_row.py WORK USER LONGKEY"""
import json, os, random, sys, time, uuid
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
import gl, browser as B
work, user, key = sys.argv[1], sys.argv[2], sys.argv[3]
acc = gl.accounts(work); today = int(time.time() // 86400)
evs = [{"id": "ev-" + str(uuid.uuid4()), "ts": today - 40 + i, "itemKey": key, "modality": ["reading", "listening", "recall"][i % 3],
        "rating": 2, "interval": 1, "due": today - 39 + i} for i in range(40)]
items = {key: {m: {"interval": 1, "ease100": 250, "reps": 13, "due": today + 30, "lapses": 0, "history": []} for m in ("reading", "listening", "recall")}}
seeded = json.load(open(os.path.join(work, "seeded.json"))) if os.path.exists(os.path.join(work, "seeded.json")) else {}
seeded[user] = {"events": 40, "again": 0}; json.dump(seeded, open(os.path.join(work, "seeded.json"), "w"))
with B.sync_playwright() as p:
    br, ctx = B.context(p, "desktop"); pg = ctx.new_page(); B.sign_in(pg, user, acc[user])
    led = B.Ledger(os.path.join(work, "ledger.jsonl"), user, "oversize")
    B.complete_lesson(pg, "fsi-01-day-01", led)
    B.wait_synced(pg, 120)
    pg.evaluate("""([evs, items]) => { const L = window.Learner; const all = L.loadProfiles(); const sid = Object.keys(localStorage).find(k => k.startsWith('glon-cloud-profile-v1:'));
      const p = all.find(x => x.id === localStorage.getItem(sid)); p.history = (p.history || []).concat(evs); Object.assign(p.items, items); L.saveProfiles(all); }""", [evs, items])
    pg.reload(wait_until="networkidle"); pg.wait_for_timeout(8000)
    n, _ = B.review(pg, 15, random.Random(9), led, pace=(400, 700))
    pg.wait_for_timeout(60000)
    st = B.local_state(pg)
    print("graded", n, "pending", st["pending"], "status", repr(st["status"]), "lastError", pg.evaluate("window.Cloud.debug.lastError"))
    br.close()
