#!/usr/bin/env python3
"""Plant a preserved oversized history row in a disposable account (isolated copy only).

Usage: GLA_DB=... GLA_TEST_PREFIXES=p1,p2 python3 inject_row.py USER EVIDENCE.json

EVIDENCE.json is the export written by ../../srs8/vps/quarantine.py: {"rows": [{
"course_id", "lesson_id", "version", "state_json", ...}]}.  Every row is written
to USER, replacing a row with the same course and lesson.  USER must start with
one of GLA_TEST_PREFIXES, and the database must not be the staging database
(GLA_STAGING_DB, if set, is refused).  Prints the bytes and event count planted.
"""
import json, os, sqlite3, sys, time

db = os.environ["GLA_DB"]
prefixes = [p for p in os.environ.get("GLA_TEST_PREFIXES", "").split(",") if p]
user, evidence = sys.argv[1], sys.argv[2]
if not prefixes or not any(user.startswith(p) for p in prefixes):
    sys.exit(f"refusing: {user} is not a disposable account ({prefixes})")
if os.environ.get("GLA_STAGING_DB") and os.path.realpath(db) == os.path.realpath(os.environ["GLA_STAGING_DB"]):
    sys.exit("refusing: this is the staging database; plant rows only in an isolated copy")
rows = json.load(open(evidence))["rows"]
c = sqlite3.connect(db, timeout=30)
sid = c.execute("select id from students where username=?", (user,)).fetchone()
if not sid:
    sys.exit(f"no account {user}")
now = int(time.time())
for r in rows:
    c.execute("delete from student_lessons where student_id=? and course_id=? and lesson_id=?",
              (sid[0], r["course_id"], r["lesson_id"]))
    c.execute("insert into student_lessons(student_id,course_id,lesson_id,started,completed,last_slide,version,state_json,updated_at)"
              " values(?,?,?,0,0,0,?,?,?)", (sid[0], r["course_id"], r["lesson_id"], r["version"], r["state_json"], now))
    st = json.loads(r["state_json"])
    print(f"planted {r['lesson_id']} {len(r['state_json'].encode())} bytes, {len(st.get('history') or [])} events, "
          f"{len({e.get('id') for e in st.get('history') or [] if e.get('id')})} distinct ids")
c.commit()
