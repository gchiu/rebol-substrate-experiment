#!/usr/bin/env python3
"""Compare the independent ledger with persisted server data, per student.

usage: reconcile.py WORK [USER ...]
Expected review events  = grades recorded in WORK/ledger.jsonl (+ WORK/seeded.json counts).
Expected completions    = lessons whose 'Lesson complete' screen the driver saw.
Requires: no lost events, no lost completions, no duplicate or extra events.
"""
import collections, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
import gl

work = sys.argv[1]
acc = gl.accounts(work)
led = [json.loads(l) for l in open(os.path.join(work, "ledger.jsonl"))] if os.path.exists(os.path.join(work, "ledger.jsonl")) else []
seeded = json.load(open(os.path.join(work, "seeded.json"))) if os.path.exists(os.path.join(work, "seeded.json")) else {}
users = sys.argv[2:] or sorted({r["user"] for r in led} | set(seeded))
out, ok_all = {}, True
for u in users:
    g = [r for r in led if r["user"] == u and r["kind"] == "grade"]
    comp = {r["lesson"] for r in led if r["user"] == u and r["kind"] == "complete"}
    exp_events = len(g) + seeded.get(u, {}).get("events", 0)
    exp_again = sum(1 for r in g if r["rating"] == 0) + seeded.get(u, {}).get("again", 0)
    s = gl.Student(u, acc[u]); s.login(); st, rows = s.sync()
    sm = gl.server_summary(rows)
    dup = sm["events"] - sm["unique_ids"] - sm["null_ids"]
    r = {"expected_events": exp_events, "server_events": sm["events"], "lost_events": max(0, exp_events - sm["events"]),
         "extra_events": max(0, sm["events"] - exp_events), "duplicate_ids": dup, "null_id_events": sm["null_ids"],
         "expected_again": exp_again, "server_again": sm["again"], "completions_seen": sorted(comp),
         "lost_completions": sorted(comp - set(sm["completed"])), "server_rows": sm["rows"],
         "sync_pages": getattr(s, "pages", None), "max_row_bytes": sm["max_row_bytes"],
         "by_device": dict(collections.Counter(r["device"] for r in g))}
    r["pass"] = (r["lost_events"] == 0 and r["extra_events"] == 0 and dup == 0 and not r["lost_completions"]
                 and exp_again == sm["again"] and st == 200)
    ok_all &= r["pass"]
    out[u] = r
    print(("PASS " if r["pass"] else "FAIL ") + u, json.dumps(r, ensure_ascii=False))
json.dump(out, open(os.path.join(work, "reconcile.json"), "w"), indent=1)
print("RECONCILE", "PASS" if ok_all else "FAIL", len(users), "students")
