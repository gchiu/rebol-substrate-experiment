#!/usr/bin/env python3
"""TEACHER-UI-01 live verification on learn.tungjung.nz (Claude). Run on the VPS after the deployment.

usage: tui_live_verify.py      (teacher login from ~/.config/glon/learn-teacher.env, read into memory only)

Uses the independent p12lib client pointed at the public site (verified TLS). Genuine accounts are only
read. One disposable student is created per run (Cantonese class plus a Mandarin grant), exercised, then disabled
(quarantined: sessions revoked). Their passwords are random and never written anywhere.
"""
import base64
import hashlib
import http.client
import json
import pathlib
import secrets
import ssl
import sys
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "pilot12"))
import p12lib as L  # noqa: E402

HOST = "learn.tungjung.nz"
env = dict(l.strip().split("=", 1) for l in (pathlib.Path.home() / ".config/glon/learn-teacher.env").read_text().splitlines() if "=" in l)
R = {"pass": 0, "fail": 0}


def check(label, ok, detail=""):
    R["pass" if ok else "fail"] += 1
    print(("PASS: " if ok else "FAIL: ") + label + ("" if ok else " " + str(detail)[:300]), flush=True)


class Live(L.Stack):
    def __init__(self):
        self.tauth = "Basic " + base64.b64encode(("%s:%s" % (env["GLA_TEACHER_USER"], env["GLA_TEACHER_PASS"])).encode()).decode()
        self.origin = "https://" + HOST
        self.port = 443

    def raw(self, method, path, body=None, headers=None, port=None):
        if port:   # direct backend on loopback (self-signed)
            c = http.client.HTTPSConnection("127.0.0.1", port, context=ssl._create_unverified_context(), timeout=60)
        else:
            c = http.client.HTTPSConnection(HOST, 443, context=ssl.create_default_context(), timeout=60)
        if isinstance(body, str):
            body = body.encode()
        c.request(method, path, body=body, headers=headers or {})
        r = c.getresponse(); data = r.read(); hdrs = r.getheaders(); c.close()
        try:
            j = json.loads(data) if data else None
        except ValueError:
            j = None
        return r.status, j, data, hdrs


s = Live()

# A. teacher boundary
for path in ("/classroom/teacher.html", "/classroom/progress.html", "/api/teacher/students?per_page=1"):
    st, _, _, _ = s.raw("GET", path)
    check("A no login: %s -> 401" % path, st == 401, st)
    st, _, _, _ = s.raw("GET", path, None, {"X-Glon-Teacher": "1"})
    check("A forged X-Glon-Teacher, no login: %s -> 401" % path, st == 401, st)
    st, _ = s.teacher("GET", path)
    check("A teacher login: %s -> 200" % path, st == 200, st)
st, _, _, _ = s.raw("GET", "/api/teacher/students?per_page=1", port=9455)
check("A backend direct without the trusted header -> 403", st == 403, st)
st, j = s.teacher("POST", "/api/teacher/manage?username=nobody-x&action=enable", {}, extra={"Origin": "https://evil.example"})
check("A teacher POST with a foreign Origin -> 403", st == 403, st)

# B. both course editions and tutorials
TUT = {"/student/tutorial.html": "35917a0e71f3bea6", "/courses/mandarin/student/tutorial.html": "a8c2b8c584015ace"}
for path in ("/student/", "/courses/mandarin/student/", "/student/tutorial.html", "/courses/mandarin/student/tutorial.html"):
    st, _, data, _ = s.raw("GET", path)
    check("B %s -> 200" % path, st == 200, st)
    if path in TUT:
        check("B %s unchanged (sha256 %s…)" % (path, TUT[path]), hashlib.sha256(data).hexdigest()[:16] == TUT[path], hashlib.sha256(data).hexdigest()[:16])
for path in ("/student/version.js", "/courses/mandarin/student/version.js", "/version.js"):
    st, _, data, _ = s.raw("GET", path)
    if st == 200:
        check("B %s build 20261216-srs9-pilot-12" % path, b"20261216-srs9-pilot-12" in data, data[:120])

# C. new interface data for the live classroom (read-only)
st, j = s.teacher("GET", "/api/teacher/students?status=all&per_page=100&sort=username")
check("C new list API: 200, matched == total accounts (%s)" % (j or {}).get("total"), st == 200 and j["matched"] == j["total"], (st, str(j)[:120]))
st, a = s.teacher("GET", "/api/teacher/students?per_page=25")
check("C default view: the active students (%s)" % (a or {}).get("active"), st == 200 and a["matched"] == a["active"] and len(a["students"]) == a["active"], (st, str(a)[:120]))
cl = s.teacher("GET", "/api/teacher/classes")[1]
ed = {e["course_id"] for e in cl.get("editions", [])}
check("C both course editions listed", {L.EN, L.ZH} <= ed, ed)
act = [c for c in cl["classes"] if c["status"] == "active"]
cen = next((c for c in act if c["course_id"] == L.EN and "default" in c["name"].lower()), None) or next((c for c in act if c["course_id"] == L.EN), None)
check("C an active Cantonese class exists (%s)" % (cen or {}).get("name"), cen is not None, [(c["name"], c["course_id"]) for c in act])
print("INFO active classes: %s (Mandarin is reached by supplementary grant in production)" % [(c["name"], c["course_id"]) for c in act])

# D. one disposable student: primary class (Cantonese) plus a Mandarin supplementary grant, as genuine students have
tag = secrets.token_hex(2)
u = "tuilive-%s" % tag
pw = secrets.token_urlsafe(18)
made = None
try:
    st, j = s.create_student(u, "TUI live check", pw, cen["id"])
    check("D create disposable %s in %s" % (u, cen["name"]), st in (200, 201), (st, j))
    made = u if st in (200, 201) else None
    st, j = s.supp("grant", username=u, course=L.ZH)
    check("D grant %s supplementary access to %s" % (u, L.ZH), st in (200, 201), (st, j))
    stu = s.student(u, pw)
    check("D %s signs in" % u, stu.login()[0] == 200)
    st, sj = stu.session()
    sup = [x.get("course_id") or x.get("courseId") or x for x in (sj or {}).get("supplementaryCourses", [])]
    check("D session shows the Mandarin grant", st == 200 and (sj or {}).get("student") and any(L.ZH in str(x) for x in sup), (st, str(sj)[:200]))
    for ed_id in (L.EN, L.ZH):
        sv = stu.save(ed_id, "tui-live-check", slide=3, completed=1)
        check("D %s saves a lesson in %s" % (u, ed_id), sv[0] in (200, 201), sv)
        st, sj = stu.sync(ed_id)
        check("D %s reads the %s lesson back" % (u, ed_id), st == 200 and "tui-live-check" in L.lessons_of(sj), (st, str(sj)[:120]))
    st, lj = s.teacher("GET", "/api/teacher/students?" + urllib.parse.urlencode({"q": u, "per_page": 25}))
    row = next((x for x in (lj or {}).get("students", []) if x["username"] == u), None)
    check("D new interface lists %s in %s with the Mandarin grant" % (u, cen["name"]),
          row is not None and row["class_id"] == cen["id"] and any(L.ZH in str(g) for g in row.get("supplementary", [])), row)
    st, pj = s.teacher("GET", "/api/teacher/progress?" + urllib.parse.urlencode({"q": u, "per_page": 25}))
    prow = next((x for x in (pj or {}).get("students", []) if x["username"] == u), None)
    check("D progress (new paged API) shows %s with completed lessons" % u, prow is not None and prow["completed"] >= 1, prow)
    st, cj = s.teacher("GET", "/api/teacher/progress")
    crow = next((x for x in (cj or {}).get("students", []) if x["username"] == u), None)
    check("D classic dashboard API shows %s" % u, st == 200 and crow is not None, (st, crow))
finally:
    if made:
        st, j = s.supp("revoke", username=u, course=L.ZH)
        check("D revoke the disposable Mandarin grant", st == 200, (st, j))
        st, j = s.manage(u, "disable")
        check("D disable (quarantine) %s" % u, st == 200, (st, j))
        st, sj = stu.session()
        check("D after disable the old cookie is signed out (/api/session student null)", st == 200 and (sj or {}).get("student") is None, (st, str(sj)[:120]))
        check("D after disable the old cookie cannot sync (401)", stu.sync(L.EN)[0] == 401)
        check("D after disable the old cookie cannot save (401/403)", stu.save(L.EN, "tui-live-check", slide=4)[0] in (401, 403))
        check("D after disable sign-in is refused", stu.login()[0] in (401, 403))
        st, j = s.teacher("GET", "/api/teacher/students?status=all&per_page=25&q=tuilive-")
        q = {x["username"]: x["status"] for x in (j or {}).get("students", [])}
        check("D all disposable accounts quarantined: %s" % q, q and all(v == "quarantined" for v in q.values()), q)

st, a2 = s.teacher("GET", "/api/teacher/students?per_page=25")
check("E active student list unchanged by the checks (%d)" % a["active"], st == 200 and [x["username"] for x in a2["students"]] == [x["username"] for x in a["students"]], (st,))
print("RESULT pass=%(pass)d fail=%(fail)d" % R)
print("TUI_LIVE " + ("PASS" if R["fail"] == 0 else "FAIL"))
sys.exit(1 if R["fail"] else 0)
