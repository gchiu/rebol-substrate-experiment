#!/usr/bin/env python3
"""Run a suite script against pilot-09's account-scoped local storage.

usage: run_scoped_state.py WORK [suite options]

Pilot-09 removed the single global profile array (glon-l3-profiles-v1) and
stores profiles per account (glon-l3-profiles-v1:<id>). The unchanged
pilot06/live_acceptance.py reads local state from the global key, so on
pilot-09 its fresh-browser checks see an empty profile. This wrapper changes
only that reader: the profile is taken from the app's signed-in profile
(window.__glonState().current). No check or threshold changes. It then runs
the suite through pilot07/run_live_with_origin.py (teacher POSTs carry the
site's own Origin).
"""
import os
import runpy
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import browser  # noqa: E402

OLD = "const all = JSON.parse(localStorage.getItem('glon-l3-profiles-v1') || '[]');"
NEW = "const __s = window.__glonState ? window.__glonState() : null; const all = (__s && __s.current) ? [__s.current] : [];"
assert browser.LOCAL_STATE.count(OLD) == 1, "suite local-state reader changed; update this wrapper"
browser.LOCAL_STATE = browser.LOCAL_STATE.replace(OLD, NEW)

sys.argv = [os.path.join(HERE, "..", "pilot07", "run_live_with_origin.py"), "--script", "live_acceptance.py"] + sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
