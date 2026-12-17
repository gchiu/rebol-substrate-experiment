#!/usr/bin/env python3
"""Pilot-12 interrupted deploy/rollback and explicit recovery at 6c8ed88 (independent test, Claude).

usage: p12_recover.py STACK_DIR STACK_SCRIPT [GROUP ...]     GROUP: U (default), F, RB

Production mode throughout: genuine tutorial packages, no DEPLOY_REHEARSAL_FIXTURES, and a
non-empty DEPLOY_UNIT. `systemctl` is a stand-in on PATH that starts/stops this stack, so the deploy's
real smoke tests run against the stack backend on a fixed port.

Crashes are `kill -9` inserted into test copies of the scripts (not DeepSeek's DEPLOY_TEST_FAULT hooks):
  deploy  K0 after the new tree is copied (before the marker)   K1 after_marker_write   K2 after_db_backup
          K3 after_app_swap   K4 after_web_old_moved   K5 after_web_swap   K6 during smoke (service started)
          K7 after_smoke   K8 after the rollback-guard drop   K9 before_marker_remove
  rollback (inside rollback_guard.py) R1 before_commit   R2 after_commit   R3 after_app_swap
          R4 after_web_old_moved   R5 after_web_swap   R6 in the shell after the guard returned
Groups: U = deploy kills from the published Pilot-11 baseline; F = deploy kills over a live Pilot-12
(forward recovery); RB = rollback kills from an eligible Pilot-12 (teacher actions authorise all progress).
Per crash: record state; check deploy and rollback refuse while a marker exists; simulate a reboot (start
the service) and check exposure; recover --apply; then deploy --apply (production recovery path); verify
the end state and that students (with password hashes) and progress are unchanged.
Nothing is deleted.
"""
import hashlib
import os
import pathlib
import re
import shutil
import sqlite3
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import p12lib as L  # noqa: E402

D = pathlib.Path(sys.argv[1]); STACK = sys.argv[2]; GROUPS = sys.argv[3:] or ["U"]
S = D / "stage"; DB = S / "private-card-accounts/accounts.db"
DEPDIR = D / "repo/docs/design/class-enrolment-01/deploy"
DEPLOY = DEPDIR / "deploy-class-enrolment-01.sh"; ROLLBACK = DEPDIR / "rollback-class-enrolment-01.sh"
RECOVER = DEPDIR / "recover-class-enrolment-01.sh"; RGUARD = DEPDIR / "rollback_guard.py"
APP11 = "0c2f97dd1db741b3eae7d6f3d3121eb89663b0a0ea42ce8bf9e9b0888f7acfb8"
CANDAPP = hashlib.sha256((D / "repo/docs/design/class-enrolment-01/candidate/app9457.glon").read_bytes()).hexdigest()
NEW = "20261216-srs9-pilot-12"; OLD = "20261215-srs9-pilot-11"
P11_WEB = S / "web.pre-class-enrolment-20261216T205540Z"
P11_APP = S / "app9457.glon.pre-class-enrolment-20261216T205540Z"
P11_DB = S / "backups/accounts-pre-class-enrolment-20261216T204842Z.db"
STUDENT, SPW = "synthreal1", "synthpass1"
BP = os.environ.get("STACK_BP", "59455")
# REC_UNIT="" runs the scripts with an empty DEPLOY_UNIT (no service control, no smoke tests, as in
# DeepSeek's rehearsal); this test then stops the service itself before each script, as an operator would.
UNIT = os.environ.get("REC_UNIT", "p12-shim.service"); NOUNIT = UNIT == ""
SHIM = D / "shim"; RUNS = D / "runs"; STAMP = time.strftime("%Y%m%dT%H%M%S")
DKILL = {"K0": ('cp -al "$S/web" "$NEWWEB"', "after"), "K1": ("fault_point after_marker_write", "after"),
         "K2": ("fault_point after_db_backup", "after"), "K3": ("fault_point after_app_swap", "after"),
         "K4": ("fault_point after_web_old_moved", "after"), "K5": ("fault_point after_web_swap", "after"),
         "K6": ('  systemctl --user start "$UNIT"', "after"), "K7": ("fault_point after_smoke", "after"),
         "K8": ('python3 -I - "$S" "$TS" "$MODE" <<\'PY\'', "before"), "K9": ("fault_point before_marker_remove", "after")}
RKILL = {"R1": 'fault_point("before_commit", "GLON_ROLLBACK_FAULT")', "R2": 'fault_point("after_commit", "GLON_ROLLBACK_FAULT")',
         "R3": 'fault_point("after_app_swap", "GLON_ROLLBACK_FAULT")', "R4": 'fault_point("after_web_old_moved", "GLON_ROLLBACK_FAULT")',
         "R5": 'fault_point("after_web_swap", "GLON_ROLLBACK_FAULT")'}
R = {"pass": 0, "fail": 0, "finding": 0}


def check(label, cond, detail=""):
    R["pass" if cond else "fail"] += 1
    print(("PASS: " if cond else "FAIL: ") + label + ("" if cond else " " + str(detail)[-700:]), flush=True)


def info(m):
    print("INFO", m, flush=True)


def finding(m):
    R["finding"] += 1
    print("FINDING:", m, flush=True)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def env():
    e = dict(os.environ); e.update({"DEPLOY_ROOT": str(S), "DEPLOY_UNIT": UNIT, "DEPLOY_PORT": BP,
                                    "STACK_BP": BP, "PATH": "%s:/usr/bin:/bin:/usr/local/bin" % SHIM})
    e.pop("DEPLOY_REHEARSAL_FIXTURES", None); e.pop("DEPLOY_TEST_FAULT", None); e.pop("GLON_ROLLBACK_FAULT", None)
    return e


def run(script, *args):
    if NOUNIT:
        stop()
    p = subprocess.run(["bash", str(script), *args], capture_output=True, text=True, env=env())
    return p.returncode, p.stdout + p.stderr


PATCH = False  # SMOKEFIX: test-only copy with `| grep -q PAT` -> `| grep -c PAT >/dev/null` (reads all input: no SIGPIPE)


def deploy_text():
    s = DEPLOY.read_text()
    if PATCH:
        s, n = re.subn(r"""\| grep -q ("[^"]*"|'[^']*')""", r"| grep -c \1 >/dev/null", s)
        assert n >= 7, n
    return s


def deploy(script=None):
    if script is None:
        script = DEPLOY
        if PATCH:
            script = DEPDIR / ".rec-smokefix.sh"; script.write_text(deploy_text())
    return run(script, str(D / "repo/docs/design/class-enrolment-01"), "--apply")


def sh(*args):
    p = subprocess.run(["bash", STACK] + list(args), capture_output=True, text=True, env=env())
    return p.returncode, p.stdout + p.stderr


def make_shim():
    SHIM.mkdir(exist_ok=True)
    (SHIM / "systemctl").write_text("""#!/bin/bash
# test stand-in: systemctl --user start|stop|is-active UNIT  ->  this stack
D=%s; STACK=%s
case "$2" in
  start) if [ -f "$D/shim.break" ]; then rel=$(cat "$D/shim.break"); t=$(date +%%s%%N); mv "$D/stage/web/$rel" "$D/runs/shim-broken-$t-$(basename "$rel")" && echo "shim: moved aside web/$rel" >> "$D/shim.log"; mv "$D/shim.break" "$D/runs/shim.break.used-$t"; fi
         STACK_BP=${STACK_BP:-%s} bash "$STACK" start "$D" >> "$D/shim.log" 2>&1 ;;
  stop) bash "$STACK" stop "$D" >> "$D/shim.log" 2>&1 || true ;;
  is-active) p=$(cat "$D/backend.pid" 2>/dev/null); if [ -n "$p" ] && [ -d /proc/$p ]; then echo active; else echo inactive; exit 3; fi ;;
  *) echo "shim: unsupported $*" >&2; exit 1 ;;
esac
""" % (D, STACK, BP))
    (SHIM / "systemctl").chmod(0o755)


def running():
    p = (D / "backend.pid").read_text().strip() if (D / "backend.pid").exists() else ""
    return bool(p) and pathlib.Path("/proc/" + p).exists()


def stop():
    if running() or (D / "edge.pid").exists():
        sh("stop", str(D))


def start():
    stop(); return sh("start", str(D))


def q(sql, *a):
    c = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    try:
        return c.execute(sql, a).fetchall()
    finally:
        c.close()


def cols(t):
    return [r[1] for r in q("PRAGMA table_info(%s)" % t)]


def snapshot():
    sc = [c for c in ("id", "username", "display_name", "status", "salt", "hash") if c in cols("students")]
    lc = [c for c in ("student_id", "lesson_id", "started", "completed", "last_slide", "version", "state_json") if c in cols("student_lessons")]
    return {"students": q("SELECT %s FROM students ORDER BY id" % ",".join(sc)),
            "lessons": sorted(q("SELECT %s FROM student_lessons" % ",".join(lc))), "lcols": lc}


def same_records(before, label):
    after = snapshot()
    check(label + ": students and password hashes unchanged", after["students"] == before["students"])
    lc = [c for c in before["lcols"] if c in after["lcols"]]
    a = sorted(tuple(r[after["lcols"].index(c)] for c in lc) for r in after["lessons"])
    b = sorted(tuple(r[before["lcols"].index(c)] for c in lc) for r in before["lessons"])
    check(label + ": progress rows unchanged (%d)" % len(b), a == b, (len(b), len(a)))


def triggers():
    return sorted(r[0] for r in q("SELECT name FROM sqlite_master WHERE type='trigger' AND name LIKE 'rollback_%'"))


def unrevoked(upto=None):
    """unrevoked sessions; with upto, only those created before the rollback (id <= upto)"""
    try:
        return q("SELECT COUNT(*) FROM sessions WHERE revoked_at IS NULL" + ("" if upto is None else " AND id<=%d" % upto))[0][0]
    except sqlite3.OperationalError:
        return -1


def web_build():
    v = S / "web/version.js"
    if not v.exists():
        return None
    m = re.search(r"2026\d{4}-srs9-pilot-\d+", v.read_text()); return m.group(0) if m else "?"


def app_kind():
    h = sha(S / "app9457.glon"); return "pilot-11" if h == APP11 else ("pilot-12" if h == CANDAPP else h[:12])


def markers():
    return [m for m in ("DEPLOY-INCOMPLETE.json", "ROLLBACK-INCOMPLETE.json") if (S / m).exists()]


def aside(p, tag):
    tag = re.sub(r"[^A-Za-z0-9._-]", "_", tag)
    if p.exists() or p.is_symlink():
        RUNS.mkdir(exist_ok=True); p.rename(RUNS / ("rec-%s-%s-%s" % (STAMP, tag, p.name)))


def to_p11(tag):
    stop()
    for m in markers():
        aside(S / m, tag)
    aside(S / "web", tag + "-web"); aside(DB, tag + "-db")
    subprocess.run(["cp", "-al", str(P11_WEB), str(S / "web")], check=True)
    shutil.copyfile(P11_APP, S / "app9457.glon"); shutil.copyfile(P11_DB, DB); DB.chmod(0o600)
    assert app_kind() == "pilot-11" and web_build() == OLD


def dkiller(point):
    s = deploy_text(); line, where = DKILL[point]
    assert s.count(line) == 1, point
    t = DEPDIR / (".rec-%s.sh" % point)
    t.write_text(s.replace(line, (line + "\nkill -9 $$") if where == "after" else ("kill -9 $$\n" + line)))
    return t


def rkiller(point):
    d = DEPDIR / (".rec-%s" % point); d.mkdir(exist_ok=True)
    shutil.copyfile(ROLLBACK, d / ROLLBACK.name)
    g = RGUARD.read_text()
    if point == "R6":
        s = (d / ROLLBACK.name).read_text(); a = "rc=$?\nset -e"
        assert s.count(a) == 1; (d / ROLLBACK.name).write_text(s.replace(a, a + "\n[ \"$rc\" = 0 ] && kill -9 $$"))
    else:
        a = RKILL[point]; assert g.count(a) == 1, point
        ind = re.search(r"\n([ \t]*)" + re.escape(a), g).group(1)
        g = g.replace(a, a + "\n" + ind + "os.kill(os.getpid(), 9)")
        if "import os" not in g:
            g = "import os\n" + g
    (d / RGUARD.name).write_text(g)
    return d / ROLLBACK.name


def exposure(label):
    """Simulated reboot: start the service in the interrupted state, check what it serves and exposes."""
    rc, out = start()
    if rc != 0:
        info("%s: service does not start in this state" % label); stop(); return
    st = L.Stack(D)
    try:
        v = st.raw("GET", "/version.js"); m = re.search(r"2026\d{4}-srs9-pilot-\d+", v[2].decode("utf-8", "replace"))
        c = st.student(STUDENT, SPW); lg = c.login()[0]; mand, mj = c.sync(course=L.ZH)
        zh = set()
        if "course_id" in cols("student_lessons"):
            zh = {r[0] for r in q("SELECT l.lesson_id FROM student_lessons l JOIN students s ON s.id=l.student_id "
                                  "WHERE s.username=? AND l.course_id=?", STUDENT, L.ZH)}
        leaked = sorted(set(L.lessons_of(mj)) & zh) if mand == 200 and isinstance(mj, dict) else []
        info("%s: reboot serves %s; sign-in %s; English-only student Mandarin read %s (Mandarin rows in DB %d)"
             % (label, m.group(0) if m else "status %s" % v[0], lg, mand, len(zh)))
        check(label + ": no unauthorised Mandarin progress after a reboot in this state", not leaked, leaked)
    except Exception as e:
        info("%s: service started but requests failed: %r" % (label, e))
    finally:
        stop()


def verify_p12(label, before):
    check(label + ": candidate app live", app_kind() == "pilot-12", app_kind())
    check(label + ": live web " + NEW, web_build() == NEW, web_build())
    check(label + ": no incomplete markers", not markers(), markers())
    check(label + ": no rollback guards", not triggers(), triggers())
    if not running():
        start()
    st = L.Stack(D)
    check(label + ": serves " + NEW, NEW in st.raw("GET", "/version.js")[2].decode())
    c = st.student(STUDENT, SPW); check(label + ": student signs in", c.login()[0] == 200)
    check(label + ": English progress readable", c.sync(course=L.EN)[0] == 200)
    check(label + ": Mandarin refused for the English-only student", c.sync(course=L.ZH)[0] == 403)
    dup = q("SELECT student_id FROM class_enrolments WHERE status='active' GROUP BY student_id HAVING COUNT(*)>1")
    check(label + ": one active primary enrolment per student", not dup, dup)
    for path in ("/student/tutorial.html", "/courses/mandarin/student/tutorial.html"):
        r = st.raw("GET", path); check(label + ": serves " + path, r[0] == 200 and NEW in r[2].decode("utf-8", "replace"), r[0])
    stop(); same_records(before, label)


def refuses_while_marked(label):
    rc, out = deploy()
    check(label + ": deploy refuses while a marker exists", rc != 0 and "marker" in out, out[-300:])
    t = (S / "LAST-PILOT11-ROLLBACK-TIMESTAMP")
    rc, out = run(ROLLBACK, t.read_text().strip() if t.exists() else "none", "--allow-active-nonenglish", "--allow-supplementary")
    check(label + ": rollback refuses while a marker exists", rc != 0, out[-300:])


def recover_then_deploy(label, before):
    rc, out = run(RECOVER, "--apply")
    info("%s: recover --apply rc=%d: %s" % (label, rc, " | ".join(l for l in out.splitlines() if l.strip())[-400:]))
    check(label + ": recover --apply succeeds", rc == 0, out)
    info("%s: after recovery app=%s web=%s markers=%s triggers=%s service=%s"
         % (label, app_kind(), web_build(), markers(), triggers(), "running" if running() else "stopped"))
    exposure(label + " after recovery")
    rc, out = deploy()
    check(label + ": deploy --apply after recovery", rc == 0 and "deployed " + NEW in out, out[-700:])
    verify_p12(label, before)


def deploy_scenario(mode, point):
    label = "%s-%s" % (mode, point); print("==== " + label, flush=True)
    if mode == "U":
        to_p11(label); start()
    else:
        assert app_kind() == "pilot-12" and web_build() == NEW and not markers(), "F needs live Pilot-12"
        start()
    before = snapshot(); p11ts = (S / "LAST-PILOT11-ROLLBACK-TIMESTAMP").read_text().strip() if (S / "LAST-PILOT11-ROLLBACK-TIMESTAMP").exists() else None
    rc, out = deploy(dkiller(point))
    check(label + ": deploy killed at " + point, rc != 0 and "deployed " + NEW not in out, (rc, out[-300:]))
    info("%s: interrupted app=%s web=%s markers=%s triggers=%s service=%s"
         % (label, app_kind(), web_build(), markers(), triggers(), "running" if running() else "stopped"))
    if markers():
        refuses_while_marked(label)
    exposure(label + " interrupted")
    if markers():
        recover_then_deploy(label, before)
    else:
        info("%s: no marker (crash before the marker); deploy again directly" % label)
        rc, out = deploy(); check(label + ": deploy --apply again", rc == 0 and "deployed " + NEW in out, out[-700:])
        verify_p12(label, before)
    if mode == "F":
        now = (S / "LAST-PILOT11-ROLLBACK-TIMESTAMP").read_text().strip() if (S / "LAST-PILOT11-ROLLBACK-TIMESTAMP").exists() else None
        check(label + ": forward recovery keeps the Pilot-11 rollback timestamp (F2)", now == p11ts, (p11ts, now))


def make_eligible():
    """Teacher actions only, as in p12_rollback2.py phase P: every progress row authorised."""
    start(); s = L.Stack(D)
    cls = {c["course_id"]: c["id"] for c in s.classes()["classes"] if c.get("status") == "active"}
    for u in [r[0] for r in q("SELECT DISTINCT s.username FROM student_lessons l JOIN students s ON s.id=l.student_id WHERE s.status<>'active'")]:
        a, b = s.manage(u, "enable")[0], s.enrol(u, "assign", cls[L.EN])[0]
        check("RB setup: reactivate and enrol %s" % u, a == 200 and b in (200, 201), (a, b))
    gc = subprocess.run(["python3", "-I", str(RGUARD), "check", str(DB), "--allow-active-nonenglish", "--allow-supplementary"], capture_output=True, text=True)
    check("RB setup: rollback eligible with acknowledgement flags", gc.returncode == 0, gc.stdout[-400:])
    stop()


def rollback_scenario(point):
    label = "RB-" + point; print("==== " + label, flush=True)
    assert app_kind() == "pilot-12" and not markers()
    start(); st = L.Stack(D); c = st.student(STUDENT, SPW)
    check(label + ": pre-rollback session", c.login()[0] == 200)
    before = snapshot(); ses = unrevoked(); ts = (S / "LAST-PILOT11-ROLLBACK-TIMESTAMP").read_text().strip()
    premax = q("SELECT COALESCE(MAX(id),0) FROM sessions")[0][0]
    rc, out = run(rkiller(point), ts, "--allow-active-nonenglish", "--allow-supplementary")
    check(label + ": rollback killed at " + point, rc != 0 and "STOP: rollback refused" not in out, (rc, out[-300:]))
    st_app, st_web, st_trig, st_ses = app_kind(), web_build(), triggers(), unrevoked()
    info("%s: interrupted app=%s web=%s markers=%s triggers=%s unrevoked_sessions=%d (before %d) service=%s"
         % (label, st_app, st_web, markers(), st_trig, st_ses, ses, "running" if running() else "stopped"))
    check(label + ": never Pilot-11 files with an unguarded database",
          not (st_app == "pilot-11" or st_web == OLD) or (len(st_trig) == 3 and st_ses == 0), (st_app, st_web, st_trig, st_ses))
    if markers():
        refuses_while_marked(label)
    exposure(label + " interrupted")
    rc, out = run(RECOVER, "--apply")
    info("%s: recover --apply rc=%d: %s" % (label, rc, " | ".join(l for l in out.splitlines() if l.strip())[-400:]))
    check(label + ": recover --apply succeeds", rc == 0, out)
    a, w, tr, us = app_kind(), web_build(), triggers(), unrevoked(premax)
    info("%s: after recovery app=%s web=%s triggers=%s unrevoked=%d markers=%s" % (label, a, w, tr, us, markers()))
    consistent = (a == "pilot-12" and w == NEW and not tr) or (a == "pilot-11" and w == OLD and len(tr) == 3 and us == 0)
    check(label + ": recovery leaves a consistent state (candidate intact, or guarded Pilot-11 with sessions revoked)", consistent, (a, w, tr, us))
    if a == "pilot-11":
        start(); c.s = L.Stack(D)  # edge port changes on restart; keep the same cookie
        sst, sj = c.session(); yst = c.sync()[0]
        info("%s: pre-rollback cookie under guarded Pilot-11: /api/session %s %s; /api/sync %s" % (label, sst, str(sj)[:120], yst))
        check(label + ": pre-rollback session rejected under guarded Pilot-11 (/api/sync not 200)", yst != 200, yst)
        stop()
    exposure(label + " after recovery")
    rc, out = deploy()
    check(label + ": forward deploy --apply after recovery", rc == 0 and "deployed " + NEW in out, out[-700:])
    verify_p12(label, before)


make_shim()
if not markers() and app_kind() != "pilot-11":
    info("start: app=%s web=%s" % (app_kind(), web_build()))
for g in GROUPS:
    if g == "U":
        for k in ("K0", "K1", "K2", "K3", "K4", "K5") + (() if NOUNIT else ("K6",)) + ("K7", "K8", "K9"):
            deploy_scenario("U", k)
    elif g == "F":
        for k in ("K3", "K4", "K7"):
            deploy_scenario("F", k)
    elif g == "SMOKE":
        # production-mode deploy with service control: does the deploy's own smoke test pass?
        print("==== SMOKE", flush=True)
        to_p11("SMOKE"); start(); before = snapshot()
        rc, out = deploy()
        check("SMOKE: production-mode deploy completes (smoke test passes)", rc == 0 and "deployed " + NEW in out, out[-400:])
        info("SMOKE: after deploy app=%s web=%s markers=%s service=%s" % (app_kind(), web_build(), markers(), "running" if running() else "stopped"))
        if rc != 0 and markers():
            rc2, out2 = run(RECOVER, "--apply")
            info("SMOKE: recover --apply rc=%d: %s" % (rc2, " | ".join(l for l in out2.splitlines() if l.strip())[-300:]))
            info("SMOKE: after recovery app=%s web=%s markers=%s triggers=%s service=%s" % (app_kind(), web_build(), markers(), triggers(), "running" if running() else "stopped"))
            check("SMOKE: recovery after the failed smoke test restores a consistent state", not markers() and (
                  (app_kind(), web_build()) in (("pilot-11", OLD), ("pilot-12", NEW))), (app_kind(), web_build(), markers()))
            same_records(before, "SMOKE")
    elif g == "F7":
        # b27f422: service-managed deploy, HTTP error detection end to end, interrupted smoke recovery,
        # service-managed rollback smoke output.
        print("==== F7-SMOKE (unmodified b27f422 script, service-managed)", flush=True)
        to_p11("F7-SMOKE"); start(); before = snapshot()
        rc, out = deploy()
        check("F7-SMOKE: production-mode service-managed deploy completes", rc == 0 and "deployed " + NEW in out, out[-500:])
        check("F7-SMOKE: service left running", running())
        verify_p12("F7-SMOKE", before)
        for rel, why in (("courses/mandarin/audio/manifest.json", "404 on the 241 KB manifest"),
                         ("student/tutorial/TESTED-BUILD.json", "404 on tutorial metadata")):
            lab = "F7-HTTP " + rel; print("==== " + lab, flush=True)
            to_p11(lab); start(); before = snapshot()
            (D / "shim.break").write_text(rel)
            rc, out = deploy()
            check(lab + ": deploy detects %s and stops" % why, rc != 0 and "smoke test failed" in out, out[-400:])
            check(lab + ": marker left, service stopped", markers() == ["DEPLOY-INCOMPLETE.json"] and not running(), (markers(), running()))
            recover_then_deploy(lab, before)
        for k in ("K6", "K7"):
            deploy_scenario("U", k)
        print("==== F7-RB (service-managed rollback smoke output)", flush=True)
        make_eligible(); start(); before = snapshot()
        ts = (S / "LAST-PILOT11-ROLLBACK-TIMESTAMP").read_text().strip()
        rc, out = run(ROLLBACK, ts, "--allow-active-nonenglish", "--allow-supplementary")
        info("F7-RB: " + " | ".join(l for l in out.splitlines() if "pilot-11" in l.lower() or "STOP" in l)[-400:])
        check("F7-RB: service-managed rollback completes", rc == 0, out[-400:])
        check("F7-RB: smoke reports backend serving pilot-11", "backend serving pilot-11" in out, out[-300:])
        check("F7-RB: smoke reports password endpoint 401", "pilot-11 password endpoint active" in out, out[-300:])
        check("F7-RB: guarded Pilot-11 running", app_kind() == "pilot-11" and web_build() == OLD and len(triggers()) == 3 and running())
        stop(); same_records(before, "F7-RB")
        rc, out = deploy()
        check("F7-RB: forward deploy after rollback", rc == 0 and "deployed " + NEW in out, out[-500:])
        verify_p12("F7-RB", before)
    elif g == "SMOKEFIX":
        PATCH = True; print("==== SMOKEFIX (test-only patched smoke pipelines)", flush=True)
        to_p11("SMOKEFIX"); start(); before = snapshot()
        rc, out = deploy()
        check("SMOKEFIX: production-mode deploy completes with the patched smoke test", rc == 0 and "deployed " + NEW in out, out[-500:])
        verify_p12("SMOKEFIX", before)
        deploy_scenario("U", "K6")
        PATCH = False
    elif g == "RB":
        make_eligible()
        for k in ("R1", "R2", "R3", "R4", "R5", "R6"):
            rollback_scenario(k)
stop()
for p in list(DEPDIR.glob(".rec-*")):
    aside(p, "script")
print("RESULT pass=%(pass)d fail=%(fail)d findings=%(finding)d" % R)
print("P12_RECOVER " + ("PASS" if R["fail"] == 0 else "FAIL"))
sys.exit(1 if R["fail"] else 0)
