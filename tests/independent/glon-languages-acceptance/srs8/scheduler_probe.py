#!/usr/bin/env python3
"""Browser scheduler checks (SRS7 blocker B2): call budget, interval cap, hostile states, recovery.

usage: scheduler_probe.py [CALLS]      (default 12000; SRS7 died at 4,083 calls per page)

Loads the student app signed out and calls its own window.__schedule directly.
SRS8 result: 12,000 calls with no failure (9.2 s), intervals capped at 3,650 days,
non-finite states throw and the next call still works; scheduler version 2.
Exit status 1 if the call budget fails, the cap is missing, or the scheduler stays dead.
"""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import browser as B

calls = int(sys.argv[1]) if len(sys.argv) > 1 else 12000
with B.sync_playwright() as p:
    br, ctx = B.context(p, "desktop"); pg = ctx.new_page()
    pg.goto(B.APP, wait_until="networkidle"); pg.wait_for_timeout(4000)
    t = time.time()
    r = pg.evaluate("""(N) => { let n = 0, err = null;
        try { for (; n < N; n++) window.__schedule([0,250,0,0], 2, 20000); } catch (e) { err = String(e).slice(0,80); }
        return {calls: n, err}; }""", calls)
    print(f"{calls} identical calls:", r, round(time.time() - t, 1), "s")
    cap = pg.evaluate("""() => { let s = [0,250,0,0]; const iv = [];
        for (let i = 0; i < 25; i++) { s = window.__schedule(s, 2, 20000 + i); iv.push(s[0]); } return iv.slice(-6); }""")
    print("intervals after 25 Good grades:", cap)
    hostile = pg.evaluate("""() => { const r = [];
        for (const st of [[-5,250,3,0],[2000000000,250,30,0],[1e21,250,3,0],[NaN,250,3,0]]) {
          try { r.push(JSON.stringify(window.__schedule(st, 2, 20500))); } catch (e) { r.push('THROW ' + String(e).slice(0,50)); } }
        try { r.push('after: ' + JSON.stringify(window.__schedule([0,250,0,0],2,1))); } catch (e) { r.push('after: DEAD ' + String(e).slice(0,40)); }
        return r; }""")
    print("hostile states:", hostile)
    ver = pg.evaluate("[window.Scheduler && window.Scheduler.version, window.Learner && window.Learner.SCHEDULER_VERSION]")
    print("scheduler version:", ver)
    br.close()
ok = r["calls"] == calls and r["err"] is None and max(cap) <= 3650 and not hostile[-1].startswith("after: DEAD")
print("RESULT scheduler", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
