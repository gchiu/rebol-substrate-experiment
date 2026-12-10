#!/usr/bin/env python3
"""Diagnose a mature-history upload: compare the app's in-memory pending set
(window.Cloud.pendingCount) with the persisted pending key, and record storage errors.
usage: diag_growth.py WORK USER N KEYSOURCE"""
import json, os, random, sys, time, uuid
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
import gl, browser as B
work, user, n, ksu = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
acc = gl.accounts(work)
ks = gl.Student(ksu, acc[ksu]); ks.login(); _, rows = ks.sync(); keys = sorted(gl.server_summary(rows)["items"])
rnd = random.Random(7); today = int(time.time() // 86400); span = max(30, n // 25)
w = [1 / (i + 1) ** 0.8 for i in range(len(keys))]; rnd.shuffle(w)
ev = [{"id": "ev-" + str(uuid.UUID(int=rnd.getrandbits(128), version=4)), "ts": today - span + int(i * span / n),
       "itemKey": rnd.choices(keys, w)[0], "modality": rnd.choice(["reading", "listening", "recall"]),
       "rating": rnd.choices([2, 1, 0], [0.7, 0.15, 0.15])[0], "interval": 1, "due": today} for i in range(n)]
PROBE = """() => { let pend = null; try { const k = Object.keys(localStorage).find(k => k.startsWith('glon-cloud-pending-v1:')); pend = JSON.parse(localStorage.getItem(k) || '[]').length; } catch (e) {}
  let chars = 0; for (let i = 0; i < localStorage.length; i++) { const k = localStorage.key(i); chars += k.length + localStorage.getItem(k).length; }
  return {mem: window.Cloud.pendingCount(), persisted: pend, status: window.Cloud.status(), dbg: window.Cloud.debug, chars, keys: Object.keys(localStorage).length}; }"""
with B.sync_playwright() as p:
    br, ctx = B.context(p, "desktop"); pg = ctx.new_page()
    cons = []; pg.on("console", lambda m: cons.append(m.text) if m.type in ("error", "warning") else None)
    B.sign_in(pg, user, acc[user])
    # Count storage write failures without changing the app: wrap Storage.prototype.setItem in the page.
    pg.evaluate("""() => { window.__quota = 0; const o = Storage.prototype.setItem; Storage.prototype.setItem = function (k, v) { try { return o.call(this, k, v); } catch (e) { window.__quota++; window.__quotaLast = k + ': ' + e.name; throw e; } }; }""")
    r = pg.evaluate("""(evs) => { const L = window.Learner; const all = L.loadProfiles(); const sid = Object.keys(localStorage).find(k => k.startsWith('glon-cloud-profile-v1:'));
        const p = all.find(x => x.id === localStorage.getItem(sid)); p.history = (p.history || []).concat(evs); L.rebuildItemStates(p, window.__schedule); L.ensureItemHistories(p);
        try { L.saveProfiles(all); return 'saved'; } catch (e) { return 'save threw ' + e.name; } }""", ev)
    print("inject:", r, flush=True)
    t0 = time.time()
    while time.time() - t0 < 900:
        s = pg.evaluate(PROBE); q = pg.evaluate("[window.__quota, window.__quotaLast || '']")
        print(round(time.time() - t0), "mem", s["mem"], "persisted", s["persisted"], "status", repr(s["status"]), "uploads", s["dbg"]["uploads"], "chars", s["chars"], "quota errors", q, flush=True)
        if s["mem"] == 0 and time.time() - t0 > 10:
            break
        pg.wait_for_timeout(10000)
    print("console errors", cons[:5])
    br.close()
s = gl.Student(user, acc[user]); s.login(); _, rows = s.sync(); sm = gl.server_summary(rows)
print("server events", sm["events"], "of", n, "rows", sm["rows"])
