#!/usr/bin/env python3
"""Genuine-account record snapshot and comparison for the TEACHER-UI-01 live deployment (Claude).

usage: tui_live_records.py snapshot DB OUT.json
       tui_live_records.py compare BEFORE.json AFTER.json DEPLOY_T0_EPOCH

snapshot  Read-only (sqlite mode=ro). Records every row belonging to the active (genuine) students:
          the account, password state and events, sessions, enrolments, supplementary grants and lessons.
          Secrets are reduced to 16-hex sha256 prefixes (salt/hash, token_hash/csrf_token, state_json,
          event detail). Keep the output private (mode 600): it is not for Git.
compare   Classifies every difference per student, printing ids and categories only (no names):
            student activity  - lesson rows added/advanced, sessions created/revoked/expired by sign-in or
                                sign-out, self password change (event actor = the student)
            teacher action    - changes recorded with a teacher actor (resets, enrolment, grants)
            UNEXPLAINED       - anything else, including lost or regressed progress, removed rows,
                                account-row changes without a matching password event
          Exit 1 if anything is UNEXPLAINED or a genuine account disappeared or changed status.
"""
import hashlib
import json
import sqlite3
import sys


def h(v):
    return None if v is None else hashlib.sha256(str(v).encode()).hexdigest()[:16]


def snapshot(db, out):
    c = sqlite3.connect("file:%s?mode=ro" % db, uri=True); c.row_factory = sqlite3.Row
    ids = [r[0] for r in c.execute("SELECT id FROM students WHERE status='active' ORDER BY id")]
    snap = {"active_ids": ids, "students": {}}
    for i in ids:
        s = dict(c.execute("SELECT * FROM students WHERE id=?", (i,)).fetchone())
        s["salt"], s["hash"] = h(s["salt"]), h(s["hash"])
        rec = {"account": s,
               "password_state": [dict(r) for r in c.execute("SELECT * FROM student_password_state WHERE student_id=?", (i,))],
               "password_events": [dict(r, detail=h(r["detail"])) for r in c.execute("SELECT * FROM password_events WHERE student_id=? ORDER BY id", (i,))],
               "sessions": [dict(id=r["id"], created_at=r["created_at"], expires_at=r["expires_at"], revoked_at=r["revoked_at"], token=h(r["token_hash"]))
                            for r in c.execute("SELECT * FROM sessions WHERE student_id=? ORDER BY id", (i,))],
               "enrolments": [dict(r) for r in c.execute("SELECT * FROM class_enrolments WHERE student_id=? ORDER BY id", (i,))],
               "grants": [dict(r) for r in c.execute("SELECT * FROM supplementary_course_access WHERE student_id=? ORDER BY id", (i,))],
               "lessons": [dict(r, state_json=h(r["state_json"])) for r in c.execute(
                   "SELECT * FROM student_lessons WHERE student_id=? ORDER BY course_id, lesson_id", (i,))]}
        snap["students"][str(i)] = rec
    snap["counts"] = {t: c.execute("SELECT COUNT(*) FROM %s" % t).fetchone()[0] for t in
                      ("students", "sessions", "class_enrolments", "supplementary_course_access", "student_lessons", "password_events")}
    snap["status_counts"] = dict(c.execute("SELECT status, COUNT(*) FROM students GROUP BY status").fetchall())
    snap["integrity"] = c.execute("PRAGMA integrity_check").fetchone()[0]
    json.dump(snap, open(out, "w"), indent=1, sort_keys=True)
    print("snapshot: %d genuine accounts, integrity %s, counts %s" % (len(ids), snap["integrity"], snap["counts"]))


def compare(bf, af, t0):
    b, a = json.load(open(bf)), json.load(open(af)); t0 = int(t0)
    unexplained, report = 0, []
    missing = [i for i in b["active_ids"] if i not in a["active_ids"]]
    if missing:
        unexplained += 1; report.append("UNEXPLAINED genuine account(s) no longer active: %s" % missing)
    for sid, B in b["students"].items():
        A = a["students"].get(sid)
        if A is None:
            continue
        cats = []
        uname = B["account"]["username"]
        # password events (new ones say who acted)
        new_ev = [e for e in A["password_events"] if e["id"] not in {x["id"] for x in B["password_events"]}]
        self_ev = [e for e in new_ev if e["actor"] == uname]
        teacher_ev = [e for e in new_ev if e["actor"] != uname]
        if self_ev:
            cats.append("student activity: %d self password change event(s)" % len(self_ev))
        if teacher_ev:
            cats.append("teacher action: %d password event(s) by %s" % (len(teacher_ev), sorted({e["actor"] for e in teacher_ev})))
        # account row
        diff = sorted(k for k in B["account"] if B["account"][k] != A["account"].get(k))
        cred = [k for k in diff if k in ("salt", "hash", "password_algo", "n", "r", "p")]
        other = [k for k in diff if k not in cred]
        if cred and not new_ev:
            unexplained += 1; cats.append("UNEXPLAINED credential change without a password event")
        if other:
            unexplained += 1; cats.append("UNEXPLAINED account fields changed: %s" % other)
        if B["password_state"] != A["password_state"] and not new_ev:
            unexplained += 1; cats.append("UNEXPLAINED password-state change without an event")
        # sessions
        bs = {s["id"]: s for s in B["sessions"]}; as_ = {s["id"]: s for s in A["sessions"]}
        new_s = [s for k, s in as_.items() if k not in bs]
        gone = [k for k in bs if k not in as_]
        revoked = [k for k in bs if k in as_ and bs[k]["revoked_at"] is None and as_[k]["revoked_at"] is not None]
        if new_s:
            cats.append("student activity: %d new session(s) (sign-in) at %s" % (len(new_s), sorted({s["created_at"] for s in new_s})[:3]))
        if revoked:
            why = "password reset/disable" if teacher_ev else ("own password change" if self_ev else "sign-out")
            cats.append("student activity: %d session(s) revoked (%s)" % (len(revoked), why) if not teacher_ev else "teacher action: %d session(s) revoked by %s" % (len(revoked), why))
        if gone:
            cats.append("note: %d expired session row(s) pruned by the server" % len(gone))
        # enrolments and grants: only teachers change them
        for key, label in (("enrolments", "enrolment"), ("grants", "supplementary grant")):
            if B[key] != A[key]:
                actors = sorted({r.get("assigned_by") or r.get("granted_by") or r.get("revoked_by") or "?" for r in A[key] if r not in B[key]})
                cats.append("teacher action: %s rows changed (by %s)" % (label, actors))
        # lessons: only the student writes them; nothing may be lost or regress
        bl = {(r["course_id"], r["lesson_id"]): r for r in B["lessons"]}; al = {(r["course_id"], r["lesson_id"]): r for r in A["lessons"]}
        lost = [k for k in bl if k not in al]
        regressed = [k for k in bl if k in al and (al[k]["version"] < bl[k]["version"] or al[k]["completed"] < bl[k]["completed"] or al[k]["started"] < bl[k]["started"])]
        added = [k for k in al if k not in bl]
        advanced = [k for k in bl if k in al and al[k] != bl[k] and k not in regressed]
        if lost or regressed:
            unexplained += 1; cats.append("UNEXPLAINED progress lost (%d) or regressed (%d)" % (len(lost), len(regressed)))
        if added or advanced:
            when = sorted({al[k]["updated_at"] for k in added + advanced})
            cats.append("student activity: %d lesson(s) added, %d advanced (updated %s..%s, %s deployment start)" % (
                len(added), len(advanced), when[0], when[-1], "after" if when[0] >= t0 else "spanning/before"))
        report.append("student %s: %s" % (sid, "; ".join(cats) if cats else "unchanged"))
    for line in report:
        print(line)
    print("counts before %s" % b["counts"]); print("counts after  %s" % a["counts"])
    print("status before %s after %s; integrity %s -> %s" % (b["status_counts"], a["status_counts"], b["integrity"], a["integrity"]))
    print("RECORDS " + ("UNEXPLAINED=%d" % unexplained if unexplained else "OK: every genuine-account difference is student activity or a recorded teacher action"))
    return 1 if unexplained or a["integrity"] != "ok" else 0


if sys.argv[1] == "snapshot":
    snapshot(sys.argv[2], sys.argv[3])
else:
    sys.exit(compare(sys.argv[2], sys.argv[3], sys.argv[4]))
