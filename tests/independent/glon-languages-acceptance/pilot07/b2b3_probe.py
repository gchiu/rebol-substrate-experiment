#!/usr/bin/env python3
"""Pilot-07: independent B2 (teacher SQL) and B3 (teacher cross-origin) probes.

usage: b2b3_probe.py WORK      (WORK from live_acceptance.py: the disposable
                                account in WORK/disposable.json is the only
                                account any request may change)

Every request below that should be refused targets only the disposable
account, and the probe checks, after each one, that the disposable account
and every other account are exactly as before (status, display name, and the
teacher progress digest). Requests set Origin explicitly; nothing is added.

B3 (teacher POST origin): missing, "null", foreign, own origin with
Sec-Fetch-Site same-site/cross-site, scheme or port mismatch -> refused and
not applied; own origin with same-origin -> applied (control).
B2 (manage SQL): quoting payloads in the username for disable, enable, reset
and edit; quoting and non-hex payloads in salt and hash; over-long values ->
refused (4xx) and nothing changed; a valid reset then works (control).
"""
import hashlib
import json
import os
import sys
import urllib.parse

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import gl  # noqa: E402

W = sys.argv[1]
user = list(json.load(open(os.path.join(W, "disposable.json"))).keys())[0]
OWN = "https://" + gl.HOST + ("" if gl.PORT == 443 else ":%d" % gl.PORT)
SAME = {"Origin": OWN, "Sec-Fetch-Site": "same-origin"}
results = []


def check(name, ok, **d):
    results.append({"check": name, "ok": bool(ok), **d})
    print(("PASS " if ok else "FAIL ") + name + " " + json.dumps(d)[:240], flush=True)


def teacher(method, path, body=None, headers=None):
    h = {"Content-Type": "application/x-www-form-urlencoded"}
    h.update(headers or {})
    return gl.req(method, path, body, h, auth=gl.TEACHER)


def snapshot():
    st, b, _, _ = teacher("GET", "/api/teacher/students")
    lst = gl.js(b) if st == 200 else []
    lst = lst.get("students", lst) if isinstance(lst, dict) else lst
    _, p, _, _ = teacher("GET", "/api/teacher/progress")
    accts = sorted((s["username"], s.get("status"), s.get("display_name")) for s in lst)
    prog = p.decode("utf-8", "replace") if isinstance(p, bytes) else str(p)
    return hashlib.sha256((json.dumps(accts) + prog).encode()).hexdigest(), accts


def manage(username, action, form=None, query=None, headers=None):
    q = urllib.parse.urlencode({"username": username, "action": action, **(query or {})})
    for _ in range(2):  # one retry if the connection drops before any HTTP reply
        st, b, _, _ = teacher("POST", "/api/teacher/manage?" + q, urllib.parse.urlencode(form or {}), headers)
        if st != -1:
            break
    return st


def refused(name, username, action, form=None, query=None, headers=None, codes=(400, 401, 403, 404)):
    before, ba = snapshot()
    st = manage(username, action, form, query, headers if headers is not None else SAME)
    after, aa = snapshot()
    d = {"status": st, "unchanged": before == after}
    if before != after:
        d["accounts_changed"] = [x for x in aa if x not in ba]
        d["disposable_now"] = [x for x in aa if x[0] == user]
    check(name, st in codes and before == after, **d)


_, accts = snapshot()
mine = [a for a in accts if a[0] == user]
check("disposable account present", len(mine) == 1, state=mine)
start_status = mine[0][1] if mine else None
# work on an active account so that disable would be visible
if start_status != "active":
    check("disposable account enabled for the probe", manage(user, "enable", headers=SAME) == 200)

print("== B3 teacher POST origin")
edit = {"new_username": user, "display_name": "b3-applied"}
for label, h in [
    ("no Origin", {}),
    ("Origin null", {"Origin": "null"}),
    ("foreign Origin", {"Origin": "https://attacker.example", "Sec-Fetch-Site": "cross-site"}),
    ("own Origin, Sec-Fetch-Site same-site", {"Origin": OWN, "Sec-Fetch-Site": "same-site"}),
    ("own Origin, Sec-Fetch-Site cross-site", {"Origin": OWN, "Sec-Fetch-Site": "cross-site"}),
    ("http scheme", {"Origin": OWN.replace("https://", "http://")}),
    ("other port", {"Origin": "https://" + gl.HOST + ":1"}),
    ("suffix host", {"Origin": OWN + ".attacker.example"}),
]:
    refused("B3 refused: " + label, user, "edit", query=edit, headers=h)
XS = {"Origin": "https://attacker.example", "Sec-Fetch-Site": "cross-site"}
st, _, _, _ = teacher("POST", "/api/teacher/hash", urllib.parse.urlencode({"password": "x" * 12}), XS)
check("B3 refused cross-site /api/teacher/hash", st in (401, 403), status=st)
probe_name = "p07b3x" + os.urandom(3).hex()
st, _, _, _ = teacher("POST", "/api/teacher/students?" + urllib.parse.urlencode({"username": probe_name, "display_name": "b3"}),
                      urllib.parse.urlencode({"salt": "0" * 32, "hash": "a" * 64}), XS)
_, accts = snapshot()
check("B3 refused cross-site account creation", st in (401, 403) and not [a for a in accts if a[0] == probe_name], status=st)
st = manage(user, "edit", query={"new_username": user, "display_name": "b3-control"}, headers=SAME)
_, accts = snapshot()
check("B3 control: same-origin edit applied", st == 200 and [a[2] for a in accts if a[0] == user] == ["b3-control"], status=st)

print("== B2 manage SQL")
for label, uname, action in [
    ("quote OR in disable", "p07-nobody' OR username='" + user, "disable"),
    ("quote OR in enable", "p07-nobody' OR '1'='1", "enable"),
    ("comment in disable", user + "'--", "disable"),
    ("semicolon statement", user + "'; UPDATE students SET status='quarantined'; --", "disable"),
    ("quote in edit", "p07-nobody' OR username='" + user, "edit"),
    ("over-long username", "a" * 4000, "disable"),  # 414 from the server's URI limit is a refusal too
]:
    refused("B2 refused: " + label, uname, action, query={"new_username": user, "display_name": "b2"} if action == "edit" else None,
            codes=(400, 401, 403, 404, 414))
good_salt, good_hash = "0" * 32, "a" * 64
for label, salt, hsh in [
    ("salt quote", "0" * 30 + "'x", good_hash),
    ("hash quote OR", good_salt, "a" * 50 + "' OR '1'='1"),
    ("salt non-hex", "z" * 32, good_hash),
    ("hash short", good_salt, "a" * 63),
    ("hash long", good_salt, "a" * 65),
    ("salt empty", "", good_hash),
    ("salt and hash 8 KB", "0" * 8192, "a" * 8192),
]:
    refused("B2 refused reset: " + label, user, "reset", form={"salt": salt, "hash": hsh}, codes=(400, 403, 413))
st, b, _, _ = teacher("POST", "/api/teacher/hash", urllib.parse.urlencode({"password": "Ga-b2-control-pw"}), SAME)
h = gl.js(b) if st == 200 else {}
st = manage(user, "reset", form={"salt": h.get("salt", ""), "hash": h.get("hash", "")}, headers=SAME)
check("B2 control: valid reset applied", st == 200 and gl.Student(user, "Ga-b2-control-pw").login()[0] == 200, status=st)

print("== restore disposable account to quarantined")
st = manage(user, "disable", headers=SAME)
_, accts = snapshot()
check("disposable quarantined again", [a[1] for a in accts if a[0] == user] == ["quarantined"], status=st)
check("disposable login refused", gl.Student(user, "Ga-b2-control-pw").login()[0] == 401)
json.dump(results, open(os.path.join(W, "b2b3.json"), "w"), indent=1)
bad = [r for r in results if not r["ok"]]
print(f"\nPILOT07_B2B3 {'PASS' if not bad else 'FAIL'}: {len(results) - len(bad)} ok, {len(bad)} failed")
sys.exit(1 if bad else 0)
