#!/usr/bin/env python3
"""Rehearse deploy-pilot11.sh and rollback-pilot11.sh on a disposable copy.

Never touches the live classroom database or live files: the prep root is made
from copies of the baseline app and a synthetic candidate database, with a
hard-linked web tree that the scripts replace rather than edit in place.
Verifies pilot-11 deploy, safe rollback with a must-change account (flagged
sessions revoked and old pilot-10 blocked by rollback_must_change_guard), and
re-deploy restoring the forced-change flow with progress preserved.
"""
import hashlib
import importlib.util
import os
import pathlib
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("acct_api", ROOT / "tests/account-management-01/acceptance.py")
api = importlib.util.module_from_spec(spec)
sys.modules["acct_api"] = api
spec.loader.exec_module(api)

STAGE = pathlib.Path("/var/tmp/glon-card-accounts-stage")
LIVE_DB = STAGE / "private-card-accounts/accounts.db"
# Retained published Pilot-10 rollout backup files (not the current live
# Pilot-11 files); these are the immutable baseline expected by
# deploy-pilot11.sh preflight/rollback.
PILOT10_APP = STAGE / "app9457.glon.pre-pilot11-20261215T212126Z"
PILOT10_WEB = STAGE / "web.pre-pilot11-20261215T212126Z"
FIXTURE_DIR = pathlib.Path(os.environ.get("PILOT12_FIXTURE_DIR", "/var/tmp/glon-pilot12-fixtures"))
SYNTH_DB = pathlib.Path(os.environ.get("PILOT12_SYNTH_PILOT10_DB",
                                      str(FIXTURE_DIR / "synthetic-pilot10-accounts.db")))
RUNTIME = pathlib.Path(os.environ.get("GLON_BIN", "/var/tmp/glon-srs9-runtime/glon-o2"))
WEBGLON = pathlib.Path(os.environ.get("WEBGLON_BIN", "/var/tmp/glon-srs9-runtime/web.glon"))
CERT = ROOT / "tests/https-g1/.cert/server.pem"
DEPLOY = ROOT / "docs/design/account-management-01a/deploy/deploy-pilot11.sh"
ROLLBACK = ROOT / "docs/design/account-management-01a/deploy/rollback-pilot11.sh"
CANDIDATE = ROOT / "docs/design/account-management-01a/candidate"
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


def sha256(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def file_state(path):
    p = pathlib.Path(path)
    st = p.stat()
    return (sha256(p), int(st.st_mtime))


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


class Server:
    def __init__(self, port, root, app_base):
        self.port = port
        self.log = root / ("server-%d.log" % port)
        self.app = root / ("test-app-%d.glon" % port)
        src = pathlib.Path(app_base).read_text(encoding="utf-8")
        for p in (9455, 8443):
            if "http/listen %d" % p in src:
                src = src.replace("http/listen %d" % p, "http/listen %d" % port)
                break
        else:
            raise RuntimeError("app has no known listen port")
        self.app.write_text(src, encoding="utf-8")
        self.private = root / "private-card-accounts"
        self.out = open(self.log, "a+")
        self.p = subprocess.Popen(
            [str(RUNTIME), "--http-bridge", "--host-bridge", "native",
             "--http-cert", str(CERT), "--http-bind", "127.0.0.1",
             "--http-max-body", "12288", "--http-threads", "8",
             "--http-max-requests", "100000", "--http-root", str(root / "web"),
             "--io-root", str(self.private), "--allow-file-read", "--allow-file-write",
             str(WEBGLON), str(self.app)],
            cwd=str(self.private), stdout=self.out, stderr=subprocess.STDOUT,
            text=True, start_new_session=True)

    def wait(self):
        end = time.time() + 25
        while time.time() < end:
            if self.p.poll() is not None:
                return False
            try:
                s = socket.create_connection(("127.0.0.1", self.port), timeout=0.3)
                s.close(); return True
            except OSError:
                time.sleep(0.05)
        return False

    def stop(self):
        if self.p.poll() is None:
            try: os.killpg(self.p.pid, signal.SIGTERM)
            except ProcessLookupError: pass
        try: self.p.wait(timeout=8)
        except subprocess.TimeoutExpired:
            try: os.killpg(self.p.pid, signal.SIGKILL)
            except ProcessLookupError: pass
            self.p.wait(timeout=5)
        self.out.close()


def run_script(script, args, root, allow_fail=False):
    env = dict(os.environ)
    env["DEPLOY_ROOT"] = str(root)
    env["DEPLOY_UNIT"] = ""
    env["DEPLOY_PORT"] = "0"
    p = subprocess.run(["bash", str(script), *[str(a) for a in args]], env=env, text=True,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if p.returncode != 0 and not allow_fail:
        raise RuntimeError("%s failed: %s" % (script, p.stdout))
    return p


def db_rows(root, username):
    db = sqlite3.connect(str(root / "private-card-accounts/accounts.db"))
    db.row_factory = sqlite3.Row
    row = db.execute("SELECT * FROM students WHERE username=?", (username,)).fetchone()
    if not row:
        db.close(); return None, []
    sid = row["id"]
    rows = db.execute("SELECT lesson_id,started,completed,last_slide,version,state_json,updated_at FROM student_lessons WHERE student_id=? ORDER BY lesson_id", (sid,)).fetchall()
    db.close()
    return dict(row), [tuple(r) for r in rows]


def trigger_exists(root, name):
    db = sqlite3.connect(str(root / "private-card-accounts/accounts.db"))
    found = db.execute("SELECT 1 FROM sqlite_master WHERE type='trigger' AND name=?", (name,)).fetchone()
    db.close()
    return bool(found)


def main():
    if not SYNTH_DB.is_file():
        print("STOP: retained synthetic Pilot-10 fixture missing: %s" % SYNTH_DB)
        return 2
    if not PILOT10_APP.is_file() or not PILOT10_WEB.is_dir():
        print("STOP: retained Pilot-10 baseline backup missing: %s / %s" % (PILOT10_APP, PILOT10_WEB))
        return 2
    td = pathlib.Path(tempfile.mkdtemp(prefix="glon-p11-rehearsal-", dir="/var/tmp"))
    root = td / "stage"
    root.mkdir()
    src = td / "src"
    src.mkdir()
    shutil.copytree(CANDIDATE, src / "candidate")
    live_watch = [LIVE_DB] + [STAGE / f for f in [
        "app9457.glon", "web/student/cloud.js", "web/classroom/progress.html",
        "web/version.js", "web/student/index.html", "web/student/style.css", "web/sw.js"]]
    live_before = {str(p): file_state(p) if p.exists() else None for p in live_watch}
    try:
        # Base rehearsal root: copy published Pilot-10 app/web and retained
        # synthetic fixture; never edit the live tree or old environments.
        shutil.copy2(PILOT10_APP, root / "app9457.glon")
        (root / "private-card-accounts").mkdir(mode=0o700)
        sdb = sqlite3.connect("file:%s?mode=ro" % SYNTH_DB, uri=True)
        ddb = sqlite3.connect(str(root / "private-card-accounts/accounts.db"))
        sdb.backup(ddb)
        sdb.close(); ddb.close()
        os.chmod(root / "private-card-accounts/accounts.db", 0o600)
        subprocess.run(["cp", "-al", str(PILOT10_WEB), str(root / "web")], check=True)

        p = run_script(DEPLOY, [src], root)
        expect("pilot-11 preflight dry run succeeds", p.returncode == 0 and "dry run: nothing changed" in p.stdout, p.stdout)
        p = run_script(DEPLOY, [src, "--apply"], root)
        expect("pilot-11 deploy rehearsal applies", "deployed 20261215-srs9-pilot-11" in p.stdout, p.stdout)
        expect("rehearsal installed candidate app",
               sha256(root / "app9457.glon") == sha256(CANDIDATE / "app9457.glon"))
        expect("rehearsal installed candidate web files and build string",
               sha256(root / "web/student/cloud.js") == sha256(CANDIDATE / "web/student/cloud.js")
               and sha256(root / "web/classroom/progress.html") == sha256(CANDIDATE / "web/classroom/progress.html")
               and "20261215-srs9-pilot-11" in (root / "web/version.js").read_text()
               and "20261214-srs9-pilot-10" not in (root / "web/student/index.html").read_text())
        backups = list((root / "backups").glob("accounts-pre-pilot11-*.db"))
        expect("rehearsal db backup created", len(backups) == 1, backups)
        expect("rehearsal baseline app backup kept",
               (root / ("app9457.glon.pre-pilot11-" + (root / "LAST-DEPLOY-pilot11").read_text().strip())).is_file())

        # Run pilot-11 on the rehearsal root and create normal + flagged accounts.
        port = free_port()
        srv = Server(port, root, root / "app9457.glon")
        if not srv.wait():
            print((root / ("server-%d.log" % port)).read_text(errors="replace")[:2000])
            expect("pilot-11 rehearsal server starts", False)
            return 1
        api.APP = root / "app9457.glon"  # not used by helpers except direct paths
        st, r = api.create_student(port, "p11norm", "Pilot 11 Normal", "normpass123")
        expect("pilot-11 creates normal account", st == 201, (st, r))
        st, r = api.create_student(port, "p11flag", "Pilot 11 Flagged", "flagorig123")
        expect("pilot-11 creates flagged account", st == 201, (st, r))
        nc = api.Client(port); st, _ = nc.login("p11norm", "normpass123"); expect("normal login", st == 200, st)
        st, _, _ = nc.save("norm-lesson", api.state_for("norm-lesson", 5), version=0, completed=1, slide=5)
        expect("normal progress saved", st == 200, st)
        fc = api.Client(port); st, _ = fc.login("p11flag", "flagorig123"); expect("flagged login before reset", st == 200, st)
        st, _, _ = fc.save("flag-lesson", api.state_for("flag-lesson", 8), version=0, completed=1, slide=8)
        expect("flagged progress saved", st == 200, st)
        _norm_row, norm_progress = db_rows(root, "p11norm")
        _flag_row, flag_progress = db_rows(root, "p11flag")
        st, r = api.reset_student(port, "p11flag", "flagtemp123")
        expect("pilot-11 admin temporary reset succeeds", st == 200, (st, r))
        ft = api.Client(port); st, data = ft.login("p11flag", "flagtemp123")
        expect("pilot-11 temporary login works with must_change=1",
               st == 200 and b'"must_change_password":1' in data, (st, data[:160]))
        # Leave the temporary session active across rollback.
        srv.stop()
        expect("pilot-11 progress still present before rollback",
               db_rows(root, "p11norm")[1] == norm_progress and db_rows(root, "p11flag")[1] == flag_progress)

        # Rollback to pilot-10 with guard.
        time.sleep(1.1)
        ts = (root / "LAST-DEPLOY-pilot11").read_text().strip()
        p = run_script(ROLLBACK, [ts], root)
        expect("pilot-11 rollback rehearsal applies", "app is pilot-10" in p.stdout and "web tree is pilot-10" in p.stdout, p.stdout)
        expect("rollback restored published pilot-10 app",
               sha256(root / "app9457.glon") == sha256(PILOT10_APP))
        expect("rollback restored pilot-10 web build",
               "20261214-srs9-pilot-10" in (root / "web/version.js").read_text())
        expect("rollback installed must-change guard trigger", trigger_exists(root, "rollback_must_change_guard"))
        db = sqlite3.connect(str(root / "private-card-accounts/accounts.db"))
        flag_id = db.execute("SELECT id FROM students WHERE username='p11flag'").fetchone()[0]
        flag_state = db.execute("SELECT must_change_password FROM student_password_state WHERE student_id=?", (flag_id,)).fetchone()[0]
        active_flag_sessions = db.execute("SELECT COUNT(*) FROM sessions WHERE student_id=? AND revoked_at IS NULL", (flag_id,)).fetchone()[0]
        db.close()
        expect("rollback preserved must-change state for redeploy", flag_state == 1, flag_state)
        expect("rollback revoked flagged account sessions", active_flag_sessions == 0, active_flag_sessions)
        expect("rollback preserved progress/SRS",
               db_rows(root, "p11norm")[1] == norm_progress and db_rows(root, "p11flag")[1] == flag_progress)

        # Old pilot-10 app must not admit the flagged temporary password or
        # bypass the forced change; normal account still works.
        oldport = free_port()
        oldsrv = Server(oldport, root, root / "app9457.glon")
        if not oldsrv.wait():
            print((root / ("server-%d.log" % oldport)).read_text(errors="replace")[:2000])
            expect("pilot-10 rehearsal server starts", False)
            return 1
        try:
            db = sqlite3.connect(str(root / "private-card-accounts/accounts.db"))
            before_sessions = db.execute("SELECT COUNT(*) FROM sessions WHERE student_id=?", (flag_id,)).fetchone()[0]
            db.close()
            oldc = api.Client(oldport)
            st, data = oldc.login("p11flag", "flagtemp123")
            expect("pilot-10 rollback blocks flagged account login", st != 200 and not oldc.cookie, (st, data[:120]))
            db = sqlite3.connect(str(root / "private-card-accounts/accounts.db"))
            after_sessions = db.execute("SELECT COUNT(*) FROM sessions WHERE student_id=?", (flag_id,)).fetchone()[0]
            db.close()
            expect("pilot-10 rollback creates no session for flagged account", after_sessions == before_sessions,
                   (before_sessions, after_sessions))
            cn = api.Client(oldport)
            st, _ = cn.login("p11norm", "normpass123")
            expect("pilot-10 rollback still admits unflagged normal account", st == 200, st)
            st, rows, _ = cn.sync_rows()
            expect("pilot-10 normal progress preserved after rollback",
                   st == 200 and any(r.get("lesson") == "norm-lesson" for r in rows), (st, rows))
        finally:
            oldsrv.stop()

        # Re-deploy pilot-11: guard dropped, flagged account resumes forced change.
        time.sleep(1.1)
        p = run_script(DEPLOY, [src, "--apply"], root)
        expect("pilot-11 re-deploy succeeds", "deployed 20261215-srs9-pilot-11" in p.stdout, p.stdout)
        expect("pilot-11 redeploy drops rollback guard", not trigger_exists(root, "rollback_must_change_guard"))
        expect("pilot-11 redeploy preserves must-change state and progress",
               db_rows(root, "p11flag")[1] == flag_progress and db_rows(root, "p11norm")[1] == norm_progress)
        newport = free_port()
        newsrv = Server(newport, root, root / "app9457.glon")
        if not newsrv.wait():
            print((root / ("server-%d.log" % newport)).read_text(errors="replace")[:2000])
            expect("pilot-11 re-deploy server starts", False)
            return 1
        try:
            nf = api.Client(newport)
            st, data = nf.login("p11flag", "flagtemp123")
            expect("redeployed pilot-11 temporary login works again",
                   st == 200 and b'"must_change_password":1' in data, (st, data[:160]))
            st, data, _ = nf.request("GET", "/api/sync?after=")
            expect("redeployed pilot-11 still blocks sync before forced change",
                   st == 403 and b"password change required" in data, (st, data[:120]))
            st, data, _ = nf.change_password("flagtemp123", "flagfinal123", "flagfinal123")
            expect("redeployed pilot-11 forced change succeeds", st == 200, (st, data[:120]))
            st, rows, _ = nf.sync_rows()
            expect("redeployed pilot-11 restores flagged progress after forced change",
                   st == 200 and any(r.get("lesson") == "flag-lesson" for r in rows), (st, rows))
        finally:
            newsrv.stop()

        live_after = {str(p): file_state(p) if p.exists() else None for p in live_watch}
        expect("live DB and files unchanged throughout rehearsal", live_before == live_after)

        if FAILS:
            print("PILOT11_ROLLBACK_REHEARSAL FAIL (%d failed)" % len(FAILS))
            for f in FAILS:
                print(" -", f)
            return 1
        print("PASSED %d checks" % PASSES)
        print("PILOT11_ROLLBACK_REHEARSAL_OK")
        return 0
    finally:
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
