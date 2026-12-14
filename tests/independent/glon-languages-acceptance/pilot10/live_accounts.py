"""create|disable the two disposable live-check accounts p10lc01/p10lc02 (writes 0600 students.json)"""
import sys, os, json, secrets, urllib.parse
sys.path.insert(0, "/mnt/d/repos/diagnostics/gpk-2/acct-r/tests/independent/glon-languages-acceptance/lib")
import gl
OWN = "https://" + gl.HOST
SAME = {"Origin": OWN, "Sec-Fetch-Site": "same-origin", "Content-Type": "application/x-www-form-urlencoded"}
T = lambda p, f: gl.req("POST", p, urllib.parse.urlencode(f), SAME, auth=gl.TEACHER)
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "students.json")
if sys.argv[1] == "create":
    pw = {}
    for n in (1, 2):
        u = "p10lc%02d" % (n + 2); p = "Ga-" + secrets.token_urlsafe(12)
        st, b, _, _ = T("/api/teacher/hash", {"password": p}); h = gl.js(b)
        st, b, _, _ = T("/api/teacher/students?" + urllib.parse.urlencode({"username": u, "display_name": "P10 Live Check %d" % n}), {"salt": h["salt"], "hash": h["hash"]})
        print(u, st); pw[u] = p
    fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600); os.write(fd, json.dumps(pw).encode()); os.close(fd)
else:
    for u in ("p10lc03", "p10lc04"):
        st, b, _, _ = T("/api/teacher/manage?" + urllib.parse.urlencode({"username": u, "action": "disable"}), {}); print(u, "disable", st)
    st, b, _, _ = gl.req("GET", "/api/teacher/students?status=all", auth=gl.TEACHER)
    print({s["username"]: s["status"] for s in gl.js(b)["students"] if s["username"].startswith("p10l")})
