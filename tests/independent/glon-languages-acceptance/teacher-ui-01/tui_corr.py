#!/usr/bin/env python3
"""Focused re-acceptance probe for the TEACHER-UI-01 corrections (Claude, independent).

usage: tui_corr.py STACK_DIR      (stack running the corrected candidate on a seeded DB, e.g. tui_accept.py UP)

Checks exactly what 6a46548e claims, against the running stack's edge, using the stack's own teacher
login (read from STACK_DIR/stack.priv into memory only) and the stack database read-only as the model:
  C1 NUL anywhere in q -> exactly 400 on students and progress
  C2 legacy error texts restored ("valid class_id required"); other 400s keep the JSON error shape
  C3 literal searches with real matches equal the database model (', %, _, !, \\, CJK)
  C4 15-digit pagination boundary: 15 digits accepted (incl. leading zeros), 16+ rejected
  C5 concurrent teacher list requests with different parameters each get their own correct answer
"""
import base64
import json
import pathlib
import sqlite3
import ssl
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request

D = pathlib.Path(sys.argv[1])
PORT = int((D / "edge.port").read_text().strip())
U, P = (D / "stack.priv").read_text().splitlines()[:2]
AUTH = "Basic " + base64.b64encode(("%s:%s" % (U, P)).encode()).decode()
DB = D / "stage/private-card-accounts/accounts.db"
CTX = ssl._create_unverified_context()
R = {"pass": 0, "fail": 0}


def check(label, ok, detail=""):
    R["pass" if ok else "fail"] += 1
    print(("PASS: " if ok else "FAIL: ") + label + ("" if ok else " " + str(detail)[:300]), flush=True)


def get(path):
    req = urllib.request.Request("https://127.0.0.1:%d%s" % (PORT, path), headers={"Authorization": AUTH})
    try:
        with urllib.request.urlopen(req, context=CTX, timeout=60) as r:
            b = r.read(); return r.status, b
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def js(b):
    try:
        return json.loads(b)
    except Exception:
        return None


def walk(params):
    """All usernames over every page (per_page 25)."""
    out, page = [], 1
    while True:
        st, b = get("/api/teacher/students?" + urllib.parse.urlencode(dict(params, per_page=25, page=page)))
        j = js(b)
        if st != 200 or j is None:
            return None, (st, b[:120])
        out += [s["username"] for s in j["students"]]
        if page >= max(j["pages"], 1):
            return out, j["matched"]
        page += 1


db = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)


def fold(s):
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in s)  # SQLite LIKE: ASCII-only case folding


def model(q, status="all"):
    rows = db.execute("SELECT username, display_name, status FROM students").fetchall()
    return sorted(u for u, n, st in rows if (status == "all" or (st == "active") == (status == "active"))
                  and (fold(q) in fold(u) or fold(q) in fold(n or "")))


# C1
for ep in ("students", "progress"):
    for q in ("\x00", "a\x00b", "\x00x", "x\x00"):
        st, b = get("/api/teacher/%s?" % ep + urllib.parse.urlencode({"q": q, "per_page": 25}))
        j = js(b)
        check("C1 %s q=%r: exactly 400 with a JSON error" % (ep, q), st == 400 and isinstance(j, dict) and "error" in j, (st, b[:100]))

# C2
for path, want in (("/api/teacher/students?class_id=abc", "valid class_id required"), ("/api/teacher/students?class_id=0", "valid class_id required"),
                   ("/api/teacher/progress?class_id=abc", "valid class_id required"), ("/api/teacher/progress?class_id=0", "valid class_id required"),
                   ("/api/teacher/students?page=0", None), ("/api/teacher/progress?per_page=501", None)):
    st, b = get(path); j = js(b) or {}
    check("C2 %s: 400 %s" % (path, repr(want) if want else "with a JSON error"), st == 400 and (j.get("error") == want if want else bool(j.get("error"))), (st, b[:120]))

# C3
for q in ("O'Brien", "'", "100%", "%", "50%_off", "_", "under_score", "bang!mark", "!", "back\\slash", "\\", "say \"hi\"", "陳", "Zoë", "zoë", "ZOË"):
    got, m = walk({"q": q, "status": "all"})
    exp = model(q)
    check("C3 q=%r: %d rows, equal to the database model" % (q, len(exp)), got is not None and sorted(got) == exp, (m, len(got or []), len(exp)))
for q in ("O'Brien", "50%_off", "bang!mark"):
    st, b = get("/api/teacher/progress?" + urllib.parse.urlencode({"q": q, "per_page": 100})); j = js(b) or {}
    exp = model(q, "active")
    check("C3 progress q=%r equals the active-student model (%d)" % (q, len(exp)), st == 200 and sorted(s["username"] for s in j.get("students", [])) == exp, (st, b[:100]))

# C4
total = js(get("/api/teacher/students?status=all&per_page=25")[1])["matched"]
for v, ok in (("999999999999999", True), ("000000000000002", True), ("1000000000000000", False), ("0000000000000002", False), ("2", True)):
    st, b = get("/api/teacher/students?status=all&per_page=25&page=" + v); j = js(b) or {}
    if ok:
        expect_rows = 25 if int(v) == 2 and total > 25 else (0 if int(v) * 25 - 25 >= total else None)
        check("C4 page=%s (%d chars): 200, page %d%s" % (v, len(v), int(v), "" if expect_rows is None else ", %d rows" % expect_rows),
              st == 200 and j.get("page") == int(v) and (expect_rows is None or len(j["students"]) == expect_rows), (st, b[:120]))
    else:
        check("C4 page=%s (%d chars): 400" % (v, len(v)), st == 400, (st, b[:80]))
for v, ok in ("000000000000025", True), ("0000000000000025", False):
    st, b = get("/api/teacher/progress?per_page=" + v)
    check("C4 progress per_page=%s (%d chars): %s" % (v, len(v), "200" if ok else "400"), st == (200 if ok else 400), (st, b[:80]))

# C5
specs = [{"q": "Student", "status": "all", "sort": "display_name", "order": "desc"}, {"q": "tui.", "status": "active"},
         {"status": "inactive", "sort": "status"}, {"q": "陳", "status": "all", "course_id": "yue-for-mandarin-01"},
         {"class_id": "none", "status": "all"}, {"q": "O'Brien", "status": "all"}]
expect = {}
for i, sp in enumerate(specs):
    st, b = get("/api/teacher/students?" + urllib.parse.urlencode(dict(sp, per_page=50))); expect[i] = b
mismatch = []


def worker(i, n):
    for _ in range(n):
        st, b = get("/api/teacher/students?" + urllib.parse.urlencode(dict(specs[i], per_page=50)))
        if st != 200 or b != expect[i]:
            mismatch.append((i, st, len(b)))


ts = [threading.Thread(target=worker, args=(i, 8)) for i in range(len(specs))]
[t.start() for t in ts]; [t.join() for t in ts]
check("C5 %d concurrent requests over %d different queries: every response identical to its sequential answer" % (8 * len(specs), len(specs)), not mismatch, mismatch[:5])

st, b = get("/version.js")
check("service alive after the probe", st == 200, st)
print("RESULT pass=%(pass)d fail=%(fail)d" % R)
print("TUI_CORR " + ("PASS" if R["fail"] == 0 else "FAIL"))
sys.exit(1 if R["fail"] else 0)
