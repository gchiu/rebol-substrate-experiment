#!/usr/bin/env python3
"""Pilot-07 diagnostic for live_acceptance.py check "D fresh browser restores
item states": which item fields differ between a freshly restored browser and
the server, and whether the difference persists.

usage: d_restore_diag.py WORK   (WORK from live_acceptance.py)

Re-enables the disposable account (same-origin teacher POST), signs in on a
fresh phone browser exactly as check D does, and compares the browser's item
states with /api/sync at 3 s (when D compares) and again at 15 s, field by
field. Leaves the account quarantined. Makes no grades.
"""
import json
import os
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import gl  # noqa: E402
import browser as B  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

W = sys.argv[1]
user, pw = list(json.load(open(os.path.join(W, "disposable.json"))).items())[0]
OWN = "https://" + gl.HOST + ("" if gl.PORT == 443 else ":%d" % gl.PORT)
SAME = {"Origin": OWN, "Sec-Fetch-Site": "same-origin", "Content-Type": "application/x-www-form-urlencoded"}


def manage(action):
    return gl.req("POST", "/api/teacher/manage?" + urllib.parse.urlencode({"username": user, "action": action}), "", SAME, auth=gl.TEACHER)[0]


def server_items():
    s = gl.Student(user, pw)
    s.login()
    st, rows = s.sync()
    return gl.server_summary(rows)["items"]


def diff(local, server):
    out = []
    for k in sorted(set(local) | set(server)):
        a, b = local.get(k), server.get(k)
        if a == b:
            continue
        if not isinstance(a, dict) or not isinstance(b, dict):
            out.append((k, "missing" if a is None or b is None else "type", a, b))
            continue
        for mode in sorted(set(a) | set(b)):
            x, y = a.get(mode), b.get(mode)
            if x == y:
                continue
            if isinstance(x, dict) and isinstance(y, dict):
                fields = {f: (x.get(f), y.get(f)) for f in sorted(set(x) | set(y)) if x.get(f) != y.get(f)}
                out.append((k, mode, fields))
            else:
                out.append((k, mode, x, y))
    return out


print("enable:", manage("enable"))
try:
    with sync_playwright() as p:
        br, ctx = B.context(p, "phone")
        pg = ctx.new_page()
        B.sign_in(pg, user, pw)
        for wait in (3000, 12000):
            pg.wait_for_timeout(wait)
            loc = B.local_state(pg)["items"]
            srv = server_items()
            d = diff(loc, srv)
            print(f"after +{wait} ms: local {len(loc)} items, server {len(srv)} items, equal={loc == srv}, differences={len(d)}")
            for x in d[:20]:
                print("   ", json.dumps(x, ensure_ascii=False)[:400])
        br.close()
finally:
    print("disable:", manage("disable"))
    print("login after disable:", gl.Student(user, pw).login()[0])
