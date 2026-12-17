#!/usr/bin/env python3
"""Create a disposable synthetic accounts database for TEACHER-UI-01 tests.

Copies the retained Pilot-12 synthetic schema fixture (no genuine data), clears
all student/class/progress rows, then inserts a deterministic synthetic
population with active/quarantined/archived accounts, classes for both course
editions, primary enrolments (including unassigned), supplementary grants and
lesson progress rows. Never touches the live or accepted preview databases.
"""
import argparse
import json
import os
import pathlib
import shutil
import sqlite3
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
FIXTURE = pathlib.Path("/var/tmp/glon-pilot12-fixtures/synthetic-pilot12-preview-accounts.db")
TABLES = ["students", "sessions", "student_lessons", "login_rate", "student_password_state",
          "password_events", "classes", "class_enrolments", "supplementary_course_access",
          "app_meta"]


def create_db(out_path, count, seed=20261217):
    out_path = pathlib.Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists():
        out_path.unlink()
    for suffix in ("-wal", "-shm"):
        side = pathlib.Path(str(out_path) + suffix)
        if side.exists():
            side.unlink()
    if not FIXTURE.is_file():
        raise SystemExit("missing retained synthetic schema fixture: %s" % FIXTURE)
    shutil.copyfile(FIXTURE, out_path)
    os.chmod(out_path, 0o600)
    db = sqlite3.connect(str(out_path), timeout=10)
    db.execute("PRAGMA foreign_keys=OFF")
    for t in TABLES:
        db.execute("DELETE FROM " + t)
    db.execute("DELETE FROM sqlite_sequence")
    # Keep the two approved course_editions rows; ensure exact test-suite shape.
    db.execute("DELETE FROM course_editions")
    db.executemany(
        "INSERT INTO course_editions(course_id,title,edition_path,status) VALUES (?,?,?,?)",
        [("cantonese-foundations", "Cantonese Foundations", "/student/", "active"),
         ("yue-for-mandarin-01", "Mandarin Edition", "/courses/mandarin/", "active")])
    # Reuse a valid scrypt verifier shape from the synthetic fixture (no known/real credential).
    base = sqlite3.connect("file:%s?mode=ro" % FIXTURE, uri=True)
    verifier = base.execute(
        "SELECT password_algo,salt,hash,n,r,p FROM students ORDER BY id LIMIT 1").fetchone()
    base.close()
    if not verifier:
        raise SystemExit("fixture has no student verifier shape")
    now = int(time.time())
    # Deterministic classes: two active English, one active Mandarin, one archived English.
    classes = [
        (1, "English A", "cantonese-foundations", "active", now - 5000, now - 100),
        (2, "English B", "cantonese-foundations", "active", now - 4000, now - 100),
        (3, "Mandarin A", "yue-for-mandarin-01", "active", now - 3000, now - 100),
        (4, "English Archive", "cantonese-foundations", "archived", now - 6000, now - 200),
    ]
    db.executemany(
        "INSERT INTO classes(id,name,course_id,status,created_at,updated_at) VALUES (?,?,?,?,?,?)",
        classes)
    db.execute("INSERT INTO app_meta(key,value) VALUES ('default_class_id','1')")
    db.execute("INSERT INTO app_meta(key,value) VALUES ('class_enrolment_migration_01',?)",
               (str(now),))
    names = ["Alex", "Bella", "Chen", "Dani", "Evan", "Faye", "Gabe", "Hana", "Iris", "Jin",
             "Kai", "Lena", "Mina", "Noah", "Owen", "Pia", "Quinn", "Rui", "Sora", "Theo"]
    students = []
    enrolments = []
    supplements = []
    lessons = []
    meta = {"count": count, "active": 0, "quarantined": 0, "archived": 0,
            "classes": [{"id": c[0], "name": c[1], "course_id": c[2], "status": c[3]} for c in classes],
            "samples": {}}
    active_ids = []
    # deterministic mixing routine with seed without relying on Python hash randomization
    def mix(i, salt=0):
        return (i * 37 + seed * 17 + salt * 13) % 100
    for i in range(1, count + 1):
        username = "stu%04d" % i
        display = "%s Synthetic %04d" % (names[(i + seed) % len(names)], i)
        r = i % 10
        status = "active" if r != 8 and r != 9 else ("quarantined" if r == 8 else "archived")
        sid = i
        created = now - 100000 + i
        students.append((sid, username, display, status, created) + tuple(verifier))
        meta[status] += 1
        if status == "active":
            active_ids.append(sid)
            if mix(i) < 5:
                cls = None
            else:
                cls_id = [1, 2, 3][mix(i, 1) % 3]
                cls = cls_id
                enrolments.append((cls_id, sid, "active", now - 2000 + i, None, "teacher"))
            if cls in (1, 2) and mix(i, 2) < 22:
                supplements.append((sid, "yue-for-mandarin-01", "active", now - 1000 + i, None,
                                    "teacher", None))
            if cls == 3 and mix(i, 3) < 8:
                supplements.append((sid, "cantonese-foundations", "active", now - 1000 + i, None,
                                    "teacher", None))
            if cls in (1, 2, 3):
                course = "yue-for-mandarin-01" if cls == 3 else "cantonese-foundations"
                nlessons = 1 + (i % 3)
                for j in range(nlessons):
                    lesson = ("mandarin-%02d-day-01" % (j + 1)) if course == "yue-for-mandarin-01" else ("fsi-01-day-%02d" % (j + 1))
                    state = '{"items":{},"history":[],"lesson":{"best":"A","reviewEnrolled":true}}'
                    lessons.append((sid, course, lesson, 1, 1 if (i + j) % 2 == 0 else 0,
                                    5 + j * 3, 1, state, now - 500 + i + j))
            if "active" not in meta["samples"]:
                meta["samples"]["active"] = {"id": sid, "username": username, "display_name": display, "class_id": cls}
            if cls is None and "unassigned" not in meta["samples"]:
                meta["samples"]["unassigned"] = {"id": sid, "username": username, "display_name": display}
            if supplements and supplements[-1][0] == sid and "supplementary" not in meta["samples"]:
                meta["samples"]["supplementary"] = {"id": sid, "username": username, "display_name": display, "class_id": cls, "course_id": supplements[-1][1]}
        elif status == "quarantined" and "quarantined" not in meta["samples"]:
            meta["samples"]["quarantined"] = {"id": sid, "username": username, "display_name": display}
        elif status == "archived" and "archived" not in meta["samples"]:
            meta["samples"]["archived"] = {"id": sid, "username": username, "display_name": display}
    db.executemany(
        "INSERT INTO students(id,username,display_name,status,created_at,password_algo,salt,hash,n,r,p) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        students)
    db.executemany(
        "INSERT INTO class_enrolments(class_id,student_id,status,assigned_at,ended_at,assigned_by) VALUES (?,?,?,?,?,?)",
        enrolments)
    db.executemany(
        "INSERT INTO supplementary_course_access(student_id,course_id,status,granted_at,revoked_at,granted_by,revoked_by) VALUES (?,?,?,?,?,?,?)",
        supplements)
    db.executemany(
        "INSERT INTO student_lessons(student_id,course_id,lesson_id,started,completed,last_slide,version,state_json,updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
        lessons)
    # Ensure no stale migration default class is recreated if class text changed.
    db.execute("UPDATE app_meta SET value='1' WHERE key='default_class_id'")
    db.commit()
    db.execute("PRAGMA journal_mode=DELETE")
    db.execute("VACUUM")
    db.close()
    meta["counts"] = {
        "students": count,
        "active": meta["active"],
        "quarantined": meta["quarantined"],
        "archived": meta["archived"],
        "class_enrolments_active": len(enrolments),
        "supplementary_active": len(supplements),
        "lesson_rows": len(lessons),
    }
    return meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--count", type=int, required=True)
    ap.add_argument("--seed", type=int, default=20261217)
    ap.add_argument("--meta", default="")
    args = ap.parse_args()
    meta = create_db(args.out, args.count, args.seed)
    if args.meta:
        pathlib.Path(args.meta).write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
