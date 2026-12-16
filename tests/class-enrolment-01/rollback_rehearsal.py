#!/usr/bin/env python3
"""Rehearse deploy-class-enrolment-01.sh and its guarded rollback on a
disposable copy. Never touches the live classroom DB or live files."""
import hashlib
import json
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
LIVE_WATCH = [STAGE / "private-card-accounts/accounts.db", STAGE / "app9457.glon"] + [
    STAGE / ("web/" + f) for f in [
        "classroom/progress.html", "student/app.js", "student/cloud.js", "student/index.html",
        "student/style.css", "version.js", "sw.js"]]
WEB_FILES = ["classroom/progress.html", "student/app.js", "student/cloud.js",
             "student/index.html", "student/style.css", "version.js", "sw.js"]
REQUIRED_WEB = WEB_FILES
DEPLOY = ROOT / "docs/design/class-enrolment-01/deploy/deploy-class-enrolment-01.sh"
ROLLBACK = ROOT / "docs/design/class-enrolment-01/deploy/rollback-class-enrolment-01.sh"
CANDIDATE = ROOT / "docs/design/class-enrolment-01/candidate"
PILOT11_APP = ROOT / "docs/design/account-management-01a/candidate/app9457.glon"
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
    def __init__(self, port, root):
        self.port = port
        self.log = root / ("server-%d.log" % port)
        src = (root / "app9457.glon").read_text(encoding="utf-8")
        for p in (9455, 8443):
            if f"http/listen {p}" in src:
                src = src.replace(f"http/listen {p}", f"http/listen {port}")
                break
        else:
            raise RuntimeError("app has no known listen port")
        self.app = root / ("test-app-%d.glon" % port)
        self.app.write_text(src, encoding="utf-8")
        self.private = root / "private-card-accounts"
        self.out = open(self.log, "a+")
        self.p = subprocess.Popen(
            [str(api.GLON_DEFAULT), "--http-bridge", "--host-bridge", "native",
             "--http-cert", str(api.CERT), "--http-bind", "127.0.0.1",
             "--http-max-body", "12288", "--http-threads", "8",
             "--http-max-requests", "100000", "--http-root", str(root / "web"),
             "--io-root", str(self.private), "--allow-file-read", "--allow-file-write",
             str(api.WEBGLON), str(self.app)],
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
        raise RuntimeError(f"{script} failed: {p.stdout}")
    return p


def triggers(root):
    db = sqlite3.connect(str(root / "private-card-accounts/accounts.db"))
    rows = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='trigger' ORDER BY name")]
    db.close(); return rows


def seed_shared_assets(root):
    """Provide the immutable shared assets the isolated rehearsal web root
    normally inherits from the live Pilot-11 tree. Mutable files are never
    hard-linked/shared with the live tree; only immutable assets are linked."""
    manifest = json.loads((CANDIDATE / "web/courses/mandarin/audio/manifest.json").read_text(encoding="utf-8"))
    audio_dst = root / "web/audio"
    audio_dst.mkdir(parents=True, exist_ok=True)
    for entry in manifest["entries"]:
        if str(entry.get("resourceId", "")).startswith("nar-zh-"):
            continue
        name = pathlib.Path(entry["url"]).name
        src = STAGE / "web/audio" / name
        dst = audio_dst / name
        if not dst.exists():
            os.link(src, dst)
    for name in ("glon.wasm", "glon-constrained.wasm"):
        dst = root / "web" / name
        if not dst.exists():
            os.link(STAGE / "web" / name, dst)
    for dirname in ("libs", "fonts", "characters"):
        src_root = STAGE / "web" / dirname
        for src in src_root.rglob("*"):
            if not src.is_file():
                continue
            dst = root / "web" / dirname / src.relative_to(src_root)
            dst.parent.mkdir(parents=True, exist_ok=True)
            if not dst.exists():
                os.link(src, dst)


def create_student(port, username, display, password):
    h = api.teacher_hash(port, password)
    assert h[0] == 200, h
    return api.teacher_api(port, "POST", "/api/teacher/students?" + api.urllib.parse.urlencode(
        {"username": username, "display_name": display}), {"salt": h[1]["salt"], "hash": h[1]["hash"]})


def main():
    td = pathlib.Path(tempfile.mkdtemp(prefix="class-p12-rehearsal-", dir="/var/tmp"))
    root = td / "stage"
    root.mkdir()
    (root / "private-card-accounts").mkdir()
    (root / "web/classroom").mkdir(parents=True)
    (root / "web/student").mkdir(parents=True)
    shutil.copy2(PILOT11_APP, root / "app9457.glon")
    for f in WEB_FILES:
        shutil.copy2(STAGE / "web" / f, root / "web" / f)
    # Deploy preflight checks the published password tutorial baseline too.
    shutil.copy2(STAGE / "web/student/tutorial.html", root / "web/student/tutorial.html")
    seed_shared_assets(root)
    live_before = {str(p): file_state(p) if p.exists() else None for p in LIVE_WATCH}
    srv = None
    try:
        # Seed synthetic Pilot-11 database.
        port = free_port()
        srv = Server(port, root)
        expect("pilot-11 synthetic server starts", srv.wait())
        st, r = create_student(port, "p12eng", "P12 English", "engpass123")
        expect("seed English student", st == 201, (st, r))
        st, r = create_student(port, "p12man", "P12 Mandarin", "manpass123")
        expect("seed Mandarin-bound student", st == 201, (st, r))
        st, r = create_student(port, "p12end", "P12 Ended", "endpass123")
        expect("seed ended-enrolment student", st == 201, (st, r))
        ce = api.Client(port); st, _ = ce.login("p12eng", "engpass123"); expect("eng login", st == 200)
        cm = api.Client(port); st, _ = cm.login("p12man", "manpass123"); expect("man login", st == 200)
        cn = api.Client(port); st, _ = cn.login("p12end", "endpass123"); expect("end login", st == 200)
        st, _, _ = api.Client(port).request("GET", "/api/teacher/classes")
        # Old app route has no class API; direct header gets 404.
        st, _ = api.teacher_api(port, "GET", "/api/teacher/classes")
        expect("pilot-11 has no classes endpoint", st == 404, st)
        eng_cookie, eng_csrf = ce.cookie, ce.csrf
        man_cookie, man_csrf = cm.cookie, cm.csrf
        st, _, _ = ce.save("p12-eng-lesson", api.state_for("p12-eng-lesson", 3), version=0, slide=3)
        expect("seed English progress", st == 200, st)
        st, _, _ = cm.save("p12-man-lesson", api.state_for("p12-man-lesson", 5), version=0, slide=5)
        expect("seed Mandarin student pre-transfer English progress", st == 200, st)
        srv.stop(); srv = None

        # Deploy dry-run and apply.
        p = run_script(DEPLOY, [ROOT / "docs/design/class-enrolment-01", ""], root, allow_fail=True)
        expect("class-enrolment deploy preflight dry run succeeds", p.returncode == 0 and "dry run" in p.stdout, p.stdout)
        expect("dry run did not change root", sha256(root / "app9457.glon") == sha256(PILOT11_APP))
        p = run_script(DEPLOY, [ROOT / "docs/design/class-enrolment-01", "--apply"], root)
        expect("class-enrolment deploy rehearsal applies", "deployed 20261216-srs9-pilot-12" in p.stdout, p.stdout)
        expect("candidate app installed", sha256(root / "app9457.glon") == sha256(CANDIDATE / "app9457.glon"))
        expect("candidate web build installed", "20261216-srs9-pilot-12" in (root / "web/version.js").read_text())
        expect("Mandarin edition shell installed at /courses/mandarin/",
               (root / "web/courses/mandarin/student/index.html").is_file() and
               json.loads((root / "web/courses/mandarin/student/curriculum.json").read_text(encoding="utf-8"))["course"]["id"] == "yue-for-mandarin-01" and
               len(list((root / "web/courses/mandarin/audio").glob("nar-zh-*.mp3"))) == 173)
        expect("deploy recorded LAST-DEPLOY-class-enrolment", (root / "LAST-DEPLOY-class-enrolment").exists())

        # Start candidate on deployed root, create Mandarin class/enrolments, bridge progress.
        port = free_port(); srv = Server(port, root)
        expect("candidate rehearsal server starts after deploy", srv.wait())
        st, cl = api.teacher_api(port, "GET", "/api/teacher/classes")
        expect("candidate classes API works after migration", st == 200 and len(cl["classes"]) == 1, (st, cl))
        default_id = cl["classes"][0]["id"]
        st, mand = api.teacher_api(port, "POST", "/api/teacher/classes?" + api.urllib.parse.urlencode(
            {"name": "Mandarin Rehearsal", "course_id": "yue-for-mandarin-01"}), {})
        expect("create Mandarin class in rehearsal", st == 201, (st, mand))
        # Supplementary grant for p12eng while primary remains English.
        st, g = api.teacher_api(port, "POST", "/api/teacher/supplementary?" + api.urllib.parse.urlencode(
            {"username": "p12eng", "action": "grant", "course_id": "yue-for-mandarin-01"}), {})
        expect("grant supplementary Mandarin access to p12eng", st == 201, (st, g))
        ceng = api.Client(port); st, _ = ceng.login("p12eng", "engpass123")
        expect("p12eng login with supplementary", st == 200, st)
        st, data, _ = ceng.save("p12-eng-supp-lesson", api.state_for("p12-eng-supp-lesson", 4),
                                version=0, slide=4, course="yue-for-mandarin-01")
        expect("p12eng saves supplementary Mandarin progress", st == 200, (st, data[:100]))
        eng_supp_cookie, eng_supp_csrf = ceng.cookie, ceng.csrf
        # Revoke supplementary access: read and write both return 403. The
        # historical revoked row and preserved progress must still block a
        # Pilot-11 rollback because Pilot-11 would allow reading that course.
        st, rv = api.teacher_api(port, "POST", "/api/teacher/supplementary?" + api.urllib.parse.urlencode(
            {"username": "p12eng", "action": "revoke", "course_id": "yue-for-mandarin-01"}), {})
        expect("revoke supplementary Mandarin before rollback check", st == 200, (st, rv))
        st, data, _ = ceng.request("GET", "/api/sync?after=&course=yue-for-mandarin-01")
        expect("revoked supplementary student read denied 403", st == 403 and b"course not assigned" in data, (st, data[:120]))
        st, data, _ = ceng.save("p12-revoked-write", api.state_for("p12-revoked-write", 4),
                                version=0, slide=4, course="yue-for-mandarin-01")
        expect("revoked supplementary student write denied 403", st == 403 and b"course not assigned" in data, (st, data[:120]))
        srv.stop(); srv = None
        ts = (root / "LAST-DEPLOY-class-enrolment").read_text().strip()

        # Supplementary/read-side refusal before non-default primary exists.
        # The grant is revoked but its history/progress row remains, so a
        # safe rollback must still refuse: Pilot-11 would let the revoked
        # student regain read access to the supplementary course.
        p = run_script(ROLLBACK, [ts], root, allow_fail=True)
        expect("rollback refuses revoked supplementary history/progress (read-side protection)",
               p.returncode != 0 and "STOP:" in p.stdout and "supplementary" in p.stdout and "off-primary" in p.stdout, p.stdout)
        p = run_script(ROLLBACK, [ts, "--allow-active-nonenglish"], root, allow_fail=True)
        expect("non-English flag alone does not bypass supplementary/read-side refusal",
               p.returncode != 0 and "supplementary" in p.stdout, p.stdout)
        p = run_script(ROLLBACK, [ts, "--allow-supplementary"], root, allow_fail=True)
        expect("allow-supplementary does not override revoked/off-primary read exposure",
               p.returncode != 0 and "off-primary" in p.stdout and "revoked" in p.stdout, p.stdout)
        p = run_script(ROLLBACK, [ts, "--allow-active-nonenglish", "--allow-supplementary"], root, allow_fail=True)
        expect("both allow flags still refuse revoked/off-primary read exposure",
               p.returncode != 0 and "off-primary" in p.stdout, p.stdout)
        expect("refused rollback left candidate files/triggers untouched",
               sha256(root / "app9457.glon") == sha256(CANDIDATE / "app9457.glon") and
               "20261216-srs9-pilot-12" in (root / "web/version.js").read_text() and triggers(root) == [],
               triggers(root))

        # Resume candidate to set non-default primary and ended primary.
        port = free_port(); srv = Server(port, root)
        expect("candidate rehearsal server restarts after refusal", srv.wait())
        st, regrant = api.teacher_api(port, "POST", "/api/teacher/supplementary?" + api.urllib.parse.urlencode(
            {"username": "p12eng", "action": "grant", "course_id": "yue-for-mandarin-01"}), {})
        expect("regrant supplementary Mandarin after revocation refusal check", st == 201, (st, regrant))
        st, _ = api.teacher_api(port, "POST", "/api/teacher/enrolments?" + api.urllib.parse.urlencode(
            {"username": "p12man", "action": "assign", "class_id": mand["id"]}), {})
        expect("transfer p12man to Mandarin in rehearsal", st == 200, st)
        st, _ = api.teacher_api(port, "POST", "/api/teacher/enrolments?" + api.urllib.parse.urlencode(
            {"username": "p12end", "action": "end"}), {})
        expect("end p12end enrolment in rehearsal", st == 200, st)
        db = sqlite3.connect(str(root / "private-card-accounts/accounts.db"))
        man_sid = db.execute("SELECT id FROM students WHERE username='p12man'").fetchone()[0]
        end_sid = db.execute("SELECT id FROM students WHERE username='p12end'").fetchone()[0]
        eng_sid = db.execute("SELECT id FROM students WHERE username='p12eng'").fetchone()[0]
        db.close()
        srv.stop(); srv = None

        # Guarded rollback: refuse with active non-default + supplementary/read side.
        p = run_script(ROLLBACK, [ts], root, allow_fail=True)
        expect("rollback refuses while primary + supplementary restrictions active without flags",
               p.returncode != 0 and "STOP:" in p.stdout and "non-default" in p.stdout and "supplementary" in p.stdout, p.stdout)
        p = run_script(ROLLBACK, [ts, "--allow-active-nonenglish"], root, allow_fail=True)
        expect("rollback still refuses supplementary without allow-supplementary",
               p.returncode != 0 and "supplementary" in p.stdout, p.stdout)
        expect("refused rollback left candidate files/triggers untouched again",
               sha256(root / "app9457.glon") == sha256(CANDIDATE / "app9457.glon") and triggers(root) == [], triggers(root))

        # Forced rollback with both flags installs guards and revokes affected sessions.
        p = run_script(ROLLBACK, [ts, "--allow-active-nonenglish", "--allow-supplementary"], root)
        expect("explicit guarded rollback applies", "app is pilot-11" in p.stdout and "web tree is pilot-11" in p.stdout, p.stdout)
        expect("rollback restored pilot-11 app/web",
               sha256(root / "app9457.glon") == sha256(PILOT11_APP) and
               "20261215-srs9-pilot-11" in (root / "web/version.js").read_text())
        expect("rollback removes the Mandarin edition static path", not (root / "web/courses/mandarin").exists())
        expect("rollback installed course enrolment write guards",
               {"rollback_course_enrolment_guard_ins", "rollback_course_enrolment_guard_upd"}.issubset(set(triggers(root))), triggers(root))
        db = sqlite3.connect(str(root / "private-card-accounts/accounts.db"))
        sessions = dict(db.execute("SELECT student_id,COUNT(*) FROM sessions WHERE revoked_at IS NULL GROUP BY student_id").fetchall())
        db.close()
        expect("forced rollback revoked non-default primary and supplementary sessions",
               sessions.get(man_sid, 0) == 0 and sessions.get(eng_sid, 0) == 0, sessions)

        # Start Pilot-11 on rolled root: progress preserved; DB write guard active.
        port = free_port(); srv = Server(port, root)
        expect("pilot-11 rehearsal server starts after rollback", srv.wait())
        cm_old = api.Client(port); cm_old.cookie = man_cookie; cm_old.csrf = man_csrf
        st, ses = cm_old.session()
        expect("p12man pre-rollback session revoked", st == 200 and ses.get("student") is None, (st, ses))
        ce_old = api.Client(port); ce_old.cookie = eng_cookie; ce_old.csrf = eng_csrf
        st, ses = ce_old.session()
        expect("p12eng pre-rollback session revoked because of supplementary rows", st == 200 and ses.get("student") is None, (st, ses))
        ce_supp_old = api.Client(port); ce_supp_old.cookie = eng_supp_cookie; ce_supp_old.csrf = eng_supp_csrf
        st, ses = ce_supp_old.session()
        expect("p12eng supplementary session revoked", st == 200 and ses.get("student") is None, (st, ses))
        # Re-login p12eng: active primary English and active supplementary Mandarin writes allowed by guard.
        ce2 = api.Client(port); st, _ = ce2.login("p12eng", "engpass123")
        expect("p12eng login under rollback", st == 200, st)
        st, _, _ = ce2.save("p12-eng-after", api.state_for("p12-eng-after", 4), version=0, slide=4)
        expect("active default-English primary can save under pilot-11 + guard", st == 200, st)
        st, _, _ = ce2.save("p12-eng-supp-after", api.state_for("p12-eng-supp-after", 4), version=0, slide=4,
                            course="yue-for-mandarin-01")
        expect("active supplementary Mandarin can save under pilot-11 + guard", st == 200, st)
        st, data, _ = ce2.save("p12-eng-blocked", api.state_for("p12-eng-blocked", 2), version=0, slide=2,
                               course="forged-course")
        expect("rollback guard blocks unassigned course even with supplementary", st != 200, (st, data[:120]))
        # Re-login p12man (pilot-11 page): primary Mandarin allowed, English blocked.
        cm2 = api.Client(port); st, _ = cm2.login("p12man", "manpass123")
        expect("p12man can login under rollback (sessions not disabled)", st == 200, st)
        st, data, _ = cm2.save("p12-man-english-write", api.state_for("p12-man-english-write", 2), version=0, slide=2,
                               course="cantonese-foundations")
        expect("rollback guard blocks Mandarin student writing English course", st != 200, (st, data[:120]))
        st, rows, _ = cm2.sync_rows()
        expect("blocked rollback write left no row", st == 200 and not any(r.get("lesson") == "p12-man-english-write" for r in rows), (st, rows))
        # Re-login ended/unassigned student: English save blocked by guard.
        cn2 = api.Client(port); st, _ = cn2.login("p12end", "endpass123")
        expect("p12end can login under rollback", st == 200, st)
        st, data, _ = cn2.save("p12-end-write", api.state_for("p12-end-write", 2), version=0, slide=2)
        expect("rollback guard blocks unassigned student writing any course", st != 200, (st, data[:120]))
        st, rows, _ = cn2.sync_rows()
        expect("unassigned blocked write left no row", st == 200 and not any(r.get("lesson") == "p12-end-write" for r in rows), (st, rows))
        # Existing progress still preserved.
        st, rows, _ = ce2.sync_rows()
        expect("rollback preserved existing English primary progress/SRS",
               st == 200 and any(r.get("lesson") == "p12-eng-lesson" for r in rows), (st, rows))
        srv.stop(); srv = None

        # Re-deploy candidate drops guards and restores primary + supplementary 403 enforcement.
        p = run_script(DEPLOY, [ROOT / "docs/design/class-enrolment-01", "--apply"], root)
        expect("class-enrolment re-deploy succeeds", "deployed 20261216-srs9-pilot-12" in p.stdout, p.stdout)
        expect("re-deploy dropped rollback course guards",
               "rollback_course_enrolment_guard_ins" not in triggers(root) and
               "rollback_course_enrolment_guard_upd" not in triggers(root), triggers(root))
        port = free_port(); srv = Server(port, root)
        expect("candidate server starts after re-deploy", srv.wait())
        cm3 = api.Client(port); st, _ = cm3.login("p12man", "manpass123")
        expect("p12man login after re-deploy", st == 200, st)
        st, sesm = cm3.session()
        expect("p12man primary Mandarin enrolment intact after re-deploy",
               st == 200 and sesm.get("enrolment", {}).get("courseId") == "yue-for-mandarin-01", (st, sesm))
        st, data, _ = cm3.save("p12-man-en-after", api.state_for("p12-man-en-after", 2), version=0, slide=2,
                               course="cantonese-foundations")
        expect("re-deployed candidate rejects old English course for Mandarin student with 403",
               st == 403 and b"course not assigned" in data, (st, data[:120]))
        st, data, _ = cm3.save("p12-man-yue-after", api.state_for("p12-man-yue-after", 2), version=0, slide=2,
                               course="yue-for-mandarin-01")
        expect("re-deployed candidate allows assigned Mandarin course save", st == 200, (st, data[:120]))
        ce3 = api.Client(port); st, _ = ce3.login("p12eng", "engpass123")
        st, sese = ce3.session()
        expect("p12eng primary English preserved with supplementary Mandarin after re-deploy",
               st == 200 and sese.get("enrolment", {}).get("courseId") == "cantonese-foundations" and
               len(sese.get("supplementaryCourses") or []) == 1, (st, sese))
        st, data, _ = ce3.save("p12-eng-supp-after2", api.state_for("p12-eng-supp-after2", 4), version=0, slide=4,
                               course="yue-for-mandarin-01")
        expect("re-deployed candidate allows supplementary Mandarin save", st == 200, (st, data[:120]))
        st, data, _ = ce3.request("GET", "/api/sync?after=&course=yue-for-mandarin-01")
        rows = []
        if st == 200:
            rows = json.loads(data).get("rows", [])
        expect("re-deployed candidate preserves supplementary progress",
               st == 200 and any(r.get("lesson") in ("p12-eng-supp-lesson", "p12-eng-supp-after", "p12-eng-supp-after2") for r in rows), (st, data[:120]))
        cn3 = api.Client(port); st, _ = cn3.login("p12end", "endpass123")
        st, data, _ = cn3.save("p12-end-after", api.state_for("p12-end-after", 2), version=0, slide=2)
        expect("re-deployed candidate rejects unassigned student save with 403 no class assigned",
               st == 403 and b"no class assigned" in data, (st, data[:120]))
        srv.stop(); srv = None

        live_after = {str(p): file_state(p) if p.exists() else None for p in LIVE_WATCH}
        expect("live DB and files unchanged throughout rehearsal", live_before == live_after,
               {k: (live_before[k], live_after[k]) for k in live_before if live_before[k] != live_after[k]})
        if FAILS:
            print("P12_ROLLBACK_REHEARSAL FAIL (%d failed)" % len(FAILS))
            for f in FAILS:
                print(" -", f)
            return 1
        print("PASSED %d checks" % PASSES)
        print("CLASS_ENROLMENT_ROLLBACK_REHEARSAL_OK")
        return 0
    finally:
        if srv:
            srv.stop()
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
