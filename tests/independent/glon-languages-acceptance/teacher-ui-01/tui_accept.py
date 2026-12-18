#!/usr/bin/env python3
"""TEACHER-UI-01 independent acceptance (Claude). Synthetic data only; isolated p12stack.sh stack.

usage: tui_accept.py STACK_DIR STACK_SCRIPT PHASE...
  PHASES: COMPAT FUNC SEC SCALE
  COMPAT  baseline (b27f422 app) and candidate on the same seeded N=100 database: every legacy
          read request must return the same status and the same legacy fields and rows.
  FUNC    candidate: search, filters, sorts and pagination against results computed independently
          from the database; every management operation; progress paging and course isolation.
  SEC     candidate: auth, Origin/CSRF, forged header, malformed and extreme parameters, SQL
          injection and literal search characters; database schema and records unchanged after.
  SCALE   N = 100, 500, 1000: latency and size (baseline and candidate), backend RSS, student
          sign-in/save latency during teacher navigation, oversized responses, size boundary.
Results: printed PASS/FAIL/INFO lines and $STACK_DIR/tui-results.json (measurements).
Nothing outside STACK_DIR is written; nothing is deleted (replaced files are moved to runs/).
"""
import hashlib
import json
import math
import os
import pathlib
import shutil
import sqlite3
import statistics
import subprocess
import sys
import threading
import time
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "pilot12"))
import p12lib as L  # noqa: E402

D = pathlib.Path(sys.argv[1]); STACK = sys.argv[2]; PHASES = sys.argv[3:]
S = D / "stage"; DB = S / "private-card-accounts/accounts.db"; RUNS = D / "runs"; RUNS.mkdir(exist_ok=True)
BASE = D / "base"; DBS = D / "dbs"; DBS.mkdir(exist_ok=True)
# TUI_CANDIDATE selects another extracted overlay (e.g. the 6a46548e corrections); default is the 9869d40a tree
CAND = pathlib.Path(os.environ.get("TUI_CANDIDATE", str(D / "repo/docs/design/teacher-ui-01/candidate")))
SEED = pathlib.Path(__file__).resolve().parent / "tui_seed.py"
EN, ZH = "cantonese-foundations", "yue-for-mandarin-01"
SPW = "synthpass1"  # synthetic password of synthreal1, reused by every generated student
R = {"pass": 0, "fail": 0}; FINDINGS = []; RES = json.loads((D / "tui-results.json").read_text()) if (D / "tui-results.json").exists() else {}
STAMP = time.strftime("%Y%m%dT%H%M%S")


def check(label, ok, detail=""):
    R["pass" if ok else "fail"] += 1
    print(("PASS: " if ok else "FAIL: ") + label + ("" if ok else " " + str(detail)[-500:]), flush=True)
    return ok


def info(m):
    print("INFO " + m, flush=True)


def finding(sev, m):
    FINDINGS.append((sev, m)); print("FINDING [%s]: %s" % (sev, m), flush=True)


def save():
    RES["findings"] = FINDINGS
    (D / "tui-results.json").write_text(json.dumps(RES, indent=1, ensure_ascii=False))


# ---------------------------------------------------------------- stack control
def sh(*a):
    p = subprocess.run(["bash", STACK, *a], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def stop():
    if (D / "backend.pid").exists() or (D / "edge.pid").exists():
        rc, out = sh("stop", str(D)); assert rc == 0, out


def aside(p, tag):
    if p.exists():
        p.rename(RUNS / ("%s-%s-%s" % (STAMP, tag, p.name)))


def prepare_base():
    BASE.mkdir(exist_ok=True)
    if not (BASE / "app9457.glon").exists():
        stop()
        shutil.copyfile(S / "app9457.glon", BASE / "app9457.glon")
        shutil.copyfile(S / "web/classroom/progress.html", BASE / "progress.html")
        shutil.copyfile(DB, BASE / "accounts.db")


def seeded(n):
    out = DBS / ("n%d.db" % n)
    if not out.exists():
        p = subprocess.run([sys.executable, "-I", str(SEED), str(BASE / "accounts.db"), str(out), str(n)], capture_output=True, text=True)
        assert p.returncode == 0, p.stderr; info(p.stdout.strip())
    return out


MODE = {"app": None, "db": None}


def mode(app, dbfile, label):
    """app: 'baseline' or 'candidate'. Installs the app, its classroom pages and a fresh copy of dbfile."""
    stop()
    for suf in ("", "-wal", "-shm"):
        aside(pathlib.Path(str(DB) + suf), "db")
    shutil.copyfile(dbfile, DB); DB.chmod(0o600)
    src = BASE / "app9457.glon" if app == "baseline" else CAND / "app9457.glon"
    shutil.copyfile(src, S / "app9457.glon")
    cl = S / "web/classroom"
    if app == "baseline":
        shutil.copyfile(BASE / "progress.html", cl / "progress.html")
        if (cl / "teacher.html").exists():
            aside(cl / "teacher.html", "web")
    else:
        shutil.copyfile(CAND / "web/classroom/progress.html", cl / "progress.html")
        shutil.copyfile(CAND / "web/classroom/teacher.html", cl / "teacher.html")
    rc, out = sh("start", str(D)); assert rc == 0, out
    MODE.update(app=app, db=dbfile)
    info("mode %s: %s app %s, db %s" % (label, app, hashlib.sha256((S / "app9457.glon").read_bytes()).hexdigest()[:12], dbfile.name))
    return L.Stack(D)


def rss():
    p = (D / "backend.pid").read_text().strip()
    st = dict(l.split(":", 1) for l in pathlib.Path("/proc/%s/status" % p).read_text().splitlines() if ":" in l)
    return int(st["VmRSS"].split()[0]), int(st["VmHWM"].split()[0])


def alive(s):
    try:
        return s.raw("GET", "/version.js")[0] == 200 and pathlib.Path("/proc/" + (D / "backend.pid").read_text().strip()).exists()
    except Exception:
        return False


# ---------------------------------------------------------------- requests
def tget(s, path, auth=True, extra=None, port=None):
    h = {"Origin": s.origin}
    if auth:
        h["Authorization"] = s.tauth
    h.update(extra or {})
    t0 = time.perf_counter()
    try:
        st, j, raw, _ = s.raw("GET", path, None, h, port=port)
    except Exception as e:
        return -1, None, 0, (time.perf_counter() - t0) * 1000, repr(e)
    return st, j, len(raw), (time.perf_counter() - t0) * 1000, raw


def q(sql, *a):
    c = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    try:
        return c.execute(sql, a).fetchall()
    finally:
        c.close()


# ---------------------------------------------------------------- independent model of the list endpoint
def fold(x):
    return x.translate({c: c + 32 for c in range(65, 91)})  # SQLite NOCASE / LIKE: ASCII only


def model_rows():
    return q("""SELECT s.id,s.username,s.display_name,s.status,COALESCE(e.class_id,0),COALESCE(c.name,''),COALESCE(c.course_id,''),
               COALESCE(ce.title,''),(SELECT COUNT(*) FROM supplementary_course_access a WHERE a.student_id=s.id AND a.status='active')
               FROM students s LEFT JOIN class_enrolments e ON e.student_id=s.id AND e.status='active' LEFT JOIN classes c ON c.id=e.class_id
               LEFT JOIN course_editions ce ON ce.course_id=c.course_id""")


def model(rows, status="active", class_id=0, course="", qs="", sort="username", order="asc"):
    out = []
    for r in rows:
        if status == "active" and r[3] != "active":
            continue
        if status == "inactive" and r[3] == "active":
            continue
        if class_id == -1 and r[4] != 0:
            continue
        if class_id > 0 and r[4] != class_id:
            continue
        if course and r[6] != course:
            continue
        if qs and fold(qs) not in fold(r[1]) and fold(qs) not in fold(r[2]):
            continue
        out.append(r)
    k = {"username": lambda r: fold(r[1]).encode(), "display_name": lambda r: fold(r[2]).encode(), "status": lambda r: fold(r[3]).encode(),
         "class": lambda r: fold(r[5]).encode(), "course": lambda r: fold(r[7]).encode(), "supplementary": lambda r: r[8]}[sort]
    out.sort(key=lambda r: r[0])
    out.sort(key=k, reverse=(order == "desc"))
    return [r[0] for r in out]


def walk(s, base_q, per_page):
    ids, pages, matched = [], None, None
    page = 1
    while True:
        st, j, size, ms, _ = tget(s, "/api/teacher/students?" + urllib.parse.urlencode(dict(base_q, page=page, per_page=per_page)))
        if st != 200:
            return None, (st, page)
        matched, pages = j["matched"], j["pages"]
        ids += [x["id"] for x in j["students"]]
        if page >= max(pages, 1):
            return ids, (matched, pages)
        page += 1


# ================================================================= COMPAT
LEGACY = ["/api/teacher/students", "/api/teacher/students?status=active", "/api/teacher/students?status=inactive",
          "/api/teacher/students?status=all", "/api/teacher/students?class_id=1", "/api/teacher/students?class_id=none",
          "/api/teacher/students?status=all&class_id=none", "/api/teacher/students?class_id=CZH", "/api/teacher/students?status=inactive&class_id=1",
          "/api/teacher/students?class_id=0", "/api/teacher/students?class_id=abc", "/api/teacher/students?status=bogus",
          "/api/teacher/progress", "/api/teacher/progress?class_id=1", "/api/teacher/progress?class_id=CZH",
          "/api/teacher/progress?course=" + ZH, "/api/teacher/progress?course=" + EN, "/api/teacher/progress?class_id=0",
          "/api/teacher/progress?class_id=99999", "/api/teacher/classes"]
ADDED_LIST = {"q", "course_id", "sort", "order", "page", "per_page", "matched", "pages"}
ADDED_PROG = {"matched", "page", "per_page", "pages"}


def capture(s):
    czh = str(q("SELECT id FROM classes WHERE name='Mandarin speakers'")[0][0])
    out = {}
    for p in LEGACY:
        p2 = p.replace("CZH", czh)
        st, j, size, ms, raw = tget(s, p2)
        out[p] = {"status": st, "json": j, "size": size}
    return out


def compat(n):
    db = seeded(n)
    sb = mode("baseline", db, "compat-baseline"); b = capture(sb)
    sc = mode("candidate", db, "compat-candidate"); c = capture(sc)
    for p in LEGACY:
        x, y = b[p], c[p]
        if not check("COMPAT N=%d %s: same status (%s)" % (n, p, x["status"]), x["status"] == y["status"], (x["status"], y["status"])):
            continue
        if x["status"] != 200:
            if x["json"] != y["json"]:
                info("COMPAT %s: error body changed %s -> %s" % (p, x["json"], y["json"]))
            continue
        bj, cj = x["json"], y["json"]
        added = set(cj) - set(bj)
        allowed = ADDED_LIST if "/students" in p else ADDED_PROG if "/progress" in p else set()
        check("COMPAT N=%d %s: only documented fields added %s" % (n, p, sorted(added)), added <= allowed, added - allowed)
        for k in bj:
            if k == "students":
                continue
            check("COMPAT N=%d %s: field %s unchanged" % (n, p, k), bj[k] == cj.get(k), (bj[k], cj.get(k)))
        if "students" in bj:
            bs, cs = bj["students"], cj["students"]
            check("COMPAT N=%d %s: same students in the same order (%d)" % (n, p, len(bs)), [r["id"] for r in bs] == [r["id"] for r in cs],
                  ([r["id"] for r in bs][:8], [r["id"] for r in cs][:8]))
            diff = [(r["id"], k) for r, r2 in zip(bs, cs) for k in set(r) | set(r2) if r.get(k) != r2.get(k)]
            check("COMPAT N=%d %s: every row field identical" % (n, p), not diff, diff[:6])
    RES.setdefault("compat", {})[str(n)] = {p: [b[p]["status"], b[p]["size"], c[p]["size"]] for p in LEGACY}
    return sc


# ================================================================= FUNC
def func():
    s = mode("candidate", seeded(100), "func")
    rows = model_rows()
    cls = {r[1]: r[0] for r in q("SELECT id,name FROM classes")}
    cz, ce = cls["Mandarin speakers"], cls["English (default)"]
    cases = [dict(), dict(status="all"), dict(status="inactive"), dict(class_id=ce), dict(class_id="none"), dict(status="all", class_id="none"),
             dict(course_id=ZH), dict(course_id=EN), dict(q="tui00"), dict(q="TUI00"), dict(q="陳大文"), dict(q="🙂"), dict(q="Ångström"),
             dict(q="%"), dict(q="_"), dict(q="!"), dict(q="'"), dict(q='"'), dict(q="\\"), dict(q="50%_off"), dict(q="o'brien"),
             dict(q="長長"), dict(q="zzzz-nomatch"), dict(status="all", q="tui.", course_id=EN), dict(status="all", class_id=cz, q="1")]
    for c in cases:
        mq = dict(status=c.get("status", "active"), class_id=-1 if c.get("class_id") == "none" else int(c.get("class_id", 0)),
                  course=c.get("course_id", ""), qs=c.get("q", ""))
        for sort in ("username", "display_name", "status", "class", "course", "supplementary"):
            for order in ("asc", "desc"):
                exp = model(rows, sort=sort, order=order, **mq)
                if sort != "username" and len(c) > 1 and order == "desc":
                    continue
                got, meta = walk(s, dict(c, sort=sort, order=order), 25)
                lab = "FUNC %s sort=%s %s" % (json.dumps(c, ensure_ascii=False), sort, order)
                if got is None:
                    check(lab + ": request ok", False, meta); continue
                check(lab + ": all pages = independent result (%d), no duplicates or omissions" % len(exp),
                      got == exp and len(set(got)) == len(got) and meta[0] == len(exp) and meta[1] == math.ceil(len(exp) / 25),
                      (len(got), len(exp), meta, [x for x in exp if x not in got][:5], got[:5], exp[:5]))
                if sort != "username":
                    break
    for pp in (25, 50, 100):
        for sort in ("display_name", "class", "supplementary"):
            exp = model(rows, status="all", sort=sort, order="desc")
            got, meta = walk(s, dict(status="all", sort=sort, order="desc"), pp)
            check("FUNC paging per_page=%d status=all sort=%s desc: stable, complete (%d)" % (pp, sort, len(exp)), got == exp, (meta, len(got or [])))
    st, j, *_ = tget(s, "/api/teacher/students?status=all&page=999&per_page=25")
    check("FUNC page beyond the last: 200, empty, matched still the total", st == 200 and j["students"] == [] and j["matched"] == len(model(rows, status="all")), (st, j and j.get("matched")))
    # row content: legacy fields identical in content to a model of the legacy row
    st, j, *_ = tget(s, "/api/teacher/students?status=all&per_page=500")
    sup = {r[0]: r[8] for r in rows}
    bad = [x["id"] for x in j["students"] if not isinstance(x["supplementary"], list) or len(x["supplementary"]) != sup[x["id"]]]
    check("FUNC every row's supplementary list matches its active grants", not bad, bad[:5])
    names = {r[0]: r[2] for r in rows}
    bad = [x["id"] for x in j["students"] if x["display_name"] != names[x["id"]]]
    check("FUNC Unicode, 96-byte and quote/backslash display names round-trip exactly", not bad, bad[:5])
    # progress: paging, search, course isolation
    st, j, *_ = tget(s, "/api/teacher/progress")
    act = q("SELECT COUNT(*) FROM students WHERE status='active'")[0][0]
    check("FUNC progress default: all %d active, matched/pages" % act, st == 200 and len(j["students"]) == act and j["matched"] == act and j["pages"] == 1, (st, j and j.get("matched")))
    seen = []
    for page in range(1, 6):
        st, j, *_ = tget(s, "/api/teacher/progress?per_page=25&page=%d" % page); seen += [x["id"] for x in j["students"]]
    check("FUNC progress paging complete, no duplicates", sorted(seen) == sorted(set(seen)) and len(seen) == act, (len(seen), act))
    st, j, *_ = tget(s, "/api/teacher/progress?q=" + urllib.parse.quote("陳大文"))
    check("FUNC progress search (CJK)", st == 200 and j["students"] and all("陳大文" in x["display_name"] for x in j["students"]), st)
    st, j, *_ = tget(s, "/api/teacher/progress?class_id=%d" % cz)
    zh_started = dict(q("SELECT s.id, SUM(l.started) FROM students s JOIN class_enrolments e ON e.student_id=s.id AND e.status='active' "
                        "JOIN student_lessons l ON l.student_id=s.id AND l.course_id=? WHERE e.class_id=? AND s.status='active' GROUP BY s.id", ZH, cz))
    check("FUNC progress for a Mandarin class counts only Mandarin lessons", st == 200 and all(x["started"] == zh_started.get(x["id"], 0) for x in j["students"])
          and all(x["course_id"] == ZH for x in j["students"]), st)
    st, j, *_ = tget(s, "/api/teacher/progress?course=" + ZH)
    en_only = {r[0] for r in q("SELECT id FROM students s WHERE status='active' AND NOT EXISTS (SELECT 1 FROM student_lessons l WHERE l.student_id=s.id AND l.course_id=?)", ZH)}
    check("FUNC progress course=Mandarin shows 0 for students without Mandarin lessons", st == 200 and all(x["started"] == 0 for x in j["students"] if x["id"] in en_only), st)
    # every management operation (unchanged code paths) through the edge
    u = "tuiacc-new1"; pw1, pw2, tmp = "Acc-pass-1x", "Acc-pass-2y", "Temp-pass-3z"
    st, j = s.create_student(u, "Acceptance 新 student", pw1, ce); check("FUNC create student in a class", st in (200, 201), (st, j))
    st, j, *_ = tget(s, "/api/teacher/students?q=tuiacc-new1"); check("FUNC new student found by search with its class", st == 200 and j["matched"] == 1 and j["students"][0]["class_id"] == ce, j)
    a = s.student(u, pw1); check("FUNC new student signs in", a.login()[0] == 200)
    check("FUNC save progress", a.save(EN, "acc-en-1", slide=2)[0] == 200)
    st, j = s.reset(u, tmp); check("FUNC teacher password reset", st == 200, (st, j))
    check("FUNC old password refused after reset", s.student(u, pw1).login()[0] != 200)
    b = s.student(u, tmp); st, j = b.login(); check("FUNC temporary password signs in with must-change", st == 200 and "must" in json.dumps(j).lower(), j)
    check("FUNC progress blocked until the forced change", b.sync(course=EN)[0] in (401, 403, 409, 428))
    check("FUNC forced change succeeds", b.change_password(tmp, pw2)[0] == 200)
    st, j = b.sync(course=EN); check("FUNC progress kept after reset and change", st == 200 and "acc-en-1" in L.lessons_of(j), st)
    st, j = s.teacher("POST", "/api/teacher/manage?" + urllib.parse.urlencode({"username": u, "action": "edit", "new_username": u, "display_name": "Renamed ✓ student"}))
    check("FUNC edit display name", st == 200, (st, j))
    st, j = s.enrol(u, "assign", cz); check("FUNC move to the Mandarin class", st in (200, 201), (st, j))
    st, j, *_ = tget(s, "/api/teacher/students?q=tuiacc-new1&course_id=" + ZH); check("FUNC course filter follows the move", j["matched"] == 1, j)
    check("FUNC English progress refused after the move (course isolation)", b.sync(course=EN)[0] == 403)
    st, j = s.supp("grant", u, EN); check("FUNC grant English as supplementary", st in (200, 201), (st, j))
    check("FUNC English readable with the grant", b.sync(course=EN)[0] == 200)
    st, j, *_ = tget(s, "/api/teacher/students?q=tuiacc-new1&sort=supplementary&order=desc")
    check("FUNC grant shown in the listing", j["students"][0]["supplementary"] and j["students"][0]["supplementary"][0]["courseId"] == EN, j)
    st, j = s.supp("revoke", u, EN); check("FUNC revoke", st == 200, (st, j)); check("FUNC English refused after revoke", b.sync(course=EN)[0] == 403)
    st, j = s.enrol(u, "end"); check("FUNC end primary enrolment", st == 200, (st, j))
    st, j, *_ = tget(s, "/api/teacher/students?class_id=none&q=tuiacc-new1"); check("FUNC now listed as unassigned", j["matched"] == 1, j)
    st, j = s.manage(u, "disable"); check("FUNC disable", st == 200, (st, j)); check("FUNC disabled student cannot sign in", s.student(u, pw2).login()[0] != 200)
    st, j, *_ = tget(s, "/api/teacher/students?status=inactive&q=tuiacc-new1"); check("FUNC listed as inactive (quarantined)", j["matched"] == 1 and j["students"][0]["status"] == "quarantined", j)
    st, j = s.manage(u, "enable"); check("FUNC enable", st == 200, (st, j)); check("FUNC re-enabled student signs in", s.student(u, pw2).login()[0] == 200)
    st, j = s.create_class("Acceptance class", ZH); check("FUNC create class", st in (200, 201), (st, j))
    nc = q("SELECT id FROM classes WHERE name='Acceptance class'")[0][0]
    for act, extra in (("rename", {"name": "Acceptance class 2"}), ("archive", {}), ("reactivate", {})):
        st, j = s.teacher("POST", "/api/teacher/classes/manage?" + urllib.parse.urlencode(dict({"class_id": nc, "action": act}, **extra)))
        check("FUNC class %s" % act, st == 200, (st, j))
    st, j = s.teacher("POST", "/api/teacher/backup"); check("FUNC backup", st == 200, (st, j))
    # stale-request safety: an action names the student explicitly, so paging/sorting cannot redirect it
    st, j, *_ = tget(s, "/api/teacher/students?status=all&sort=display_name&order=desc&page=3&per_page=25")
    target = [x for x in j["students"] if x["status"] == "active"][0]["username"]
    snap = q("SELECT id,status FROM students ORDER BY id")
    st, j = s.manage(target, "disable")
    after = q("SELECT id,status FROM students ORDER BY id")
    changed = [a for a, b in zip(snap, after) if a != b]
    tid = q("SELECT id FROM students WHERE username=?", target)[0][0]
    check("FUNC action on a row taken from page 3 of a sorted list changes exactly that student", st == 200 and changed == [(tid, "active")], (st, j, changed))
    check("FUNC restore it", s.manage(target, "enable")[0] == 200)


# ================================================================= SEC
def sec():
    s = mode("candidate", seeded(100), "sec")
    schema = q("SELECT sql FROM sqlite_master ORDER BY name"); counts = q("SELECT (SELECT COUNT(*) FROM students),(SELECT COUNT(*) FROM student_lessons),(SELECT COUNT(*) FROM class_enrolments),(SELECT COUNT(*) FROM sessions)")
    rows = model_rows()
    for p in ("/api/teacher/students?page=1&per_page=25", "/api/teacher/progress?per_page=25", "/classroom/teacher.html", "/classroom/progress.html"):
        check("SEC %s without login: 401" % p, tget(s, p, auth=False)[0] == 401)
        check("SEC %s with forged X-Glon-Teacher, no login: 401" % p, tget(s, p, auth=False, extra={"X-Glon-Teacher": "1"})[0] == 401)
    bp = s.backend
    check("SEC backend directly without the trusted header: 403", tget(s, "/api/teacher/students?per_page=25", auth=False, port=bp)[0] == 403)
    for path, form in (("/api/teacher/manage?username=synthreal2&action=disable", None), ("/api/teacher/supplementary?action=grant&username=synthreal2&course_id=" + ZH, None)):
        st, j = s.teacher("POST", path, extra={"Origin": "https://evil.example"})
        check("SEC POST %s with a foreign Origin: 403 (CSRF)" % path.split("?")[0], st == 403, (st, j))
        st, j = s.teacher("POST", path, extra={"Origin": "https://127.0.0.1:1"})
        check("SEC POST %s with a same-site different-port Origin: 403" % path.split("?")[0], st == 403, (st, j))
    check("SEC synthreal2 unchanged after refused POSTs", q("SELECT status FROM students WHERE username='synthreal2'")[0][0] == "active")
    bad = {"page": ["0", "-1", "abc", "1.5", " 1", "1e3", "+1", "%00", "18446744073709551617", "9223372036854775808", "99999999999999999999999"],
           "per_page": ["0", "-1", "501", "100000000000", "abc", "18446744073709551716", "1;DROP TABLE students"],
           "sort": ["bogus", "username;DROP TABLE students", "s.id", "USERNAME", "username ", "(SELECT 1)"],
           "order": ["up", "DESC", "asc;--", ""],
           "class_id": ["-5", "1 OR 1=1", "0x1", "1)--"],
           "course_id": ["x' OR '1'='1", "a" * 97, "cantonese-foundations'--", "../x", "é"],
           "status": ["ACTIVE", "active' OR '1'='1"]}
    for k, vals in bad.items():
        for v in vals:
            path = "/api/teacher/students?" + urllib.parse.urlencode({k: v}) + ("" if k in ("page", "per_page") else "&per_page=25")
            st, j, size, ms, raw = tget(s, path)
            if k == "order" and v == "":
                check("SEC order= (empty) defaults to asc", st == 200 and j["order"] == "asc", st); continue
            if st == 200:
                info("SEC %s=%r accepted: page=%s per_page=%s matched=%s students=%d" % (k, v, j.get("page"), j.get("per_page"), j.get("matched"), len(j.get("students", []))))
                if k == "page" and len(j.get("students", [])) and j.get("page", 0) > 1000:
                    finding("non-blocking", "page=%s wraps in parse-int (no overflow guard): accepted as page %s and returned %d rows of page 1 data"
                            % (v, j.get("page"), len(j["students"])))
                pg, pp = j.get("page", 1), j.get("per_page", 500)
                check("SEC %s=%r: effective page/per_page in range and no extra rows" % (k, v),
                      pg >= 1 and 1 <= pp <= 500 and len(j.get("students", [])) <= pp, (pg, pp, len(j.get("students", []))))
            else:
                check("SEC %s=%r: rejected with 400 JSON error" % (k, v), st == 400 and isinstance(j, dict) and "error" in j, (st, raw[:120] if isinstance(raw, bytes) else raw))
        check("SEC service alive after malformed %s values" % k, alive(s))
    for k, vals in (("page", ["0", "abc", "99999999999999999999999"]), ("per_page", ["0", "501", "abc"])):
        for v in vals:
            st, j, *_ = tget(s, "/api/teacher/progress?" + urllib.parse.urlencode({k: v}))
            if st == 200:
                info("SEC progress %s=%r accepted: page=%s per_page=%s students=%d" % (k, v, j.get("page"), j.get("per_page"), len(j["students"])))
            else:
                check("SEC progress %s=%r: 400" % (k, v), st == 400, st)
    inj = ["' OR '1'='1", "x' OR 1=1 --", "%' UNION SELECT hash,salt,1,1,1,1,1,1,1,1 FROM students --", "'; DROP TABLE students; --",
           "\\' OR 1=1", "!' OR 1=1 --", "' ESCAPE '!' OR 1=1 --", "%%", "__", "!!", "!%", "''", "a'b'c", "\"); DROP TABLE x;--"]
    for v in inj:
        st, j, size, ms, raw = tget(s, "/api/teacher/students?status=all&per_page=500&q=" + urllib.parse.quote(v))
        exp = model(rows, status="all", qs=v)
        check("SEC q=%r: 200 with only literal matches (%d)" % (v, len(exp)), st == 200 and [x["id"] for x in j["students"]] == exp, (st, raw[:160] if isinstance(raw, bytes) else raw, len(exp)))
        st, j, *_ = tget(s, "/api/teacher/progress?q=" + urllib.parse.quote(v))
        check("SEC progress q=%r: 200, literal" % v, st == 200 and all(fold(v) in fold(x["username"]) or fold(v) in fold(x["display_name"]) for x in j["students"]), st)
    for v, lab in (("a" * 96, "96 bytes"), ("長" * 32, "96 bytes CJK")):
        check("SEC q of %s accepted" % lab, tget(s, "/api/teacher/students?q=" + urllib.parse.quote(v))[0] == 200)
    for raw_q, lab in (("a" * 97, "97 bytes"), ("%FF", "invalid UTF-8"), ("%C3", "truncated UTF-8"), ("%ED%A0%80", "UTF-8 surrogate"), ("%00", "NUL"), ("a%00b", "embedded NUL")):
        st, j, size, ms, raw = tget(s, "/api/teacher/students?q=" + raw_q)
        ok = st == 400 or (st == 200 and isinstance(j, dict) and all(isinstance(x, dict) for x in j.get("students", [])))
        check("SEC q=%s: rejected (400) or a valid literal search, never a server error" % lab, ok and st != 500, (st, raw[:160] if isinstance(raw, bytes) else raw))
        if st == 200 and lab.endswith("NUL"):
            info("SEC q=%s returned %d rows (matched %s)" % (lab, len(j["students"]), j.get("matched")))
    check("SEC service alive after injection and encoding probes", alive(s))
    check("SEC schema unchanged after all probes", q("SELECT sql FROM sqlite_master ORDER BY name") == schema)
    check("SEC record counts unchanged after all probes", q("SELECT (SELECT COUNT(*) FROM students),(SELECT COUNT(*) FROM student_lessons),(SELECT COUNT(*) FROM class_enrolments),(SELECT COUNT(*) FROM sessions)")[0][:3] == counts[0][:3])
    # display names that pass valid-display but are not valid UTF-8 or contain JSON metacharacters
    for disp, lab in (('Quote " and \\ back', "quote/backslash"), ("Tab\u007fDEL", "DEL")):
        st, j = s.create_student("tuisec%d" % len(lab), disp, "Sec-pass-1x", None)
        st2, j2, size, ms, raw = tget(s, "/api/teacher/students?status=all&per_page=25&q=tuisec%d" % len(lab))
        check("SEC display name with %s: listing is valid JSON and round-trips" % lab, st2 == 200 and j2 and j2["students"] and j2["students"][0]["display_name"] == disp, (st, st2, raw[:200] if isinstance(raw, bytes) else raw))


# ================================================================= SCALE
NEW_UI = [("page1 25", "/api/teacher/students?per_page=25&page=1"), ("page1 50", "/api/teacher/students?per_page=50&page=1"),
          ("page1 100", "/api/teacher/students?per_page=100&page=1"), ("all statuses 100", "/api/teacher/students?status=all&per_page=100"),
          ("search name", "/api/teacher/students?status=all&per_page=25&q=%E9%99%B3"), ("search username", "/api/teacher/students?per_page=25&q=tui00"),
          ("class filter", "/api/teacher/students?per_page=25&class_id=1"), ("course filter", "/api/teacher/students?per_page=25&course_id=" + ZH),
          ("unassigned", "/api/teacher/students?per_page=25&class_id=none"), ("sort supplementary desc", "/api/teacher/students?per_page=100&sort=supplementary&order=desc"),
          ("sort display desc", "/api/teacher/students?per_page=100&sort=display_name&order=desc"), ("last page 100", "/api/teacher/students?status=all&per_page=100&page=LAST"),
          ("progress page1 25", "/api/teacher/progress?per_page=25"), ("progress search", "/api/teacher/progress?per_page=25&q=tui0"),
          ("classes", "/api/teacher/classes")]
LEGACY_SCALE = [("legacy list (active)", "/api/teacher/students"), ("legacy list all", "/api/teacher/students?status=all"),
                ("legacy progress", "/api/teacher/progress"), ("legacy classes", "/api/teacher/classes")]


def measure(s, specs, n_all):
    out = {}
    for name, p in specs:
        p = p.replace("LAST", str(max(1, math.ceil(n_all / 100))))
        lat, last = [], None
        for _ in range(5):
            st, j, size, ms, raw = tget(s, p); lat.append(ms); last = (st, size, raw if st != 200 else None)
            if st != 200:
                break
        out[name] = {"status": last[0], "bytes": last[1], "ms_median": round(statistics.median(lat), 1), "ms_max": round(max(lat), 1)}
        if last[0] != 200:
            out[name]["error"] = (last[2][:160].decode("utf-8", "replace") if isinstance(last[2], bytes) else str(last[2]))
        out[name]["alive_after"] = alive(s)
    return out


import itertools
LATN = itertools.count()


def student_latency(s, seconds, teacher_load, specs=None):
    stopf = threading.Event(); tl = []
    specs = specs or NEW_UI

    def teacher():
        i = 0
        while not stopf.is_set():
            _, p = specs[i % len(specs)]; i += 1
            st, j, size, ms, raw = tget(s, p.replace("LAST", "2")); tl.append(ms)
    th = None
    if teacher_load:
        th = threading.Thread(target=teacher); th.start()
    sign, savel, errs = [], [], 0
    end = time.time() + seconds; k = 0
    while time.time() < end:
        c = s.student("synthreal1", SPW)
        t0 = time.perf_counter(); st = c.login()[0]; sign.append((time.perf_counter() - t0) * 1000)
        # a new lesson id per cycle: version 0 is then valid (re-saving one lesson at version 0 is a 409 by design)
        t0 = time.perf_counter(); st2 = c.save(EN, "lat-%s-%d" % (STAMP, next(LATN)), slide=k % 9 + 1)[0]; savel.append((time.perf_counter() - t0) * 1000)
        errs += (st != 200) + (st2 != 200); k += 1
        c.logout()
    stopf.set()
    if th:
        th.join()
    med = lambda x: round(statistics.median(x), 1) if x else None
    p95 = lambda x: round(sorted(x)[int(len(x) * 0.95) - 1], 1) if len(x) >= 20 else (round(max(x), 1) if x else None)
    return {"signin_ms_median": med(sign), "signin_ms_p95": p95(sign), "save_ms_median": med(savel), "save_ms_p95": p95(savel),
            "student_cycles": k, "errors": errs, "teacher_requests": len(tl), "teacher_ms_median": med(tl)}


def scale():
    for n in (100, 500, 1000):
        db = seeded(n); n_all = q("SELECT COUNT(*) FROM students")[0][0] if False else n
        res = {}
        for app in ("baseline", "candidate"):
            s = mode(app, db, "scale-%d-%s" % (n, app))
            r0 = rss()
            m = measure(s, LEGACY_SCALE + (NEW_UI if app == "candidate" else []), n)
            r1 = rss()
            res[app] = {"requests": m, "rss_kib_start": r0[0], "rss_kib_after": r1[0], "hwm_kib": r1[1]}
            for name, v in m.items():
                info("SCALE N=%d %s %-24s status %s %7d B %7.1f ms (max %.1f)%s" % (n, app, name, v["status"], v["bytes"], v["ms_median"], v["ms_max"],
                                                                                   "" if v["status"] == 200 else " ERROR " + v.get("error", "")))
                check("SCALE N=%d %s %s: service still alive" % (n, app, name), v["alive_after"])
            if app == "candidate":
                for name, v in m.items():
                    if name.startswith("legacy") or name == "classes":
                        continue
                    check("SCALE N=%d candidate %s: 200 within 1 s" % (n, name), v["status"] == 200 and v["ms_median"] < 1000, v)
                idle = student_latency(s, 15, False); busy = student_latency(s, 20, True)
                res["student_idle"] = idle; res["student_during_teacher_navigation"] = busy
                info("SCALE N=%d student sign-in/save idle %s / %s ms; during teacher navigation %s / %s ms (p95 %s / %s; %d teacher requests, median %s ms)"
                     % (n, idle["signin_ms_median"], idle["save_ms_median"], busy["signin_ms_median"], busy["save_ms_median"], busy["signin_ms_p95"], busy["save_ms_p95"],
                        busy["teacher_requests"], busy["teacher_ms_median"]))
                check("SCALE N=%d student requests succeed during teacher navigation" % n, busy["errors"] == 0 and idle["errors"] == 0, (idle["errors"], busy["errors"]))
                # oversized response and size boundary
                big = measure(s, [("per_page=500 all", "/api/teacher/students?status=all&per_page=500"),
                                  ("per_page=500 sort display", "/api/teacher/students?status=all&per_page=500&sort=display_name")], n)
                res["oversize"] = big
                for name, v in big.items():
                    info("SCALE N=%d oversize %s: status %s %d B%s" % (n, name, v["status"], v["bytes"], "" if v["status"] == 200 else " " + v.get("error", "")))
                    check("SCALE N=%d %s: succeeds or fails gracefully; service alive" % (n, name), v["alive_after"] and v["status"] in (200, 400, 413, 500, 502, 503), v)
                if n == 1000:
                    lo, hi, best = 100, 500, None
                    while lo <= hi:
                        mid = (lo + hi) // 2
                        st, j, size, ms, raw = tget(s, "/api/teacher/students?status=all&per_page=%d&sort=display_name" % mid)
                        if st == 200:
                            best = (mid, size); lo = mid + 1
                        else:
                            hi = mid - 1; fail = (mid, st, raw[:100] if isinstance(raw, bytes) else raw)
                    res["boundary"] = {"largest_ok_per_page": best and best[0], "largest_ok_bytes": best and best[1]}
                    info("SCALE boundary at N=1000 (status=all, display-name order): largest successful per_page %s = %s bytes" % best if best else "none")
                    check("SCALE boundary search left the service alive", alive(s))
                    st, j, size, ms, raw = tget(s, "/classroom/progress.html")
                    check("SCALE legacy dashboard page served at N=1000", st == 200, st)
            r2 = rss(); res[app]["rss_kib_end"] = r2[0]; res[app]["hwm_kib_end"] = r2[1]
            info("SCALE N=%d %s RSS start %d KiB, after requests %d KiB, end %d KiB, peak %d KiB" % (n, app, r0[0], r1[0], r2[0], r2[1]))
        RES.setdefault("scale", {})[str(n)] = res; save()


def lat():
    out = {}
    for n in (100, 500, 1000):
        s = mode("candidate", seeded(n), "lat-%d" % n)
        idle = student_latency(s, 15, False); busy = student_latency(s, 20, True)
        out["candidate-%d" % n] = {"idle": idle, "teacher_new_ui": busy}
        info("LAT N=%d candidate: student sign-in/save idle %s/%s ms (p95 %s/%s); during new-UI navigation %s/%s ms (p95 %s/%s); %d teacher requests, median %s ms"
             % (n, idle["signin_ms_median"], idle["save_ms_median"], idle["signin_ms_p95"], idle["save_ms_p95"], busy["signin_ms_median"], busy["save_ms_median"],
                busy["signin_ms_p95"], busy["save_ms_p95"], busy["teacher_requests"], busy["teacher_ms_median"]))
        check("LAT N=%d student sign-in and save all succeed, idle and during navigation (%d+%d cycles)" % (n, idle["student_cycles"], busy["student_cycles"]),
              idle["errors"] == 0 and busy["errors"] == 0, (idle["errors"], busy["errors"]))
        check("LAT N=%d save p95 under 1 s during teacher navigation" % n, busy["save_ms_p95"] < 1000, busy["save_ms_p95"])
    s = mode("baseline", seeded(100), "lat-baseline-100")
    busy = student_latency(s, 25, True, LEGACY_SCALE[:3])
    out["baseline-100-legacy-dashboard"] = busy
    info("LAT N=100 baseline: student sign-in/save during legacy-dashboard loading %s/%s ms (p95 %s/%s); %d teacher requests, median %s ms"
         % (busy["signin_ms_median"], busy["save_ms_median"], busy["signin_ms_p95"], busy["save_ms_p95"], busy["teacher_requests"], busy["teacher_ms_median"]))
    RES["latency"] = out


def worst():
    """Worst-case rows for the new UI's largest page: 64-byte usernames, 96 '"' display names (JSON-escaped to 192
    bytes), an active grant each, longest class name."""
    w = DBS / "worst.db"
    if not w.exists():
        shutil.copyfile(seeded(100), w)
        c = sqlite3.connect(w)
        ids = [r[0] for r in c.execute("SELECT id FROM students WHERE status='active' ORDER BY id")]
        for k, i in enumerate(ids):
            c.execute("UPDATE students SET username=?, display_name=? WHERE id=?", (("w%03d" % k + "x" * 64)[:64], '"' * 96, i))
            c.execute("DELETE FROM supplementary_course_access WHERE student_id=? AND status='active'", (i,))
            prim = c.execute("SELECT c.course_id FROM class_enrolments e JOIN classes c ON c.id=e.class_id WHERE e.student_id=? AND e.status='active'", (i,)).fetchone()
            c.execute("INSERT INTO supplementary_course_access(student_id,course_id,status,granted_at,granted_by) VALUES (?,?,'active',1,'seed')",
                      (i, ZH if not prim or prim[0] == EN else EN))
        c.execute("UPDATE classes SET name=substr(name || ' ' || hex(randomblob(40)), 1, 64)")
        c.commit(); c.close()
    s = mode("candidate", w, "worst")
    out = {}
    for pp in (25, 50, 100):
        st, j, size, ms, raw = tget(s, "/api/teacher/students?per_page=%d" % pp)
        out[pp] = [st, size]
        info("WORST per_page=%d: status %s, %d bytes" % (pp, st, size))
        check("WORST per_page=%d (the UI's page sizes): succeeds or fails gracefully, service alive" % pp, alive(s))
        if pp == 100 and st != 200:
            finding("non-blocking", "a 100-row page of worst-case rows (96 escaped quotes per name, 64-byte usernames, a grant each) exceeds the 64 KiB response cap: %s" % raw[:80])
    st, j, size, ms, raw = tget(s, "/api/teacher/progress?per_page=100")
    info("WORST progress per_page=100: status %s, %d bytes" % (st, size)); out["progress100"] = [st, size]
    RES["worst"] = out


prepare_base()
for ph in PHASES:
    print("==== " + ph, flush=True)
    {"COMPAT": lambda: compat(100), "COMPAT500": lambda: compat(500), "FUNC": func, "SEC": sec, "SCALE": scale, "LAT": lat, "WORST": worst, "UP": lambda: mode("candidate", seeded(100), "up (left running)"),
     "UPPILOT12": lambda: mode("baseline", seeded(100), "Pilot-12 production stand-in for the deployment rehearsal (left running)"),
     "UPBASE": lambda: mode("candidate", BASE / "accounts.db", "up with the fresh setup DB, for the Pilot-12 regression probes (left running)")}[ph]()
    save()
if not {"UP", "UPBASE", "UPPILOT12"} & set(PHASES):
    stop()
print("RESULT pass=%(pass)d fail=%(fail)d" % R, "findings=%d" % len(FINDINGS))
print("TUI_ACCEPT " + ("PASS" if R["fail"] == 0 else "FAIL"))
sys.exit(1 if R["fail"] else 0)
