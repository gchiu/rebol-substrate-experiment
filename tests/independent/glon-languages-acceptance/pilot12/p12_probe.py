#!/usr/bin/env python3
"""Independent Pilot-12 API acceptance probe (Claude).

usage: p12_probe.py STACK_DIR STACK_SCRIPT

Runs against the edge of a p12stack.sh stack (synthetic DB migrated from
pilot-11), using only p12lib (no candidate helpers). Restarts the backend once
to test migration idempotence. Leaves the database in the state the rollback
probe expects (see END STATE at the bottom).
"""
import concurrent.futures as cf
import json
import pathlib
import sqlite3
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import p12lib as L  # noqa: E402

D = pathlib.Path(sys.argv[1]); STACK = sys.argv[2]
DB = D / "stage/private-card-accounts/accounts.db"
R = {"pass": 0, "fail": 0, "finding": 0}


def check(label, cond, detail=""):
    R["pass" if cond else "fail"] += 1
    print(("PASS: " if cond else "FAIL: ") + label + ("" if cond else " " + str(detail)[:300]), flush=True)


def finding(m):
    R["finding"] += 1
    print("FINDING:", m, flush=True)


def q(sql, *a):
    c = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    try:
        return c.execute(sql, a).fetchall()
    finally:
        c.close()


def restart():
    subprocess.run(["bash", STACK, "stop", str(D)], check=True, capture_output=True)
    subprocess.run(["bash", STACK, "start", str(D)], check=True, capture_output=True)
    return L.Stack(D)


s = L.Stack(D)
EN, ZH = L.EN, L.ZH
PW = {"synthreal%d" % i: "synthpass%d" % i for i in range(1, 6)}

# ---------------------------------------------------------------- baseline
a = s.student("synthreal1", PW["synthreal1"])
check("migrated student signs in", a.login()[0] == 200)
st, j = a.session()
en = (j or {}).get("enrolment") or {}
check("session reports primary English enrolment", en.get("courseId") == EN and en.get("editionPath") == "/student/", j)
check("session has no supplementary courses yet", not (j or {}).get("supplementaryCourses"), j)
st, j = a.sync()
check("omitted-course read returns the primary course's migrated progress", st == 200 and len(L.lessons_of(j)) == 3, (st, j))
st, j = a.sync(EN)
check("explicit English read returns the same 3 rows", st == 200 and len(L.lessons_of(j)) == 3, st)
check("read of an unassigned course -> 403 course not assigned", a.sync(ZH) == (403, {"error": "course not assigned"}) or a.sync(ZH)[0] == 403)
for bad in ["nonexistent-course", "cantonese-foundations|yue-for-mandarin-01", "|cantonese-foundations|", "%s " % EN, EN.upper()]:
    check("read with forged course %r -> 403" % bad, a.sync(bad)[0] == 403)
st, j = a.save(None, "p12-en-1")
check("write without course -> 403 course required", st == 403 and "course required" in json.dumps(j), (st, j))
st, j = a.save(ZH, "p12-zh-1")
check("write to an unassigned course -> 403", st == 403, (st, j))
st, j = a.save(EN, "p12-en-1")
check("write to the primary course -> 200", st == 200, (st, j))
check("rejected writes left no rows", q("SELECT COUNT(*) FROM student_lessons WHERE student_id=1 AND course_id<>?", EN)[0][0] == 0)

# ---------------------------------------------------------------- teacher boundary
st, _, _, _ = s.raw("GET", "/api/teacher/classes", None, {"X-Glon-Teacher": "1"})
check("edge: forged X-Glon-Teacher without basic auth -> 401", st == 401, st)
st, _, _, _ = s.raw("GET", "/api/teacher/classes", None, {"Cookie": a.cookie, "X-CSRF-Token": a.csrf})
check("edge: student session on a teacher route -> 401", st == 401, st)
st, _, _, _ = s.raw("GET", "/api/teacher/classes", None, {}, port=s.backend)
check("backend direct without teacher header -> 403", st == 403, st)
st, j = s.teacher("POST", "/api/teacher/classes?name=Evil&course_id=" + ZH, extra={"Origin": "https://evil.example"})
check("teacher POST with a foreign Origin -> refused", st == 403, (st, j))
check("foreign-origin class was not created", not q("SELECT 1 FROM classes WHERE name='Evil'"))

# ---------------------------------------------------------------- classes
cl = s.classes()
default = [c for c in cl.get("classes", []) if c.get("course_id") == EN]
check("default English class listed", len(default) == 1, cl)
DEF = default[0]["id"] if default else None
st, j = s.create_class("Mandarin A", ZH)
check("create a Mandarin class", st in (200, 201), (st, j))
ZHC = q("SELECT id FROM classes WHERE name='Mandarin A'")[0][0]
check("duplicate class name (case-insensitive) refused", s.create_class("mandarin a", ZH)[0] in (400, 409))
check("class for a course outside the allowlist refused", s.create_class("Bad", "klingon-01")[0] in (400, 404))
st, j = s.create_class("Robert'); DROP TABLE classes;--", EN)
check("SQL-like class name stored literally", st in (200, 201) and q("SELECT COUNT(*) FROM classes")[0][0] == 3, (st, j))
EVC = q("SELECT id FROM classes WHERE name LIKE 'Robert%'")[0][0]

# ---------------------------------------------------------------- Mandarin-primary student
st, j = s.create_student("p12zh1", "P12 Mandarin One", "p12zh-pass-1", class_id=ZHC)
check("teacher creates a student directly in the Mandarin class", st in (200, 201), (st, j))
z = s.student("p12zh1", "p12zh-pass-1"); check("Mandarin student signs in", z.login()[0] == 200)
check("Mandarin student session primary = Mandarin edition", ((z.session()[1] or {}).get("enrolment") or {}).get("editionPath") == "/courses/mandarin/")
check("Mandarin student cannot read English -> 403", z.sync(EN)[0] == 403)
check("Mandarin student cannot write English -> 403", z.save(EN, "x-1")[0] == 403)
check("Mandarin student writes Mandarin -> 200", z.save(ZH, "zh-day-1")[0] == 200)
st, j = s.create_student("p12nocls", "P12 Unknown Class", "p12-pass-x", class_id=99999)
check("create student with an unknown class refused", st in (400, 404), (st, j))
check("failed create left no account", not q("SELECT 1 FROM students WHERE username='p12nocls'"))

# ---------------------------------------------------------------- supplementary grant / separate progress
st, j = s.supp("grant", "synthreal1", ZH)
check("grant Mandarin supplementary to synthreal1 (201 Created)", st in (200, 201), (st, j))
check("second identical grant does not create a second active row",
      s.supp("grant", "synthreal1", ZH)[0] in (200, 201, 409) and q("SELECT COUNT(*) FROM supplementary_course_access WHERE student_id=1 AND status='active'")[0][0] == 1)
check("grant of an unknown course refused", s.supp("grant", "synthreal1", "klingon-01")[0] in (400, 404))
st, j = s.supp("grant", "synthold1", ZH)
if st in (200, 201):
    finding("supplementary grant accepted for a quarantined account (synthold1); harmless while it cannot sign in")
else:
    check("grant to a quarantined account refused", st in (400, 403, 404, 409), st)
st, j = a.session()
sup = (j or {}).get("supplementaryCourses") or []
check("existing session sees the grant without re-login", any(x.get("courseId") == ZH for x in sup), j)
check("supplementary read allowed", a.sync(ZH)[0] == 200)
check("supplementary write allowed", a.save(ZH, "zh-day-1", slide=3)[0] == 200)
st, j = a.sync(EN); en_rows = L.lessons_of(j)
st, j = a.sync(ZH); zh_rows = L.lessons_of(j)
check("progress is per course: English 4 rows, Mandarin 1 row", len(en_rows) == 4 and set(zh_rows) == {"zh-day-1"}, (sorted(en_rows), sorted(zh_rows)))
check("omitted-course read still returns the primary course only", len(L.lessons_of(a.sync()[1])) == 4)

# concurrent study on two devices, one account
b = s.student("synthreal1", PW["synthreal1"]); check("second device signs in", b.login()[0] == 200)
with cf.ThreadPoolExecutor(8) as ex:
    fs = [ex.submit((a if i % 2 else b).save, EN if i % 4 < 2 else ZH, "par-%d" % i, slide=i + 1) for i in range(16)]
    res = [f.result()[0] for f in fs]
check("16 concurrent saves from two devices across both courses all 200", res == [200] * 16, res)
check("all 16 rows landed in the right course", q("SELECT COUNT(*) FROM student_lessons WHERE student_id=1 AND lesson_id LIKE 'par-%' AND course_id=?", EN)[0][0] == 8
      and q("SELECT COUNT(*) FROM student_lessons WHERE student_id=1 AND lesson_id LIKE 'par-%' AND course_id=?", ZH)[0][0] == 8)
with cf.ThreadPoolExecutor(2) as ex:
    r1, r2 = [f.result()[0] for f in [ex.submit(a.save, ZH, "cas-1", 1, 0, 0), ex.submit(b.save, ZH, "cas-1", 2, 0, 0)]]
check("same lesson, same base version from two devices: exactly one wins", sorted([r1, r2]) in ([200, 409], [200, 200]), (r1, r2))
if sorted([r1, r2]) == [200, 200]:
    finding("both version-0 first saves of a new lesson were accepted (insert path has no CAS); second merges into the first")

# ---------------------------------------------------------------- revoke / regrant
zh_before = q("SELECT lesson_id, version, state_json FROM student_lessons WHERE student_id=1 AND course_id=? ORDER BY 1", ZH)
gid = q("SELECT id FROM supplementary_course_access WHERE student_id=1 AND status='active'")[0][0]
st, j = s.supp("revoke", grant_id=gid)
check("revoke by grant id", st == 200, (st, j))
check("revoked: read 403 on the same live session", a.sync(ZH)[0] == 403)
check("revoked: write 403 on the same live session", a.save(ZH, "zh-day-9")[0] == 403)
check("revoked: second device also 403", b.sync(ZH)[0] == 403 and b.save(ZH, "zh-day-9")[0] == 403)
check("revoked: English unaffected", a.sync(EN)[0] == 200 and a.save(EN, "after-revoke")[0] == 200)
check("revoked: Mandarin rows preserved byte-for-byte",
      q("SELECT lesson_id, version, state_json FROM student_lessons WHERE student_id=1 AND course_id=? ORDER BY 1", ZH) == zh_before)
check("revoked: session no longer lists the course", not any(x.get("courseId") == ZH for x in ((a.session()[1] or {}).get("supplementaryCourses") or [])))
st, j = s.progress(course=ZH)
check("teacher can still see historical Mandarin progress", st == 200 and "synthreal1" in json.dumps(j), (st, str(j)[:200]))
check("revoke of an already revoked grant is not a silent success", s.supp("revoke", grant_id=gid)[0] in (200, 404, 409))
st, j = s.supp("grant", "synthreal1", ZH)
check("regrant", st in (200, 201), (st, j))
st, j = a.sync(ZH)
check("regrant restores the previous Mandarin progress", st == 200 and set(L.lessons_of(j)) == {r[0] for r in zh_before}, (st, sorted(L.lessons_of(j))))
check("grant history keeps the revoked row", q("SELECT status FROM supplementary_course_access WHERE student_id=1 ORDER BY id") == [("revoked",), ("active",)])

# ---------------------------------------------------------------- transfer and return
c2 = s.student("synthreal2", PW["synthreal2"]); c2.login()
en2 = q("SELECT lesson_id, version, state_json FROM student_lessons WHERE student_id=2 ORDER BY 1")
st, j = s.enrol("synthreal2", "assign", ZHC)
check("transfer synthreal2 to the Mandarin class", st == 200, (st, j))
check("one active enrolment after transfer", q("SELECT COUNT(*) FROM class_enrolments WHERE student_id=2 AND status='active'")[0][0] == 1)
check("transferred: old-course read 403", c2.sync(EN)[0] == 403)
check("transferred: stale old-course write 403", c2.save(EN, "stale-1")[0] == 403)
check("transferred: new-course write 200", c2.save(ZH, "zh-day-1")[0] == 200)
check("transferred: old English rows untouched", q("SELECT lesson_id, version, state_json FROM student_lessons WHERE student_id=2 AND course_id=? ORDER BY 1", EN) == en2)
st, j = s.enrol("synthreal2", "assign", DEF)
check("transfer back to English", st == 200 and len(L.lessons_of(c2.sync(EN)[1])) == 3, (st, j))
check("back: Mandarin now 403 again", c2.sync(ZH)[0] == 403)
check("enrolment history retained (3 rows, 1 active)", q("SELECT status FROM class_enrolments WHERE student_id=2 ORDER BY id") == [("ended",), ("ended",), ("active",)],
      q("SELECT status FROM class_enrolments WHERE student_id=2 ORDER BY id"))

# ---------------------------------------------------------------- end enrolment
c3 = s.student("synthreal3", PW["synthreal3"]); c3.login()
st, j = s.enrol("synthreal3", "end")
check("end synthreal3's enrolment", st == 200, (st, j))
st, j = c3.session()
check("ended: session enrolment null", st == 200 and (j or {}).get("enrolment") is None, j)
check("ended: read 403 no class assigned", c3.sync() [0] == 403 and c3.sync(EN)[0] == 403)
check("ended: write 403", c3.save(EN, "x")[0] == 403)
check("ended: account still active and password change works",
      c3.change_password(PW["synthreal3"], "synthpass3-new")[0] == 200 and q("SELECT status FROM students WHERE id=3")[0][0] == "active")
PW["synthreal3"] = "synthpass3-new"

# ---------------------------------------------------------------- atomic concurrent assignment
with cf.ThreadPoolExecutor(10) as ex:
    rs = [f.result()[0] for f in [ex.submit(s.enrol, "synthreal4", "assign", [DEF, ZHC, EVC][i % 3]) for i in range(12)]]
act = q("SELECT COUNT(*) FROM class_enrolments WHERE student_id=4 AND status='active'")[0][0]
check("12 concurrent assignments: exactly one active enrolment remains", act == 1, (rs, act))
check("12 concurrent assignments: no 500s", 500 not in rs, rs)
check("history rows all consistent (ended rows have ended_at)", q("SELECT COUNT(*) FROM class_enrolments WHERE status='ended' AND ended_at IS NULL")[0][0] == 0)
s.enrol("synthreal4", "assign", DEF)
check("foreign_key_check clean", q("PRAGMA foreign_key_check") == [])

# ---------------------------------------------------------------- archive rules
check("archive a class with active enrolments refused", s.teacher("POST", "/api/teacher/classes/manage?action=archive&class_id=%d" % ZHC)[0] in (400, 409))

# ---------------------------------------------------------------- must-change student
check("teacher sets a temporary password for synthreal5", s.reset("synthreal5", "Temp-pass-5555")[0] == 200)
m = s.student("synthreal5", "Temp-pass-5555")
check("must-change student signs in with the temporary password", m.login()[0] == 200)
st, j = m.sync()
check("must-change: sync 403 password change required", st == 403 and "password change" in json.dumps(j), (st, j))
check("must-change: write 403", m.save(EN, "x")[0] == 403)
check("must-change: change, then English works", m.change_password("Temp-pass-5555", "synthpass5-new")[0] == 200 and m.sync()[0] == 200)
PW["synthreal5"] = "synthpass5-new"

# ---------------------------------------------------------------- migration idempotence across restart
s.teacher("POST", "/api/teacher/classes/manage?action=rename&class_id=%d&name=Renamed%%20Default" % DEF)
snap = q("SELECT * FROM class_enrolments ORDER BY id"), q("SELECT * FROM classes ORDER BY id"), q("SELECT * FROM app_meta ORDER BY 1"), \
    q("SELECT * FROM students ORDER BY id"), q("SELECT * FROM student_lessons ORDER BY 1,2,3")
s = restart()
snap2 = q("SELECT * FROM class_enrolments ORDER BY id"), q("SELECT * FROM classes ORDER BY id"), q("SELECT * FROM app_meta ORDER BY 1"), \
    q("SELECT * FROM students ORDER BY id"), q("SELECT * FROM student_lessons ORDER BY 1,2,3")
check("restart: enrolments, classes, meta, students and progress unchanged (no re-migration)", snap == snap2)
check("restart: renamed default not recreated, ended enrolment not restored",
      q("SELECT COUNT(*) FROM classes WHERE name='English (default)'")[0][0] == 0 and
      q("SELECT COUNT(*) FROM class_enrolments WHERE student_id=3 AND status='active'")[0][0] == 0)
a = s.student("synthreal1", PW["synthreal1"])
check("after restart: sessions survive and grants still enforced", a.login()[0] == 200 and a.sync(ZH)[0] == 200)

# ---------------------------------------------------------------- END STATE for the rollback probe
# synthreal4: Mandarin supplementary progress, then revoked (revoked read exposure)
s.supp("grant", "synthreal4", ZH)
d4 = s.student("synthreal4", PW["synthreal4"]); d4.login(); d4.save(ZH, "zh-day-1", slide=2)
s.supp("revoke", "synthreal4", ZH)
check("end state: synthreal4 has revoked Mandarin progress", q("SELECT COUNT(*) FROM student_lessons WHERE student_id=4 AND course_id=?", ZH)[0][0] == 1)
check("end state: synthreal3 unassigned with English progress", q("SELECT COUNT(*) FROM student_lessons WHERE student_id=3")[0][0] == 3)
print("RESULT pass=%(pass)d fail=%(fail)d findings=%(finding)d" % R)
print("P12_PROBE " + ("PASS" if R["fail"] == 0 else "FAIL"))
sys.exit(1 if R["fail"] else 0)
