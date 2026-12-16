#!/usr/bin/env python3
"""Explicit interrupted deployment/rollback recovery for class-enrolment-01.

Reads $DEPLOY_ROOT/DEPLOY-INCOMPLETE.json or ROLLBACK-INCOMPLETE.json written
before the risky transition and restores a consistent fail-closed state:

Deploy interruption:
  * If the new candidate app/web are fully installed AND smoke verification had
    completed (allow_complete_forward), finish the forward deployment: ensure
    rollback guards are dropped, write deployment markers, clear the marker.
  * Otherwise restore the previous app and web from the pre-deploy backups
    (keeping any rollback write guards intact), move partial/new trees aside so
    the operator can rerun the corrected deploy. No student data is changed.

Rollback interruption:
  * If the guarded database transaction committed, finish switching to Pilot-11
    only now that write guards and session revocation are durable, verify them,
    clear the marker.
  * If the transaction did not commit, no Pilot-11 file can have been switched
    by rollback_guard; verify candidate files remain, clear the marker.

The service is left stopped for the operator to restart/rerun deploy (fail
closed). Never changes student rows, credentials, enrolments or progress.
"""
import json
import os
import pathlib
import shutil
import sqlite3
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rollback_guard as rg  # noqa: E402

DEPLOY_MARKER = "DEPLOY-INCOMPLETE.json"
ROLLBACK_MARKER = "ROLLBACK-INCOMPLETE.json"


def atomic_copy(src, dst):
    rg.atomic_copy_file(src, dst)


def sha(path):
    return rg.sha256_file(path)


def atomic_write_text(path, text):
    path = pathlib.Path(path)
    fd, tmp = tempfile.mkstemp(prefix=".recover-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass


def unique_path(base):
    p = pathlib.Path(base)
    if not p.exists():
        return p
    i = 1
    while True:
        q = pathlib.Path(str(p) + ".%d" % i)
        if not q.exists():
            return q
        i += 1


def move_aside(path, label):
    path = pathlib.Path(path)
    if not path.exists():
        return None
    dest = unique_path(label)
    os.rename(str(path), str(dest))
    return dest


def recover_deploy(stage, m, marker):
    ts = m["ts"]
    new_build = m["new_build"]
    new_app_sha = m["new_app_sha256"]
    prev_app_sha = m["prev_app_sha256"]
    prev_web_sha = m["prev_web_version_sha256"]
    pre_app = stage / m["pre_app"]
    pre_web = stage / m["pre_web"]
    new_web = stage / m["new_web"]
    current_app = stage / "app9457.glon"
    current_web = stage / "web"
    version = current_web / "version.js"
    live_new = (current_app.is_file() and sha(current_app) == new_app_sha and
                version.is_file() and new_build in version.read_text(encoding="utf-8", errors="ignore"))
    if live_new and m.get("allow_complete_forward") is True:
        # Complete the forward deployment under the rollback guards (if any)
        # that remained installed until after smoke verification.
        db_path = stage / "private-card-accounts/accounts.db"
        if db_path.is_file():
            db = sqlite3.connect(str(db_path), timeout=15, isolation_level=None)
            try:
                db.execute("BEGIN IMMEDIATE")
                for name in rg.TRIGGERS:
                    db.execute("DROP TRIGGER IF EXISTS " + name)
                db.execute("COMMIT")
            except Exception:
                try:
                    db.execute("ROLLBACK")
                except Exception:
                    pass
                raise
            finally:
                db.close()
        atomic_write_text(stage / "LAST-DEPLOY-class-enrolment", ts + "\n")
        atomic_write_text(stage / "LAST-DEPLOY-MODE", m.get("mode", "") + "\n")
        if m.get("mode") == "pilot-11-upgrade":
            atomic_write_text(stage / "LAST-PILOT11-ROLLBACK-TIMESTAMP", ts + "\n")
        marker.unlink(missing_ok=True)
        return "completed-forward deploy %s (guards dropped, markers written; start service or rerun deploy)" % ts

    # Restore previous app/web, preserving guards and student data.
    if not pre_app.is_file():
        raise RuntimeError("previous app backup missing: %s" % pre_app)
    if sha(current_app) != prev_app_sha:
        if sha(pre_app) != prev_app_sha:
            raise RuntimeError("previous app backup hash does not match recorded previous app")
        atomic_copy(pre_app, current_app)
    if sha(current_app) != prev_app_sha:
        raise RuntimeError("failed to restore previous app hash")
    if pre_web.is_dir():
        if current_web.exists():
            cur_ver = current_web / "version.js"
            cur_sha = sha(cur_ver) if cur_ver.is_file() else ""
            if cur_sha == prev_web_sha:
                # Current web is already the previous tree; preserve duplicate backup aside.
                move_aside(pre_web, stage / ("web.extra-pre-deploy-" + ts))
            else:
                move_aside(current_web, stage / ("web.failed-deploy-" + ts))
                os.rename(str(pre_web), str(current_web))
        else:
            os.rename(str(pre_web), str(current_web))
    else:
        if not current_web.is_dir() or not version.is_file() or sha(version) != prev_web_sha:
            raise RuntimeError("previous web tree is not intact and no pre-deploy web backup exists")
    if not version.is_file() or sha(version) != prev_web_sha:
        raise RuntimeError("previous web version hash mismatch after restore")
    if new_web.exists() and new_web.resolve() != current_web.resolve():
        move_aside(new_web, stage / ("web.aborted-deploy-" + ts))
    marker.unlink(missing_ok=True)
    return "restored previous app/web for interrupted deploy %s; service left stopped; rerun deploy" % ts


def recover_rollback(stage, m, marker):
    ts = m["ts"]
    app11 = m["app11_sha256"]
    old_build = m["old_build"]
    pre_app = stage / m["pre_app"]
    pre_web = stage / m["pre_web"]
    failed_app = stage / m["failed_app"]
    failed_web = stage / m["failed_web"]
    current_app = stage / "app9457.glon"
    current_web = stage / "web"
    db_path = stage / "private-card-accounts/accounts.db"
    guards = False
    if db_path.is_file():
        db = sqlite3.connect(str(db_path), timeout=15, isolation_level=None)
        try:
            guards = all(bool(db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='trigger' AND name=?", (n,)).fetchone()) for n in rg.TRIGGERS)
        finally:
            db.close()
    if not guards:
        # The guarded transaction did not commit; rollback_guard swaps files
        # only after COMMIT, so the candidate app/web must still be intact.
        if sha(current_app) == app11:
            raise RuntimeError("Pilot-11 app present without rollback guards; refusing unsafe state")
        if current_web.is_dir() and old_build in (current_web / "version.js").read_text(encoding="utf-8", errors="ignore"):
            raise RuntimeError("Pilot-11 web present without rollback guards; refusing unsafe state")
        marker.unlink(missing_ok=True)
        return "interrupted rollback %s had not committed; candidate files unchanged; service left stopped; rerun rollback or forward deploy" % ts

    # Commit is durable: finish the Pilot-11 switch, keeping guards/session revocation.
    if not pre_app.is_file() or sha(pre_app) != app11:
        raise RuntimeError("Pilot-11 app backup missing or hash mismatch")
    if not failed_app.exists() and sha(current_app) != app11:
        atomic_copy(current_app, failed_app)
    if sha(current_app) != app11:
        atomic_copy(pre_app, current_app)
    if sha(current_app) != app11:
        raise RuntimeError("failed to restore Pilot-11 app")
    if pre_web.is_dir():
        if current_web.exists():
            if failed_web.exists():
                raise RuntimeError("both current web and failed web exist during rollback recovery")
            os.rename(str(current_web), str(failed_web))
        os.rename(str(pre_web), str(current_web))
    if not current_web.is_dir() or old_build not in (current_web / "version.js").read_text(encoding="utf-8", errors="ignore"):
        raise RuntimeError("Pilot-11 web tree missing or version mismatch")
    # Re-assert revocation and guards atomically, ensuring no session became active.
    db = sqlite3.connect(str(db_path), timeout=15, isolation_level=None)
    try:
        db.execute("PRAGMA locking_mode=EXCLUSIVE")
        db.execute("BEGIN EXCLUSIVE")
        db.execute("UPDATE sessions SET revoked_at=strftime('%s','now') WHERE revoked_at IS NULL")
        rg.write_guards(db)
        db.execute("COMMIT")
        active = db.execute("SELECT COUNT(*) FROM sessions WHERE revoked_at IS NULL").fetchone()[0]
        if active:
            raise RuntimeError("active sessions remain after rollback recovery")
        for n in rg.TRIGGERS:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE type='trigger' AND name=?", (n,)).fetchone():
                raise RuntimeError("rollback guard missing after recovery: " + n)
    finally:
        db.close()
    marker.unlink(missing_ok=True)
    return "completed interrupted rollback %s: Pilot-11 is guarded, all sessions revoked; service left stopped (start or forward deploy)" % ts


def main(argv):
    if len(argv) < 3 or argv[1] != "apply":
        print("usage: recover_guard.py apply STAGE")
        return 2
    stage = pathlib.Path(argv[2])
    dm = stage / DEPLOY_MARKER
    rm = stage / ROLLBACK_MARKER
    if dm.exists() and rm.exists():
        print("STOP: both deploy and rollback incomplete markers exist; operator inspection required")
        return 2
    if dm.exists():
        try:
            marker = json.loads(dm.read_text(encoding="utf-8"))
            msg = recover_deploy(stage, marker, dm)
        except Exception as e:
            print("STOP: interrupted deploy recovery failed: %s" % e)
            return 2
        print("recovered: " + msg)
        return 0
    if rm.exists():
        try:
            marker = json.loads(rm.read_text(encoding="utf-8"))
            msg = recover_rollback(stage, marker, rm)
        except Exception as e:
            print("STOP: interrupted rollback recovery failed: %s" % e)
            return 2
        print("recovered: " + msg)
        return 0
    print("no incomplete deployment or rollback marker present")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
