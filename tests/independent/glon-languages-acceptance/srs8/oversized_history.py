#!/usr/bin/env python3
"""P1 reproducer: a history row grown past the state limit by the server-side union
crashes the server when it is read back.

usage: oversized_history.py WORK USER grow ROUNDS   grow one history row, 40 events per PUT
       oversized_history.py WORK USER resync        fresh restore (history=0), then a history sync

Every PUT is below the 8,192-byte state limit; the server unions each one into the
stored row, which therefore grows without bound.  On SRS8 (20261210-srs8-06,
runtime a4133ff6) a stored row of 57,984 bytes was still read; at about 64 KB
(round 9 for this row shape) the history sync answered 500 and the runtime halted
("sqlite/reply: ** halted (no SIN!...)", "service drain failed", "http: stopped").
After that every history sync of the same account halts it again; a fresh
restore (history=0) does not.

THIS STOPS THE SERVER FOR EVERY STUDENT.  It refuses to run unless
GLA_ALLOW_SERVER_CRASH=1 is set.  Afterwards quarantine the account
(vps/quarantine.py) so that nobody's later sync of it crashes the server again.
"""
import json, os, sys, uuid
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import gl

if os.environ.get("GLA_ALLOW_SERVER_CRASH") != "1":
    sys.exit("refusing: this probe crashes the server under test; set GLA_ALLOW_SERVER_CRASH=1")
work, user, mode = sys.argv[1], sys.argv[2], sys.argv[3]
acc = gl.accounts(work)
s = gl.Student(user, acc[user]); s.login()
ROW = "__srs_h_0123456789abcdef_0"
KEY = gl.COURSE + ":lex:w:你"


def stored():
    st, rows = s.sync()
    mine = [x for x in rows if x["lesson"] == ROW]
    if st != 200 or not mine:
        return st, None, None
    return st, len(json.dumps(mine[0]["state"], ensure_ascii=False, separators=(",", ":")).encode()), len(mine[0]["state"]["history"])


if mode == "grow":
    ver, sent = 0, 0
    for r in range(int(sys.argv[4])):
        hist = [{"id": "ev-" + str(uuid.uuid4()), "ts": 20797, "itemKey": KEY, "modality": "reading",
                 "rating": 2, "interval": 1, "due": 20798} for _ in range(40)]
        st, b, _, _ = s.put(ROW, {"items": {}, "history": hist}, version=ver, started=0)
        if st != 200:
            print("round", r, "PUT", st, b[:80]); break
        ver = gl.js(b)["version"]; sent += 40
        st2, size, n = stored()
        print(f"round {r}: sent {sent} events; sync {st2}; stored row {size} bytes, {n} events", flush=True)
        if size is None:
            print("RESULT P1 REPRODUCED: history sync failed once the stored row grew past the previous size"); break
    else:
        print("RESULT row still readable after all rounds")
elif mode == "resync":
    st, b, _, _ = gl.req("GET", f"/api/sync?after=&course={gl.COURSE}&history=0", None, s.H())
    print("fresh restore (history=0):", st, len(b), "bytes")
    st, b, _, _ = gl.req("GET", f"/api/sync?after=&course={gl.COURSE}", None, s.H())
    print("history sync:", st, b[:60])
    st2, _, _, _ = gl.req("GET", "/api/session", None, s.H())
    print("next request:", st2, "(check the service restart counter on the host)")
    print("RESULT P1 RECURS" if st >= 500 or st < 0 else "RESULT history sync answered")
else:
    sys.exit(__doc__)
