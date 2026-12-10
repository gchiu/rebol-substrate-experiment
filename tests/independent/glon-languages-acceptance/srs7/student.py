#!/usr/bin/env python3
"""One browser student: sign in, complete lessons, grade reviews, wait for sync.

usage: student.py WORK USER DEVICE LESSONS TARGET SEED [--latency MS] [--start-delay S]
       [--settle S] [--close-unsynced] [--stop-at EPOCH]
LESSONS is comma-separated lesson ids ('' for none). Records grades and observed
completions in WORK/ledger.jsonl and a summary in WORK/result-USER-DEVICE-SEED.json.
"""
import argparse, json, os, random, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
import gl, browser as B

ap = argparse.ArgumentParser()
ap.add_argument("work"); ap.add_argument("user"); ap.add_argument("device"); ap.add_argument("lessons")
ap.add_argument("target", type=int); ap.add_argument("seed", type=int)
ap.add_argument("--latency", type=int, default=0); ap.add_argument("--start-delay", type=float, default=0)
ap.add_argument("--settle", type=float, default=120); ap.add_argument("--close-unsynced", action="store_true")
ap.add_argument("--stop-at", type=float, default=0); ap.add_argument("--save-state", default="")
a = ap.parse_args()
time.sleep(a.start_delay)
acc = gl.accounts(a.work)
tag = f"{a.user}-{a.device}-{a.seed}"
log = B.logger(os.path.join(a.work, f"student-{tag}.log"))
led = B.Ledger(os.path.join(a.work, "ledger.jsonl"), a.user, f"{a.device}-{a.seed}")
rnd = random.Random(a.seed)
errs, puts = [], []
with B.sync_playwright() as p:
    br, ctx = B.context(p, a.device)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: (errs.append(str(e)), log("PAGEERROR", e)))
    pg.on("response", lambda r: puts.append((time.time(), r.status)) if ("/api/lesson" in r.url and r.request.method == "PUT") else None)
    B.sign_in(pg, a.user, acc[a.user])
    B.latency(ctx, pg, a.latency)
    log("signed in:", B.local_state(pg)["status"])
    done = []
    for lid in [x for x in a.lessons.split(",") if x]:
        if B.complete_lesson(pg, lid, led, log=log):
            done.append(lid)
    n, grades = B.review(pg, a.target, rnd, led, log=log, stop_at=a.stop_at or None)
    log("graded", n, grades)
    if a.close_unsynced:
        st = B.local_state(pg)
        log("closing with pending", st["pending"])
        if a.save_state:
            json.dump(ctx.storage_state(), open(a.save_state, "w"))
    waited = None if a.close_unsynced else B.wait_synced(pg, a.settle)
    st = B.local_state(pg)
    br.close()
res = {"user": a.user, "device": a.device, "seed": a.seed, "latency": a.latency, "lessons_completed": done,
       "grades": n, "by_rating": grades, "puts": len(puts), "put_status": sorted({s for _, s in puts}),
       "non200": sum(1 for _, s in puts if s != 200), "page_errors": errs, "sync_wait_s": waited,
       "final_pending": st["pending"], "final_status": st["status"], "local_events": len(st["ids"]),
       "local_ids": st["ids"], "probe": st["probe"], "storage_chars": st["storageChars"]}
json.dump(res, open(os.path.join(a.work, f"result-{tag}.json"), "w"))
log("RESULT", json.dumps({k: v for k, v in res.items() if k != "local_ids"}))
