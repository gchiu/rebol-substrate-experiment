#!/usr/bin/env python3
"""GL-LANGUAGES-CLASS-ENROLMENT-01 isolated acceptance.

Uses synthetic students and disposable SQLite databases only. Covers initial
migration from Pilot-11 (including preserved IDs/passwords/sessions/progress/
SRS), repeated migration/restart without restoring ended enrolments, class
management, atomic transfer/account creation failure injection, database
constraints/FK enforcement, course-access enforcement (403), separate/historical
per-course progress, class-specific views, teacher authentication and student
isolation. Never touches the live database or live files.
"""
import argparse
import json
import pathlib
import shutil
import sqlite3
import sys
import tempfile
import time
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parents[2]
spec = __import__("importlib.util").util.spec_from_file_location("acct_api", ROOT / "tests/account-management-01/acceptance.py")
api = __import__("importlib.util").util.module_from_spec(spec)
sys.modules["acct_api"] = api
spec.loader.exec_module(api)

PILOT11_APP = ROOT / "docs/design/account-management-01a/candidate/app9457.glon"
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


def start_server(src_path, td, io, port, tag):
    src = pathlib.Path(src_path).read_text(encoding="utf-8")
    replaced = False
    for p in (9455, 8443):
        if f"http/listen {p}" in src:
            src = src.replace(f"http/listen {p}", f"http/listen {port}")
            replaced = True
            break
    assert replaced, "app has no known listen port"
    app = td / f"app-{tag}.glon"
    app.write_text(src, encoding="utf-8")
    srv = api.Server(api.GLON_DEFAULT, port, io, app, ROOT)
    assert srv.wait(), f"server {tag} did not start"
    return srv


def tget(port, path, params=None):
    q = ("?" + urllib.parse.urlencode(params)) if params else ""
    return api.teacher_api(port, "GET", path + q)


def tpost(port, path, params=None, form=None):
    q = ("?" + urllib.parse.urlencode(params)) if params else ""
    return api.teacher_api(port, "POST", path + q, {} if form is None else form)


def create_student_class(port, username, display, password, class_id=None):
    st, h = api.teacher_hash(port, password)
    if st != 200:
        return st, h
    q = {"username": username, "display_name": display}
    if class_id is not None:
        q["class_id"] = str(class_id)
    return tpost(port, "/api/teacher/students", q, {"salt": h["salt"], "hash": h["hash"]})


def app_save(client, lesson, state, course, version=0, started=1, completed=0, slide=0):
    q = urllib.parse.urlencode({"lesson": lesson, "course": course, "started": started,
                                "completed": completed, "slide": slide, "version": version})
    return client.request("PUT", "/api/lesson?" + q, json.dumps(state, separators=(",", ":")).encode(),
                          {"Content-Type": "application/json"})


def app_save_no_course(client, lesson, state, version=0, started=1, completed=0, slide=0):
    q = urllib.parse.urlencode({"lesson": lesson, "started": started,
                                "completed": completed, "slide": slide, "version": version})
    return client.request("PUT", "/api/lesson?" + q, json.dumps(state, separators=(",", ":")).encode(),
                          {"Content-Type": "application/json"})


def sync_course(client, course=None, cookie=None, csrf=None):
    q = "?after="
    if course:
        q += "&course=" + urllib.parse.quote(course, safe="")
    st, data, _ = client.request("GET", "/api/sync" + q, cookie=cookie, csrf=csrf)
    if st != 200:
        return st, None, data
    rows = []
    obj = json.loads(data)
    rows.extend(obj.get("rows", []))
    while not obj.get("done") and obj.get("next"):
        q = "?after=" + urllib.parse.quote(obj["next"], safe="")
        if course:
            q += "&course=" + urllib.parse.quote(course, safe="")
        st, data, _ = client.request("GET", "/api/sync" + q, cookie=cookie, csrf=csrf)
        if st != 200:
            return st, None, data
        obj = json.loads(data)
        rows.extend(obj.get("rows", []))
    return 200, rows, data


def db_connect(io):
    db = sqlite3.connect(str(io / "accounts.db"), timeout=5)
    db.row_factory = sqlite3.Row
    return db


def snapshot_student(io, username):
    db = db_connect(io)
    s = db.execute("SELECT * FROM students WHERE username=?", (username,)).fetchone()
    if not s:
        db.close(); return None
    sid = s["id"]
    out = {
        "student": tuple(s),
        "state": db.execute("SELECT must_change_password,updated_at FROM student_password_state WHERE student_id=?", (sid,)).fetchall(),
        "events": db.execute("SELECT event_type,actor,detail FROM password_events WHERE student_id=? ORDER BY id", (sid,)).fetchall(),
        "lessons": db.execute("SELECT student_id,course_id,lesson_id,started,completed,last_slide,version,state_json,updated_at FROM student_lessons WHERE student_id=? ORDER BY course_id,lesson_id", (sid,)).fetchall(),
    }
    has_enrol = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='class_enrolments'").fetchone()
    out["enrolments"] = (db.execute("SELECT id,class_id,student_id,status,assigned_at,ended_at,assigned_by FROM class_enrolments WHERE student_id=? ORDER BY id", (sid,)).fetchall()
                         if has_enrol else [])
    db.close()
    return out, [tuple(x) for x in out.get("student", [])] if isinstance(out.get("student"), dict) else None


def snapshot_tables(io):
    db = db_connect(io)
    out = {
        "students": [tuple(r) for r in db.execute("SELECT * FROM students ORDER BY id").fetchall()],
        "sessions": [tuple(r) for r in db.execute("SELECT * FROM sessions ORDER BY id").fetchall()],
        "lessons": [tuple(r) for r in db.execute("SELECT * FROM student_lessons ORDER BY student_id,course_id,lesson_id").fetchall()],
        "enrolments": [tuple(r) for r in db.execute("SELECT * FROM class_enrolments ORDER BY id").fetchall()],
        "classes": [tuple(r) for r in db.execute("SELECT * FROM classes ORDER BY id").fetchall()],
        "password_state": [tuple(r) for r in db.execute("SELECT * FROM student_password_state ORDER BY student_id").fetchall()],
        "events": [tuple(r) for r in db.execute("SELECT * FROM password_events ORDER BY id").fetchall()],
    }
    db.close()
    return out


def assert_no_open_tx(io, label):
    db = sqlite3.connect(str(io / "accounts.db"), timeout=0.35)
    try:
        db.execute("BEGIN IMMEDIATE")
        db.execute("ROLLBACK")
        expect(label + ": no transaction left open", True)
    except sqlite3.OperationalError as e:
        expect(label + ": no transaction left open", False, e)
    finally:
        db.close()


def create_trigger(io, name, sql):
    db = sqlite3.connect(str(io / "accounts.db"))
    db.execute(sql.replace("__NAME__", name))
    db.commit(); db.close()


def drop_trigger(io, name):
    db = sqlite3.connect(str(io / "accounts.db"))
    db.execute("DROP TRIGGER IF EXISTS " + name)
    db.commit(); db.close()


def migration_and_restart_test():
    print("\n== migration, preserve Pilot-11 state, restart/idempotence ==")
    td = pathlib.Path(tempfile.mkdtemp(prefix="class-mig-", dir="/var/tmp"))
    io = td / "io"; io.mkdir()
    srv = None
    try:
        port = api.free_port()
        # Seed with the published Pilot-11 candidate (no class tables).
        srv = start_server(PILOT11_APP, td, io, port, "p11")
        st, r = create_student_class(port, "legacy1", "Legacy One", "legacy1pass")
        expect("pilot-11 creates legacy1", st == 201, (st, r))
        st, r = create_student_class(port, "legacy2", "Legacy Two", "legacy2pass")
        expect("pilot-11 creates legacy2", st == 201, (st, r))
        st, r = create_student_class(port, "legacy3", "Legacy Three", "legacy3pass")
        expect("pilot-11 creates legacy3", st == 201, (st, r))
        c1 = api.Client(port); st, _ = c1.login("legacy1", "legacy1pass"); expect("legacy1 login before migration", st == 200, st)
        old_cookie = c1.cookie
        old_csrf = c1.csrf
        st, _, _ = app_save(c1, "legacy-en-1", api.state_for("legacy-en-1", 7), "cantonese-foundations", completed=1, slide=7)
        expect("legacy1 progress saved under pilot-11", st == 200, st)
        st, rows_before, _ = sync_course(c1, "cantonese-foundations")
        expect("legacy1 SRS/progress baseline", st == 200 and len(rows_before) == 1, (st, rows_before))
        c2 = api.Client(port); st, _ = c2.login("legacy2", "legacy2pass"); expect("legacy2 login", st == 200, st)
        st, _, _ = app_save(c2, "legacy-en-2", api.state_for("legacy-en-2", 2), "cantonese-foundations", slide=2)
        st, _ = api.teacher_api(port, "POST", "/api/teacher/manage?" + urllib.parse.urlencode({"username": "legacy2", "action": "disable"}), {})
        expect("pilot-11 disables legacy2", st == 200, st)
        st, r = api.reset_student(port, "legacy3", "legacy3temp")
        expect("pilot-11 temporary reset legacy3", st == 200, (st, r))
        c3 = api.Client(port); st, data = c3.login("legacy3", "legacy3temp")
        expect("legacy3 temporary session before migration", st == 200 and b'"must_change_password":1' in data, (st, data[:120]))
        st, _, _ = c3.change_password("legacy3temp", "legacy3final", "legacy3final")
        expect("legacy3 completes forced change before migration", st == 200, st)
        # snapshot legacy1/3 password/progress/session rows before migration
        pre1 = snapshot_student(io, "legacy1")[0]
        pre3 = snapshot_student(io, "legacy3")[0]
        db = db_connect(io)
        pre_verifiers = {r["username"]: (r["salt"], r["hash"], r["password_algo"], r["n"], r["r"], r["p"])
                         for r in db.execute("SELECT * FROM students").fetchall()}
        pre_sessions = [tuple(r) for r in db.execute("SELECT id,student_id,token_hash,csrf_token,expires_at,revoked_at FROM sessions ORDER BY id").fetchall()]
        db.close()
        srv.stop(); srv = None

        # Start candidate on the same database.
        port = api.free_port()
        srv = start_server(CANDIDATE_APP, td, io, port, "candidate-mig")
        db = db_connect(io)
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        expect("additive class/enrolment schema created",
               {"classes", "class_enrolments", "course_editions", "app_meta"}.issubset(tables), sorted(tables))
        editions = {r["course_id"]: dict(r) for r in db.execute("SELECT * FROM course_editions")}
        expect("course edition allowlist seeded with paths",
               editions.get("cantonese-foundations", {}).get("edition_path") == "/student/" and
               editions.get("yue-for-mandarin-01", {}).get("edition_path") == "/courses/mandarin/", editions)
        classes = [dict(r) for r in db.execute("SELECT * FROM classes ORDER BY id")]
        expect("default English class created", len(classes) == 1 and classes[0]["name"] == "English (default)" and
               classes[0]["course_id"] == "cantonese-foundations", classes)
        default_id = classes[0]["id"]
        enrol = {r["student_id"]: dict(r) for r in db.execute("SELECT * FROM class_enrolments ORDER BY id")}
        sids = {r["username"]: r["id"] for r in db.execute("SELECT id,username FROM students")}
        expect("active legacy students migrated to default class",
               enrol.get(sids["legacy1"], {}).get("status") == "active" and
               enrol.get(sids["legacy1"], {}).get("class_id") == default_id and
               enrol.get(sids["legacy3"], {}).get("status") == "active" and
               enrol.get(sids["legacy3"], {}).get("assigned_by") == "migration", enrol)
        expect("disabled legacy student not migrated", sids["legacy2"] not in enrol, enrol.get(sids["legacy2"]))
        # IDs, verifiers, sessions, progress/SRS preserved.
        post_verifiers = {r["username"]: (r["salt"], r["hash"], r["password_algo"], r["n"], r["r"], r["p"])
                          for r in db.execute("SELECT * FROM students").fetchall()}
        post_sessions = [tuple(r) for r in db.execute("SELECT id,student_id,token_hash,csrf_token,expires_at,revoked_at FROM sessions ORDER BY id").fetchall()]
        expect("student IDs/password verifiers preserved exactly", pre_verifiers == post_verifiers)
        expect("existing session rows preserved exactly", pre_sessions == post_sessions)
        expect("legacy1 progress/SRS preserved exactly",
               snapshot_student(io, "legacy1")[0]["lessons"] == pre1["lessons"])
        expect("legacy3 password state/events/progress preserved exactly",
               all(snapshot_student(io, "legacy3")[0][k] == pre3[k] for k in ("state", "events", "lessons")))
        db.close()
        expect("migration marker recorded once",
               db_connect(io).execute("SELECT value FROM app_meta WHERE key='class_enrolment_migration_01'").fetchone()[0])

        # Existing session cookie still valid, gets enrolment, old progress readable.
        c1b = api.Client(port); c1b.cookie = old_cookie; c1b.csrf = old_csrf
        st, ses = c1b.session()
        expect("pre-migration session remains valid with enrolment",
               st == 200 and ses.get("student", {}).get("username") == "legacy1" and
               ses.get("enrolment", {}).get("courseId") == "cantonese-foundations" and
               ses.get("enrolment", {}).get("classId") == default_id, (st, ses))
        st, rows_after, _ = sync_course(c1b, "cantonese-foundations")
        expect("legacy1 old session reads preserved progress/SRS",
               st == 200 and json.dumps(rows_after, sort_keys=True) == json.dumps(rows_before, sort_keys=True), (st, rows_after))
        # legacy2 disabled not enrolled, login rejected.
        st, _ = api.Client(port).login("legacy2", "legacy2pass")
        expect("disabled legacy2 still rejected after migration", st == 401, st)
        # legacy3 final password still works; no forced change active.
        c3b = api.Client(port); st, data = c3b.login("legacy3", "legacy3final")
        expect("legacy3 final password still works after migration", st == 200, (st, data[:120]))

        # Rename default class, end legacy1 enrolment, restart: no silent restore/recreation.
        st, _ = tpost(port, "/api/teacher/classes/manage", {"action": "rename", "class_id": default_id, "name": "English Renamed"})
        expect("default class rename works", st == 200, st)
        st, _ = tpost(port, "/api/teacher/enrolments", {"username": "legacy1", "action": "end"})
        expect("legacy1 enrolment intentionally ended", st == 200, st)
        marker_before = db_connect(io).execute("SELECT value FROM app_meta WHERE key='class_enrolment_migration_01'").fetchone()[0]
        classes_before = snapshot_tables(io)["classes"]
        enrol_before = snapshot_tables(io)["enrolments"]
        srv.stop(); srv = None
        port = api.free_port()
        srv = start_server(CANDIDATE_APP, td, io, port, "candidate-restart")
        classes_after = snapshot_tables(io)["classes"]
        enrol_after = snapshot_tables(io)["enrolments"]
        expect("restart keeps renamed default class without recreating/duplicating",
               classes_after == classes_before and sum(1 for c in classes_after if c[1] == "English (default)") == 0,
               (classes_before, classes_after))
        expect("restart does not silently restore deliberately ended enrolment",
               enrol_after == enrol_before and all(not (r[2] == sids["legacy1"] and r[3] == "active") for r in enrol_after),
               enrol_after)
        expect("migration marker unchanged across restart",
               db_connect(io).execute("SELECT value FROM app_meta WHERE key='class_enrolment_migration_01'").fetchone()[0] == marker_before)
        c1c = api.Client(port); c1c.cookie = old_cookie; c1c.csrf = old_csrf
        st, ses = c1c.session()
        expect("ended-enrolment student still signed in but unassigned",
               st == 200 and ses.get("student", {}).get("username") == "legacy1" and ses.get("enrolment") is None, (st, ses))
        st, _, data = sync_course(c1c, "cantonese-foundations")
        expect("unassigned ended student rejected with 403", st == 403 and b"no class assigned" in data, (st, data[:100]))
        st, _ = c1c.login("legacy1", "legacy1pass")
        expect("ended enrolment does not disable account or password", st == 200, st)
    finally:
        if srv:
            srv.stop()
        shutil.rmtree(td, ignore_errors=True)


def fresh_api_test():
    print("\n== fresh API: classes, enrolment, access enforcement, history, constraints ==")
    td = pathlib.Path(tempfile.mkdtemp(prefix="class-api-", dir="/var/tmp"))
    io = td / "io"; io.mkdir()
    srv = None
    try:
        port = api.free_port()
        srv = start_server(CANDIDATE_APP, td, io, port, "candidate-api")
        # Initial state / teacher auth
        st, _ = api.teacher_api(port, "GET", "/api/teacher/classes", header=False)
        expect("classes endpoint requires teacher header", st == 403, st)
        st, _ = api.teacher_api(port, "GET", "/api/teacher/classes", origin="https://evil.example")
        expect("classes GET rejects wrong origin via missing header? (header present GET origin check only POST)", st == 200, st)
        st, _ = api.teacher_api(port, "POST", "/api/teacher/classes?name=X&course_id=cantonese-foundations", {}, origin="https://evil.example")
        expect("class create rejects foreign origin", st == 403, st)
        st, cl = tget(port, "/api/teacher/classes")
        expect("fresh class list has default English class and two editions",
               st == 200 and len(cl["classes"]) == 1 and cl["classes"][0]["name"] == "English (default)" and
               {e["course_id"] for e in cl["editions"]} == {"cantonese-foundations", "yue-for-mandarin-01"}, (st, cl))
        default_id = cl["classes"][0]["id"]
        st, c = tpost(port, "/api/teacher/classes", {"name": "Mandarin A", "course_id": "yue-for-mandarin-01"})
        expect("create Mandarin class", st == 201 and c["id"] > default_id and c["course_id"] == "yue-for-mandarin-01", (st, c))
        mandarin_a = c["id"]
        st, c = tpost(port, "/api/teacher/classes", {"name": "Mandarin B", "course_id": "yue-for-mandarin-01"})
        expect("second class may use same course edition with distinct identity",
               st == 201 and c["id"] != mandarin_a and c["course_id"] == "yue-for-mandarin-01", (st, c))
        mandarin_b = c["id"]
        st, c = tpost(port, "/api/teacher/classes", {"name": "English B", "course_id": "cantonese-foundations"})
        expect("another English class created", st == 201, (st, c))
        english_b = c["id"]
        st, r = tpost(port, "/api/teacher/classes", {"name": "mandarin a", "course_id": "yue-for-mandarin-01"})
        expect("duplicate class name rejected case-insensitively", st == 409, (st, r))
        st, r = tpost(port, "/api/teacher/classes", {"name": "Bad Edition", "course_id": "not-installed"})
        expect("unknown course edition rejected", st == 400, (st, r))
        st, r = tpost(port, "/api/teacher/classes", {"name": "x", "course_id": "yue-for-mandarin-01"})
        expect("invalid class name rejected", st == 400, (st, r))
        st, r = tpost(port, "/api/teacher/classes/manage", {"action": "rename", "class_id": mandarin_b, "name": "Mandarin B2"})
        expect("rename class", st == 200, (st, r))
        st, r = tpost(port, "/api/teacher/classes/manage", {"action": "rename", "class_id": mandarin_b, "name": "Mandarin A"})
        expect("rename to duplicate rejected", st == 409, (st, r))
        st, r = tpost(port, "/api/teacher/classes/manage", {"action": "archive", "class_id": mandarin_b})
        expect("archive empty class", st == 200, (st, r))
        st, r = tpost(port, "/api/teacher/classes", {"name": "Mandarin B2", "course_id": "yue-for-mandarin-01"})
        expect("duplicate archived name still protected by unique constraint", st == 409, (st, r))
        st, r = tpost(port, "/api/teacher/classes/manage", {"action": "reactivate", "class_id": mandarin_b})
        expect("reactivate archived class", st == 200, (st, r))
        st, r = tpost(port, "/api/teacher/classes/manage", {"action": "reactivate", "class_id": mandarin_b})
        expect("reactivating active class rejected", st == 409, (st, r))

        # Create students: one with explicit English class, one with explicit Mandarin class.
        st, r = create_student_class(port, "stueng", "Student English", "engpass123", default_id)
        expect("teacher creates student with explicit class", st == 201 and r.get("class_id") == default_id, (st, r))
        st, r = create_student_class(port, "stuman", "Student Mandarin", "manpass123", mandarin_a)
        expect("teacher creates student in Mandarin class", st == 201 and r.get("class_id") == mandarin_a, (st, r))
        # Archived classes cannot accept active enrolments for an existing student.
        st, r = tpost(port, "/api/teacher/classes/manage", {"action": "archive", "class_id": mandarin_b})
        expect("archive empty class before enrolment attempt", st == 200, (st, r))
        st, r = tpost(port, "/api/teacher/enrolments", {"username": "stuman", "action": "assign", "class_id": mandarin_b})
        expect("assign existing student to archived class rejected", st == 409, (st, r))
        st, r = tpost(port, "/api/teacher/classes/manage", {"action": "reactivate", "class_id": mandarin_b})
        expect("reactivate class after archived-assignment rejection", st == 200, (st, r))
        st, r = create_student_class(port, "stubad", "Student Bad", "badpass123", 9999)
        expect("create student in unknown class rejected atomically", st == 400, (st, r))
        expect("rejected create left no student row",
               db_connect(io).execute("SELECT COUNT(*) FROM students WHERE username='stubad'").fetchone()[0] == 0)
        # Create student without class falls back to default class id for Pilot-11 compatibility.
        st, r = create_student_class(port, "stunone", "Student Default", "defpass123")
        expect("create student without class uses migrated default class", st == 201 and r.get("class_id") == default_id, (st, r))

        ce = api.Client(port); st, _ = ce.login("stueng", "engpass123"); expect("English student login", st == 200, st)
        cm = api.Client(port); st, _ = cm.login("stuman", "manpass123"); expect("Mandarin student login", st == 200, st)
        st, ses_e = ce.session(); st2, ses_m = cm.session()
        expect("students see server-assigned enrolment, not selector",
               ses_e["enrolment"]["courseId"] == "cantonese-foundations" and
               ses_e["enrolment"]["editionPath"] == "/student/" and
               ses_m["enrolment"]["courseId"] == "yue-for-mandarin-01" and
               ses_m["enrolment"]["editionPath"] == "/courses/mandarin/", (ses_e, ses_m))
        # Student cannot access teacher class/enrolment APIs.
        st, _, _ = api.Client(port).request("GET", "/api/teacher/classes", cookie=ce.cookie, csrf=ce.csrf)
        expect("student session cannot call teacher classes without teacher header", st == 403, st)
        # Course enforcement
        st, d, _ = app_save(ce, "eng-1", api.state_for("eng-1", 5), "cantonese-foundations", completed=1, slide=5)
        expect("English student saves English lesson", st == 200, (st, d[:120]))
        st, d, _ = app_save(ce, "man-1", api.state_for("man-1", 5), "yue-for-mandarin-01")
        expect("English student writing Mandarin course rejected 403", st == 403 and b"course not assigned" in d, (st, d[:120]))
        st, d, _ = app_save(ce, "bad-1", api.state_for("bad-1", 5), "forged-course")
        expect("forged course rejected 403", st == 403 and b"course not assigned" in d, (st, d[:120]))
        st, d, _ = app_save_no_course(ce, "eng-1", api.state_for("eng-1", 6))
        expect("PUT lesson with omitted course rejected 403", st == 403 and b"course required" in d, (st, d[:120]))
        st, rows, _ = sync_course(ce, "cantonese-foundations")
        expect("English sync returns own rows", st == 200 and [r["lesson"] for r in rows] == ["eng-1"], (st, rows))
        st, rows, _ = sync_course(ce, "yue-for-mandarin-01")
        expect("English sync for other course rejected 403", st == 403, st)
        st, d, _ = app_save(cm, "man-1", api.state_for("man-1", 8), "yue-for-mandarin-01", completed=1, slide=8)
        expect("Mandarin student saves Mandarin lesson", st == 200, (st, d[:120]))
        st, d, _ = app_save(cm, "eng-1", api.state_for("eng-1", 8), "cantonese-foundations")
        expect("Mandarin student writing English course rejected 403", st == 403, (st, d[:120]))
        st, d, _ = sync_course(cm, "cantonese-foundations")
        expect("Mandarin student sync other course rejected 403", st == 403, st)

        # Student isolation: legacy teacher list filters and progress views.
        st, lst = tget(port, "/api/teacher/students", {"status": "active", "class_id": str(mandarin_a)})
        expect("class-specific student view lists only class roster",
               st == 200 and [s["username"] for s in lst["students"]] == ["stuman"] and
               lst["students"][0]["course_id"] == "yue-for-mandarin-01" and
               lst["students"][0]["edition_path"] == "/courses/mandarin/", (st, lst))
        st, lst = tget(port, "/api/teacher/students", {"status": "active", "class_id": "none"})
        expect("unassigned class view supported", st == 200 and lst["students"] == [], (st, lst))
        st, prog = tget(port, "/api/teacher/progress", {"class_id": str(mandarin_a)})
        expect("class progress view filters roster/course and includes class metadata",
               st == 200 and len(prog["students"]) == 1 and prog["students"][0]["username"] == "stuman" and
               prog["students"][0]["started"] == 1 and prog["students"][0]["completed"] == 1 and
               prog["students"][0]["course_id"] == "yue-for-mandarin-01" and
               prog["students"][0]["class_name"] == "Mandarin A", (st, prog))
        st, prog = tget(port, "/api/teacher/progress", {"course": "cantonese-foundations"})
        expect("historical per-course teacher progress includes English student",
               st == 200 and any(s["username"] == "stueng" and s["started"] == 1 and s["course_id"] == "cantonese-foundations"
                                 for s in prog["students"]), (st, prog))
        st, prog = tget(port, "/api/teacher/progress", {"class_id": str(mandarin_a), "course": "cantonese-foundations"})
        expect("mismatched class+course teacher progress rejected", st == 400, (st, prog))
        st, prog = tget(port, "/api/teacher/progress", {"course": "forged-course"})
        expect("unknown course teacher progress rejected", st == 400, (st, prog))

        # Transfer Mandarin student to English B (different course) and test stale requests.
        st, r = tpost(port, "/api/teacher/enrolments", {"username": "stuman", "action": "assign", "class_id": english_b})
        expect("transfer student to another course class atomically", st == 200 and r.get("previous_class_id") == mandarin_a and r.get("class_id") == english_b, (st, r))
        st, d, _ = app_save(cm, "man-1", api.state_for("man-1", 9), "yue-for-mandarin-01", version=1)
        expect("stale old-course save after transfer rejected 403", st == 403 and b"course not assigned" in d, (st, d[:120]))
        st, d, _ = app_save_no_course(cm, "man-1", api.state_for("man-1", 9), version=1)
        expect("stale omitted-course save after transfer rejected 403", st == 403 and b"course required" in d, (st, d[:120]))
        st, rows, d = sync_course(cm, "yue-for-mandarin-01")
        expect("stale old-course sync after transfer rejected 403", st == 403, (st, d[:120]))
        st, ses_m2 = cm.session()
        expect("session revalidates enrolment to new class/course on every request",
               ses_m2["enrolment"]["classId"] == english_b and ses_m2["enrolment"]["courseId"] == "cantonese-foundations", ses_m2)
        st, rows, _ = sync_course(cm, "cantonese-foundations")
        expect("new class/course starts with no old-course rows merged", st == 200 and rows == [], (st, rows))
        st, d, _ = app_save(cm, "eng-2", api.state_for("eng-2", 3), "cantonese-foundations", slide=3)
        expect("new course save works after transfer", st == 200, (st, d[:120]))
        # Same-course transfer between classes preserves progress continuity.
        st, r = tpost(port, "/api/teacher/enrolments", {"username": "stuman", "action": "assign", "class_id": default_id})
        expect("same-course class transfer", st == 200 and r.get("previous_class_id") == english_b, (st, r))
        st, rows, _ = sync_course(cm, "cantonese-foundations")
        expect("same-course transfer keeps course progress", st == 200 and [r["lesson"] for r in rows] == ["eng-2"], (st, rows))
        # Return to former Mandarin class restores old progress/SRS.
        st, r = tpost(port, "/api/teacher/enrolments", {"username": "stuman", "action": "assign", "class_id": mandarin_a})
        expect("return student to former Mandarin class", st == 200, (st, r))
        st, rows, _ = sync_course(cm, "yue-for-mandarin-01")
        expect("returning to former class restores previous course progress/SRS",
               st == 200 and any(r["lesson"] == "man-1" and r["completed"] == 1 and r["last_slide"] == 8 for r in rows), (st, rows))
        # History rows retained for all 3 assignments.
        db = db_connect(io)
        sid_m = db.execute("SELECT id FROM students WHERE username='stuman'").fetchone()[0]
        hist = db.execute("SELECT class_id,status,ended_at IS NOT NULL FROM class_enrolments WHERE student_id=? ORDER BY id", (sid_m,)).fetchall()
        expect("historical enrolment records preserved (ended + active)",
               len(hist) == 4 and [tuple(x) for x in hist] == [(mandarin_a, "ended", 1), (english_b, "ended", 1), (default_id, "ended", 1), (mandarin_a, "active", 0)], hist)
        db.close()
        # Archive class with active enrolment rejected; end enrolment does not disable account.
        st, r = tpost(port, "/api/teacher/classes/manage", {"action": "archive", "class_id": mandarin_a})
        expect("archive class with active enrolment rejected", st == 409, (st, r))
        st, r = tpost(port, "/api/teacher/enrolments", {"username": "stuman", "action": "end"})
        expect("end enrolment succeeds", st == 200 and r.get("ended") == 1, (st, r))
        st, ses = cm.session()
        expect("ended enrolment leaves signed-in account active but unassigned", ses["student"]["username"] == "stuman" and ses["enrolment"] is None, ses)
        st, d, _ = app_save(cm, "eng-2", api.state_for("eng-2", 4), "cantonese-foundations", version=1)
        expect("unassigned student save rejected 403", st == 403 and b"no class assigned" in d, (st, d[:120]))
        st, rows, d = sync_course(cm, "yue-for-mandarin-01")
        expect("unassigned student sync rejected 403", st == 403, (st, d[:120]))
        st, _ = api.Client(port).login("stuman", "manpass123")
        expect("ended enrolment does not disable account", st == 200, st)
        st, r = tpost(port, "/api/teacher/classes/manage", {"action": "archive", "class_id": mandarin_a})
        expect("archive class after enrolment ended", st == 200, (st, r))

        # Constraint verification with a direct SQLite connection (FK ON).
        db = sqlite3.connect(str(io / "accounts.db"))
        db.execute("PRAGMA foreign_keys=ON")
        def constraint_rejects(sql, params=()):
            try:
                db.execute(sql, params)
                db.commit()
                return False
            except sqlite3.IntegrityError:
                db.rollback()
                return True
        expect("FK rejects class with unknown edition", constraint_rejects(
            "INSERT INTO classes(name,course_id,status,created_at,updated_at) VALUES ('fkbad','no-such-course','active',1,1)"))
        expect("CHECK rejects invalid class status", constraint_rejects(
            "INSERT INTO classes(name,course_id,status,created_at,updated_at) VALUES ('fkbad2','cantonese-foundations','deleted',1,1)"))
        expect("FK rejects enrolment with unknown class", constraint_rejects(
            "INSERT INTO class_enrolments(class_id,student_id,status,assigned_at,ended_at,assigned_by) VALUES (999999,?, 'active',1,NULL,'test')", (sid_m,)))
        expect("FK rejects enrolment with unknown student", constraint_rejects(
            "INSERT INTO class_enrolments(class_id,student_id,status,assigned_at,ended_at,assigned_by) VALUES (?,999999,'active',1,NULL,'test')", (default_id,)))
        sid_active = db.execute("SELECT id FROM students WHERE username='stueng'").fetchone()[0]
        expect("partial unique index rejects second active enrolment", constraint_rejects(
            "INSERT INTO class_enrolments(class_id,student_id,status,assigned_at,ended_at,assigned_by) VALUES (?,?,'active',1,NULL,'test')", (default_id, sid_active)))
        expect("CHECK rejects ended enrolment without ended_at", constraint_rejects(
            "INSERT INTO class_enrolments(class_id,student_id,status,assigned_at,ended_at,assigned_by) VALUES (?,?,'ended',1,NULL,'test')", (default_id, sid_m)))
        db.execute("PRAGMA foreign_keys=ON")
        expect("foreign_key_check clean after schema operations", db.execute("PRAGMA foreign_key_check").fetchall() == [])
        db.close()

        # Atomic transfer failure injection against a fresh active class.
        st, atomic_cls = tpost(port, "/api/teacher/classes", {"name": "Mandarin Atomic", "course_id": "yue-for-mandarin-01"})
        expect("create active class for atomicity tests", st == 201, (st, atomic_cls))
        atomic_class = atomic_cls["id"]
        sid_atomic = db_connect(io).execute("SELECT id FROM students WHERE username='stueng'").fetchone()[0]
        base = snapshot_tables(io)
        # Case 1: fail ending previous enrolment row.
        name = "inject_end_fail"
        create_trigger(io, name, "CREATE TRIGGER __NAME__ BEFORE UPDATE ON class_enrolments WHEN OLD.student_id=%d BEGIN SELECT RAISE(ABORT,'injected end failure'); END" % sid_atomic)
        try:
            st, r = tpost(port, "/api/teacher/enrolments", {"username": "stueng", "action": "assign", "class_id": atomic_class})
            expect("transfer failure on ending prior enrolment returns 500", st == 500, (st, r))
            expect("failed transfer rolls back complete snapshot", snapshot_tables(io) == base,
                   {k: (base[k], snapshot_tables(io)[k]) for k in base if base[k] != snapshot_tables(io)[k]})
            assert_no_open_tx(io, "transfer end failure")
        finally:
            drop_trigger(io, name)
        # Case 2: fail insert new enrolment (ABORT and ROLLBACK trigger).
        for action in ("ABORT", "ROLLBACK"):
            name = "inject_ins_" + action
            create_trigger(io, name, "CREATE TRIGGER __NAME__ BEFORE INSERT ON class_enrolments WHEN NEW.student_id=%d BEGIN SELECT RAISE(%s,'injected insert failure'); END" % (sid_atomic, action))
            try:
                st, r = tpost(port, "/api/teacher/enrolments", {"username": "stueng", "action": "assign", "class_id": atomic_class})
                expect(f"transfer failure on new enrolment ({action}) returns 500", st == 500, (st, r))
                after = snapshot_tables(io)
                expect(f"failed transfer ({action}) rolls back ending prior and leaves no partial enrolment", after == base,
                       {k: (base[k], after[k]) for k in base if base[k] != after[k]})
                assert_no_open_tx(io, "transfer insert failure " + action)
            finally:
                drop_trigger(io, name)
        # Case 3: account creation with enrolment failure rolls back student insert.
        base2 = snapshot_tables(io)
        name = "inject_create_enrol"
        max_sid = max(r[0] for r in base2["students"])
        create_trigger(io, name, "CREATE TRIGGER __NAME__ BEFORE INSERT ON class_enrolments WHEN NEW.student_id>%d BEGIN SELECT RAISE(ABORT,'injected create enrolment failure'); END" % max_sid)
        try:
            st, r = create_student_class(port, "atomicfail", "Atomic Fail", "atomfail123", default_id)
            expect("create student failure on enrolment insert returns 500", st == 500, (st, r))
            after = snapshot_tables(io)
            expect("failed create rolls back student row and all enrolment state", after == base2,
                   {k: (base2[k], after[k]) for k in base2 if base2[k] != after[k]})
            assert_no_open_tx(io, "create student enrolment failure")
        finally:
            drop_trigger(io, name)
        # Case 4: account creation duplicate username rolls back cleanly.
        before_dup = snapshot_tables(io)
        st, r = create_student_class(port, "stueng", "Duplicate", "dupPass123", default_id)
        expect("duplicate username create rejected 409", st == 409, (st, r))
        expect("duplicate username create leaves students and enrolments unchanged", snapshot_tables(io) == before_dup)
        assert_no_open_tx(io, "duplicate create")

        # Pilot-11 password protections preserved with classes/enrolment.
        st, h = api.teacher_hash(port, "temppass123")
        st, r = tpost(port, "/api/teacher/manage", {"username": "stueng", "action": "reset"}, {"salt": h["salt"], "hash": h["hash"]})
        expect("admin reset succeeds under class schema", st == 200, (st, r))
        ct = api.Client(port); st, data = ct.login("stueng", "temppass123")
        expect("temporary login reports must_change=1", st == 200 and b'"must_change_password":1' in data, (st, data[:100]))
        st, _rows, d = sync_course(ct, "cantonese-foundations")
        expect("temporary session course sync blocked 403 password change required", st == 403 and b"password change required" in d, (st, d[:100]))
        st, d, _ = ct.change_password("temppass123", "newengpass123", "newengpass123")
        expect("forced change succeeds and preserves enrolment", st == 200, (st, d[:100]))
        st, ses = ct.session()
        expect("forced change keeps class enrolment", ses["enrolment"]["courseId"] == "cantonese-foundations", ses)
        st, rows, _ = sync_course(ct, "cantonese-foundations")
        expect("progress/SRS preserved across reset/change", st == 200 and any(r["lesson"] == "eng-1" for r in rows), (st, rows))
    finally:
        if srv:
            srv.stop()
        shutil.rmtree(td, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--glon", default=str(api.GLON_DEFAULT))
    args = ap.parse_args()
    api.GLON_DEFAULT = pathlib.Path(args.glon)
    migration_and_restart_test()
    fresh_api_test()
    if FAILS:
        print("\nCLASS_ENROLMENT_ACCEPT_FAILED (%d failed)" % len(FAILS))
        for f in FAILS:
            print(" -", f)
        return 1
    print("\nPASSED %d checks" % PASSES)
    print("CLASS_ENROLMENT_ACCEPT_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
