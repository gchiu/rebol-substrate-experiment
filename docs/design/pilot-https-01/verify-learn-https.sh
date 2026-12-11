#!/usr/bin/env bash
# Verify the public learn hostname. Run as the deployment user, no sudo.
set -euo pipefail
BASE=https://learn.tungjung.nz
TEACHER_FILE=${TEACHER_FILE:-$HOME/.config/glon-languages/teacher-password.txt}
python3 - "$BASE" "$TEACHER_FILE" <<'PY'
import base64, ssl, sys, urllib.request, urllib.error
base, teacher_file = sys.argv[1], sys.argv[2]
ctx = ssl.create_default_context()  # public trust only; no unverified context

def req(path, user=None, password=None):
    headers = {}
    if user is not None:
        headers["Authorization"] = "Basic " + base64.b64encode(
            (user + ":" + password).encode()).decode()
    r = urllib.request.Request(base + path, headers=headers)
    try:
        x = urllib.request.urlopen(r, context=ctx, timeout=15)
        return x.status, x.read(80)
    except urllib.error.HTTPError as e:
        return e.code, e.read(80)

status, body = req("/student/")
print("student", status)
assert status == 200, status

status, body = req("/classroom/progress.html")
print("teacher no auth", status)
assert status == 401, status

status, body = req("/api/teacher/progress")
print("teacher api no auth", status)
assert status == 401, status

tp = open(teacher_file).read().strip()
status, body = req("/classroom/progress.html", "teacher", tp)
print("teacher auth", status)
assert status == 200, status

status, body = req("/api/teacher/progress", "teacher", tp)
print("teacher api auth", status)
assert status == 200, status

status, body = req("/api/teacher/progress", "canto", "test")
print("student on teacher api", status)
assert status == 401, status
PY
