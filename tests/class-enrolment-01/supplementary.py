#!/usr/bin/env python3
"""GL-LANGUAGES-CLASS-ENROLMENT-01A supplementary course access API acceptance.

Synthetic student + isolated DB only. Covers grant/revoke/history/restart,
authorisation against primary OR supplementary, explicit write course,
separate concurrent two-device progress, primary membership preservation,
read/write revocation, regrant restoration, constraints and password regression.
"""
import argparse
import importlib.util
import json
import pathlib
import shutil
import sqlite3
import sys
import tempfile
import threading
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("acct_api", ROOT / "tests/account-management-01/acceptance.py")
api = importlib.util.module_from_spec(spec)
sys.modules["acct_api"] = api
spec.loader.exec_module(api)

CANDIDATE_APP = ROOT / "docs/design/class-enrolment-01/candidate/app9457.glon"
FAILS = []
PASSES = 0


def expect(label, cond, detail=""):
    global PASSES
    if cond:
        PASSES += 1
        print("PASS:", label)
    else:
        FAILS.append(label + ((" " + str(detail)) if detail else ""))
        print("FAIL:", label, detail)


def start_server(td, io, port, tag="sup"):
    src = CANDIDATE_APP.read_text(encoding="utf-8")
    src = src.replace("http/listen 9455", f"http/listen {port}")
    app = td / f"app-{tag}.glon"
    app.write_text(src, encoding="utf-8")
    srv = api.Server(api.GLON_DEFAULT, port, io, app, ROOT)
    assert srv.wait(), "server did not start"
    return srv


def tget(port, path, params=None):
    q = ("?" + urllib.parse.urlencode(params)) if params else ""
    return api.teacher_api(port, "GET", path + q)


def tpost(port, path, params=None, form=None):
    q = ("?" + urllib.parse.urlencode(params)) if params else ""
    return api.teacher_api(port, "POST", path + q, {} if form is None else form)


def save(c, lesson, course, version=0, slide=3):
    q = urllib.parse.urlencode({"lesson": lesson, "course": course, "started": 1,
                                "completed": 1, "slide": slide, "version": version})
    return c.request("PUT", "/api/lesson?" + q, json.dumps(api.state_for(lesson, slide)).encode(),
                     {"Content-Type": "application/json"})[:2]


def save_no_course(c, lesson, version=0):
    q = urllib.parse.urlencode({"lesson": lesson, "started": 1, "completed": 1, "slide": 3, "version": version})
    return c.request("PUT", "/api/lesson?" + q, json.dumps(api.state_for(lesson, 3)).encode(),
                     {"Content-Type": "application/json"})[:2]


def sync(c, course=None):
    q = "/api/sync?after="
    if course:
        q += "&course=" + urllib.parse.quote(course, safe="")
    st, data, _ = c.request("GET", q)
    if st != 200:
        return st, None, data
    rows = json.loads(data).get("rows", [])
    return st, [r["lesson"] for r in rows], data


def db_connect(io):
    db = sqlite3.connect(str(io / "accounts.db"), timeout=5)
    db.row_factory = sqlite3.Row
    return db


def create_trigger(io, name, sql):
    db = sqlite3.connect(str(io / "accounts.db"))
    db.execute(sql.replace("__NAME__", name))
    db.commit(); db.close()


def drop_trigger(io, name):
    db = sqlite3.connect(str(io / "accounts.db"))
    db.execute("DROP TRIGGER IF EXISTS " + name)
    db.commit(); db.close()


def assert_no_open_tx(io, label):
    db = sqlite3.connect(str(io / "accounts.db"), timeout=0.35)
    try:
        db.execute("BEGIN IMMEDIATE"); db.execute("ROLLBACK")
        expect(label + ": no transaction left open", True)
    except sqlite3.OperationalError as e:
        expect(label + ": no transaction left open", False, e)
    finally:
        db.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--glon", default=str(api.GLON_DEFAULT))
    args = ap.parse_args()
    api.GLON_DEFAULT = pathlib.Path(args.glon)
    td = pathlib.Path(tempfile.mkdtemp(prefix="class-sup-", dir="/var/tmp"))
    io = td / "io"; io.mkdir()
    srv = None
    try:
        port = api.free_port()
        srv = start_server(td, io, port)
        st, cl = tget(port, "/api/teacher/classes")
        expect("classes API available", st == 200 and len(cl["editions"]) == 2, (st, cl))
        st, m = tpost(port, "/api/teacher/classes", {"name": "Mandarin Sup", "course_id": "yue-for-mandarin-01"})
        expect("create Mandarin class", st == 201, (st, m))
        st, eb = tpost(port, "/api/teacher/classes", {"name": "English Other", "course_id": "cantonese-foundations"})
        expect("create second English class", st == 201, (st, eb))
        st, r = api.create_student(port, "supstu", "Supplementary Student", "suppass123")
        expect("create primary English student", st == 201 and r.get("class_id") == 1, (st, r))
        c1 = api.Client(port); st, _ = c1.login("supstu", "suppass123"); expect("student login", st == 200, st)
        st, ses0 = c1.session()
        expect("primary English only, no supplementary initially",
               ses0["enrolment"]["courseId"] == "cantonese-foundations" and ses0["supplementaryCourses"] == [], ses0)
        primary_row = db_connect(io).execute("SELECT id,class_id,status,assigned_at FROM class_enrolments WHERE student_id=(SELECT id FROM students WHERE username='supstu') AND status='active'").fetchone()
        st, r = save(c1, "eng-1", "cantonese-foundations", 0, 4)
        expect("primary English save works", st == 200, (st, r[:120]))

        # Grant validation and authorisation boundary.
        st, _ = api.teacher_api(port, "POST", "/api/teacher/supplementary?" + urllib.parse.urlencode(
            {"username": "supstu", "action": "grant", "course_id": "yue-for-mandarin-01"}), {}, header=False)
        expect("supplementary API requires teacher header", st == 403, st)
        st, _ = api.teacher_api(port, "POST", "/api/teacher/supplementary?" + urllib.parse.urlencode(
            {"username": "supstu", "action": "grant", "course_id": "yue-for-mandarin-01"}), {}, origin="https://evil.example")
        expect("supplementary API rejects foreign origin", st == 403, st)
        st, r = tpost(port, "/api/teacher/supplementary", {"username": "missing", "action": "grant", "course_id": "yue-for-mandarin-01"})
        expect("grant unknown student rejected", st == 400, (st, r))
        st, r = tpost(port, "/api/teacher/supplementary", {"username": "supstu", "action": "grant", "course_id": "no-such-course"})
        expect("grant unknown course rejected", st == 400, (st, r))
        st, r = api.create_student(port, "supinactive", "Supplementary Inactive", "inactivepass1")
        expect("create quarantined-candidate student", st == 201, (st, r))
        st, r = tpost(port, "/api/teacher/manage", {"username": "supinactive", "action": "disable"})
        expect("disable student before supplementary grant", st == 200, (st, r))
        st, r = tpost(port, "/api/teacher/supplementary", {"username": "supinactive", "action": "grant", "course_id": "yue-for-mandarin-01"})
        expect("grant to inactive/quarantined account rejected 400", st == 400, (st, r))
        db = db_connect(io)
        inactive_grants = db.execute("SELECT COUNT(*) AS n FROM supplementary_course_access WHERE student_id=(SELECT id FROM students WHERE username='supinactive')").fetchone()["n"]
        inactive_status = db.execute("SELECT status FROM students WHERE username='supinactive'").fetchone()["status"]
        db.close()
        expect("rejected inactive grant wrote no row and left status quarantined", inactive_grants == 0 and inactive_status == "quarantined", (inactive_grants, inactive_status))
        st, r = tpost(port, "/api/teacher/supplementary", {"username": "supstu", "action": "grant", "course_id": "yue-for-mandarin-01"})
        expect("teacher grants Mandarin supplementary access", st == 201 and r.get("course_id") == "yue-for-mandarin-01" and r.get("grant_id"), (st, r))
        grant1 = r["grant_id"]
        st, r = tpost(port, "/api/teacher/supplementary", {"username": "supstu", "action": "grant", "course_id": "yue-for-mandarin-01"})
        expect("duplicate active supplementary grant rejected 409", st == 409, (st, r))
        st, ses1 = c1.session()
        expect("session returns primary + supplementaryCourses",
               ses1["enrolment"]["courseId"] == "cantonese-foundations" and
               len(ses1["supplementaryCourses"]) == 1 and
               ses1["supplementaryCourses"][0]["courseId"] == "yue-for-mandarin-01" and
               ses1["supplementaryCourses"][0]["editionPath"] == "/courses/mandarin/" and
               ses1["supplementaryCourses"][0]["grantId"] == grant1, ses1)
        db = db_connect(io)
        primary_after = db.execute("SELECT id,class_id,status,assigned_at FROM class_enrolments WHERE student_id=(SELECT id FROM students WHERE username='supstu') AND status='active'").fetchone()
        db.close()
        expect("supplementary grant preserves primary class enrolment row exactly", tuple(primary_row) == tuple(primary_after))
        st, lst = tget(port, "/api/teacher/students", {"status": "active"})
        stu = [s for s in lst["students"] if s["username"] == "supstu"][0]
        expect("teacher student list includes supplementary courses",
               len(stu["supplementary"]) == 1 and stu["supplementary"][0]["courseId"] == "yue-for-mandarin-01", stu)

        # Authorised primary OR supplementary; explicit write course.
        st, r = save(c1, "man-1", "yue-for-mandarin-01", 0, 7)
        expect("supplementary Mandarin save works", st == 200, (st, r[:120]))
        st, r = save_no_course(c1, "man-omit")
        expect("omitted course write still rejected 403", st == 403 and b"course required" in r, (st, r[:120]))
        st, r = save(c1, "bad-1", "forged-course")
        expect("forged course write rejected 403", st == 403 and b"course not assigned" in r, (st, r[:120]))
        st, rows, data = sync(c1, "cantonese-foundations")
        expect("primary sync returns English row only", st == 200 and rows == ["eng-1"], (st, rows))
        st, rows, data = sync(c1, "yue-for-mandarin-01")
        expect("supplementary sync returns Mandarin row only", st == 200 and rows == ["man-1"], (st, rows))
        st, rows, data = sync(c1)
        expect("omitted sync read uses primary English only", st == 200 and rows == ["eng-1"], (st, rows))
        st, rows, data = sync(c1, "forged-course")
        expect("forged supplementary sync rejected 403", st == 403, (st, data[:100]))
        db = db_connect(io)
        lesson_courses = {r["course_id"]: r["lesson_id"] for r in db.execute("SELECT course_id,lesson_id FROM student_lessons WHERE student_id=(SELECT id FROM students WHERE username='supstu')")}
        db.close()
        expect("separate progress rows per course in DB",
               lesson_courses.get("cantonese-foundations") == "eng-1" and lesson_courses.get("yue-for-mandarin-01") == "man-1", lesson_courses)
        st, prog = tget(port, "/api/teacher/progress", {"course": "yue-for-mandarin-01"})
        expect("teacher historical per-course progress includes supplementary progress",
               st == 200 and any(s["username"] == "supstu" and s["started"] == 1 for s in prog["students"]), (st, prog))
        st, prog = tget(port, "/api/teacher/progress", {"class_id": 1})
        expect("primary class progress view still shows primary course progress",
               st == 200 and any(s["username"] == "supstu" and s["started"] == 1 and s["course_id"] == "cantonese-foundations" for s in prog["students"]), (st, prog))

        # Simultaneous two-device study of both courses.
        c_eng = api.Client(port); c_eng.login("supstu", "suppass123")
        c_man = api.Client(port); c_man.login("supstu", "suppass123")
        results = {}
        barrier = threading.Barrier(2)
        def worker(key, client, lesson, course, slide):
            barrier.wait()
            results[key] = save(client, lesson, course, 0, slide)
        t1 = threading.Thread(target=worker, args=("eng", c_eng, "eng-device2", "cantonese-foundations", 6))
        t2 = threading.Thread(target=worker, args=("man", c_man, "man-device2", "yue-for-mandarin-01", 8))
        t1.start(); t2.start(); t1.join(20); t2.join(20)
        expect("simultaneous two-device saves both succeed",
               results.get("eng", (0,))[0] == 200 and results.get("man", (0,))[0] == 200, results)
        st, eng_rows, _ = sync(c_eng, "cantonese-foundations")
        st2, man_rows, _ = sync(c_man, "yue-for-mandarin-01")
        expect("two-device outcome keeps separate course rows and SRS",
               st == 200 and st2 == 200 and set(eng_rows) == {"eng-1", "eng-device2"} and set(man_rows) == {"man-1", "man-device2"},
               (eng_rows, man_rows))

        # Revoke: historical rows retained, read/write access denied, regrant restores.
        st, r = tpost(port, "/api/teacher/supplementary", {"username": "supstu", "action": "revoke", "grant_id": grant1})
        expect("teacher revokes supplementary access", st == 200 and r.get("revoked") == 1 and r.get("grant_id") == grant1, (st, r))
        st, ses2 = c1.session()
        expect("revoked supplementary absent from session and primary preserved",
               ses2["supplementaryCourses"] == [] and ses2["enrolment"]["courseId"] == "cantonese-foundations", ses2)
        st, _rows, r = sync(c1, "yue-for-mandarin-01")
        expect("revoked supplementary read/sync rejected 403", st == 403 and b"course not assigned" in r, (st, r[:120]))
        st, r = save(c1, "man-blocked", "yue-for-mandarin-01", 1)
        expect("revoked supplementary write rejected 403", st == 403 and b"course not assigned" in r, (st, r[:120]))
        st, r = save(c1, "eng-2", "cantonese-foundations", 1)
        expect("primary English still works after supplementary revoke", st == 200, (st, r[:120]))
        db = db_connect(io)
        rows = db.execute("SELECT status,revoked_at,revoked_by FROM supplementary_course_access WHERE id=?", (grant1,)).fetchone()
        lessons = db.execute("SELECT lesson_id FROM student_lessons WHERE student_id=(SELECT id FROM students WHERE username='supstu') AND course_id='yue-for-mandarin-01' ORDER BY lesson_id").fetchall()
        db.close()
        expect("revoked grant row and historical Mandarin progress preserved",
               rows["status"] == "revoked" and rows["revoked_at"] is not None and rows["revoked_by"] == "teacher" and
               [x["lesson_id"] for x in lessons] == ["man-1", "man-device2"], (dict(rows), [dict(x) for x in lessons]))
        st, r = tpost(port, "/api/teacher/supplementary", {"username": "supstu", "action": "revoke", "grant_id": grant1})
        expect("revoking already revoked grant returns 404", st == 404, (st, r))
        st, r = tpost(port, "/api/teacher/supplementary", {"username": "supstu", "action": "grant", "course_id": "yue-for-mandarin-01"})
        expect("regrant supplementary access succeeds with new grant row", st == 201 and r["grant_id"] != grant1, (st, r))
        grant2 = r["grant_id"]
        st, ses3 = c1.session()
        expect("regranted supplementary appears in session",
               len(ses3["supplementaryCourses"]) == 1 and ses3["supplementaryCourses"][0]["grantId"] == grant2, ses3)
        st, rows, data = sync(c1, "yue-for-mandarin-01")
        expect("previous Mandarin progress restores after regrant",
               st == 200 and set(rows) == {"man-1", "man-device2"}, (st, rows))
        db = db_connect(io)
        grants = db.execute("SELECT status FROM supplementary_course_access WHERE student_id=(SELECT id FROM students WHERE username='supstu') ORDER BY id").fetchall()
        db.close()
        expect("supplementary grant history preserves revoked and active rows", [g["status"] for g in grants] == ["revoked", "active"], [dict(g) for g in grants])

        # Revoke by username+course_id also works; primary class change preserves supplementary grant.
        st, r = tpost(port, "/api/teacher/enrolments", {"username": "supstu", "action": "assign", "class_id": eb["id"]})
        expect("primary class transfer between same course", st == 200, (st, r))
        st, ses4 = c1.session()
        expect("primary class change keeps active supplementary grant unchanged",
               ses4["enrolment"]["classId"] == eb["id"] and len(ses4["supplementaryCourses"]) == 1 and ses4["supplementaryCourses"][0]["grantId"] == grant2, ses4)
        st, r = tpost(port, "/api/teacher/supplementary", {"username": "supstu", "action": "revoke", "course_id": "yue-for-mandarin-01"})
        expect("revoke by username+course_id works", st == 200 and r["grant_id"] == grant2, (st, r))
        st, r = tpost(port, "/api/teacher/supplementary", {"username": "supstu", "action": "grant", "course_id": "yue-for-mandarin-01"})
        expect("grant again after class transfer works", st == 201, (st, r))
        # End primary while supplementary remains: union authorisation keeps supplementary active.
        st, r = tpost(port, "/api/teacher/enrolments", {"username": "supstu", "action": "end"})
        expect("primary enrolment can end independently", st == 200, (st, r))
        st, ses5 = c1.session()
        expect("ended primary leaves supplementary active and enrolment null",
               ses5["enrolment"] is None and len(ses5["supplementaryCourses"]) == 1, ses5)
        st, rows, _ = sync(c1, "yue-for-mandarin-01")
        expect("supplementary access authorises read after primary ended", st == 200 and "man-1" in rows, (st, rows))
        st, r = save(c1, "man-after-end", "yue-for-mandarin-01", 2)
        expect("supplementary access authorises write after primary ended", st == 200, (st, r[:120]))
        st, _rows, r = sync(c1, "cantonese-foundations")
        expect("ended primary course rejected 403 despite supplementary", st == 403, (st, r[:120]))
        st, r = tpost(port, "/api/teacher/enrolments", {"username": "supstu", "action": "assign", "class_id": 1})
        expect("restore former primary English class", st == 200, (st, r))
        st, ses6 = c1.session()
        expect("restored primary membership in session alongside supplementary",
               ses6["enrolment"]["classId"] == 1 and len(ses6["supplementaryCourses"]) == 1, ses6)

        # Constraints and injected DB failures.
        db = sqlite3.connect(str(io / "accounts.db"))
        db.execute("PRAGMA foreign_keys=ON")
        sid = db.execute("SELECT id FROM students WHERE username='supstu'").fetchone()[0]
        def rejects(sql, params=()):
            try:
                db.execute(sql, params); db.commit(); return False
            except sqlite3.IntegrityError:
                db.rollback(); return True
        expect("FK rejects supplementary unknown student", rejects(
            "INSERT INTO supplementary_course_access(student_id,course_id,status,granted_at,revoked_at) VALUES (999999,'yue-for-mandarin-01','active',1,NULL)"))
        expect("FK rejects supplementary unknown course", rejects(
            "INSERT INTO supplementary_course_access(student_id,course_id,status,granted_at,revoked_at) VALUES (?, 'forged', 'active', 1, NULL)", (sid,)))
        expect("CHECK rejects active grant with revoked_at", rejects(
            "INSERT INTO supplementary_course_access(student_id,course_id,status,granted_at,revoked_at) VALUES (?, 'cantonese-foundations','active',1,2)", (sid,)))
        expect("CHECK rejects revoked grant without revoked_at", rejects(
            "INSERT INTO supplementary_course_access(student_id,course_id,status,granted_at,revoked_at) VALUES (?, 'cantonese-foundations','revoked',1,NULL)", (sid,)))
        expect("unique partial index rejects duplicate active supplementary grant", rejects(
            "INSERT INTO supplementary_course_access(student_id,course_id,status,granted_at,revoked_at) VALUES (?, 'yue-for-mandarin-01','active',1,NULL)", (sid,)))
        expect("foreign_key_check clean", db.execute("PRAGMA foreign_key_check").fetchall() == [])
        db.close()
        # Inject failure on grant insert and revoke update; state unchanged.
        db = db_connect(io)
        before_supp = [tuple(r) for r in db.execute("SELECT * FROM supplementary_course_access ORDER BY id").fetchall()]
        db.close()
        create_trigger(io, "inject_supp_grant", "CREATE TRIGGER __NAME__ BEFORE INSERT ON supplementary_course_access BEGIN SELECT RAISE(ABORT,'injected grant failure'); END")
        try:
            st, r = tpost(port, "/api/teacher/supplementary", {"username": "supstu", "action": "revoke", "course_id": "yue-for-mandarin-01"})
            expect("setup revoke before grant injection", st == 200, (st, r))
            db = db_connect(io); before_supp = [tuple(x) for x in db.execute("SELECT * FROM supplementary_course_access ORDER BY id").fetchall()]; db.close()
            st, r = tpost(port, "/api/teacher/supplementary", {"username": "supstu", "action": "grant", "course_id": "yue-for-mandarin-01"})
            expect("injected grant failure returns failure", st in (409, 500), (st, r))
            db = db_connect(io); after_supp = [tuple(x) for x in db.execute("SELECT * FROM supplementary_course_access ORDER BY id").fetchall()]; db.close()
            expect("injected grant failure leaves supplementary rows unchanged", after_supp == before_supp)
            assert_no_open_tx(io, "supplementary grant failure")
        finally:
            drop_trigger(io, "inject_supp_grant")
        # grant back for revoke injection test
        st, r = tpost(port, "/api/teacher/supplementary", {"username": "supstu", "action": "grant", "course_id": "yue-for-mandarin-01"})
        expect("grant restored after grant failure test", st == 201, (st, r))
        db = db_connect(io); before_supp = [tuple(x) for x in db.execute("SELECT * FROM supplementary_course_access ORDER BY id").fetchall()]; db.close()
        create_trigger(io, "inject_supp_revoke", "CREATE TRIGGER __NAME__ BEFORE UPDATE ON supplementary_course_access BEGIN SELECT RAISE(ABORT,'injected revoke failure'); END")
        try:
            st, r = tpost(port, "/api/teacher/supplementary", {"username": "supstu", "action": "revoke", "course_id": "yue-for-mandarin-01"})
            expect("injected revoke failure returns 500", st == 500, (st, r))
            db = db_connect(io); after_supp = [tuple(x) for x in db.execute("SELECT * FROM supplementary_course_access ORDER BY id").fetchall()]; db.close()
            expect("injected revoke failure leaves supplementary rows unchanged", after_supp == before_supp)
            assert_no_open_tx(io, "supplementary revoke failure")
        finally:
            drop_trigger(io, "inject_supp_revoke")

        # Restart idempotence: supplementary grant/history preserved.
        db = db_connect(io); pre_restart = [tuple(random_row) for random_row in db.execute("SELECT * FROM supplementary_course_access ORDER BY id").fetchall()]; db.close()
        srv.stop(); srv = None
        port = api.free_port(); srv = start_server(td, io, port, "sup-restart")
        c1.port = port
        st, ses7 = c1.session()
        expect("restart preserves active supplementary access",
               st == 200 and ses7["enrolment"]["classId"] == 1 and len(ses7["supplementaryCourses"]) == 1, (st, ses7))
        db = db_connect(io); post_restart = [tuple(row) for row in db.execute("SELECT * FROM supplementary_course_access ORDER BY id").fetchall()]; db.close()
        expect("restart preserves supplementary history rows exactly", pre_restart == post_restart)

        # Pilot-11 password reset/forced change preserves supplementary access.
        st, h = api.teacher_hash(port, "temppass123")
        st, r = tpost(port, "/api/teacher/manage", {"username": "supstu", "action": "reset"}, {"salt": h["salt"], "hash": h["hash"]})
        expect("password reset works with supplementary access", st == 200, (st, r))
        ct = api.Client(port); st, data = ct.login("supstu", "temppass123")
        expect("temporary password login", st == 200 and b'"must_change_password":1' in data, (st, data[:100]))
        st, _rows, r = sync(ct, "cantonese-foundations")
        expect("temporary session blocked on both courses", st == 403 and b"password change required" in r, (st, r[:100]))
        st, r, _ = ct.change_password("temppass123", "finalpass123", "finalpass123")
        expect("forced change succeeds", st == 200, (st, r[:100]))
        st, ses8 = ct.session()
        expect("forced change keeps primary class and supplementary access",
               ses8["enrolment"]["classId"] == 1 and len(ses8["supplementaryCourses"]) == 1, ses8)
        st, rows, _ = sync(ct, "yue-for-mandarin-01")
        expect("Mandarin progress still accessible after password change", st == 200 and "man-1" in rows, (st, rows))
    finally:
        if srv:
            srv.stop()
        shutil.rmtree(td, ignore_errors=True)
    if FAILS:
        print("\nSUPPLEMENTARY_ACCEPT_FAILED (%d failed)" % len(FAILS))
        for f in FAILS:
            print(" -", f)
        return 1
    print("\nPASSED %d checks" % PASSES)
    print("CLASS_ENROLMENT_SUPPLEMENTARY_ACCEPT_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
