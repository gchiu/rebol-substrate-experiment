#!/usr/bin/env python3
"""Pilot-12 live acceptance through the public HTTPS front end (Claude, independent).

usage: live_probe.py HOST TEACHER_ENV
Uses publicly trusted TLS (verified). Teacher credentials are read from TEACHER_ENV and kept in memory.
Creates two disposable students (p12l1, p12l2) with random in-memory passwords, never printed, and
quarantines both at the end ('disable' also revokes their sessions). Genuine accounts are only read
through the teacher listing (counts); none is modified.
"""
import base64
import hashlib
import http.client
import json
import pathlib
import re
import secrets
import ssl
import sys
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "pilot12"))
import p12lib as L  # noqa: E402

HOST = sys.argv[1]; ENV = pathlib.Path(sys.argv[2])
NEW = "20261216-srs9-pilot-12"
TLS = ssl.create_default_context()
R = {"pass": 0, "fail": 0}


def check(label, ok, detail=""):
    R["pass" if ok else "fail"] += 1
    print(("PASS: " if ok else "FAIL: ") + label + ("" if ok else " " + str(detail)[-400:]), flush=True)


class Live(L.Stack):
    def __init__(self):
        kv = dict(l.split("=", 1) for l in ENV.read_text().splitlines() if "=" in l)
        u, p = kv["GLA_TEACHER_USER"].strip().strip('"'), kv["GLA_TEACHER_PASS"].strip().strip('"')
        self.tauth = "Basic " + base64.b64encode(("%s:%s" % (u, p)).encode()).decode()
        self.origin = "https://" + HOST

    def raw(self, method, path, body=None, headers=None, port=None):
        c = http.client.HTTPSConnection(HOST, 443, context=TLS, timeout=60)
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


def get(path, **h):
    st, j, data, hdrs = s.raw("GET", path, None, h or {})
    return st, data, dict((k.lower(), v) for k, v in hdrs)


# ---------------------------------------------------------------- public build, editions, tutorials
st, d, _ = get("/version.js"); check("L1 /version.js serves " + NEW, st == 200 and NEW.encode() in d, st)
st, d, _ = get("/student/"); check("L1 English edition /student/ 200", st == 200, st)
st, d, _ = get("/courses/mandarin/student/"); check("L1 Mandarin edition 200 with 教程 link", st == 200 and "教程".encode() in d, st)
for base, ver in (("/student/", "tut-20261217a"), ("/courses/mandarin/student/", "tut-20261217a-zh")):
    st, d, _ = get(base + "tutorial.html")
    check("L2 %stutorial.html 200, build and %s" % (base, ver), st == 200 and NEW.encode() in d and ver.encode() in d, st)
    st, d, _ = get(base + "tutorial/TESTED-BUILD.json"); m = json.loads(d)
    check("L2 %s TESTED-BUILD: build, commit 6c8ed88, checks passed" % base,
          m.get("build") == NEW and str(m.get("commit", "")).startswith("6c8ed880") and m["browser_evidence"]["result"] == "PASS", m.get("build"))
    bad = []
    for rel, want in m["assets"].items():
        st, d, _ = get(base + rel)
        if st != 200 or hashlib.sha256(d).hexdigest() != want:
            bad.append((rel, st))
    check("L2 %s all %d tutorial assets served with recorded hashes" % (base, len(m["assets"])), not bad, bad[:5])

# ---------------------------------------------------------------- auth boundaries (no credentials)
st, _, _ = get("/api/teacher/classes"); check("L3 teacher API 401 without login", st == 401, st)
st, _, _ = get("/api/teacher/classes", **{"X-Glon-Teacher": "1"}); check("L3 forged X-Glon-Teacher header 401", st == 401, st)
st, _, _ = get("/classroom/progress.html"); check("L3 teacher dashboard 401 without login", st == 401, st)
st, j, _, _ = s.raw("POST", "/api/account/password", "", {"Origin": s.origin, "Content-Type": "application/x-www-form-urlencoded"})
check("L3 password route 401 without a session", st == 401, st)
st, _, _ = get("/classroom/progress.html", Authorization=s.tauth); check("L3 teacher dashboard 200 with teacher login", st == 200, st)

# ---------------------------------------------------------------- teacher API and disposable students
c = s.classes()
eds = {e["course_id"] for e in c.get("editions", [])}
check("L4 editions: Cantonese Foundations and Mandarin", {L.EN, L.ZH} <= eds, eds)
en_cls = [k["id"] for k in c["classes"] if k["course_id"] == L.EN and k["status"] == "active"]
check("L4 default English class present", len(en_cls) >= 1, c["classes"]); EC = en_cls[0]
st, j = s.students(); act = [x for x in (j or {}).get("students", []) if x.get("status") == "active"]
genuine = sorted(x["username"] for x in act)
check("L4 teacher listing shows 5 active students by default", len(act) == 5, len(act))

pw = {u: secrets.token_urlsafe(18) for u in ("p12l1", "p12l2")}
for u in pw:
    st, j = s.create_student(u, "Pilot-12 live check " + u[-1], pw[u], EC)
    check("L5 create disposable %s in the English class" % u, st in (200, 201), (st, j))
a, b = s.student("p12l1", pw["p12l1"]), s.student("p12l2", pw["p12l2"])
check("L5 p12l1 signs in", a.login()[0] == 200)
sj = a.session()[1] or {}
check("L5 session shows the English primary class", L.EN in json.dumps(sj), json.dumps(sj)[:300])
LES = "p12live-en-1"
st, j = a.save(L.EN, LES, slide=3); check("L6 English progress saved", st == 200, (st, j))
st, j = a.sync(course=L.EN); check("L6 English progress read back", st == 200 and LES in L.lessons_of(j), (st, list(L.lessons_of(j))[:5]))
check("L6 Mandarin read refused without a grant (403)", a.sync(course=L.ZH)[0] == 403)
check("L6 Mandarin write refused without a grant (403)", a.save(L.ZH, "p12live-zh-1", slide=1)[0] == 403)
a2 = s.student("p12l1", pw["p12l1"]); check("L7 fresh sign-in (new browser)", a2.login()[0] == 200)
st, j = a2.sync(course=L.EN); row = L.lessons_of(j).get(LES) or {}
check("L7 progress restored in the fresh session", st == 200 and LES in L.lessons_of(j), row)
st, j = s.progress(); check("L7 teacher progress lists p12l1", st == 200 and "p12l1" in json.dumps(j), st)

check("L8 p12l2 signs in", b.login()[0] == 200)
st, j = s.supp("grant", "p12l2", L.ZH); check("L8 teacher grants Mandarin to p12l2", st in (200, 201), (st, j))
st, j = b.save(L.ZH, "p12live-zh-1", slide=2); check("L8 Mandarin progress saved with the grant", st == 200, (st, j))
st, j = b.sync(course=L.ZH); check("L8 Mandarin progress read back", st == 200 and "p12live-zh-1" in L.lessons_of(j), st)
st, j = s.supp("revoke", "p12l2", L.ZH); check("L9 teacher revokes Mandarin", st == 200, (st, j))
check("L9 Mandarin refused after revoke (403)", b.sync(course=L.ZH)[0] == 403)
check("L9 English still available after revoke", b.sync(course=L.EN)[0] == 200)
st, j = s.progress(status="all"); check("L9 revoked Mandarin progress kept (teacher view)", st == 200 and "p12live-zh-1" in json.dumps(j), st)
check("L9 p12l1 cannot read p12l2's Mandarin (403)", a2.sync(course=L.ZH)[0] == 403)

# ---------------------------------------------------------------- cleanup: quarantine, sessions revoked
for u, cl in (("p12l1", a2), ("p12l2", b)):
    st, j = s.manage(u, "disable"); check("L10 quarantine %s" % u, st == 200, (st, j))
    check("L10 %s session revoked (sync 401)" % u, cl.sync(course=L.EN)[0] == 401)
    check("L10 %s cannot sign in" % u, s.student(u, pw[u]).login()[0] != 200)
check("L10 old p12l1 session revoked", a.sync(course=L.EN)[0] == 401)
st, j = s.students(); act2 = sorted(x["username"] for x in (j or {}).get("students", []) if x.get("status") == "active")
check("L10 active students unchanged (5, same accounts)", act2 == genuine, len(act2))
pw.clear()
print("RESULT pass=%(pass)d fail=%(fail)d" % R)
print("P12_LIVE " + ("PASS" if R["fail"] == 0 else "FAIL"))
sys.exit(1 if R["fail"] else 0)
