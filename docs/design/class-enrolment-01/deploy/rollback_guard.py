#!/usr/bin/env python3
"""Eligibility checks and atomic guarded rollback for GL-LANGUAGES-CLASS-ENROLMENT-01.

The published Pilot-11 app does not enforce class, primary-course or
supplementary-course access on reads (/api/sync?course=).  Rolling back to it
is therefore safe only when every preserved student_lessons row belongs to an
active student and to a course they are actively authorised to study:

  * active primary enrolment in an active class whose course edition is active;
  * or an active supplementary grant whose course edition is active.

Any progress row for an inactive/quarantined or missing account, or outside
that authorisation set, is an unconditional rollback blocker.  No flag can
override it and this tool never temporarily changes students.status.

Commands:
  rollback_guard.py check DB [--allow-active-nonenglish] [--allow-supplementary]
  rollback_guard.py apply DB STAGE TS APP11 OLD [flags]

`apply` stops no service itself.  The caller stops the service, then `apply`
holds SQLite BEGIN EXCLUSIVE (and exclusive locking mode across COMMIT) while
re-checking eligibility, revoking sessions, installing INSERT/UPDATE/DELETE
write guards and committing.  Only after those guards are durable does it
switch app/web files, still holding the SQLite lock.  An interruption before
COMMIT leaves candidate files untouched; an interruption after COMMIT leaves
Pilot-11 guarded and sessions revoked, never unguarded Pilot-11.  A rollback
journal (ROLLBACK-INCOMPLETE.json) records the operation for explicit recovery.
"""
import hashlib
import json
import os
import pathlib
import shutil
import signal
import sqlite3
import sys
import tempfile

DEFAULT_COURSE = "cantonese-foundations"
TRIGGERS = ("rollback_course_enrolment_guard_ins",
            "rollback_course_enrolment_guard_upd",
            "rollback_course_enrolment_guard_del")
ROLLBACK_MARKER = "ROLLBACK-INCOMPLETE.json"
DEPLOY_MARKER = "DEPLOY-INCOMPLETE.json"


def table_exists(db, name):
    return bool(db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone())


def scalar(db, sql, params=()):
    row = db.execute(sql, params).fetchone()
    return int(row[0] or 0) if row else 0


def analyze(db, allow_noneng, allow_supp):
    """Return (blockers, summary, exposure) using the current transaction/view."""
    has_students = table_exists(db, "students")
    has_lessons = table_exists(db, "student_lessons")
    has_classes = table_exists(db, "classes")
    has_enrol = table_exists(db, "class_enrolments")
    has_editions = table_exists(db, "course_editions")
    has_supp = table_exists(db, "supplementary_course_access")

    active_nonenglish = 0
    supp_total = active_supp = revoked_supp = 0
    if has_enrol and has_classes:
        active_nonenglish = scalar(
            db,
            "SELECT COUNT(*) FROM class_enrolments e JOIN classes c ON c.id=e.class_id "
            "WHERE e.status='active' AND c.course_id<>?",
            (DEFAULT_COURSE,),
        )
    if has_supp:
        supp_total = scalar(db, "SELECT COUNT(*) FROM supplementary_course_access")
        active_supp = scalar(db, "SELECT COUNT(*) FROM supplementary_course_access WHERE status='active'")
        revoked_supp = scalar(db, "SELECT COUNT(*) FROM supplementary_course_access WHERE status='revoked'")

    inactive_missing = active_unauth = revoked_off_primary = off_primary = 0
    if has_lessons:
        if not has_students:
            inactive_missing = scalar(db, "SELECT COUNT(*) FROM student_lessons")
        else:
            inactive_missing = scalar(
                db,
                "SELECT COUNT(*) FROM student_lessons l LEFT JOIN students s ON s.id=l.student_id "
                "WHERE s.id IS NULL OR s.status<>'active'",
            )
            if has_enrol and has_classes and has_editions and has_students:
                primary_ok = (
                    "EXISTS (SELECT 1 FROM class_enrolments e "
                    "JOIN classes c ON c.id=e.class_id "
                    "JOIN course_editions ce ON ce.course_id=c.course_id "
                    "WHERE e.student_id=s.id AND e.status='active' "
                    "AND c.status='active' AND ce.status='active' AND c.course_id=l.course_id)"
                )
                if has_supp:
                    supp_ok = (
                        "EXISTS (SELECT 1 FROM supplementary_course_access a "
                        "JOIN course_editions ce2 ON ce2.course_id=a.course_id "
                        "WHERE a.student_id=s.id AND a.status='active' "
                        "AND ce2.status='active' AND a.course_id=l.course_id)"
                    )
                    revoked_clause = (
                        " AND EXISTS (SELECT 1 FROM supplementary_course_access r "
                        "WHERE r.student_id=l.student_id AND r.course_id=l.course_id AND r.status='revoked')"
                    )
                else:
                    supp_ok = "0"
                    revoked_clause = ""
                base = (
                    "SELECT COUNT(*) FROM student_lessons l JOIN students s ON s.id=l.student_id "
                    "WHERE s.status='active' AND NOT ((" + primary_ok + ") OR (" + supp_ok + "))"
                )
                active_unauth = scalar(db, base)
                revoked_off_primary = scalar(db, base + revoked_clause)
                if has_supp:
                    off_primary = scalar(
                        db,
                        "SELECT COUNT(*) FROM student_lessons l JOIN students s ON s.id=l.student_id "
                        "WHERE s.status='active' AND NOT (" + primary_ok + ") AND (" + supp_ok + ")",
                    )
            elif scalar(db, "SELECT COUNT(*) FROM student_lessons") > 0:
                # Cannot prove authorisation without the class/edition tables.
                active_unauth = scalar(
                    db,
                    "SELECT COUNT(*) FROM student_lessons l JOIN students s ON s.id=l.student_id WHERE s.status='active'",
                )

    blocked = []
    exposure = bool(inactive_missing or active_unauth)
    if inactive_missing:
        blocked.append(
            "%d progress row(s) belong to inactive/quarantined or missing student accounts; "
            "Pilot-11 would let a reactivated account read this historical progress" % inactive_missing
        )
    if active_unauth:
        blocked.append(
            "%d off-primary/unauthorised progress row(s) remain outside active primary class or "
            "active supplementary authorisation (%d revoked supplementary historical row(s), "
            "%d active supplementary row(s), %d supplementary row(s) total); "
            "Pilot-11 would let these students regain reads via /api/sync?course="
            % (active_unauth, revoked_off_primary, active_supp, supp_total)
        )
    # Flags are only acknowledgements for otherwise-safe active configurations.
    # When exposure exists, they never override the refusal.
    if not exposure:
        if active_nonenglish and allow_noneng != "--allow-active-nonenglish":
            blocked.append(
                "%d active primary enrolment(s) use a non-default course; "
                "pass --allow-active-nonenglish to acknowledge" % active_nonenglish
            )
        if (supp_total or off_primary) and allow_supp != "--allow-supplementary":
            blocked.append(
                "%d supplementary access row(s) (%d active, %d revoked historical) and "
                "%d off-primary supplementary progress row(s) require --allow-supplementary"
                % (supp_total, active_supp, revoked_supp, off_primary)
            )
    summary = (
        "active_non-default_primary=%d supplementary_total=%d active_supp=%d "
        "revoked_supp=%d inactive_missing_progress=%d unauthorised_progress=%d "
        "revoked_off_primary=%d off_primary_supplementary_progress=%d flags=%s/%s"
        % (active_nonenglish, supp_total, active_supp, revoked_supp, inactive_missing,
           active_unauth, revoked_off_primary, off_primary,
           bool(allow_noneng), bool(allow_supp))
    )
    return blocked, summary, exposure


def open_db(db_path, readonly):
    db = sqlite3.connect(str(db_path), timeout=15, isolation_level=None)
    db.execute("PRAGMA busy_timeout=15000")
    if readonly:
        db.execute("PRAGMA query_only=ON")
    return db


def run_check(db_path, allow_noneng, allow_supp):
    db = open_db(db_path, readonly=True)
    try:
        blocked, summary, exposure = analyze(db, allow_noneng, allow_supp)
    finally:
        db.close()
    print("rollback preflight: " + summary)
    if blocked:
        print("STOP: " + "; ".join(blocked) + ".")
        print("Pilot-11 cannot enforce primary/supplementary course access (including read-side /api/sync?course= restriction).")
        if exposure:
            print("This unauthorised/inactive-account read exposure is unconditional: no rollback flag can override it, and student status must not be changed as a workaround. Keep the corrected Pilot-12 candidate running (or forward-recover it); resolve the historic progress/authorisation with the operator before any Pilot-11 rollback.")
        else:
            print("The preserved configuration is otherwise safe; pass only the acknowledgement flags shown above. Write guards and session revocation will still be applied.")
        return 3
    return 0


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def atomic_copy_file(src, dst):
    src = pathlib.Path(src)
    dst = pathlib.Path(dst)
    fd, tmp = tempfile.mkstemp(prefix=".rollback-", dir=str(dst.parent))
    try:
        with os.fdopen(fd, "wb") as out, open(src, "rb") as inp:
            shutil.copyfileobj(inp, out)
            out.flush()
            os.fsync(out.fileno())
        shutil.copystat(src, tmp)
        os.replace(tmp, dst)
    finally:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass


def write_json_atomic(path, obj):
    path = pathlib.Path(path)
    fd, tmp = tempfile.mkstemp(prefix=".marker-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(obj, f, indent=2, sort_keys=True)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass


def fault_point(name, env_name):
    if os.environ.get(env_name) != name:
        return
    if os.environ.get("GLON_REHEARSAL_FAULT_OK") != "1":
        raise RuntimeError("fault injection %s requires GLON_REHEARSAL_FAULT_OK=1" % name)
    print("FAULT-INJECTED:" + name, flush=True)
    os.kill(os.getpid(), signal.SIGKILL)


def write_guards(db):
    missing = [t for t in ("students", "sessions", "student_lessons", "class_enrolments",
                           "classes", "course_editions", "supplementary_course_access")
               if not table_exists(db, t)]
    if missing:
        raise RuntimeError("rollback requires class-enrolment tables: missing " + ", ".join(missing))
    for name in TRIGGERS:
        db.execute("DROP TRIGGER IF EXISTS " + name)
    auth_new = (
        "SELECT 1 FROM students s WHERE s.id=NEW.student_id AND s.status='active' AND ("
        "EXISTS (SELECT 1 FROM class_enrolments e JOIN classes c ON c.id=e.class_id "
        "JOIN course_editions ce ON ce.course_id=c.course_id WHERE e.student_id=s.id "
        "AND e.status='active' AND c.status='active' AND ce.status='active' "
        "AND c.course_id=NEW.course_id) OR "
        "EXISTS (SELECT 1 FROM supplementary_course_access a JOIN course_editions ce2 "
        "ON ce2.course_id=a.course_id WHERE a.student_id=s.id AND a.status='active' "
        "AND ce2.status='active' AND a.course_id=NEW.course_id))"
    )
    auth_old = auth_new.replace("NEW.", "OLD.")
    db.execute(
        "CREATE TRIGGER rollback_course_enrolment_guard_ins BEFORE INSERT ON student_lessons "
        "WHEN NOT EXISTS (" + auth_new + ") "
        "BEGIN SELECT RAISE(ABORT,'course enrolment required'); END"
    )
    db.execute(
        "CREATE TRIGGER rollback_course_enrolment_guard_upd BEFORE UPDATE ON student_lessons "
        "WHEN NOT EXISTS (" + auth_new + ") "
        "BEGIN SELECT RAISE(ABORT,'course enrolment required'); END"
    )
    db.execute(
        "CREATE TRIGGER rollback_course_enrolment_guard_del BEFORE DELETE ON student_lessons "
        "WHEN NOT EXISTS (" + auth_old + ") "
        "BEGIN SELECT RAISE(ABORT,'course enrolment required'); END"
    )


def run_apply(db_path, stage, ts, app11_hash, old_build, allow_noneng, allow_supp):
    stage = pathlib.Path(stage)
    app_marker = stage / DEPLOY_MARKER
    rb_marker = stage / ROLLBACK_MARKER
    if app_marker.exists():
        print("STOP: incomplete deployment marker exists (%s); run recover-class-enrolment-01.sh --apply first" % app_marker)
        return 2
    if rb_marker.exists():
        print("STOP: incomplete rollback marker exists (%s); run recover-class-enrolment-01.sh --apply first" % rb_marker)
        return 2
    pre_app = stage / ("app9457.glon.pre-class-enrolment-" + ts)
    pre_web = stage / ("web.pre-class-enrolment-" + ts)
    failed_app = stage / ("app9457.glon.failed-class-enrolment-" + ts)
    failed_web = stage / ("web.failed-class-enrolment-" + ts)
    current_app = stage / "app9457.glon"
    current_web = stage / "web"
    for p, label in ((pre_app, "pilot-11 app backup"), (pre_web, "pilot-11 web backup"),
                     (current_app, "current app"), (current_web, "current web")):
        if not p.exists():
            print("STOP: missing %s (%s)" % (label, p))
            return 2
    if sha256_file(pre_app) != app11_hash:
        print("STOP: backup app is not the published Pilot-11 app (refusing non-Pilot-11 rollback backup)")
        return 2
    pre_version = pre_web / "version.js"
    if not pre_version.is_file() or old_build not in pre_version.read_text(encoding="utf-8", errors="ignore"):
        print("STOP: backup web tree is not the published Pilot-11 build %s" % old_build)
        return 2

    journal = {
        "type": "rollback",
        "ts": ts,
        "stage": str(stage),
        "app11_sha256": app11_hash,
        "old_build": old_build,
        "pre_app": str(pre_app),
        "pre_web": str(pre_web),
        "failed_app": str(failed_app),
        "failed_web": str(failed_web),
    }
    write_json_atomic(rb_marker, journal)

    db = open_db(db_path, readonly=False)
    committed = False
    try:
        db.execute("PRAGMA locking_mode=EXCLUSIVE")
        try:
            db.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as e:
            print("STOP: could not acquire exclusive database lock: %s" % e)
            rb_marker.unlink(missing_ok=True)
            return 2
        blocked, summary, exposure = analyze(db, allow_noneng, allow_supp)
        print("rollback final locked preflight: " + summary)
        if blocked:
            db.execute("ROLLBACK")
            rb_marker.unlink(missing_ok=True)
            print("STOP: " + "; ".join(blocked) + ".")
            print("Pilot-11 cannot enforce primary/supplementary course access (including read-side /api/sync?course= restriction).")
            if exposure:
                print("Unconditional read exposure detected while holding the exclusive lock: no flag can override it; candidate unchanged.")
            return 3

        revoked = db.execute(
            "UPDATE sessions SET revoked_at=strftime('%s','now') WHERE revoked_at IS NULL"
        ).rowcount
        write_guards(db)
        fault_point("before_commit", "GLON_ROLLBACK_FAULT")
        try:
            db.execute("COMMIT")
        except Exception as e:
            try:
                db.execute("ROLLBACK")
            except Exception:
                pass
            print("STOP: database commit failed; candidate unchanged: %s" % e)
            rb_marker.unlink(missing_ok=True)
            return 2
        committed = True
        # Exclusive locking mode keeps the SQLite file lock held after COMMIT
        # until this connection closes, so eligibility cannot change while files swap.
        fault_point("after_commit", "GLON_ROLLBACK_FAULT")

        # The write guards and session revocation are now durable BEFORE any
        # Pilot-11 file appears.  Swap app first (atomic replace), then web.
        if not failed_app.exists():
            atomic_copy_file(current_app, failed_app)
        if sha256_file(current_app) != app11_hash:
            atomic_copy_file(pre_app, current_app)
            if sha256_file(current_app) != app11_hash:
                raise RuntimeError("restored app hash mismatch")
        fault_point("after_app_swap", "GLON_ROLLBACK_FAULT")
        if pre_web.exists():
            if current_web.exists():
                if failed_web.exists():
                    raise RuntimeError("both current web and failed web exist during rollback")
                os.rename(str(current_web), str(failed_web))
            fault_point("after_web_old_moved", "GLON_ROLLBACK_FAULT")
            os.rename(str(pre_web), str(current_web))
        fault_point("after_web_swap", "GLON_ROLLBACK_FAULT")
        if not current_web.exists() or old_build not in (current_web / "version.js").read_text(encoding="utf-8", errors="ignore"):
            raise RuntimeError("restored web version mismatch")
        rb_marker.unlink(missing_ok=True)
    finally:
        db.close()
    print("rollback guards installed; all active sessions revoked: %d" % revoked)
    print("app is pilot-11")
    print("web tree is pilot-11")
    return 0


def main(argv):
    if len(argv) < 3:
        print("usage: rollback_guard.py check|apply DB ...")
        return 2
    cmd = argv[1]
    db_path = argv[2]
    rest = argv[3:]
    allow_noneng = "--allow-active-nonenglish" if "--allow-active-nonenglish" in rest else ""
    allow_supp = "--allow-supplementary" if "--allow-supplementary" in rest else ""
    if cmd == "check":
        unknown = [a for a in rest if a not in ("--allow-active-nonenglish", "--allow-supplementary")]
        if unknown:
            print("STOP: unknown option(s): " + " ".join(unknown))
            return 2
        return run_check(db_path, allow_noneng, allow_supp)
    if cmd == "apply":
        if len(rest) < 4:
            print("usage: rollback_guard.py apply DB STAGE TS APP11 OLD [flags]")
            return 2
        stage, ts, app11_hash, old_build = rest[0], rest[1], rest[2], rest[3]
        unknown = [a for a in rest[4:] if a not in ("--allow-active-nonenglish", "--allow-supplementary")]
        if unknown:
            print("STOP: unknown option(s): " + " ".join(unknown))
            return 2
        return run_apply(db_path, stage, ts, app11_hash, old_build, allow_noneng, allow_supp)
    print("STOP: unknown command " + cmd)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
