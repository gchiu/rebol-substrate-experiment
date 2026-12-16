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
RECOVER = ROOT / "docs/design/class-enrolment-01/deploy/recover-class-enrolment-01.sh"
GUARD = ROOT / "docs/design/class-enrolment-01/deploy/rollback_guard.py"
VALIDATOR = ROOT / "docs/design/class-enrolment-01/deploy/validate_tutorial.py"
REHEARSAL_ENV = {"DEPLOY_REHEARSAL_FIXTURES": "1", "DEPLOY_REHEARSAL": "1"}
CANDIDATE = ROOT / "docs/design/class-enrolment-01/candidate"
PILOT11_APP = ROOT / "docs/design/account-management-01a/candidate/app9457.glon"
NEW = "20261216-srs9-pilot-12"
OLD = "20261215-srs9-pilot-11"
APP11 = "0c2f97dd1db741b3eae7d6f3d3121eb89663b0a0ea42ce8bf9e9b0888f7acfb8"
CORE_TABLES = ["students", "class_enrolments", "classes", "student_lessons",
               "supplementary_course_access", "student_password_state", "password_events"]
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


def run_script(script, args, root, allow_fail=False, extra_env=None):
    env = dict(os.environ)
    env["DEPLOY_ROOT"] = str(root)
    env["DEPLOY_UNIT"] = ""
    env["DEPLOY_PORT"] = "0"
    if extra_env:
        env.update({k: str(v) for k, v in extra_env.items()})
    p = subprocess.run(["bash", str(script), *[str(a) for a in args]], env=env, text=True,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if p.returncode != 0 and not allow_fail:
        raise RuntimeError(f"{script} failed: {p.stdout}")
    return p


def run_deploy(args, root, allow_fail=False, production=False, extra_env=None):
    env = {} if production else dict(REHEARSAL_ENV)
    if extra_env:
        env.update(extra_env)
    return run_script(DEPLOY, args, root, allow_fail=allow_fail, extra_env=env)


def run_recover(root, apply=True, allow_fail=False):
    args = ["--apply"] if apply else []
    return run_script(RECOVER, args, root, allow_fail=allow_fail)


def run_validator(web_root, rehearsal=False, allow_fail=False):
    args = ([sys.executable, "-I", str(VALIDATOR)] +
            (["--rehearsal-fixture"] if rehearsal else []) +
            [str(web_root), NEW])
    p = subprocess.run(args, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if p.returncode != 0 and not allow_fail:
        raise RuntimeError(f"validator failed: {p.stdout}")
    return p


def run_guard(args, allow_fail=False, extra_env=None):
    env = dict(os.environ)
    if extra_env:
        env.update({k: str(v) for k, v in extra_env.items()})
    p = subprocess.run([sys.executable, "-I", str(GUARD), *[str(a) for a in args]], text=True,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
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
        "rehearsal_fixture": True,
        "checks": {
            "tests/tutorial.js": "REHEARSAL FIXTURE ONLY - NOT PRODUCTION EVIDENCE",
            "tools/check_tutorial.py": "REHEARSAL FIXTURE ONLY - NOT PRODUCTION EVIDENCE",
            "frame_review": "REHEARSAL FIXTURE ONLY - NOT PRODUCTION EVIDENCE",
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
    cand = src / "candidate"
    lines = []
    for f in sorted(p for p in cand.rglob("*") if p.is_file() and p.name != "SHA256SUMS"):
        lines.append("%s  %s" % (sha256(f), f.relative_to(cand).as_posix()))
    (cand / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")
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
    """Tutorial validation separation (no server needed)."""
    # Repository candidate carries both genuine Claude tutorial packages.
    repo_cand = ROOT / "docs/design/class-enrolment-01/candidate/web"
    for rel in ("student/tutorial.html", "student/tutorial/TESTED-BUILD.json",
                "courses/mandarin/student/tutorial.html",
                "courses/mandarin/student/tutorial/TESTED-BUILD.json"):
        expect("repository candidate contains genuine tutorial file: " + rel, (repo_cand / rel).is_file())
    for pth in (repo_cand / "student/tutorial/TESTED-BUILD.json",
                repo_cand / "courses/mandarin/student/tutorial/TESTED-BUILD.json"):
        meta = json.loads(pth.read_text(encoding="utf-8"))
        expect("genuine tutorial metadata names Pilot-12 build: " + pth.parent.parent.name,
               meta.get("classroom_player", {}).get("build") == NEW and
               meta.get("asset_version", "").startswith("tut-") and
               len(meta.get("assets") or {}) >= 30, meta.get("asset_version"))

    # Production validation rejects the rehearsal-only synthetic fixture.
    p = run_validator(src / "candidate/web", rehearsal=False, allow_fail=True)
    expect("production tutorial validator rejects synthetic rehearsal fixture",
           p.returncode != 0 and "STOP:" in p.stdout and
           ("fixture" in p.stdout.lower() or "synthetic" in p.stdout.lower()), p.stdout)
    p = run_validator(src / "candidate/web", rehearsal=True, allow_fail=True)
    expect("rehearsal-fixture mode accepts the explicitly marked rehearsal fixture only",
           p.returncode == 0 and "REHEARSAL-ONLY" in p.stdout and "NOT production evidence" in p.stdout, p.stdout)
    q = run_validator(repo_cand, rehearsal=True, allow_fail=True)
    expect("rehearsal-fixture mode refuses genuine package not marked as rehearsal fixture",
           q.returncode != 0 and "not marked rehearsal_fixture" in q.stdout, q.stdout)
    p = run_deploy([src, ""], root, allow_fail=True, production=True)
    expect("production deploy path rejects synthetic rehearsal fixture before any change",
           p.returncode != 0 and "STOP:" in p.stdout and "tutorial" in p.stdout.lower() and
           ("fixture" in p.stdout.lower() or "synthetic" in p.stdout.lower()), p.stdout)
    expect("rejected production deploy left root unchanged", sha256(root / "app9457.glon") == sha256(PILOT11_APP))

    # Rehearsal-only mode is explicitly separate and dry-run still changes nothing.
    p = run_deploy([src, ""], root, allow_fail=True)
    expect("rehearsal deploy preflight dry run succeeds with marked fixture only",
           p.returncode == 0 and "dry run" in p.stdout and "REHEARSAL-ONLY" in p.stdout, p.stdout)
    expect("rehearsal dry run did not change root", sha256(root / "app9457.glon") == sha256(PILOT11_APP))

    # Real media validation rejects 1x1 PNG even when asset hashes/metadata say PASS.
    media_src = td / "variant-media"
    shutil.copytree(ROOT / "docs/design/class-enrolment-01", media_src,
                    ignore=shutil.ignore_patterns("evidence", "__pycache__"))
    img_rel = "tutorial/img/d01-signed-out.png"
    img = media_src / "candidate/web/student" / img_rel
    img.write_bytes(make_png())  # 1x1 PNG
    mp = media_src / "candidate/web/student/tutorial/TESTED-BUILD.json"
    m = json.loads(mp.read_text())
    m["assets"][img_rel] = sha256(img)
    mp.write_text(json.dumps(m, indent=2))
    q = run_validator(media_src / "candidate/web", rehearsal=False, allow_fail=True)
    expect("production tutorial validator rejects synthetic 1x1 PNG even with matching hashes",
           q.returncode != 0 and "PNG is too small/synthetic" in q.stdout, q.stdout)
    # Fake MP4 is rejected by media validation too.
    media_src2 = td / "variant-media-mp4"
    shutil.copytree(ROOT / "docs/design/class-enrolment-01", media_src2,
                    ignore=shutil.ignore_patterns("evidence", "__pycache__"))
    vid_rel = "tutorial/video/walkthrough.mp4"
    vid = media_src2 / "candidate/web/student" / vid_rel
    vid.write_bytes(b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"FAKE")
    mp = media_src2 / "candidate/web/student/tutorial/TESTED-BUILD.json"
    m = json.loads(mp.read_text())
    m["assets"][vid_rel] = sha256(vid)
    mp.write_text(json.dumps(m, indent=2))
    q = run_validator(media_src2 / "candidate/web", rehearsal=False, allow_fail=True)
    expect("production tutorial validator rejects fake MP4 even with matching hashes",
           q.returncode != 0 and "MP4" in q.stdout, q.stdout)

    # Structural rejection variants in rehearsal-fixture mode.
    def clone_src(tag):
        dst = td / ("variant-" + tag)
        shutil.copytree(src, dst)
        return dst

    v = clone_src("oldbuild")
    mp = v / "candidate/web/student/tutorial/TESTED-BUILD.json"
    m = json.loads(mp.read_text())
    m["classroom_player"]["build"] = OLD
    mp.write_text(json.dumps(m))
    q = run_validator(v / "candidate/web", rehearsal=True, allow_fail=True)
    expect("validator rejects stale tutorial metadata build", q.returncode != 0 and "old build" in q.stdout, q.stdout)

    v = clone_src("badhash")
    mp = v / "candidate/web/student/tutorial/TESTED-BUILD.json"
    m = json.loads(mp.read_text())
    first = sorted(k for k in m["assets"] if k.startswith("tutorial/img/"))[0]
    m["assets"][first] = "0" * 64
    mp.write_text(json.dumps(m))
    q = run_validator(v / "candidate/web", rehearsal=True, allow_fail=True)
    expect("validator rejects tutorial asset hash mismatch", q.returncode != 0 and "hash mismatch" in q.stdout, q.stdout)

    v = clone_src("novideo")
    (v / "candidate/web/student/tutorial/video/walkthrough.mp4").unlink()
    q = run_validator(v / "candidate/web", rehearsal=True, allow_fail=True)
    expect("validator rejects missing tutorial video", q.returncode != 0 and "STOP:" in q.stdout, q.stdout)

    v = clone_src("zhvoice")
    mp = v / "candidate/web/courses/mandarin/student/tutorial/TESTED-BUILD.json"
    m = json.loads(mp.read_text())
    m["narration"]["voice"] = "en-US-WrongVoice"
    mp.write_text(json.dumps(m))
    q = run_validator(v / "candidate/web", rehearsal=True, allow_fail=True)
    expect("validator rejects wrong Mandarin narration voice", q.returncode != 0 and "voice" in q.stdout, q.stdout)

    v = clone_src("nozh")
    shutil.rmtree(v / "candidate/web/courses/mandarin/student/tutorial")
    (v / "candidate/web/courses/mandarin/student/tutorial.html").unlink()
    q = run_validator(v / "candidate/web", rehearsal=True, allow_fail=True)
    expect("validator rejects missing Simplified-Chinese Mandarin tutorial",
           q.returncode != 0 and "STOP:" in q.stdout, q.stdout)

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

    p = run_deploy([src, "--apply"], root)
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
    p = run_deploy([src, "--apply"], root)
    expect("forward recovery deploy over refused candidate succeeds", "deployed " + NEW in p.stdout and "forward-recovery" in p.stdout, p.stdout)
    ts_forward = (root / "LAST-DEPLOY-class-enrolment").read_text().strip()
    expect("forward recovery output gives no misleading Pilot-11 rollback timestamp",
           ("Rollback (" not in p.stdout and "rollback-class-enrolment-01.sh " + ts_forward not in p.stdout and
            "no new Pilot-11 rollback point" in p.stdout), p.stdout)
    expect("forward recovery records mode and keeps original Pilot-11 rollback timestamp",
           (root / "LAST-DEPLOY-MODE").read_text().strip() == "forward-recovery" and
           (root / "LAST-PILOT11-ROLLBACK-TIMESTAMP").read_text().strip() == ts,
           ((root / "LAST-DEPLOY-MODE").read_text(), (root / "LAST-PILOT11-ROLLBACK-TIMESTAMP").read_text(), ts))
    expect("forward recovery preserves all DB records and keeps guards empty",
           table_snapshot(root, ["students", "class_enrolments", "classes", "student_lessons",
                                 "supplementary_course_access", "student_password_state", "password_events"]) == snap_before and
           triggers(root) == [])
    port = free_port(); srv = Server(port, root)
    expect("candidate starts after forward recovery", srv.wait())
    p = run_script(ROLLBACK, [ts_forward, "--allow-active-nonenglish", "--allow-supplementary"], root, allow_fail=True)
    expect("rollback refuses forward-recovery backup timestamp before stopping candidate",
           p.returncode != 0 and "not the published Pilot-11 app" in p.stdout and "STOP:" in p.stdout, p.stdout)
    st, data, _ = api.Client(port).request("GET", "/version.js")
    expect("misleading-rollback refusal left candidate running", st == 200 and NEW.encode() in data, (st, data[:80]))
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

    p = run_deploy([src, "--apply"], root)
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

    # Interrupted forward deploy over guarded Pilot-11 must fail closed (guards intact);
    # recovery restores guarded Pilot-11, then deploy completes forward.
    snap_guarded = table_snapshot(root, CORE_TABLES)
    p = run_deploy([src, "--apply"], root, allow_fail=True, extra_env={"DEPLOY_TEST_FAULT": "after_app_swap"})
    expect("guarded forward deploy interrupted at after_app_swap",
           p.returncode != 0 and (root / "DEPLOY-INCOMPLETE.json").is_file() and
           {"rollback_course_enrolment_guard_ins", "rollback_course_enrolment_guard_upd",
            "rollback_course_enrolment_guard_del"}.issubset(set(triggers(root))), (p.stdout, triggers(root)))
    p = run_recover(root, apply=True)
    expect("recovery restores guarded Pilot-11 after interrupted deploy",
           p.returncode == 0 and not (root / "DEPLOY-INCOMPLETE.json").exists() and
           sha256(root / "app9457.glon") == sha256(PILOT11_APP) and
           OLD in (root / "web/version.js").read_text() and
           {"rollback_course_enrolment_guard_ins", "rollback_course_enrolment_guard_upd",
            "rollback_course_enrolment_guard_del"}.issubset(set(triggers(root))), (p.stdout, triggers(root)))
    expect("interrupted guarded deploy recovery preserved all DB records",
           table_snapshot(root, CORE_TABLES) == snap_guarded)

    # Forward re-deploy over rolled-back Pilot-11 drops guards and restores candidate.
    p = run_deploy([src, "--apply"], root)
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


def scenario_deploy_interruptions(td, src):
    print("\n== interrupted deployment points fail closed; explicit recovery; data preserved ==")
    points = ["after_marker_write", "after_db_backup", "after_app_swap",
              "after_web_old_moved", "after_web_swap", "after_smoke",
              "before_guard_drop", "after_guard_drop"]
    for point in points:
        root = make_fresh_root(td, "deploy-" + point)
        port = free_port()
        srv = Server(port, root)
        expect("deploy-interrupt seed server starts " + point, srv.wait())
        st, r = create_student(port, "dint", "Deploy Interrupt", "dintpass123")
        expect("deploy-interrupt seed student " + point, st == 201, (st, r))
        c = api.Client(port); st, _ = c.login("dint", "dintpass123")
        st, _, _ = c.save("dint-lesson", api.state_for("dint-lesson", 2), version=0, slide=2)
        expect("deploy-interrupt seed progress " + point, st == 200, st)
        srv.stop(); srv = None
        snap = table_snapshot(root, CORE_TABLES)
        p = run_deploy([src, "--apply"], root, allow_fail=True,
                       extra_env={"DEPLOY_TEST_FAULT": point})
        expect("deploy interrupted at " + point,
               p.returncode != 0 and (root / "DEPLOY-INCOMPLETE.json").is_file(), p.stdout)
        # Fail-closed check at the interruption point: never unguarded Pilot-11 app
        # with new web, and no service root missing where web should be.
        app_now = sha256(root / "app9457.glon")
        web_exists = (root / "web/version.js").is_file()
        if point == "after_app_swap":
            expect("interrupted after_app_swap has candidate app (auth enforcing)",
                   app_now == sha256(src / "candidate/app9457.glon"), app_now)
        if point == "after_web_old_moved":
            expect("interrupted mid web swap has no live web tree (fails closed)",
                   not (root / "web").exists() and app_now == sha256(src / "candidate/app9457.glon"))
        if point in ("after_web_swap", "after_smoke", "before_guard_drop", "after_guard_drop"):
            expect("interrupted post-swap deploy has candidate app + new web",
                   app_now == sha256(src / "candidate/app9457.glon") and web_exists and
                   NEW in (root / "web/version.js").read_text())
        expect("interrupted deploy preserved all accounts/passwords/enrolments/progress " + point,
               table_snapshot(root, CORE_TABLES) == snap)
        p = run_recover(root, apply=False, allow_fail=True)
        expect("recovery dry run changes nothing " + point,
               p.returncode == 0 and "dry run" in p.stdout and (root / "DEPLOY-INCOMPLETE.json").is_file(), p.stdout)
        p = run_recover(root, apply=True)
        expect("recovery succeeds " + point,
               p.returncode == 0 and not (root / "DEPLOY-INCOMPLETE.json").exists(), p.stdout)
        if point in ("after_smoke", "before_guard_drop", "after_guard_drop"):
            expect("recovery completed forward for " + point,
                   sha256(root / "app9457.glon") == sha256(src / "candidate/app9457.glon") and
                   NEW in (root / "web/version.js").read_text() and triggers(root) == [] and
                   (root / "LAST-DEPLOY-MODE").read_text().strip() == "pilot-11-upgrade", p.stdout)
        else:
            # Pre-smoke interruption restores previous files so rerunning deploy works.
            expect("recovery restored previous Pilot-11 files for " + point,
                   sha256(root / "app9457.glon") == sha256(PILOT11_APP) and
                   OLD in (root / "web/version.js").read_text() and triggers(root) == [], p.stdout)
            p = run_deploy([src, "--apply"], root)
            expect("rerun deploy succeeds after interrupted deploy recovery " + point,
                   "deployed " + NEW in p.stdout and
                   sha256(root / "app9457.glon") == sha256(src / "candidate/app9457.glon") and
                   NEW in (root / "web/version.js").read_text(), p.stdout)
        expect("deploy interruption/recovery preserved all DB records " + point,
               table_snapshot(root, CORE_TABLES) == snap)


def scenario_rollback_interruptions(td, src):
    print("\n== interrupted rollback cannot leave unguarded Pilot-11; recovery ==")
    template = make_fresh_root(td, "rb-template")
    port = free_port(); srv = Server(port, template)
    expect("rollback-interrupt seed server starts", srv.wait())
    for u, pw in [("rbeng", "rbengpass123"), ("rbman", "rbmanpass123"), ("rbplain", "rbplainpass123")]:
        st, r = create_student(port, u, "Rollback Interrupt " + u, pw)
        expect("rollback-interrupt seed student " + u, st == 201, (st, r))
    ce = api.Client(port); st, _ = ce.login("rbeng", "rbengpass123")
    st, _, _ = ce.save("rb-eng-1", api.state_for("rb-eng-1", 2), version=0, slide=2)
    cp = api.Client(port); st, _ = cp.login("rbplain", "rbplainpass123")
    st, _, _ = cp.save("rb-plain-1", api.state_for("rb-plain-1", 2), version=0, slide=2)
    srv.stop(); srv = None
    p = run_deploy([src, "--apply"], template)
    expect("rollback-interrupt template deploy applies", "deployed " + NEW in p.stdout, p.stdout)
    ts = (template / "LAST-DEPLOY-class-enrolment").read_text().strip()
    port = free_port(); srv = Server(port, template)
    expect("rollback-interrupt candidate server starts", srv.wait())
    st, mand = tpost(port, "/api/teacher/classes", {"name": "RB Mandarin", "course_id": "yue-for-mandarin-01"})
    expect("rollback-interrupt create Mandarin", st == 201, (st, mand))
    st, _ = tpost(port, "/api/teacher/enrolments", {"username": "rbman", "action": "assign", "class_id": mand["id"]})
    cm = api.Client(port); st, _ = cm.login("rbman", "rbmanpass123")
    st, _, _ = cm.save("rb-man-1", api.state_for("rb-man-1", 2), version=0, slide=2, course="yue-for-mandarin-01")
    expect("rollback-interrupt rbman Mandarin progress", st == 200, st)
    st, _ = tpost(port, "/api/teacher/supplementary", {"username": "rbeng", "action": "grant", "course_id": "yue-for-mandarin-01"})
    ce2 = api.Client(port); st, _ = ce2.login("rbeng", "rbengpass123")
    st, _, _ = ce2.save("rb-eng-zh", api.state_for("rb-eng-zh", 2), version=0, slide=2, course="yue-for-mandarin-01")
    expect("rollback-interrupt rbeng supplementary progress", st == 200, st)
    srv.stop(); srv = None
    snap_template = table_snapshot(template, CORE_TABLES)
    points = ["before_commit", "after_commit", "after_app_swap", "after_web_old_moved", "after_web_swap"]
    for point in points:
        root = td / ("rb-" + point)
        shutil.copytree(template, root)
        p = run_script(ROLLBACK, [ts, "--allow-active-nonenglish", "--allow-supplementary"], root,
                       allow_fail=True, extra_env={"GLON_ROLLBACK_FAULT": point, "GLON_REHEARSAL_FAULT_OK": "1"})
        expect("rollback interrupted at " + point,
               p.returncode != 0 and (root / "ROLLBACK-INCOMPLETE.json").is_file(), p.stdout)
        if point == "before_commit":
            expect("interrupted pre-commit rollback left candidate files and no triggers",
                   sha256(root / "app9457.glon") == sha256(src / "candidate/app9457.glon") and
                   NEW in (root / "web/version.js").read_text() and triggers(root) == [],
                   (triggers(root), p.stdout))
        else:
            expect("interrupted post-commit rollback has durable guards and revoked sessions " + point,
                   {"rollback_course_enrolment_guard_ins", "rollback_course_enrolment_guard_upd",
                    "rollback_course_enrolment_guard_del"}.issubset(set(triggers(root))) and
                   sessions_unrevoked(root) == 0,
                   (point, triggers(root), sessions_unrevoked(root)))
        p = run_recover(root, apply=False, allow_fail=True)
        expect("rollback recovery dry run changes nothing " + point,
               p.returncode == 0 and "dry run" in p.stdout and (root / "ROLLBACK-INCOMPLETE.json").is_file(), p.stdout)
        p = run_recover(root, apply=True)
        expect("rollback recovery succeeds " + point,
               p.returncode == 0 and not (root / "ROLLBACK-INCOMPLETE.json").exists(), p.stdout)
        if point == "before_commit":
            expect("pre-commit rollback recovery leaves candidate intact and unguarded",
                   sha256(root / "app9457.glon") == sha256(src / "candidate/app9457.glon") and
                   NEW in (root / "web/version.js").read_text() and triggers(root) == [], triggers(root))
            p = run_script(ROLLBACK, [ts, "--allow-active-nonenglish", "--allow-supplementary"], root)
            expect("retrying rollback after pre-commit recovery applies safely",
                   "app is pilot-11" in p.stdout and sha256(root / "app9457.glon") == sha256(PILOT11_APP), p.stdout)
        else:
            expect("post-commit rollback recovery completed guarded Pilot-11 " + point,
                   sha256(root / "app9457.glon") == sha256(PILOT11_APP) and
                   OLD in (root / "web/version.js").read_text() and
                   {"rollback_course_enrolment_guard_ins", "rollback_course_enrolment_guard_upd",
                    "rollback_course_enrolment_guard_del"}.issubset(set(triggers(root))) and
                   sessions_unrevoked(root) == 0,
                   (point, triggers(root), sessions_unrevoked(root)))
        expect("interrupted rollback recovery preserved all accounts/passwords/enrolments/progress " + point,
               table_snapshot(root, CORE_TABLES) == snap_template)
        if point == "after_web_swap":
            p = run_deploy([src, "--apply"], root)
            expect("forward recovery succeeds after interrupted-rollback recovery",
                   "deployed " + NEW in p.stdout and triggers(root) == [] and
                   sha256(root / "app9457.glon") == sha256(src / "candidate/app9457.glon") and
                   table_snapshot(root, CORE_TABLES) == snap_template, p.stdout)


def main():
    td = pathlib.Path(tempfile.mkdtemp(prefix="class-p12-rehearsal-", dir="/var/tmp"))
    live_before = {str(p): file_state(p) if p.exists() else None for p in LIVE_WATCH}
    try:
        src = make_src(td)
        pre_root = make_fresh_root(td, "preflight")
        check_tutorial_preflight(td, pre_root, src)
        scenario_unsafe_refusal(td, src)
        scenario_safe_rollback(td, src)
        scenario_deploy_interruptions(td, src)
        scenario_rollback_interruptions(td, src)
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
