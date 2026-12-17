#!/usr/bin/env python3
"""Read-only digest of the genuine (active) students' accounts, credentials, enrolments and progress.
Prints 16-hex prefixes only: no credentials or personal data. usage: genuine_digest.py DB"""
import hashlib, sqlite3, sys
c = sqlite3.connect("file:%s?mode=ro" % sys.argv[1], uri=True)
def h(rows): return hashlib.sha256(repr(rows).encode()).hexdigest()[:16]
def tables(): return {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
def cols(t): return [r[1] for r in c.execute("PRAGMA table_info(%s)" % t)]
ids = [r[0] for r in c.execute("SELECT id FROM students WHERE status='active' ORDER BY id")]
print("active", ids)
T = tables()
for i in ids:
    acct = c.execute("SELECT * FROM students WHERE id=?", (i,)).fetchall()
    les = sorted(c.execute("SELECT * FROM student_lessons WHERE student_id=?", (i,)).fetchall())
    extra = []
    for t in ("student_password_state", "class_enrolments", "supplementary_course_access"):
        if t in T and "student_id" in cols(t):
            extra.append((t, sorted(c.execute("SELECT * FROM %s WHERE student_id=?" % t, (i,)).fetchall())))
    pe = c.execute("SELECT COUNT(*) FROM password_events WHERE student_id=?", (i,)).fetchone()[0] if "password_events" in T and "student_id" in cols("password_events") else "-"
    print(i, "account", h(acct), "lessons", len(les), h(les), "enrol/state", h(extra), "password_events", pe)
print("status", c.execute("SELECT status, COUNT(*) FROM students GROUP BY status ORDER BY status").fetchall())
print("progress_rows_total", c.execute("SELECT COUNT(*) FROM student_lessons").fetchone()[0])
print("integrity", c.execute("PRAGMA quick_check").fetchone()[0])
