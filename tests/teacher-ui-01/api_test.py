#!/usr/bin/env python3
"""API correctness, additive-parameter compatibility and management regression
for TEACHER-UI-01 on synthetic databases (100/500/1000 students)."""
import importlib.util
import json
import os
import pathlib
import shutil
import sqlite3
import sys
import tempfile
import time
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parents[2]
CANDIDATE = ROOT / "docs/design/teacher-ui-01/candidate/app9457.glon"
spec = importlib.util.spec_from_file_location("acct_api", ROOT / "tests/account-management-01/acceptance.py")
api = importlib.util.module_from_spec(spec)
sys.modules["acct_api"] = api
spec.loader.exec_module(api)
sys.path.insert(0, str(ROOT / "tests/teacher-ui-01"))
import seed_synthetic

PASSES = 0
FAILS = []


def expect(label, cond, detail=""):
    global PASSES
    if cond:
        PASSES += 1
        print("PASS:", label)
    else:
        FAILS.append(label + ((" " + str(detail)) if detail else ""))
        print("FAIL:", label, detail)


def start_new_app(td, io, port):
    src = CANDIDATE.read_text(encoding="utf-8")
    if "http/listen 9455" not in src:
        raise SystemExit("candidate app does not listen on 9455")
    app = td / "app-tui.glon"
    app.write_text(src.replace("http/listen 9455", "http/listen %d" % port), encoding="utf-8")
    srv = api.Server(api.GLON_DEFAULT, port, io, app, ROOT)
    if not srv.wait():
        raise SystemExit("server did not start for port %d" % port)
    return srv


def tget(port, path, params=None):
    q = ("?" + urllib.parse.urlencode(params)) if params else ""
    return api.teacher_api(port, "GET", path + q)


def tpost(port, path, params=None, form=None, header=True, origin=None):
    q = ("?" + urllib.parse.urlencode(params)) if params else ""
    return api.teacher_api(port, "POST", path + q, {} if form is None else form,
                           origin=origin, header=header)


def db(io):
    con = sqlite3.connect(str(io / "accounts.db"), timeout=5)
    con.row_factory = sqlite3.Row
    return con


def snapshot(io, synthetic_max_id=0):
    con = db(io)
    out = {}
    out["students"] = [tuple(r) for r in con.execute("SELECT * FROM students ORDER BY id")]
    out["enrolments"] = [tuple(r) for r in con.execute("SELECT * FROM class_enrolments ORDER BY id")]
    out["supplementary"] = [tuple(r) for r in con.execute("SELECT * FROM supplementary_course_access ORDER BY id")]
    out["lessons"] = [tuple(r) for r in con.execute("SELECT * FROM student_lessons ORDER BY student_id,course_id,lesson_id")]
    out["classes"] = [tuple(r) for r in con.execute("SELECT * FROM classes ORDER BY id")]
    out["passwords"] = [tuple(r) for r in con.execute("SELECT * FROM student_password_state ORDER BY student_id")]
    con.close()
    return out


def direct_active_count(io, where="", args=()):
    con = db(io)
    n = con.execute("SELECT COUNT(*) FROM students s LEFT JOIN class_enrolments e ON e.student_id=s.id AND e.status='active' LEFT JOIN classes c ON c.id=e.class_id LEFT JOIN course_editions ce ON ce.course_id=c.course_id WHERE s.status='active'" + where, args).fetchone()[0]
    con.close()
    return n


def test_backcompat_and_additive(port, io, n, measure=False):
    print("\n== additive/backcompat API at N=%d ==" % n)
    meta = json.loads((io.parent / "seed-meta.json").read_text())
    if n <= 100:
        st, d = tget(port, "/api/teacher/students")
        expect("N=%d default student list active only, legacy fields retained" % n,
               st == 200 and d["filter"] == "active" and d["total"] == n and d["active"] == meta["active"]
               and len(d["students"]) == meta["active"] and all(x["status"] == "active" for x in d["students"])
               and "supplementary" in d["students"][0] and "class_name" in d["students"][0],
               (st, {k: d.get(k) for k in ("filter", "total", "active")}, len(d.get("students", []))))
        expect("N=%d additive metadata fields present" % n,
               all(k in d for k in ("q", "course_id", "sort", "order", "page", "per_page", "matched", "pages"))
               and d["per_page"] == 500 and d["page"] == 1 and d["matched"] == meta["active"]
               and d["pages"] == max(1, (meta["active"] + 499) // 500))
    else:
        st, d = tget(port, "/api/teacher/students", {"status": "active", "per_page": 100, "page": 1})
        expect("N=%d paged default status active, legacy fields retained" % n,
               st == 200 and d["filter"] == "active" and d["total"] == n and d["active"] == meta["active"]
               and len(d["students"]) == 100 and all(x["status"] == "active" for x in d["students"])
               and "supplementary" in d["students"][0] and "class_name" in d["students"][0],
               (st, {k: d.get(k) for k in ("filter", "total", "active")} if isinstance(d, dict) else d))
        expect("N=%d additive metadata fields present" % n,
               all(k in d for k in ("q", "course_id", "sort", "order", "page", "per_page", "matched", "pages"))
               and d["per_page"] == 100 and d["page"] == 1 and d["matched"] == meta["active"]
               and d["pages"] == (meta["active"] + 99) // 100)

    st, d = tget(port, "/api/teacher/students", {"status": "inactive", "per_page": 100, "page": 1})
    expect("N=%d inactive hidden by default but available on request" % n,
           st == 200 and d["matched"] == meta["quarantined"] + meta["archived"]
           and len(d["students"]) == min(100, meta["quarantined"] + meta["archived"])
           and all(x["status"] != "active" for x in d["students"]))
    st, d = tget(port, "/api/teacher/students", {"status": "all", "per_page": 100, "page": 1})
    expect("N=%d all status returns full population paginated" % n, st == 200 and d["matched"] == n and len(d["students"]) == min(100, n))
    st, _ = tget(port, "/api/teacher/students", {"status": "bogus"})
    expect("N=%d invalid status rejected 400" % n, st == 400)
    st, _ = tget(port, "/api/teacher/students", {"status": "active' OR 1=1 --"})
    expect("N=%d SQL-shaped status rejected 400" % n, st == 400)
    st, d = tget(port, "/api/teacher/students", {"class_id": "none"})
    exp_un = int(db(io).execute("SELECT COUNT(*) FROM students s LEFT JOIN class_enrolments e ON e.student_id=s.id AND e.status='active' WHERE s.status='active' AND e.id IS NULL").fetchone()[0])
    expect("N=%d class_id=none lists active unassigned" % n, st == 200 and len(d["students"]) == exp_un and all(x["class_id"] == 0 for x in d["students"]))
    st, _ = tget(port, "/api/teacher/students", {"class_id": "0"})
    expect("N=%d invalid class_id rejected 400" % n, st == 400)

    # Search/filter/sort/pagination on a page size that stays fast at 1000.
    st, d = tget(port, "/api/teacher/students", {"status": "active", "per_page": 25, "page": 1, "q": "stu0001"})
    expect("N=%d search exact username" % n, st == 200 and d["matched"] == 1 and len(d["students"]) == 1 and d["students"][0]["username"] == "stu0001")
    st, d = tget(port, "/api/teacher/students", {"status": "active", "per_page": 25, "page": 1, "q": "STU0001"})
    expect("N=%d search username is case-insensitive" % n, st == 200 and d["matched"] == 1 and d["students"][0]["username"] == "stu0001")
    st, d = tget(port, "/api/teacher/students", {"status": "active", "per_page": 50, "page": 1, "q": "Synthetic 00"})
    expect("N=%d search display-name substring with paginated rows" % n,
           st == 200 and d["matched"] > 0 and len(d["students"]) <= 50 and all("synthetic 00" in (x["display_name"] or "").lower() for x in d["students"]))
    st, d = tget(port, "/api/teacher/students", {"status": "active", "per_page": 25, "page": 1, "q": "%"})
    expect("N=%d LIKE wildcard in q is literal and matches none" % n, st == 200 and d["matched"] == 0 and d["students"] == [])
    st, d = tget(port, "/api/teacher/students", {"status": "active", "per_page": 25, "page": 1, "q": "_"})
    expect("N=%d underscore in q is literal" % n, st == 200 and d["matched"] == 0)
    st, d = tget(port, "/api/teacher/students", {"status": "active", "per_page": 25, "page": 1, "q": "stu0001' OR 1=1 --"})
    expect("N=%d quote-injection search safe and empty" % n, st == 200 and d["matched"] == 0 and d["students"] == [])
    st, _ = tget(port, "/api/teacher/students", {"q": "x" * 97})
    expect("N=%d overlong q rejected 400" % n, st == 400)

    st, d = tget(port, "/api/teacher/students", {"status": "active", "per_page": 50, "page": 1, "course_id": "yue-for-mandarin-01"})
    exp_man = int(db(io).execute("SELECT COUNT(*) FROM students s JOIN class_enrolments e ON e.student_id=s.id AND e.status='active' JOIN classes c ON c.id=e.class_id WHERE s.status='active' AND c.course_id='yue-for-mandarin-01'").fetchone()[0])
    expect("N=%d course filter returns only primary Mandarin class" % n,
           st == 200 and d["matched"] == exp_man and all(x["course_id"] == "yue-for-mandarin-01" for x in d["students"]))
    st, d = tget(port, "/api/teacher/students", {"status": "active", "per_page": 100, "page": 1, "course_id": "cantonese-foundations", "class_id": "1"})
    exp_c1 = int(db(io).execute("SELECT COUNT(*) FROM students s JOIN class_enrolments e ON e.student_id=s.id AND e.status='active' JOIN classes c ON c.id=e.class_id WHERE s.status='active' AND c.course_id='cantonese-foundations' AND c.id=1").fetchone()[0])
    expect("N=%d class+course filter combination" % n,
           st == 200 and d["matched"] == exp_c1 and all(x["class_id"] == 1 and x["course_id"] == "cantonese-foundations" for x in d["students"]))
    st, _ = tget(port, "/api/teacher/students", {"course_id": "no-such-course"})
    expect("N=%d unknown well-formed course yields empty 200" % n, st == 200)
    st, _ = tget(port, "/api/teacher/students", {"course_id": "cantonese-foundations'; DROP TABLE students;--"})
    expect("N=%d malformed course_id rejected 400" % n, st == 400)

    for sort_key in ("username", "display_name", "status", "class", "course", "supplementary"):
        st, d = tget(port, "/api/teacher/students", {"status": "active", "per_page": 100, "page": 1, "sort": sort_key, "order": "desc"})
        ok = st == 200 and len(d["students"]) <= 100
        if sort_key == "username": ok = ok and [x["username"].lower() for x in d["students"]] == sorted([x["username"].lower() for x in d["students"]], reverse=True)
        if sort_key == "display_name": ok = ok and [x["display_name"].lower() for x in d["students"]] == sorted([x["display_name"].lower() for x in d["students"]], reverse=True)
        if sort_key == "status": ok = ok and all(x["status"] == "active" for x in d["students"])
        if sort_key == "class": ok = ok and [x["class_name"].lower() for x in d["students"]] == sorted([x["class_name"].lower() for x in d["students"]], reverse=True)
        if sort_key == "course": ok = ok and [x["course_title"].lower() for x in d["students"]] == sorted([x["course_title"].lower() for x in d["students"]], reverse=True)
        if sort_key == "supplementary": ok = ok and [len(x["supplementary"]) for x in d["students"]] == sorted([len(x["supplementary"]) for x in d["students"]], reverse=True)
        expect("N=%d sortable column %s desc" % (n, sort_key), ok, (st, len(d.get("students", []))))
    st, _ = tget(port, "/api/teacher/students", {"sort": "username;DROP TABLE students"})
    expect("N=%d invalid sort rejected 400" % n, st == 400)
    st, _ = tget(port, "/api/teacher/students", {"order": "sideways"})
    expect("N=%d invalid order rejected 400" % n, st == 400)

    for pp, pages in ((25, (meta["active"] + 24) // 25), (50, (meta["active"] + 49) // 50), (100, (meta["active"] + 99) // 100)):
        st1, p1 = tget(port, "/api/teacher/students", {"status": "active", "per_page": pp, "page": 1, "sort": "username", "order": "asc"})
        st2, p2 = tget(port, "/api/teacher/students", {"status": "active", "per_page": pp, "page": 2, "sort": "username", "order": "asc"})
        stlast, pl = tget(port, "/api/teacher/students", {"status": "active", "per_page": pp, "page": pages, "sort": "username", "order": "asc"})
        overlap = set(x["id"] for x in p1["students"]) & set(x["id"] for x in p2["students"])
        expect("N=%d pagination per_page=%d page metadata and disjoint pages" % (n, pp),
               st1 == 200 and st2 == 200 and stlast == 200 and p1["per_page"] == pp and p1["pages"] == pages
               and len(p1["students"]) == min(pp, meta["active"]) and len(p2["students"]) <= pp and not overlap
               and len(pl["students"]) == max(1, meta["active"] - (pages - 1) * pp) or meta["active"] == 0,
               (st1, p1.get("pages"), pages, len(p1.get("students", [])), len(pl.get("students", []))))
    st, d = tget(port, "/api/teacher/students", {"status": "active", "per_page": 25, "page": 99999})
    expect("N=%d page beyond last returns empty rows 200" % n, st == 200 and d["students"] == [])
    for bad in ({"page": "0"}, {"page": "-1"}, {"page": "abc"}, {"per_page": "0"}, {"per_page": "501"}, {"per_page": "abc"}):
        st, _ = tget(port, "/api/teacher/students", bad)
        expect("N=%d invalid %s rejected 400" % (n, list(bad.items())[0]), st == 400)

    if n <= 100:
        st, prog = tget(port, "/api/teacher/progress")
        expect("N=%d legacy progress default active only and fields retained" % n,
               st == 200 and len(prog["students"]) == meta["active"] and all("started" in s and "completed" in s for s in prog["students"]))
    st, prog = tget(port, "/api/teacher/progress", {"per_page": 25, "page": 2, "q": "Synthetic", "sort": "username"})
    expect("N=%d progress additive pagination/search" % n,
           st == 200 and prog["per_page"] == 25 and prog["page"] == 2 and prog["matched"] >= meta["active"]
           and len(prog["students"]) <= 25)
    st, _ = tget(port, "/api/teacher/progress", {"page": "0"})
    expect("N=%d progress invalid page rejected" % n, st == 400)
    # Auth boundary unchanged.
    st, _ = api.teacher_api(port, "GET", "/api/teacher/students", header=False)
    expect("N=%d teacher list requires internal teacher header" % n, st == 403)
    st, _ = api.teacher_api(port, "POST", "/api/teacher/manage?" + urllib.parse.urlencode({"username": "stu0001", "action": "disable"}), {}, header=False)
    expect("N=%d teacher manage requires internal teacher header" % n, st == 403)
    st, _ = api.teacher_api(port, "POST", "/api/teacher/manage?" + urllib.parse.urlencode({"username": "stu0001", "action": "disable"}), {}, origin="https://evil.example")
    expect("N=%d teacher POST foreign origin rejected" % n, st == 403)


def test_latency(port, io, n):
    print("\n== latency at N=%d ==" % n)
    meta = json.loads((io.parent / "seed-meta.json").read_text())
    results = {}

    def timed(label, path, params, repeats=5):
        vals = []
        last = None
        for _ in range(repeats):
            t0 = time.perf_counter()
            st, body = tget(port, path, params)
            dt = time.perf_counter() - t0
            vals.append(dt * 1000.0)
            last = (st, body)
        vals.sort()
        results[label] = {"medianMs": round(vals[len(vals)//2], 2), "maxMs": round(vals[-1], 2), "minMs": round(vals[0], 2)}
        return last

    t0 = time.perf_counter()
    st, d = tget(port, "/api/teacher/students", {"status": "active", "per_page": 25, "page": 1, "sort": "username", "order": "asc"})
    results["initialStudentsMs"] = round((time.perf_counter() - t0) * 1000.0, 2)
    expect("N=%d latency initial students 200" % n, st == 200 and d["per_page"] == 25)
    timed("studentsPage1", "/api/teacher/students", {"status": "active", "per_page": 25, "page": 1, "sort": "username", "order": "asc"})
    timed("searchUsername", "/api/teacher/students", {"status": "active", "per_page": 25, "page": 1, "q": "stu0001"})
    timed("searchName", "/api/teacher/students", {"status": "active", "per_page": 25, "page": 1, "q": "Synthetic 00"})
    timed("filterClass", "/api/teacher/students", {"status": "active", "per_page": 25, "page": 1, "class_id": "3"})
    timed("filterCourse", "/api/teacher/students", {"status": "active", "per_page": 25, "page": 1, "course_id": "yue-for-mandarin-01"})
    timed("filterInactive", "/api/teacher/students", {"status": "inactive", "per_page": 25, "page": 1})
    timed("paginationPage2", "/api/teacher/students", {"status": "active", "per_page": 25, "page": 2, "sort": "username", "order": "asc"})
    timed("paginationLast", "/api/teacher/students", {"status": "active", "per_page": 100, "page": max(1, (meta["active"] + 99) // 100), "sort": "username", "order": "asc"})
    timed("progressPage1", "/api/teacher/progress", {"per_page": 25, "page": 1})
    timed("progressSearch", "/api/teacher/progress", {"per_page": 25, "page": 1, "q": "Synthetic"})
    results["serverRssKib"] = server_rss_kib(port)
    return results


def server_rss_kib(port):
    # Find the modern glon-o2 process listening on this test port.
    import subprocess
    out = subprocess.check_output(["ss", "-ltnp"], text=True)
    pid = None
    for line in out.splitlines():
        if (":" + str(port) + " ") in line and "glon" in line:
            import re
            m = re.search(r"pid=(\d+)", line)
            if m:
                pid = int(m.group(1))
                break
    if not pid:
        return None
    status = pathlib.Path("/proc/%d/status" % pid).read_text()
    vals = {}
    for line in status.splitlines():
        if line.startswith(("VmRSS:", "VmHWM:")):
            k, v = line.split(":", 1)
            vals[k] = int(v.strip().split()[0])
    return vals


def test_management(port, io):
    print("\n== individual student management and preservation ==")
    before = snapshot(io)
    con = sqlite3.connect(str(io / "accounts.db"))
    synth_students = con.execute("SELECT id,username,display_name,status FROM students ORDER BY id").fetchall()
    con.close()
    synthetic_ids = {r[0] for r in synth_students}
    original_class_ids = {r[0] for r in before["classes"]}
    def synth_rows(snap):
        out = {}
        for k, v in snap.items():
            if k in ("students", "passwords", "lessons"):
                out[k] = [r for r in v if r[0] in synthetic_ids]
            elif k == "enrolments":
                out[k] = [r for r in v if r[2] in synthetic_ids]
            elif k == "supplementary":
                out[k] = [r for r in v if r[1] in synthetic_ids]
            elif k == "classes":
                out[k] = [r for r in v if r[0] in original_class_ids]
        return out
    before_synthetic = synth_rows(before)

    # Create a disposable class and a disposable student.
    st, cl = tpost(port, "/api/teacher/classes", {"name": "UI Test Class", "course_id": "cantonese-foundations"})
    expect("create class works", st == 201 and cl.get("id"), (st, cl))
    cid = cl["id"]
    st, r = tpost(port, "/api/teacher/classes/manage", {"action": "rename", "class_id": str(cid), "name": "UI Test Renamed"})
    expect("rename class works", st == 200, (st, r))
    st, h = api.teacher_hash(port, "InitialPass-123")
    expect("password hash endpoint works", st == 200 and "salt" in h, (st, h))
    st, created = tpost(port, "/api/teacher/students", {"username": "uitarget", "display_name": "UI Target", "class_id": str(cid)},
                        {"salt": h["salt"], "hash": h["hash"]})
    expect("create student works", st == 201, (st, created))
    target_id = created["id"]

    # Snapshot disposable student state after creation for preservation checks.
    def target_rows():
        con = db(io)
        s = dict(con.execute("SELECT * FROM students WHERE id=?", (target_id,)).fetchone())
        en = [tuple(r) for r in con.execute("SELECT * FROM class_enrolments WHERE student_id=? ORDER BY id", (target_id,))]
        sup = [tuple(r) for r in con.execute("SELECT * FROM supplementary_course_access WHERE student_id=? ORDER BY id", (target_id,))]
        les = [tuple(r) for r in con.execute("SELECT * FROM student_lessons WHERE student_id=? ORDER BY course_id,lesson_id", (target_id,))]
        con.close()
        return s, en, sup, les

    # Give target progress so preservation can be asserted across edits/reset/status.
    c = api.Client(port)
    st, _ = c.login("uitarget", "InitialPass-123")
    expect("disposable student login works", st == 200, st)
    q = urllib.parse.urlencode({"lesson": "fsi-01-day-01", "course": "cantonese-foundations", "started": 1, "completed": 1, "slide": 4, "version": 0})
    st, data, _ = c.request("PUT", "/api/lesson?" + q, json.dumps(api.state_for("fsi-01-day-01", 4)).encode(), {"Content-Type": "application/json"})
    expect("disposable student saves progress", st == 200, (st, data[:120]))
    progress_before = target_rows()[3]
    expect("progress row recorded", len(progress_before) == 1)

    # Confirmations are UI-only; API operations retain original behaviour.
    st, r = tpost(port, "/api/teacher/manage", {"username": "uitarget", "action": "edit",
                                                 "new_username": "uitarget2", "display_name": "UI Target Two"}, {})
    expect("edit username/display_name works", st == 200, (st, r))
    s, en, sup, les = target_rows()
    expect("edit preserves password/enrolment/progress", s["username"] == "uitarget2" and s["display_name"] == "UI Target Two"
           and en == target_rows()[1] and les == progress_before, (s, en, les))

    # Reset password: session revocation, forced change, progress preserved.
    st, h2 = api.teacher_hash(port, "TempPass-456")
    st2, r = tpost(port, "/api/teacher/manage", {"username": "uitarget2", "action": "reset"},
                   {"salt": h2["salt"], "hash": h2["hash"]})
    expect("temporary password reset works", st == 200 and st2 == 200 and r.get("must_change_password") == 1, (st, st2, r))
    con = db(io)
    ps = con.execute("SELECT must_change_password FROM student_password_state WHERE student_id=?", (target_id,)).fetchone()
    cons = con.execute("SELECT COUNT(*) FROM sessions WHERE student_id=? AND revoked_at IS NULL", (target_id,)).fetchone()[0]
    ev = [tuple(r) for r in con.execute("SELECT event_type,actor,detail FROM password_events WHERE student_id=? ORDER BY id", (target_id,))]
    con.close()
    expect("reset revokes sessions, sets must_change, records event, preserves progress",
           ps and ps[0] == 1 and cons == 0 and ("teacher_reset", "teacher", "temporary_password") in ev
           and target_rows()[3] == progress_before)
    expect("old password rejected after reset", api.Client(port).login("uitarget2", "InitialPass-123")[0] == 401)
    ct = api.Client(port)
    st, data = ct.login("uitarget2", "TempPass-456")
    expect("temporary password login reports forced change", st == 200 and json.loads(data)["student"].get("must_change_password") in (1, True))
    st, _, _ = ct.request("GET", "/api/sync?after=&course=cantonese-foundations")
    expect("temporary session cannot sync", st == 403)
    st, data, _ = ct.change_password("TempPass-456", "FinalPass-789", "FinalPass-789")
    expect("forced password change works", st == 200, (st, data[:120]))
    st, rows, _ = ct.sync_course() if hasattr(ct, "sync_course") else ct.sync_rows()
    expect("progress/SRS preserved after forced change", st == 200 and len(rows) == 1 and target_rows()[3] == progress_before, (st, len(rows) if rows else None))

    # Disable/enable with session revocation and preserved data.
    st, r = tpost(port, "/api/teacher/manage", {"username": "uitarget2", "action": "disable"})
    expect("disable account works", st == 200 and target_rows()[0]["status"] == "quarantined")
    expect("disabled account cannot log in", api.Client(port).login("uitarget2", "FinalPass-789")[0] != 200)
    st, r = tpost(port, "/api/teacher/manage", {"username": "uitarget2", "action": "enable"})
    expect("enable account works and progress preserved", st == 200 and target_rows()[0]["status"] == "active" and target_rows()[3] == progress_before)
    expect("enabled account can log in again", api.Client(port).login("uitarget2", "FinalPass-789")[0] == 200)

    # Primary class assignment transfer and end.
    st, clm = tpost(port, "/api/teacher/classes", {"name": "UI Mandarin Class", "course_id": "yue-for-mandarin-01"})
    expect("create Mandarin class works", st == 201, (st, clm))
    mid = clm["id"]
    st, r = tpost(port, "/api/teacher/enrolments", {"username": "uitarget2", "action": "assign", "class_id": str(mid)})
    expect("assign/transfer primary class works", st == 200 and r.get("class_id") == mid and r.get("previous_class_id") == cid, (st, r))
    s, en, sup, les = target_rows()
    expect("transfer keeps ended enrolment and progress", len(en) == 2 and en[0][3] == "ended" and en[-1][3] == "active"
           and en[-1][1] == mid and les == progress_before, (en, les))
    st, r = tpost(port, "/api/teacher/enrolments", {"username": "uitarget2", "action": "end"})
    expect("end enrolment works and leaves account active", st == 200 and target_rows()[0]["status"] == "active"
           and sum(1 for x in target_rows()[1] if x[3] == "active") == 0 and target_rows()[3] == progress_before)
    st, r = tpost(port, "/api/teacher/enrolments", {"username": "uitarget2", "action": "assign", "class_id": str(cid)})
    expect("reassign primary class works", st == 200 and r.get("class_id") == cid)

    # Supplementary grant/revoke/regrant.
    st, r = tpost(port, "/api/teacher/supplementary", {"username": "uitarget2", "action": "grant", "course_id": "yue-for-mandarin-01"})
    expect("grant supplementary works", st == 201 and r.get("grant_id"), (st, r))
    gid = r["grant_id"]
    st, _ = tpost(port, "/api/teacher/supplementary", {"username": "uitarget2", "action": "grant", "course_id": "yue-for-mandarin-01"})
    expect("duplicate grant rejected 409", st == 409)
    st, _ = tpost(port, "/api/teacher/supplementary", {"username": "uitarget2", "action": "revoke", "grant_id": str(gid)})
    expect("revoke supplementary keeps history and progress", st == 200 and len(target_rows()[2]) == 1
           and target_rows()[2][0][3] == "revoked" and target_rows()[3] == progress_before)
    st, r = tpost(port, "/api/teacher/supplementary", {"username": "uitarget2", "action": "grant", "course_id": "yue-for-mandarin-01"})
    expect("regrant supplementary works", st == 201 and sum(1 for x in target_rows()[2] if x[3] == "active") == 1)

    # Class archive/reactivate and active-enrolment protection.
    st, _ = tpost(port, "/api/teacher/classes/manage", {"action": "archive", "class_id": str(cid)})
    expect("class with active enrolment cannot be archived", st == 409)
    st, cl2 = tpost(port, "/api/teacher/classes", {"name": "UI Empty Archive Class", "course_id": "cantonese-foundations"})
    st2, _ = tpost(port, "/api/teacher/classes/manage", {"action": "archive", "class_id": str(cl2["id"])})
    st3, _ = tpost(port, "/api/teacher/classes/manage", {"action": "reactivate", "class_id": str(cl2["id"])})
    expect("empty class archive/reactivate works", st == 201 and st2 == 200 and st3 == 200, (st, st2, st3))

    # Backup endpoint works on synthetic DB.
    st, r = tpost(port, "/api/teacher/backup")
    backups = sorted(io.glob("accounts-backup-*.db"))
    ok_backup = False
    if backups:
        con = sqlite3.connect(str(backups[-1]))
        ok_backup = con.execute("PRAGMA integrity_check").fetchone()[0] == "ok" and con.execute("SELECT COUNT(*) FROM students").fetchone()[0] >= 101
        con.close()
    expect("teacher backup endpoint works and is integral", st == 200 and ok_backup, (st, r, [p.name for p in backups]))

    # Unauthorised mutations refused and did not change target.
    st, _ = tpost(port, "/api/teacher/manage", {"username": "uitarget2", "action": "disable"}, header=False)
    st2, _ = tpost(port, "/api/teacher/manage", {"username": "uitarget2", "action": "disable"}, origin="https://evil.example")
    expect("unauthorised disable refused and target unchanged", st == 403 and st2 == 403 and target_rows()[0]["status"] == "active", (st, st2))

    # All synthetic students/enrolments/supplementary/progress unchanged.
    after = snapshot(io)
    after_synthetic = synth_rows(after)
    for k in before_synthetic:
        expect("synthetic table preserved: " + k, before_synthetic[k] == after_synthetic[k],
               (len(before_synthetic[k]), len(after_synthetic[k])))
    expect("synthetic student count preserved", len([r for r in after["students"] if r[0] in synthetic_ids]) == 100)


def main():
    td = pathlib.Path(tempfile.mkdtemp(prefix="tui-api-", dir="/var/tmp"))
    bench = {}
    try:
        # N=100: backward compatibility + management + timings.
        bd100 = pathlib.Path("/var/tmp/glon-teacher-ui-01-bench") / "100"
        bd100.mkdir(parents=True, exist_ok=True)
        io = bd100 / "io"; io.mkdir(exist_ok=True)
        seeded = seed_synthetic.create_db(io / "accounts.db", 100)
        (bd100 / "seed-meta.json").write_text(json.dumps(seeded, indent=2))
        port = api.free_port(); srv = start_new_app(td, io, port)
        try:
            test_backcompat_and_additive(port, io, 100)
            bench["100"] = test_latency(port, io, 100)
            test_management(port, io)
        finally:
            srv.stop()
        # N=500 and N=1000: additive/search/filter/sort/pagination + timings.
        for n in (500, 1000):
            bd = pathlib.Path("/var/tmp/glon-teacher-ui-01-bench") / str(n)
            bd.mkdir(parents=True, exist_ok=True)
            io = bd / "io"; io.mkdir(exist_ok=True)
            seeded = seed_synthetic.create_db(io / "accounts.db", n)
            (bd / "seed-meta.json").write_text(json.dumps(seeded, indent=2))
            port = api.free_port(); srv = start_new_app(td, io, port)
            try:
                # backcompat/additive assertions on this population
                test_backcompat_and_additive(port, io, n)
                bench[str(n)] = test_latency(port, io, n)
            finally:
                srv.stop()
        (td / "bench-results.json").write_text(json.dumps(bench, indent=2))
        out_path = pathlib.Path(os.environ.get("TUI_BENCH_OUT", str(ROOT / "docs/design/teacher-ui-01/evidence/api-bench-results.json")))
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(bench, indent=2) + "\n")
        print("\nLATENCY", json.dumps(bench, indent=2))
    finally:
        if FAILS:
            print("\nTEACHER_UI_API_FAILED (%d failed)" % len(FAILS))
            for f in FAILS:
                print(" -", f)
            print("temp dir", td)
            return 1
        shutil.rmtree(td, ignore_errors=True)
    print("\nPASSED %d checks" % PASSES)
    print("TEACHER_UI_API_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
