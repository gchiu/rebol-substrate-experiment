#!/usr/bin/env python3
"""Bounded-authentication burst: K attackers send maximum-size (1 KiB) %XX login
bodies back to back for S seconds while a legitimate student logs in, syncs and
saves every second.  Measures the legitimate student's latency.
usage: authburst.py WORK USER K S [KIND]   KIND = pct1k (default) | plain1k | big12k | rotate | known"""
import json, os, sys, threading, time, urllib.parse
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
import gl
work, user, k, secs = sys.argv[1], sys.argv[2], int(sys.argv[3]), float(sys.argv[4])
kind = sys.argv[5] if len(sys.argv) > 5 else "pct1k"
acc = gl.accounts(work)
body = {"pct1k": "username=a&password=" + "%41" * 334, "plain1k": "username=a&password=" + "A" * 1004,
        "big12k": "username=a&password=" + "%41" * 3990, "rotate": None, "known": None}[kind]
stop = time.time() + secs; att = []
import random
def attacker():
    rnd = random.Random()
    while time.time() < stop:
        b = body
        if kind == "rotate":   # a new plausible username each time, so no per-username lockout applies
            b = urllib.parse.urlencode({"username": "u%08x" % rnd.getrandbits(32), "password": "wrong-password-1"})
        elif kind == "known":  # wrong passwords against one real username (lockout path)
            b = urllib.parse.urlencode({"username": os.environ.get("GLA_PREFIX", "s7") + "iso1", "password": "wrong-password-%d" % rnd.getrandbits(16)})
        st, _, _, dt = gl.req("POST", "/api/login", b, gl.FORM, timeout=90); att.append((st, dt))
th = [threading.Thread(target=attacker) for _ in range(k)]; [t.start() for t in th]
leg = []; s = gl.Student(user, acc[user]); ver = 0
while time.time() < stop:
    t = time.time(); st, _, dt = s.login(); leg.append(("login", st, time.time() - t))
    t = time.time(); st, rows = s.sync(); leg.append(("sync", st, time.time() - t))
    t = time.time(); st, b, _, dt = s.put("fsi-02-day-05", {"items": {}, "history": []}, version=ver); leg.append(("save", st, time.time() - t))
    if st == 200: ver = gl.js(b)["version"]
    elif st == 409:
        ver = [r for r in rows if r["lesson"] == "fsi-02-day-05"][0]["version"] if any(r["lesson"] == "fsi-02-day-05" for r in rows) else 0
    time.sleep(max(0, 1 - (time.time() - t)))
[t.join() for t in th]
L = sorted(x[2] for x in leg); A = sorted(x[1] for x in att)
bad = [x for x in leg if x[1] not in (200, 409)]
r = {"kind": kind, "attackers": k, "seconds": secs, "body_bytes": len(body or ""), "attack_requests": len(att),
     "attack_status": sorted({x[0] for x in att}), "attack_p50": round(A[len(A) // 2], 3),
     "legit_requests": len(leg), "legit_failed": len(bad), "legit_p50": round(L[len(L) // 2], 3),
     "legit_p95": round(L[int(len(L) * .95)], 3), "legit_max": round(L[-1], 2)}
print(json.dumps(r)); open(os.path.join(work, "authburst.jsonl"), "a").write(json.dumps(r) + "\n")
