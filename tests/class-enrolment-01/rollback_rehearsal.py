#!/usr/bin/env python3
"""Rehearse deploy-class-enrolment-01.sh and its guarded rollback on disposable
copies. Never touches the live classroom DB or live files.

Covers:
  * tutorial deployment requirements (genuine versioned English + Mandarin
    packages; relabelled or incomplete Pilot-11 material is rejected);
  * unsafe Pilot-11 rollback refusal reproducing the two independent B1
    read-exposure cases: ended primary enrolment history and transferred-back
    history, plus revoked supplementary progress, inactive/quarantined
    accounts with progress, unassigned/archived-class students and teacher
    account reactivation;
  * refusal with every flag combination, existing sessions and running
    candidate untouched; locked re-check against eligibility change;
  * safe allowed rollback with only authorised configurations, session
    revocation, INSERT/UPDATE/DELETE write guards, preserved records/passwords/
    enrolments/history, fresh logins and Pilot-11 read/write guard behaviour;
  * forward recovery: re-deploy corrected candidate over existing candidate
    (after refused rollback) and over rolled-back Pilot-11, dropping guards and
    restoring 403 enforcement.
"""
import hashlib
import importlib.util
import json
import os
import pathlib
import shutil
import signal
import socket
import sqlite3
import struct
import subprocess
import sys
import tempfile
import time
import urllib.parse
import zlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("acct_api", ROOT / "tests/account-management-01/acceptance.py")
api = importlib.util.module_from_spec(spec)
sys.modules["acct_api"] = api
spec.loader.exec_module(api)

STAGE = pathlib.Path("/var/tmp/glon-card-accounts-stage")
LIVE_WATCH = [STAGE / "private-card-accounts/accounts.db", STAGE / "app9457.glon"] + [
    STAGE / ("web/" + f) for f in [
        "classroom/progress.html", "student/app.js", "student/cloud.js", "student/index.html",
        "student/style.css", "version.js", "sw.js", "student/tutorial.html"]]
WEB_FILES = ["classroom/progress.html", "student/app.js", "student/cloud.js",
             "student/index.html", "student/style.css", "version.js", "sw.js"]
DEPLOY = ROOT / "docs/design/class-enrolment-01/deploy/deploy-class-enrolment-01.sh"
ROLLBACK = ROOT / "docs/design/class-enrolment-01/deploy/rollback-class-enrolment-01.sh"
GUARD = ROOT / "docs/design/class-enrolment-01/deploy/rollback_guard.py"
VALIDATOR = ROOT / "docs/design/class-enrolment-01/deploy/validate_tutorial.py"
CANDIDATE = ROOT / "docs/design/class-enrolment-01/candidate"
PILOT11_APP = ROOT / "docs/design/account-management-01a/candidate/app9457.glon"
NEW = "20261216-srs9-pilot-12"
OLD = "20261215-srs9-pilot-11"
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


def run_guard(args, allow_fail=False):
    p = subprocess.run([sys.executable, "-I", str(GUARD), *[str(a) for a in args]], text=True,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if p.returncode != 0 and not allow_fail:
        raise RuntimeError(f"{GUARD} failed: {p.stdout}")
    return p


def triggers(root):
    db = sqlite3.connect(str(root / "private-card-accounts/accounts.db"))
    rows = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='trigger' ORDER BY name")]
    db.close(); return rows


def table_snapshot(root, tables):
    db = sqlite3.connect(str(root / "private-card-accounts/accounts.db"))
    out = {}
    for t in tables:
        try:
            out[t] = [tuple(r) for r in db.execute("SELECT * FROM " + t + " ORDER BY rowid").fetchall()]
        except sqlite3.OperationalError:
            out[t] = []
    db.close()
    return out


def sessions_unrevoked(root):
    db = sqlite3.connect(str(root / "private-card-accounts/accounts.db"))
    n = db.execute("SELECT COUNT(*) FROM sessions WHERE revoked_at IS NULL").fetchone()[0]
    db.close(); return n


def seed_shared_assets(root):
    """Provide immutable shared assets the isolated rehearsal web root normally
    inherits from the live Pilot-11 tree. Mutable files are never shared."""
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


def make_png():
    raw = b"\x00\xff\x00\x00\xff"
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def write_tutorial_package(student_dir, base_name, lang, build, asset_version, title, extra_meta=None):
    """Create a synthetic but contract-valid tutorial package for deployment tests."""
    pkg = student_dir / "tutorial"
    (pkg / "img").mkdir(parents=True, exist_ok=True)
    (pkg / "video").mkdir(parents=True, exist_ok=True)
    png = make_png()
    imgs = []
    for i in range(1, 31):
        name = "d%02d-test.png" % i
        (pkg / "img" / name).write_bytes(png)
        imgs.append("tutorial/img/" + name)
    (pkg / "video/walkthrough-poster.png").write_bytes(png)
    (pkg / "video/walkthrough.mp4").write_bytes(
        b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"TUTORIAL-FIXTURE-" + build.encode())
    (pkg / "video/walkthrough.vtt").write_text(
        "WEBVTT\n\n00:00.000 --> 00:02.000\nTest caption for %s\n" % build, encoding="utf-8")
    css = ".tutorial{color:#111}\n"
    (pkg / "tutorial.css").write_text(css, encoding="utf-8")
    if lang == "en":
        terms = ["Which site are you using?", "Quick start", "A short walkthrough", "Signing in",
                 "Your password", "Changing your password", "If you forget your password",
                 "Change temporary password", "Password change required before studying",
                 "Devices that are offline", "Your class", "Supplementary course"]
        body = "".join("<h2>%s</h2><p>%s tutorial content</p>" % (t, build) for t in terms)
        imgs_html = "".join('<img src="%s?v=%s" alt="%s">' % (x, asset_version, x) for x in imgs)
        html = ("<!doctype html><html lang='en'><head><meta charset='utf-8'><title>%s</title>"
                "<link rel='stylesheet' href='tutorial/tutorial.css?v=%s'></head><body>"
                "<h1>%s</h1>%s%s"
                "<video id='tutorial-video' controls poster='tutorial/video/walkthrough-poster.png?v=%s'>"
                "<source src='tutorial/video/walkthrough.mp4?v=%s' type='video/mp4'>"
                "<track kind='captions' src='tutorial/video/walkthrough.vtt?v=%s'>"
                "</video></body></html>" % (title, asset_version, title, body, imgs_html,
                                             asset_version, asset_version, asset_version))
    else:
        terms = ["主修班级", "补充自学", "修改密码", "修改临时密码", "云账户", "登录", "离线设备"]
        body = "".join("<h2>%s</h2><p>%s 普通话讲解示例</p>" % (t, build) for t in terms)
        imgs_html = "".join('<img src="%s?v=%s" alt="%s">' % (x, asset_version, x) for x in imgs)
        html = ("<!doctype html><html lang=\"zh-Hans\"><head><meta charset='utf-8'><title>%s</title>"
                "<link rel='stylesheet' href='tutorial/tutorial.css?v=%s'></head><body>"
                "<h1>%s</h1>%s%s"
                "<video id='tutorial-video' controls poster='tutorial/video/walkthrough-poster.png?v=%s'>"
                "<source src='tutorial/video/walkthrough.mp4?v=%s' type='video/mp4'>"
                "<track kind='captions' src='tutorial/video/walkthrough.vtt?v=%s'>"
                "</video></body></html>" % (title, asset_version, title, body, imgs_html,
                                             asset_version, asset_version, asset_version))
    (student_dir / "tutorial.html").write_text(html, encoding="utf-8")
    assets = {
        "tutorial.html": sha256(student_dir / "tutorial.html"),
        "tutorial/tutorial.css": sha256(pkg / "tutorial.css"),
        "tutorial/video/walkthrough.mp4": sha256(pkg / "video/walkthrough.mp4"),
        "tutorial/video/walkthrough.vtt": sha256(pkg / "video/walkthrough.vtt"),
        "tutorial/video/walkthrough-poster.png": sha256(pkg / "video/walkthrough-poster.png"),
    }
    for rel in imgs:
        assets[rel] = sha256(student_dir / rel)
    meta = {
        "tutorial": title,
        "asset_version": asset_version,
        "captured_at": "2026-12-16 UTC synthetic deployment fixture",
        "classroom_player": {"build": build},
        "checks": {
            "tests/tutorial.js": "PASS synthetic fixture (not final tutorial)",
            "tools/check_tutorial.py": "PASS synthetic fixture (not final tutorial)",
        },
        "assets": assets,
    }
    if extra_meta:
        meta.update(extra_meta)
    (pkg / "TESTED-BUILD.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def make_src(td, name="src"):
    src = td / name
    shutil.copytree(ROOT / "docs/design/class-enrolment-01", src,
                    ignore=shutil.ignore_patterns("evidence", "__pycache__"))
    write_tutorial_package(src / "candidate/web/student", "en", "en", NEW, "tut-20261216p12",
                           "GL-LANGUAGES-PILOT-12 synthetic tutorial: class, supplementary, password")
    write_tutorial_package(src / "candidate/web/courses/mandarin/student", "zh", "zh", NEW,
                           "tut-20261216p12-zh", "GL-LANGUAGES-PILOT-12 简明中文教程（合成测试）",
                           {"language": "zh-Hans",
                            "narration": {"voice": "zh-CN-XiaoxiaoNeural", "rate": "-5%", "lang": "zh"}})
    return src


def make_fresh_root(td, name):
    root = td / name
    (root / "private-card-accounts").mkdir(parents=True)
    (root / "web/classroom").mkdir(parents=True)
    (root / "web/student").mkdir(parents=True)
    shutil.copy2(PILOT11_APP, root / "app9457.glon")
    for f in WEB_FILES:
        shutil.copy2(STAGE / "web" / f, root / "web" / f)
    shutil.copy2(STAGE / "web/student/tutorial.html", root / "web/student/tutorial.html")
    shutil.copytree(STAGE / "web/student/tutorial", root / "web/student/tutorial")
    seed_shared_assets(root)
    return root


def create_student(port, username, display, password):
    st, h = api.teacher_hash(port, password)
    assert st == 200, h
    return api.teacher_api(port, "POST", "/api/teacher/students?" + urllib.parse.urlencode(
        {"username": username, "display_name": display}), {"salt": h["salt"], "hash": h["hash"]})


def tpost(port, path, params=None, form=None):
    q = ("?" + urllib.parse.urlencode(params)) if params else ""
    return api.teacher_api(port, "POST", path + q, {} if form is None else form)


def sync_course(client, course):
    q = "/api/sync?after=&course=" + urllib.parse.quote(course, safe="")
    st, data, _ = client.request("GET", q)
    return st, data


def seed_and_deploy(root, src, port):
    """Start Pilot-11, create accounts through its API, then deploy candidate."""
    srv = Server(port, root)
    expect("pilot-11 synthetic server starts", srv.wait())
    return srv


def check_tutorial_preflight(td, root, src):
    """Tutorial package validation before deploy (no server needed)."""
    repo_candidate = ROOT / "docs/design/class-enrolment-01"
    p = run_script(DEPLOY, [repo_candidate, ""], root, allow_fail=True)
    expect("deploy preflight rejects repository candidate without genuine tutorial packages",
           p.returncode != 0 and "tutorial" in p.stdout.lower() and "STOP:" in p.stdout, p.stdout)
    p = run_script(DEPLOY, [src, ""], root, allow_fail=True)
    expect("deploy preflight dry run succeeds with genuine English+Mandarin tutorial fixture",
           p.returncode == 0 and "dry run" in p.stdout and "tutorial packages verified" in p.stdout, p.stdout)
    expect("dry run did not change root", sha256(root / "app9457.glon") == sha256(PILOT11_APP))

    # Invalid variants: stale metadata build, corrupted asset hash, missing video,
    # missing Mandarin narration voice, and missing Mandarin tutorial package.
    def clone_src(tag):
        dst = td / ("variant-" + tag)
        shutil.copytree(src, dst)
        return dst

    v = clone_src("oldbuild")
    mp = v / "candidate/web/student/tutorial/TESTED-BUILD.json"
    m = json.loads(mp.read_text())
    m["classroom_player"]["build"] = OLD
    mp.write_text(json.dumps(m))
    q = run_script(DEPLOY, [v, ""], root, allow_fail=True)
    expect("deploy preflight rejects stale tutorial metadata build", q.returncode != 0 and "STOP:" in q.stdout, q.stdout)

    v = clone_src("badhash")
    mp = v / "candidate/web/student/tutorial/TESTED-BUILD.json"
    m = json.loads(mp.read_text())
    first = sorted(k for k in m["assets"] if k.startswith("tutorial/img/"))[0]
    m["assets"][first] = "0" * 64
    mp.write_text(json.dumps(m))
    q = run_script(DEPLOY, [v, ""], root, allow_fail=True)
    expect("deploy preflight rejects tutorial asset hash mismatch", q.returncode != 0 and "hash mismatch" in q.stdout, q.stdout)

    v = clone_src("novideo")
    (v / "candidate/web/student/tutorial/video/walkthrough.mp4").unlink()
    q = run_script(DEPLOY, [v, ""], root, allow_fail=True)
    expect("deploy preflight rejects missing tutorial video", q.returncode != 0 and "STOP:" in q.stdout, q.stdout)

    v = clone_src("zhvoice")
    mp = v / "candidate/web/courses/mandarin/student/tutorial/TESTED-BUILD.json"
    m = json.loads(mp.read_text())
    m["narration"]["voice"] = "en-US-WrongVoice"
    mp.write_text(json.dumps(m))
    q = run_script(DEPLOY, [v, ""], root, allow_fail=True)
    expect("deploy preflight rejects wrong Mandarin narration voice", q.returncode != 0 and "voice" in q.stdout, q.stdout)

    v = clone_src("nozh")
    shutil.rmtree(v / "candidate/web/courses/mandarin/student/tutorial")
    (v / "candidate/web/courses/mandarin/student/tutorial.html").unlink()
    q = run_script(DEPLOY, [v, ""], root, allow_fail=True)
    expect("deploy preflight rejects missing Simplified-Chinese Mandarin tutorial", q.returncode != 0 and "STOP:" in q.stdout, q.stdout)


def scenario_unsafe_refusal(td, src):
    print("\n== unsafe rollback refusal: B1 read exposure + reactivation, flags cannot override ==")
    root = make_fresh_root(td, "unsafe")
    port = free_port()
    srv = Server(port, root)
    expect("unsafe seed pilot-11 server starts", srv.wait())
    users = [("p12ended", "p12endedpass"), ("p12trans", "p12transpass"),
             ("p12rev", "p12revpass"), ("p12inactive", "p12inactivepass"),
             ("p12react", "p12reactpass"), ("p12arch", "p12archpass")]
    for u, pw in users:
        st, r = create_student(port, u, "P12 " + u, pw)
        expect("seed unsafe student " + u, st == 201, (st, r))
    clients = {}
    for u, pw in users:
        c = api.Client(port); st, _ = c.login(u, pw)
        expect("seed unsafe login " + u, st == 200, st)
        st, _, _ = c.save("lesson-" + u, api.state_for("lesson-" + u, 2), version=0, slide=2)
        expect("seed unsafe English progress " + u, st == 200, st)
        clients[u] = c
    srv.stop(); srv = None

    p = run_script(DEPLOY, [src, "--apply"], root)
    expect("unsafe scenario candidate deploy applies", "deployed " + NEW in p.stdout, p.stdout)
    ts = (root / "LAST-DEPLOY-class-enrolment").read_text().strip()
    port = free_port(); srv = Server(port, root)
    expect("unsafe candidate server starts", srv.wait())
    st, cl = api.teacher_api(port, "GET", "/api/teacher/classes")
    default_id = cl["classes"][0]["id"]
    st, mand = tpost(port, "/api/teacher/classes", {"name": "Unsafe Mandarin", "course_id": "yue-for-mandarin-01"})
    expect("create Mandarin class", st == 201, (st, mand))

    # Claude B1 case 1: active student whose primary enrolment ended (3 rows in report; 1 here).
    st, _ = tpost(port, "/api/teacher/enrolments", {"username": "p12ended", "action": "end"})
    expect("end p12ended primary enrolment", st == 200, st)
    # Claude B1 case 2: student transferred to Mandarin with retained English history.
    st, _ = tpost(port, "/api/teacher/enrolments", {"username": "p12trans", "action": "assign", "class_id": mand["id"]})
    expect("transfer p12trans to Mandarin (transferred-back history)", st == 200, st)
    # Revoked supplementary progress.
    st, _ = tpost(port, "/api/teacher/supplementary", {"username": "p12rev", "action": "grant", "course_id": "yue-for-mandarin-01"})
    expect("grant p12rev supplementary Mandarin", st == 201, st)
    crev = api.Client(port); st, _ = crev.login("p12rev", "p12revpass")
    st, _, _ = crev.save("lesson-p12rev-zh", api.state_for("lesson-p12rev-zh", 3), version=0, slide=3, course="yue-for-mandarin-01")
    expect("p12rev saves supplementary Mandarin progress", st == 200, st)
    st, _ = tpost(port, "/api/teacher/supplementary", {"username": "p12rev", "action": "revoke", "course_id": "yue-for-mandarin-01"})
    expect("revoke p12rev supplementary Mandarin", st == 200, st)
    # Inactive/quarantined account with progress.
    st, _ = tpost(port, "/api/teacher/manage", {"username": "p12inactive", "action": "disable"})
    expect("disable p12inactive with progress", st == 200, st)
    # Teacher account reactivation: ended history then disable then enable.
    st, _ = tpost(port, "/api/teacher/enrolments", {"username": "p12react", "action": "end"})
    st, _ = tpost(port, "/api/teacher/manage", {"username": "p12react", "action": "disable"})
    st, _ = tpost(port, "/api/teacher/manage", {"username": "p12react", "action": "enable"})
    expect("reactivate p12react with ended historical progress", st == 200, st)
    # Archived class with unassigned active student and historical progress.
    st, extra = tpost(port, "/api/teacher/classes", {"name": "Archive Me P12", "course_id": "cantonese-foundations"})
    expect("create extra class for archive case", st == 201, (st, extra))
    st, _ = tpost(port, "/api/teacher/enrolments", {"username": "p12arch", "action": "assign", "class_id": extra["id"]})
    st, _ = tpost(port, "/api/teacher/enrolments", {"username": "p12arch", "action": "end"})
    st, _ = tpost(port, "/api/teacher/classes/manage", {"class_id": extra["id"], "action": "archive"})
    expect("archive class after p12arch ended with progress", st == 200, st)

    # Existing candidate sessions for affected students.
    live_clients = {}
    for u, pw in users:
        c = api.Client(port); st, _ = c.login(u, pw)
        if u == "p12inactive":
            expect("quarantined account cannot obtain fresh candidate session", st != 200, st)
        else:
            expect("existing candidate session " + u, st == 200, st)
            live_clients[u] = c

    # Prove candidate still enforces 403 on de-authorised courses before rollback attempt.
    st, data = sync_course(live_clients["p12trans"], "cantonese-foundations")
    expect("candidate denies transferred-back old English read 403", st == 403 and b"course not assigned" in data, (st, data[:100]))
    st, data = sync_course(live_clients["p12rev"], "yue-for-mandarin-01")
    expect("candidate denies revoked supplementary Mandarin read 403", st == 403 and b"course not assigned" in data, (st, data[:100]))
    st, data = sync_course(live_clients["p12ended"], "cantonese-foundations")
    expect("candidate denies ended primary read 403", st == 403, (st, data[:100]))

    candidate_app_before = sha256(root / "app9457.glon")
    web_version_before = (root / "web/version.js").read_text()
    snap_before = table_snapshot(root, ["students", "class_enrolments", "classes", "student_lessons",
                                        "supplementary_course_access", "student_password_state", "password_events"])
    active_sessions_before = sessions_unrevoked(root)
    expect("sessions present before refusal attempts", active_sessions_before >= 5, active_sessions_before)

    for label, flags in [
        ("no flags", []),
        ("--allow-active-nonenglish", ["--allow-active-nonenglish"]),
        ("--allow-supplementary", ["--allow-supplementary"]),
        ("both allow flags", ["--allow-active-nonenglish", "--allow-supplementary"]),
    ]:
        p = run_script(ROLLBACK, [ts, *flags], root, allow_fail=True)
        expect("unsafe rollback refuses with " + label,
               p.returncode != 0 and "STOP:" in p.stdout and "off-primary" in p.stdout and
               "Pilot-11 would let" in p.stdout and "supplementary" in p.stdout, p.stdout)
    expect("all refused rollback attempts left candidate files/triggers/DB/sessions untouched",
           sha256(root / "app9457.glon") == candidate_app_before and
           (root / "web/version.js").read_text() == web_version_before and
           triggers(root) == [] and
           table_snapshot(root, ["students", "class_enrolments", "classes", "student_lessons",
                                 "supplementary_course_access", "student_password_state", "password_events"]) == snap_before and
           sessions_unrevoked(root) == active_sessions_before,
           (triggers(root), sessions_unrevoked(root), active_sessions_before))
    # Running candidate was never stopped and still serves candidate version/API.
    st, data, _ = api.Client(port).request("GET", "/version.js")
    expect("refused rollback left candidate running", st == 200 and NEW.encode() in data, (st, data[:80]))
    st, _, _ = live_clients["p12trans"].save("blocked-old-eng", api.state_for("blocked-old-eng", 2), version=0, slide=2)
    expect("running candidate still rejects de-authorised save", st == 403, st)
    srv.stop(); srv = None

    # Forward recovery over existing candidate after refused rollback preserves DB.
    p = run_script(DEPLOY, [src, "--apply"], root)
    expect("forward recovery deploy over refused candidate succeeds", "deployed " + NEW in p.stdout and "forward-recovery" in p.stdout, p.stdout)
    expect("forward recovery preserves all DB records and keeps guards empty",
           table_snapshot(root, ["students", "class_enrolments", "classes", "student_lessons",
                                 "supplementary_course_access", "student_password_state", "password_events"]) == snap_before and
           triggers(root) == [])
    port = free_port(); srv = Server(port, root)
    expect("candidate starts after forward recovery", srv.wait())
    ctr = api.Client(port); st, _ = ctr.login("p12trans", "p12transpass")
    expect("p12trans fresh login after forward recovery", st == 200, st)
    st, data = sync_course(ctr, "cantonese-foundations")
    expect("forward-recovered candidate still denies old English history 403",
           st == 403 and b"course not assigned" in data, (st, data[:100]))
    srv.stop(); srv = None


def scenario_safe_rollback(td, src):
    print("\n== safe guarded rollback, locked re-check, sessions, reactivation, forward re-deploy ==")
    root = make_fresh_root(td, "safe")
    port = free_port()
    srv = Server(port, root)
    expect("safe seed pilot-11 server starts", srv.wait())
    for u, pw in [("safeeng", "safeengpass"), ("safeman", "safemanpass"),
                  ("safeplain", "safeplainpass"), ("inactnone", "inactnonepass")]:
        st, r = create_student(port, u, "Safe " + u, pw)
        expect("seed safe student " + u, st == 201, (st, r))
    c_eng = api.Client(port); st, _ = c_eng.login("safeeng", "safeengpass")
    st, _, _ = c_eng.save("safe-eng-1", api.state_for("safe-eng-1", 3), version=0, slide=3)
    expect("seed safeeng English progress", st == 200, st)
    c_plain = api.Client(port); st, _ = c_plain.login("safeplain", "safeplainpass")
    st, _, _ = c_plain.save("safe-plain-1", api.state_for("safe-plain-1", 2), version=0, slide=2)
    expect("seed safeplain English progress", st == 200, st)
    srv.stop(); srv = None

    p = run_script(DEPLOY, [src, "--apply"], root)
    expect("safe scenario candidate deploy applies", "deployed " + NEW in p.stdout, p.stdout)
    ts = (root / "LAST-DEPLOY-class-enrolment").read_text().strip()
    port = free_port(); srv = Server(port, root)
    expect("safe candidate server starts", srv.wait())
    st, mand = tpost(port, "/api/teacher/classes", {"name": "Safe Mandarin", "course_id": "yue-for-mandarin-01"})
    expect("create Safe Mandarin class", st == 201, (st, mand))
    # safeman: active non-default primary Mandarin with only authorised progress.
    st, _ = tpost(port, "/api/teacher/enrolments", {"username": "safeman", "action": "assign", "class_id": mand["id"]})
    expect("transfer safeman to Mandarin", st == 200, st)
    c_man = api.Client(port); st, _ = c_man.login("safeman", "safemanpass")
    expect("safeman login", st == 200, st)
    st, _, _ = c_man.save("safe-man-1", api.state_for("safe-man-1", 4), version=0, slide=4, course="yue-for-mandarin-01")
    expect("safeman saves authorised Mandarin progress", st == 200, st)
    # safeeng: active default primary English + active supplementary Mandarin with authorised progress.
    st, _ = tpost(port, "/api/teacher/supplementary", {"username": "safeeng", "action": "grant", "course_id": "yue-for-mandarin-01"})
    expect("grant safeeng supplementary Mandarin", st == 201, st)
    c_eng2 = api.Client(port); st, _ = c_eng2.login("safeeng", "safeengpass")
    st, _, _ = c_eng2.save("safe-eng-zh", api.state_for("safe-eng-zh", 5), version=0, slide=5, course="yue-for-mandarin-01")
    expect("safeeng saves authorised supplementary Mandarin progress", st == 200, st)
    # Inactive account with no progress: rollback must preserve status, not mutate it.
    st, _ = tpost(port, "/api/teacher/manage", {"username": "inactnone", "action": "disable"})
    expect("disable inactnone (no progress)", st == 200, st)
    c_safe_plain = api.Client(port); st, _ = c_safe_plain.login("safeplain", "safeplainpass")
    expect("safeplain fresh candidate session", st == 200, st)
    cookies = {"safeeng": c_eng2.cookie, "safeman": c_man.cookie, "safeplain": c_safe_plain.cookie}
    csrfs = {"safeeng": c_eng2.csrf, "safeman": c_man.csrf, "safeplain": c_safe_plain.csrf}
    snap_before = table_snapshot(root, ["students", "class_enrolments", "classes", "student_lessons",
                                        "supplementary_course_access", "student_password_state", "password_events"])
    srv.stop(); srv = None

    flags_both = ["--allow-active-nonenglish", "--allow-supplementary"]
    # Locked re-check: eligibility passes a read-only check, then an unauthorised row
    # appears before apply; apply must refuse under BEGIN EXCLUSIVE and leave candidate intact.
    p = run_guard(["check", root / "private-card-accounts/accounts.db", *flags_both], allow_fail=True)
    expect("guard read-only check passes for safe configuration", p.returncode == 0, p.stdout)
    db = sqlite3.connect(str(root / "private-card-accounts/accounts.db"))
    inact_sid = db.execute("SELECT id FROM students WHERE username='inactnone'").fetchone()[0]
    db.execute("INSERT INTO student_lessons(student_id,course_id,lesson_id,started,completed,last_slide,version,state_json,updated_at) VALUES (?,?,?,1,0,1,1,'{}',strftime('%s','now'))",
               (inact_sid, "cantonese-foundations", "race-injected"))
    db.commit(); db.close()
    app_before = sha256(root / "app9457.glon")
    ver_before = (root / "web/version.js").read_text()
    sess_before = sessions_unrevoked(root)
    p = run_guard(["apply", root / "private-card-accounts/accounts.db", root, ts,
                   "0c2f97dd1db741b3eae7d6f3d3121eb89663b0a0ea42ce8bf9e9b0888f7acfb8", OLD, *flags_both],
                  allow_fail=True)
    expect("guard apply refuses eligibility change detected while holding exclusive lock",
           p.returncode != 0 and "STOP:" in p.stdout and "Unconditional read exposure" in p.stdout, p.stdout)
    expect("locked refusal left candidate/sessions/triggers untouched",
           sha256(root / "app9457.glon") == app_before and (root / "web/version.js").read_text() == ver_before and
           triggers(root) == [] and sessions_unrevoked(root) == sess_before,
           (triggers(root), sessions_unrevoked(root), sess_before))
    db = sqlite3.connect(str(root / "private-card-accounts/accounts.db"))
    db.execute("DELETE FROM student_lessons WHERE student_id=? AND lesson_id='race-injected'", (inact_sid,))
    db.commit(); db.close()

    # Flag acknowledgement refusal for safe configurations (candidate untouched).
    p = run_script(ROLLBACK, [ts], root, allow_fail=True)
    expect("safe config refuses without acknowledgement flags",
           p.returncode != 0 and "non-default" in p.stdout and "supplementary" in p.stdout, p.stdout)
    p = run_script(ROLLBACK, [ts, "--allow-active-nonenglish"], root, allow_fail=True)
    expect("safe config refuses supplementary without --allow-supplementary",
           p.returncode != 0 and "supplementary" in p.stdout, p.stdout)
    p = run_script(ROLLBACK, [ts, "--allow-supplementary"], root, allow_fail=True)
    expect("safe config refuses non-default primary without --allow-active-nonenglish",
           p.returncode != 0 and "non-default" in p.stdout, p.stdout)
    expect("safe acknowledgement refusals left candidate untouched",
           sha256(root / "app9457.glon") == app_before and triggers(root) == [] and sessions_unrevoked(root) == sess_before)

    # Allowed guarded rollback.
    p = run_script(ROLLBACK, [ts, *flags_both], root)
    expect("safe guarded rollback applies with both acknowledgement flags",
           "app is pilot-11" in p.stdout and "web tree is pilot-11" in p.stdout and "rollback guards installed" in p.stdout, p.stdout)
    expect("rollback restored pilot-11 app/web and removed Mandarin static path",
           sha256(root / "app9457.glon") == sha256(PILOT11_APP) and
           OLD in (root / "web/version.js").read_text() and not (root / "web/courses/mandarin").exists())
    expect("rollback installed INSERT/UPDATE/DELETE course write guards",
           {"rollback_course_enrolment_guard_ins", "rollback_course_enrolment_guard_upd",
            "rollback_course_enrolment_guard_del"}.issubset(set(triggers(root))), triggers(root))
    expect("rollback revoked every active session", sessions_unrevoked(root) == 0, sessions_unrevoked(root))
    expect("rollback preserved all student records, passwords, enrolments, supplementary history and progress exactly",
           table_snapshot(root, ["students", "class_enrolments", "classes", "student_lessons",
                                 "supplementary_course_access", "student_password_state", "password_events"]) == snap_before)
    db = sqlite3.connect(str(root / "private-card-accounts/accounts.db"))
    st_inact = db.execute("SELECT status FROM students WHERE username='inactnone'").fetchone()[0]
    db.close()
    expect("rollback did not temporarily change inactive account status", st_inact == "quarantined", st_inact)

    # Start Pilot-11 on rolled root and test existing sessions, fresh logins, guards.
    port = free_port(); srv = Server(port, root)
    expect("pilot-11 rehearsal server starts after safe rollback", srv.wait())
    for u in ("safeeng", "safeman", "safeplain"):
        old = api.Client(port); old.cookie = cookies[u]; old.csrf = csrfs[u]
        st, ses = old.session()
        expect("pre-rollback session invalid after safe rollback: " + u, st == 200 and ses.get("student") is None, (st, ses))
    ce = api.Client(port); st, _ = ce.login("safeeng", "safeengpass")
    expect("fresh safeeng login under pilot-11 + guards", st == 200, st)
    st, data = sync_course(ce, "cantonese-foundations")
    expect("safeeng reads preserved English progress under rollback", st == 200 and b"safe-eng-1" in data, (st, data[:120]))
    st, data = sync_course(ce, "yue-for-mandarin-01")
    expect("safeeng reads authorised supplementary Mandarin progress under rollback",
           st == 200 and b"safe-eng-zh" in data, (st, data[:120]))
    st, _, _ = ce.save("safe-eng-after", api.state_for("safe-eng-after", 1), version=0, slide=1)
    expect("guard allows active primary English write", st == 200, st)
    st, _, _ = ce.save("safe-eng-zh-after", api.state_for("safe-eng-zh-after", 1), version=0, slide=1, course="yue-for-mandarin-01")
    expect("guard allows active supplementary Mandarin write", st == 200, st)
    st, data, _ = ce.save("safe-forged", api.state_for("safe-forged", 1), version=0, slide=1, course="forged-course")
    expect("guard blocks unassigned course write even for supplementary student", st != 200, (st, data[:120]))
    cm = api.Client(port); st, _ = cm.login("safeman", "safemanpass")
    expect("fresh safeman login under pilot-11", st == 200, st)
    st, _, _ = cm.save("safe-man-after", api.state_for("safe-man-after", 1), version=0, slide=1, course="yue-for-mandarin-01")
    expect("guard allows active non-default primary Mandarin write", st == 200, st)
    st, data, _ = cm.save("safe-man-eng-write", api.state_for("safe-man-eng-write", 1), version=0, slide=1, course="cantonese-foundations")
    expect("guard blocks Mandarin student writing English course", st != 200, (st, data[:120]))
    st, rows, _ = cm.sync_rows()
    expect("blocked Mandarin->English save left no row", st == 200 and rows is not None and not any(r.get("lesson") == "safe-man-eng-write" for r in rows), (st, rows))
    cp = api.Client(port); st, _ = cp.login("safeplain", "safeplainpass")
    expect("fresh safeplain login under pilot-11", st == 200, st)
    st, data, _ = cp.save("safe-plain-zh-write", api.state_for("safe-plain-zh-write", 1), version=0, slide=1, course="yue-for-mandarin-01")
    expect("guard blocks English-primary student without grant writing Mandarin", st != 200, (st, data[:120]))
    ci = api.Client(port); st, _ = ci.login("inactnone", "inactnonepass")
    expect("quarantined account still cannot sign in after rollback", st != 200 and not ci.cookie, st)
    srv.stop(); srv = None
    snap_post_rollback = table_snapshot(root, ["students", "class_enrolments", "classes", "student_lessons",
                                               "supplementary_course_access", "student_password_state", "password_events"])

    # DELETE guard: temporarily end safeman's enrolment via direct SQL; deleting a
    # now-unauthorised progress row must abort, then restore the enrolment row.
    db = sqlite3.connect(str(root / "private-card-accounts/accounts.db"))
    man_sid = db.execute("SELECT id FROM students WHERE username='safeman'").fetchone()[0]
    erow = db.execute("SELECT id,status,ended_at FROM class_enrolments WHERE student_id=? AND status='active'", (man_sid,)).fetchone()
    db.execute("UPDATE class_enrolments SET status='ended',ended_at=strftime('%s','now') WHERE id=?", (erow[0],))
    db.commit()
    blocked_del = False
    try:
        db.execute("DELETE FROM student_lessons WHERE student_id=? AND course_id='yue-for-mandarin-01'", (man_sid,))
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        blocked_del = True
    db.execute("UPDATE class_enrolments SET status=?,ended_at=? WHERE id=?", (erow[1], erow[2], erow[0]))
    db.commit(); db.close()
    expect("DELETE guard blocks deleting progress for a no-longer-authorised course", blocked_del)
    expect("rollback snapshot preserved after DELETE guard test",
           table_snapshot(root, ["students", "class_enrolments", "classes", "student_lessons",
                                 "supplementary_course_access", "student_password_state", "password_events"]) == snap_post_rollback)

    # Forward re-deploy over rolled-back Pilot-11 drops guards and restores candidate.
    p = run_script(DEPLOY, [src, "--apply"], root)
    expect("forward re-deploy over rolled-back Pilot-11 succeeds", "deployed " + NEW in p.stdout and "pilot-11-upgrade" in p.stdout, p.stdout)
    expect("re-deploy dropped all rollback course guards", triggers(root) == [], triggers(root))
    expect("re-deploy restored candidate app and genuine tutorial packages",
           sha256(root / "app9457.glon") == sha256(src / "candidate/app9457.glon") and
           NEW in (root / "web/version.js").read_text() and
           NEW in (root / "web/student/tutorial/TESTED-BUILD.json").read_text() and
           (root / "web/courses/mandarin/student/tutorial/TESTED-BUILD.json").is_file())
    expect("re-deploy preserved all student records/progress/enrolments/supplementary grants",
           table_snapshot(root, ["students", "class_enrolments", "classes", "student_lessons",
                                 "supplementary_course_access", "student_password_state", "password_events"]) == snap_post_rollback)
    port = free_port(); srv = Server(port, root)
    expect("candidate server starts after forward re-deploy", srv.wait())
    ce3 = api.Client(port); st, _ = ce3.login("safeeng", "safeengpass")
    expect("safeeng login after forward re-deploy", st == 200, st)
    st, ses = ce3.session()
    expect("safeeng primary English + supplementary Mandarin restored",
           st == 200 and ses.get("enrolment", {}).get("courseId") == "cantonese-foundations" and
           len(ses.get("supplementaryCourses") or []) == 1, (st, ses))
    st, data, _ = ce3.save("safe-eng-after2", api.state_for("safe-eng-after2", 1), version=0, slide=1, course="yue-for-mandarin-01")
    expect("forward-redeployed candidate allows supplementary save", st == 200, st)
    cm3 = api.Client(port); st, _ = cm3.login("safeman", "safemanpass")
    st, sesm = cm3.session()
    expect("safeman primary Mandarin restored",
           st == 200 and sesm.get("enrolment", {}).get("courseId") == "yue-for-mandarin-01", (st, sesm))
    st, data, _ = cm3.save("safe-man-old-eng", api.state_for("safe-man-old-eng", 1), version=0, slide=1, course="cantonese-foundations")
    expect("forward-redeployed candidate rejects old English course 403",
           st == 403 and b"course not assigned" in data, (st, data[:100]))
    st, data, _ = cm3.save("safe-man-after2", api.state_for("safe-man-after2", 1), version=0, slide=1, course="yue-for-mandarin-01")
    expect("forward-redeployed candidate allows assigned Mandarin save", st == 200, st)
    srv.stop(); srv = None


def main():
    td = pathlib.Path(tempfile.mkdtemp(prefix="class-p12-rehearsal-", dir="/var/tmp"))
    live_before = {str(p): file_state(p) if p.exists() else None for p in LIVE_WATCH}
    try:
        src = make_src(td)
        pre_root = make_fresh_root(td, "preflight")
        check_tutorial_preflight(td, pre_root, src)
        scenario_unsafe_refusal(td, src)
        scenario_safe_rollback(td, src)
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
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
