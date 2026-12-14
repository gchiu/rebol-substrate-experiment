#!/usr/bin/env python3
"""Pilot-10 compatibility shim for the unchanged pilot06-pilot09 probes.

usage: run_status_all.py SCRIPT [ARGS...]     (GLA_* environment as for the suite)

From pilot-10 (GL-LANGUAGES-TEACHER-PROGRESS-02), GET /api/teacher/students
returns active students only unless ?status=active|inactive|all is given.
Earlier probes list students with a plain GET and expect disabled and
quarantined accounts to be included. This shim adds status=all to those GET
requests only (POST account creation is unchanged) and then runs SCRIPT
unmodified. No probe, check or assertion is changed.
"""
import os
import runpy
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import gl  # noqa: E402

_req = gl.req


def req(method, path, *a, **k):
    if method == "GET" and path.split("?")[0] == "/api/teacher/students" and "status=" not in path:
        path += ("&" if "?" in path else "?") + "status=all"
    return _req(method, path, *a, **k)


gl.req = req
if len(sys.argv) < 2:
    sys.exit(__doc__)
script = os.path.abspath(sys.argv[1])
sys.argv = [script] + sys.argv[2:]
sys.path.insert(0, os.path.dirname(script))
runpy.run_path(script, run_name="__main__")
