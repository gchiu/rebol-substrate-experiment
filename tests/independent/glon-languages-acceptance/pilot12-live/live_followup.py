#!/usr/bin/env python3
"""Read-only follow-up to live_probe.py L2 (Claude): TESTED-BUILD fields are under classroom_player;
also check the served application files against TESTED-BUILD application_sha256. usage: live_followup.py HOST"""
import hashlib, json, ssl, sys, urllib.request
HOST = sys.argv[1]; NEW = "20261216-srs9-pilot-12"; CTX = ssl.create_default_context(); R = {"pass": 0, "fail": 0}
def get(p):
    with urllib.request.urlopen("https://%s%s" % (HOST, p), context=CTX, timeout=60) as r:
        return r.status, r.read()
def check(label, ok, d=""):
    R["pass" if ok else "fail"] += 1; print(("PASS: " if ok else "FAIL: ") + label + ("" if ok else " " + str(d)[-300:]), flush=True)
for base in ("/student/", "/courses/mandarin/student/"):
    m = json.loads(get(base + "tutorial/TESTED-BUILD.json")[1]); cp = m["classroom_player"]
    check("L2b %s TESTED-BUILD: build %s, commit 6c8ed880, edition root" % (base, NEW),
          cp["build"] == NEW and cp["candidate_commit"].startswith("6c8ed880") and cp["edition_path"] == {"/student/": "/student/", "/courses/mandarin/student/": "/courses/mandarin/"}[base], cp.get("edition_path"))
    be = m["browser_evidence"]
    check("L2b %s browser evidence PASS %d/%d" % (base, be["checks_passed"], be["checks_total"]),
          be["result"] == "PASS" and be["checks_passed"] == be["checks_total"] >= 20 and be["build"] == NEW)
    bad = []
    for rel, want in cp["application_sha256"].items():
        if rel == "app9457.glon":
            continue  # server side: checked on the VPS (5f2f56bb… live = candidate)
        st, d = get("/" + rel[len("web/"):])
        if st != 200 or hashlib.sha256(d).hexdigest() != want:
            bad.append(rel)
    check("L2b %s served application files match application_sha256 (%d files)" % (base, len(cp["application_sha256"]) - 1), not bad, bad)
print("RESULT pass=%(pass)d fail=%(fail)d" % R); sys.exit(1 if R["fail"] else 0)
