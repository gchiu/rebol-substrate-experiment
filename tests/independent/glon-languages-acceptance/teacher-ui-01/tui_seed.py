#!/usr/bin/env python3
"""Synthetic classroom population for TEACHER-UI-01 acceptance (Claude, independent of DeepSeek's seeder).

usage: tui_seed.py BASE_DB OUT_DB N

BASE_DB is a Pilot-12-migrated synthetic database (p12stack.sh setup + one start). OUT_DB gets BASE_DB's
8 synthetic accounts plus generated students up to N in total. Every generated student uses
synthreal1's password record, so its synthetic password is known to the tests. No real data.

Population, by generated index i:
  status       i%10==0 archived, i%10==1 quarantined, otherwise active
  username     tuiNNNN; every 7th mixed case (TuiNNNNx); every 11th with . - _ ; every 97th 64 bytes
  display      ASCII, CJK, emoji (4-byte UTF-8), and literal % _ ! ' " \\ ; every 13th exactly 96 bytes
  primary      English (default) 45%, English B 15%, Mandarin speakers 15%, Mandarin B 10%, unassigned 15%
               inactive students: ended enrolments only
  supplementary active: every 5th English-primary active student gets Mandarin; every 6th Mandarin-primary
               gets Cantonese; every 9th also has revoked grant history rows
  progress     active students: 3 lessons in the primary course (or English if unassigned)
  forced change every 17th active student has must_change_password=1
"""
import shutil
import sqlite3
import sys
import time

BASE, OUT, N = sys.argv[1], sys.argv[2], int(sys.argv[3])
EN, ZH = "cantonese-foundations", "yue-for-mandarin-01"
shutil.copyfile(BASE, OUT)
db = sqlite3.connect(OUT)
now = int(time.time())
pw = db.execute("SELECT password_algo,salt,hash,n,r,p FROM students WHERE username='synthreal1'").fetchone()
assert pw, "synthreal1 missing"
base_n = db.execute("SELECT COUNT(*) FROM students").fetchone()[0]


def cls(name, course):
    r = db.execute("SELECT id FROM classes WHERE name=?", (name,)).fetchone()
    if r:
        return r[0]
    return db.execute("INSERT INTO classes(name,course_id,status,created_at,updated_at) VALUES (?,?, 'active',?,?)",
                      (name, course, now, now)).lastrowid


C = {"en": cls("English (default)", EN), "en2": cls("English B", EN), "zh": cls("Mandarin speakers", ZH), "zh2": cls("Mandarin B", ZH)}
CC = {C["en"]: EN, C["en2"]: EN, C["zh"]: ZH, C["zh2"]: ZH}
CJK = "陳大文學生"
SPECIAL = ["100% done", "under_score", "bang!mark", "O'Brien", 'say "hi"', "back\\slash", "50%_off!'\""]


def display(i):
    if i % 13 == 0:  # exactly 96 bytes
        return ("長" * 32) if i % 26 == 0 else ("M" * 90 + "-%05d" % i)[:96]
    k = i % 5
    if k == 0:
        return "Student %d" % i
    if k == 1:
        return "%s %d" % (CJK, i)
    if k == 2:
        return "🙂 learner %d" % i
    if k == 3:
        return "%s %d" % (SPECIAL[i % len(SPECIAL)], i)
    return "Zoë Ångström %d" % i


def username(i):
    if i % 97 == 0:
        return ("tuilong%05d" % i + "x" * 64)[:64]
    if i % 11 == 0:
        return "tui.%04d-x_%d" % (i, i % 3)
    if i % 7 == 0:
        return "Tui%04dx" % i
    return "tui%04d" % i


added = 0
i = 0
while base_n + added < N:
    i += 1
    st = "archived" if i % 10 == 0 else ("quarantined" if i % 10 == 1 else "active")
    sid = db.execute("INSERT INTO students(username,display_name,status,created_at,password_algo,salt,hash,n,r,p) VALUES (?,?,?,?,?,?,?,?,?,?)",
                     (username(i), display(i), st, now - i, *pw)).lastrowid
    added += 1
    b = i % 20
    cid = C["en"] if b < 9 else C["en2"] if b < 12 else C["zh"] if b < 15 else C["zh2"] if b < 17 else None
    if cid is not None:
        if st == "active":
            db.execute("INSERT INTO class_enrolments(class_id,student_id,status,assigned_at,assigned_by) VALUES (?,?,'active',?,'seed')", (cid, sid, now))
        else:
            db.execute("INSERT INTO class_enrolments(class_id,student_id,status,assigned_at,ended_at,assigned_by) VALUES (?,?,'ended',?,?,'seed')", (cid, sid, now - 100, now))
    prim = CC.get(cid, EN)
    if st == "active":
        other = ZH if prim == EN else EN
        if (prim == EN and cid is not None and i % 5 == 0) or (prim == ZH and i % 6 == 0):
            db.execute("INSERT INTO supplementary_course_access(student_id,course_id,status,granted_at,granted_by) VALUES (?,?,'active',?,'seed')", (sid, other, now))
        if i % 9 == 0:
            for k in range(2):
                db.execute("INSERT INTO supplementary_course_access(student_id,course_id,status,granted_at,revoked_at,granted_by,revoked_by) VALUES (?,?,'revoked',?,?,'seed','seed')",
                           (sid, other, now - 1000 - k, now - 500 - k))
        for k in range(1, 4):
            db.execute("INSERT INTO student_lessons(student_id,course_id,lesson_id,started,completed,last_slide,version,state_json,updated_at) VALUES (?,?,?,1,?,?,1,'{}',?)",
                       (sid, prim, "seed-%s-%d" % ("zh" if prim == ZH else "en", k), 1 if k < 3 else 0, k * 2, now - k))
        if i % 17 == 0:
            db.execute("INSERT OR REPLACE INTO student_password_state(student_id,must_change_password,updated_at) VALUES (?,1,?)", (sid, now))
db.commit()
print("seeded", OUT, "total", db.execute("SELECT COUNT(*) FROM students").fetchone()[0],
      dict(db.execute("SELECT status,COUNT(*) FROM students GROUP BY status").fetchall()),
      "classes", C, "active enrolments", db.execute("SELECT COUNT(*) FROM class_enrolments WHERE status='active'").fetchone()[0],
      "active grants", db.execute("SELECT COUNT(*) FROM supplementary_course_access WHERE status='active'").fetchone()[0],
      "lessons", db.execute("SELECT COUNT(*) FROM student_lessons").fetchone()[0],
      "integrity", db.execute("PRAGMA integrity_check").fetchone()[0])
db.close()
