#!/usr/bin/env python3
"""Oversized historical record: containment and recovery, seen from the client.

    oversized_recovery.py WORK USER before EVENTS_EXPECTED
    oversized_recovery.py WORK USER after  EVENTS_EXPECTED

Run "before" after vps/inject_row.py has planted a pre-SRS9 oversized history row
in USER, and "after" once the operator's repair tool has split it.  Run it only
against an isolated copy of the service: on an unfixed runtime "before" stops it.

before: a fresh restore and a full history sync must both answer 200, the
        oversized row must be left out, a save into that row must be refused
        (4xx), and a later login and sync must still work.
after:  a full history sync must answer 200 and return every one of the
        EVENTS_EXPECTED distinct events, each exactly once, with every row
        within the 14,336-byte SRS9 bound and the 16,384-byte runtime cap.
Prints RESULT ... PASS or FAIL; exit status 0 only on PASS.
"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import gl

work, user, mode, expected = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
acc = gl.accounts(work)
s = gl.Student(user, acc[user]); s.login()
ok = True

def history_rows():
    st, rows = s.sync()          # every page
    return st, [r for r in rows if str(r.get("lesson", "")).startswith("__srs_h_")]

def check(cond, what):
    global ok
    print(("ok   " if cond else "FAIL ") + what, flush=True)
    ok = ok and cond

if mode == "before":
    st, b, _, _ = gl.req("GET", f"/api/sync?after=&course={gl.COURSE}&history=0", None, s.H())
    check(st == 200, f"fresh restore (history=0) answered {st}")
    st, rows = history_rows()
    big = [r for r in rows if len(json.dumps(r.get("state") or {}, separators=(",", ":"), ensure_ascii=False).encode()) > 14336]
    check(st == 200, f"full history sync answered {st}")
    check(not big, f"oversized row left out of the sync ({len(rows)} history rows returned)")
    st, b, _, _ = s.put("__srs_h_0123456789abcdef_0", {"items": {}, "history": [{"id": "ev-recovery-probe", "ts": 20797, "itemKey": gl.COURSE + ":lex:w:你",
                     "modality": "reading", "rating": 2, "interval": 1, "due": 20798}]}, version=10, started=0)
    check(400 <= st < 500, f"save into the oversized row refused: {st} {b[:60]!r}")
    s2 = gl.Student(user, acc[user]); s2.login()
    st, _, _, _ = gl.req("GET", f"/api/sync?after=&course={gl.COURSE}&history=0", None, s2.H())
    check(st == 200, f"later login and restore answered {st}")
elif mode == "after":
    st, rows = history_rows()
    check(st == 200, f"full history sync answered {st}")
    ids, sizes = [], []
    for r in rows:
        state = r.get("state") or {}
        sizes.append(len(json.dumps(state, separators=(",", ":"), ensure_ascii=False).encode()))
        ids += [e.get("id") for e in (state or {}).get("history") or [] if e.get("id")]
    check(len(set(ids)) == expected, f"distinct events returned: {len(set(ids))} of {expected}")
    check(len(ids) == len(set(ids)), f"no event returned twice ({len(ids)} returned)")
    check(max(sizes or [0]) <= 14336, f"{len(rows)} history rows, largest {max(sizes or [0])} bytes")
print(f"RESULT oversized recovery {mode}: {'PASS' if ok else 'FAIL'}")
sys.exit(0 if ok else 1)
