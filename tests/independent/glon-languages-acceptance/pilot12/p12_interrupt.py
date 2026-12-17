#!/usr/bin/env python3
"""Interrupted Pilot-12 deployment and forward recovery (F3/F4), independent test (Claude).

usage: p12_interrupt.py STACK_DIR STACK_SCRIPT [SCENARIO ...]

The deploy script (deploy-class-enrolment-01.sh at 7185b9f) is run from a test copy into which
`kill -9 $$` is inserted after one line, so bash dies exactly there, as in a crash or power loss:
  K1 after the new web tree is hard-link copied       (live untouched, service stopped)
  K2 after the DB backup and rollback-guard drop      (service stopped)
  K3 after the Pilot-12 app replaces app9457.glon     (app new, web old)
  K4 after the live web is renamed to web.pre-*       (no web directory)
  K5 after the new web is renamed into place          (before LAST-DEPLOY is written)
Starting states: U = published Pilot-11 baseline (upgrade); F = Pilot-12 already live (forward recovery).
For each scenario:
  1. record the interrupted state;
  2. start the service in that state (an operator restart or reboot) and check what it serves and
     whether an English-only student can read Mandarin progress; stop it again;
  3. recovery A: run the unchanged deploy --apply again;
  4. if A fails, recovery B (manual): restore app9457.glon.pre-class-enrolment-TS and, if web is
     missing, rename web.pre-class-enrolment-TS back to web; then run deploy --apply again;
  5. verify the end state: Pilot-12 served, no rollback guards, students (with password hashes)
     and lesson rows identical to before the interrupted deploy, one primary enrolment per
     student, Mandarin read refused for the English-only student.
Nothing is deleted: superseded trees are renamed into runs/.
"""
import hashlib
import pathlib
import re
import shutil
import sqlite3
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import p12lib as L  # noqa: E402

D = pathlib.Path(sys.argv[1]); STACK = sys.argv[2]
SCEN = sys.argv[3:] or ["U-K1", "U-K2", "U-K3", "U-K4", "U-K5", "F-K1", "F-K3", "F-K4", "F-K5"]
S = D / "stage"; DB = S / "private-card-accounts/accounts.db"
DEPDIR = D / "repo/docs/design/class-enrolment-01/deploy"
ORIG = DEPDIR / "deploy-class-enrolment-01.sh"
APP11 = "0c2f97dd1db741b3eae7d6f3d3121eb89663b0a0ea42ce8bf9e9b0888f7acfb8"
NEW = "20261216-srs9-pilot-12"; OLD = "20261215-srs9-pilot-11"
P11_WEB = S / "web.pre-class-enrolment-20261216T205540Z"
P11_APP = S / "app9457.glon.pre-class-enrolment-20261216T205540Z"
P11_DB = S / "backups/accounts-pre-class-enrolment-20261216T204842Z.db"
STUDENT, SPW = "synthreal1", "synthpass1"
KILL = {"K1": 'cp -al "$S/web" "$NEWWEB"',
        "K2": 'chmod 600 "$S/backups/accounts-pre-class-enrolment-$TS.db"',
        "K3": 'cp --remove-destination "$SRC/candidate/app9457.glon" "$S/app9457.glon"',
        "K4": 'mv "$S/web" "$S/web.pre-class-enrolment-$TS"',
        "K5": 'mv "$NEWWEB" "$S/web"'}
R = {"pass": 0, "fail": 0, "finding": 0}
RUNS = D / "runs"; STAMP = time.strftime("%Y%m%dT%H%M%S")


def check(label, cond, detail=""):
    R["pass" if cond else "fail"] += 1
    print(("PASS: " if cond else "FAIL: ") + label + ("" if cond else " " + str(detail)[-600:]), flush=True)


def info(m):
    print("INFO", m, flush=True)


def finding(m):
    R["finding"] += 1
    print("FINDING:", m, flush=True)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def sh(*args):
    p = subprocess.run(["bash", STACK] + list(args), capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def deploy(script):
    env = {"DEPLOY_ROOT": str(S), "DEPLOY_UNIT": "", "PATH": "/usr/bin:/bin:/usr/local/bin"}
    p = subprocess.run(["bash", str(script), str(D / "repo/docs/design/class-enrolment-01"), "--apply"],
                       capture_output=True, text=True, env=env)
    return p.returncode, p.stdout + p.stderr


def killer(point):
    s = ORIG.read_text(); line = KILL[point]
    assert s.count(line) == 1, point
    t = DEPDIR / (".interrupt-%s.sh" % point)
    t.write_text(s.replace(line, line + "\nkill -9 $$"))
    return t


def q(sql, *a):
    c = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    try:
        return c.execute(sql, a).fetchall()
    finally:
        c.close()


def cols(table):
    return [r[1] for r in q("PRAGMA table_info(%s)" % table)]


def snapshot():
    sc = [c for c in ("id", "username", "display_name", "status", "salt", "hash") if c in cols("students")]
    lc = [c for c in ("student_id", "lesson_id", "started", "completed", "last_slide", "version", "state_json") if c in cols("student_lessons")]
    return {"students": q("SELECT %s FROM students ORDER BY id" % ",".join(sc)),
            "lessons": q("SELECT %s FROM student_lessons ORDER BY %s" % (",".join(lc), ",".join(lc[:2]))),
            "lcols": lc}


def same_records(before, label):
    after = snapshot()
    check(label + ": students and password hashes unchanged", after["students"] == before["students"],
          (len(before["students"]), len(after["students"])))
    lc = [c for c in before["lcols"] if c in after["lcols"]]
    idx = [after["lcols"].index(c) for c in lc]; bidx = [before["lcols"].index(c) for c in lc]
    a = sorted(tuple(r[i] for i in idx) for r in after["lessons"])
    b = sorted(tuple(r[i] for i in bidx) for r in before["lessons"])
    check(label + ": lesson rows unchanged (%d)" % len(b), a == b, (len(b), len(a)))


def triggers():
    return [r[0] for r in q("SELECT name FROM sqlite_master WHERE type='trigger' AND name LIKE 'rollback_%'")]


def stage_names():
    return {p.name for p in S.iterdir()}


def aside(p, tag):
    if p.exists() or p.is_symlink():
        RUNS.mkdir(exist_ok=True)
        dst = RUNS / ("int-%s-%s-%s" % (STAMP, tag, p.name)); p.rename(dst)
        return dst


def web_build():
    v = S / "web/version.js"
    if not v.exists():
        return None
    m = re.search(r"2026\d{4}-srs9-pilot-\d+", v.read_text())
    return m.group(0) if m else "?"


def to_p11(tag):
    """Published Pilot-11 baseline with the original synthetic Pilot-11 database (copies, no deletion)."""
    sh("stop", str(D))
    aside(S / "web", tag + "-web"); aside(DB, tag + "-db")
    subprocess.run(["cp", "-al", str(P11_WEB), str(S / "web")], check=True)
    shutil.copyfile(P11_APP, S / "app9457.glon")
    shutil.copyfile(P11_DB, DB); DB.chmod(0o600)
    assert sha(S / "app9457.glon") == APP11 and web_build() == OLD


def probe_service(label):
    """Start the service as it is now; report what it serves and whether Mandarin progress leaks."""
    rc, out = sh("start", str(D))
    if rc != 0:
        info("%s: service does not start in this state (rc=%d)" % (label, rc))
        sh("stop", str(D)); return None
    st = L.Stack(D)
    try:
        v = st.raw("GET", "/version.js")
        served = re.search(r"2026\d{4}-srs9-pilot-\d+", v[2].decode("utf-8", "replace"))
        served = served.group(0) if served else "status %s" % v[0]
        c = st.student(STUDENT, SPW); lg = c.login()[0]
        info("%s: student sign-in -> %s" % (label, lg))
        mand, mj = c.sync(course=L.ZH)
        zh_ids = set()
        if "course_id" in cols("student_lessons"):
            zh_ids = {r[0] for r in q("SELECT l.lesson_id FROM student_lessons l JOIN students s ON s.id = l.student_id "
                                      "WHERE s.username = ? AND l.course_id = ?", STUDENT, L.ZH)}
        got = set(L.lessons_of(mj)) if mand == 200 and isinstance(mj, dict) else set()
        zh_rows = sorted(got & zh_ids)
        info("%s: student has %d Mandarin rows in the DB" % (label, len(zh_ids)))
        info("%s: service serves %s; English-only student Mandarin read -> %s, Mandarin rows %d" % (label, served, mand, len(zh_rows)))
        # Pilot-11 has no courses and ignores ?course=, returning the student's own (English) progress.
        check(label + ": no Mandarin progress readable by an English-only student while interrupted",
              mand != 200 or not zh_rows, (mand, len(zh_rows)))
        return served
    except Exception as e:  # a half-deployed state may not serve at all
        info("%s: service started but requests failed: %r" % (label, e)); return None
    finally:
        sh("stop", str(D))


def verify_end(label, before):
    check(label + ": app is the candidate", sha(S / "app9457.glon") == sha(D / "repo/docs/design/class-enrolment-01/candidate/app9457.glon"))
    check(label + ": live web is " + NEW, web_build() == NEW, web_build())
    check(label + ": no rollback guard triggers", not triggers(), triggers())
    rc, out = sh("start", str(D)); check(label + ": service starts", rc == 0, out)
    st = L.Stack(D)
    check(label + ": serves " + NEW, NEW in st.raw("GET", "/version.js")[2].decode())
    c = st.student(STUDENT, SPW)
    check(label + ": student signs in", c.login()[0] == 200)
    code, j = c.sync(course=L.EN)[:2]
    check(label + ": English-only student reads English progress", code == 200, code)
    check(label + ": English-only student refused Mandarin", c.sync(course=L.ZH)[0] == 403)
    dup = q("SELECT student_id, COUNT(*) FROM class_enrolments WHERE status='active' GROUP BY student_id HAVING COUNT(*) > 1")
    check(label + ": at most one active primary enrolment per student (migration idempotent)", not dup, dup)
    t = st.raw("GET", "/student/tutorial.html"); check(label + ": English tutorial served", t[0] == 200, t[0])
    sh("stop", str(D))
    same_records(before, label)


def scenario(name):
    mode, point = name.split("-")
    print("==== %s" % name, flush=True)
    if mode == "U":
        to_p11(name)
    else:
        to_p11(name + "-base")
        rc, out = deploy(ORIG)
        assert rc == 0 and "deployed " + NEW in out, out[-600:]
        rc, _ = sh("start", str(D)); sh("stop", str(D))  # let Pilot-12 migrate as a live deploy would
    before = snapshot(); names0 = stage_names()
    rc, out = deploy(killer(point))
    check(name + ": deploy killed at " + point, rc != 0 and "deployed " + NEW not in out, (rc, out[-300:]))
    new = sorted(stage_names() - names0)
    tsi = sorted({m.group(1) for n in new for m in [re.search(r"(\d{8}T\d{6}Z)", n)] if m})
    TS = tsi[-1] if tsi else None
    state = {"app": "pilot-11" if sha(S / "app9457.glon") == APP11 else "pilot-12", "web": web_build(),
             "triggers": triggers(), "new": new}
    info("%s interrupted state: %s" % (name, state))
    probe_service(name + " interrupted")
    rc, out = deploy(ORIG)
    if rc == 0 and "deployed " + NEW in out:
        info("%s: recovery A (deploy --apply again) succeeded" % name)
        check(name + ": recovered by running deploy --apply again", True)
    else:
        stop = [ln for ln in out.splitlines() if ln.startswith("STOP")]
        finding("%s: deploy --apply again REFUSED (%s); manual recovery needed" % (name, stop[-1] if stop else out[-200:]))
        pre_app = S / ("app9457.glon.pre-class-enrolment-%s" % TS)
        pre_web = S / ("web.pre-class-enrolment-%s" % TS)
        if not (S / "web").exists() and pre_web.exists():
            pre_web.rename(S / "web"); info("%s: manual: renamed %s back to web" % (name, pre_web.name))
        if pre_app.exists() and web_build() != NEW:
            shutil.copyfile(pre_app, S / "app9457.glon"); info("%s: manual: restored %s" % (name, pre_app.name))
        rc, out = deploy(ORIG)
        check(name + ": recovered by manual restore then deploy --apply", rc == 0 and "deployed " + NEW in out, out[-600:])
    verify_end(name, before)


if SCEN == ["RESET-P11"]:
    to_p11("reset"); print("stage reset to the published Pilot-11 baseline"); sys.exit(0)
for n in SCEN:
    scenario(n)
for p in DEPDIR.glob(".interrupt-*.sh"):
    aside(p, "script")
print("RESULT pass=%(pass)d fail=%(fail)d findings=%(finding)d" % R)
print("P12_INTERRUPT " + ("PASS" if R["fail"] == 0 else "FAIL"))
sys.exit(1 if R["fail"] else 0)
