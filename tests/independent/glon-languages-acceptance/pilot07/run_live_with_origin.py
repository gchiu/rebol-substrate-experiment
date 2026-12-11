#!/usr/bin/env python3
"""Run an unchanged pilot06 script (default live_acceptance.py) against pilot-07 or later.

Since pilot-07 (fix P06-B3) the classroom refuses every teacher POST whose
Origin is missing, null or foreign. Browsers always send Origin on a POST, so
the teacher dashboard is unaffected, but the suite's API client is not a
browser and sends none. This shim makes that client behave like the
dashboard: a teacher-authenticated POST that does not set Origin itself gets
the site's own origin (https://GLA_HOST[:GLA_PORT]). Requests that set Origin
explicitly (the suite's cross-site check G) are left exactly as written.
No check or assertion of the suite is changed.

usage: run_live_with_origin.py [--script NAME] WORK [arguments]
  NAME: a pilot06 script (live_acceptance.py, sw_session_cache.py) or a path
  relative to the suite root (srs7/isolation.py)
"""
import os
import runpy
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
name = "live_acceptance.py"
if len(sys.argv) > 2 and sys.argv[1] == "--script":
    name = sys.argv[2]
    del sys.argv[1:3]
SUITE = os.path.join(HERE, "..", name if "/" in name else os.path.join("pilot06", name))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import gl  # noqa: E402  (the same module object the suite imports)

ORIGIN = "https://" + gl.HOST + ("" if gl.PORT == 443 else ":%d" % gl.PORT)
_req = gl.req


def req(method, path, body=None, headers=None, auth=gl.STUDENT, timeout=60):
    if method.upper() == "POST" and auth == gl.TEACHER:
        h = dict(headers or {})
        if not any(k.lower() == "origin" for k in h):
            h["Origin"] = ORIGIN
            h.setdefault("Sec-Fetch-Site", "same-origin")
        headers = h
    return _req(method, path, body=body, headers=headers, auth=auth, timeout=timeout)


gl.req = req
sys.argv = [SUITE] + sys.argv[1:]
runpy.run_path(SUITE, run_name="__main__")
