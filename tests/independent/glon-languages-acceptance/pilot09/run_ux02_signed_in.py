#!/usr/bin/env python3
"""Run player-ux/ux02_check.py signed in, against a classroom behind Caddy.

usage: run_ux02_signed_in.py     (GLA_* environment as for the suite, plus
                                  UX_BASE, UX_WORK, UX_USER/UX_PASS)

Pilot-09 hides every lesson until a student signs in, so the unchanged
ux02_check.py must run in its "pilot" mode. That mode normally creates its demo
account with the local-only X-Glon-Teacher header, which Caddy strips. This
wrapper creates one disposable student through the authenticated teacher route
(same-origin POST), hands it to ux02_check.py, and quarantines it afterwards.
No check changes.
"""
import os
import runpy
import secrets
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
sys.path.insert(0, os.path.join(HERE, "..", "player-ux"))
import gl  # noqa: E402

OWN = "https://" + gl.HOST + ("" if gl.PORT == 443 else ":%d" % gl.PORT)
SAME = {"Origin": OWN, "Sec-Fetch-Site": "same-origin", "Content-Type": "application/x-www-form-urlencoded"}
user = os.environ.get("GLA_PREFIX", "p09u") + "ux" + secrets.token_hex(2)
pw = "Ga-" + secrets.token_urlsafe(12)


def T(path, form):
    return gl.req("POST", path, urllib.parse.urlencode(form), SAME, auth=gl.TEACHER)


st, b, _, _ = T("/api/teacher/hash", {"password": pw})
h = gl.js(b) if st == 200 else {}
st, _, _, _ = T("/api/teacher/students?" + urllib.parse.urlencode({"username": user, "display_name": "UX Check"}),
                {"salt": h.get("salt", ""), "hash": h.get("hash", "")})
if st not in (200, 201):
    sys.exit(f"could not create the disposable UX account: {st}")

sys.argv = [os.path.join(HERE, "..", "player-ux", "ux02_check.py"), "pilot"]
import ux_check  # noqa: E402

ux_check.demo_account = lambda p: (user, pw)
code = 0
try:
    runpy.run_path(sys.argv[0], run_name="__main__")
except SystemExit as e:
    code = e.code or 0
finally:
    st = T("/api/teacher/manage?" + urllib.parse.urlencode({"username": user, "action": "disable"}), {})[0]
    print(f"disposable UX account disabled: {st}", flush=True)
sys.exit(code)
