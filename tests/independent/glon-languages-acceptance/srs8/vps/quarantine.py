#!/usr/bin/env python3
"""Quarantine one disposable test account after preserving evidence.

usage: quarantine.py USERNAME EVIDENCE_DIR      (runs on the staging host)
Environment: GLA_DB (path of the accounts SQLite database).

1. Takes a consistent online backup of the whole database (SQLite backup API)
   into EVIDENCE_DIR/accounts-before-quarantine.db.
2. Exports every lesson row of USERNAME, with sizes, event counts and SHA-256,
   to EVIDENCE_DIR/<username>-rows.json.
3. Sets that one account's status to 'quarantined' and revokes its sessions.
   The app refuses login and sessions for any status other than 'active' and
   leaves such accounts off the teacher dashboard.  Its rows stay in place.
No other row is changed.  Refuses usernames without a test prefix given in
GLA_TEST_PREFIXES (comma-separated, required), so genuine students cannot be hit.
"""
import hashlib, json, os, sqlite3, sys
user, out = sys.argv[1], sys.argv[2]
db = os.environ.get("GLA_DB") or sys.exit("set GLA_DB")
prefixes = [p for p in os.environ.get("GLA_TEST_PREFIXES", "").split(",") if p]
if not prefixes or not any(user.startswith(p) for p in prefixes):
    sys.exit("refusing: username does not start with one of GLA_TEST_PREFIXES")
os.makedirs(out, exist_ok=False)
src = sqlite3.connect(db, timeout=30)
bak = sqlite3.connect(os.path.join(out, "accounts-before-quarantine.db")); src.backup(bak); bak.close()
row = src.execute("select id from students where username=?", (user,)).fetchone() or sys.exit("no such account")
sid = row[0]
rows = src.execute("select course_id,lesson_id,version,state_json,updated_at from student_lessons where student_id=?", (sid,)).fetchall()
ev = []
for c, l, v, s, u in rows:
    try:
        n = len(json.loads(s).get("history", [])) if s else 0
    except ValueError:
        n = None
    ev.append({"course_id": c, "lesson_id": l, "version": v, "updated_at": u, "state_bytes": len(s.encode()),
               "state_sha256": hashlib.sha256(s.encode()).hexdigest(), "events": n, "state_json": s})
json.dump({"student_id": sid, "username": user, "rows": ev}, open(os.path.join(out, user + "-rows.json"), "w"))
for e in ev:
    print(" ", e["lesson_id"], e["state_bytes"], "bytes", e["events"], "events", e["state_sha256"][:16])
with src:
    n1 = src.execute("update students set status='quarantined' where id=? and status='active'", (sid,)).rowcount
    n2 = src.execute("update sessions set revoked_at=strftime('%s','now') where student_id=? and revoked_at is null", (sid,)).rowcount
print("status rows changed", n1, "sessions revoked", n2, "now", src.execute("select status from students where id=?", (sid,)).fetchone()[0])
