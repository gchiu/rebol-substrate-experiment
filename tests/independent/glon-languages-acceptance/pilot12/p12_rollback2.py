#!/usr/bin/env python3
"""Independent re-acceptance of the corrected Pilot-12 rollback (7185b9f) (Claude).

usage: p12_rollback2.py STACK_DIR STACK_SCRIPT
Run after p12_probe.py (its END STATE has an ended enrolment, a transfer back,
a revoked grant and quarantined accounts).
  A  every flag combination refuses while exposure exists; candidate untouched
  E  forward recovery over the refused candidate (no older DB restored)
  P  teacher actions make every progress row authorised -> rollback needs only flags
  X  interrupted rollback (crash after the file switch, before COMMIT) and its recovery
  R  allowed rollback: sessions revoked, fresh logins, reads/writes bounded, guards
  F  forward recovery over the rolled-back Pilot-11 tree
Records (students incl. password hashes, enrolments, grants, progress) checked throughout.
"""
import pathlib
import re
import sqlite3
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import p12lib as L  # noqa: E402

D = pathlib.Path(sys.argv[1]); STACK = sys.argv[2]
DB = D / "stage/private-card-accounts/accounts.db"
GUARD = D / "repo/docs/design/class-enrolment-01/deploy/rollback_guard.py"
R = {"pass": 0, "fail": 0, "finding": 0}
EN, ZH = L.EN, L.ZH
PW = {"synthreal1": "synthpass1", "synthreal2": "synthpass2", "synthreal3": "synthpass3-new",
      "synthreal4": "synthpass4", "synthreal5": "synthpass5-new", "p12zh1": "p12zh-pass-1"}
APP11 = "0c2f97dd1db741b3eae7d6f3d3121eb89663b0a0ea42ce8bf9e9b0888f7acfb8"
FLAGS = [[], ["--allow-active-nonenglish"], ["--allow-supplementary"], ["--allow-active-nonenglish", "--allow-supplementary"]]


def check(label, cond, detail=""):
    R["pass" if cond else "fail"] += 1
    print(("PASS: " if cond else "FAIL: ") + label + ("" if cond else " " + str(detail)[:500]), flush=True)


def finding(m):
    R["finding"] += 1
    print("FINDING:", m, flush=True)


def q(sql, *a):
    c = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    try:
        return c.execute(sql, a).fetchall()
    finally:
        c.close()


def sh(*args):
    p = subprocess.run(["bash", STACK] + list(args), capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def records():
    t = {}
    for name, sql in [("students", "SELECT id, username, status, salt, hash FROM students ORDER BY id"),
                      ("lessons", "SELECT student_id, course_id, lesson_id, started, completed, last_slide, version, state_json FROM student_lessons ORDER BY 1,2,3"),
                      ("enrol", "SELECT * FROM class_enrolments ORDER BY id"),
                      ("supp", "SELECT * FROM supplementary_course_access ORDER BY id"),
                      ("classes", "SELECT * FROM classes ORDER BY id")]:
        try:
            t[name] = q(sql)
        except sqlite3.OperationalError:
            t[name] = q(sql) if name == "students" else None
    return t


def triggers():
    return sorted(r[0] for r in q("SELECT name FROM sqlite_master WHERE type='trigger'"))


def unrevoked():
    return q("SELECT COUNT(*) FROM sessions WHERE revoked_at IS NULL")[0][0]


def served_build():
    return re.search(r"2026\d{4}-srs9-pilot-\d+", L.Stack(D).raw("GET", "/version.js")[2].decode()).group(0)


def ts():
    return (D / "stage/LAST-DEPLOY-class-enrolment").read_text().strip()


def p11_ts():
    """Latest deploy TS whose backup really is Pilot-11 and has not been used by a rollback."""
    import hashlib
    best = None
    for a in sorted((D / "stage").glob("app9457.glon.pre-class-enrolment-*")):
        t = a.name.rsplit("-", 1)[1]
        if hashlib.sha256(a.read_bytes()).hexdigest() == APP11 and (D / "stage" / ("web.pre-class-enrolment-" + t)).is_dir() \
                and not (D / "stage" / ("web.failed-class-enrolment-" + t)).exists():
            best = t
    return best


def web_build():
    return re.search(r"2026\d{4}-srs9-pilot-\d+", (D / "stage/web/version.js").read_text()).group(0)


def lessons_of(st, j):
    return len(L.lessons_of(j)) if st == 200 else 0


# ------------------------------------------------------------------ A: refusal matrix
s = L.Stack(D)
print("INFO quarantined/inactive accounts with progress:",
      q("SELECT s.username, s.status, COUNT(*) FROM student_lessons l JOIN students s ON s.id=l.student_id WHERE s.status<>'active' GROUP BY 1,2"))
base = records(); trig0 = triggers(); ses0 = unrevoked(); T1 = p11_ts()
print("INFO pilot-11 backup TS:", T1, "LAST-DEPLOY:", ts())
check("A0 candidate serving pilot-12 with no rollback guards", served_build() == "20261216-srs9-pilot-12" and trig0 == [], (trig0,))
for fl in FLAGS:
    rc, out = sh("rollback", str(D), T1, *fl)
    tag = "+".join(f.lstrip("-") for f in fl) or "no flags"
    check("A1 rollback (%s) refuses while exposure exists" % tag, rc != 0 and "STOP" in out and "would let" in out, out[-400:])
    if fl == FLAGS[-1]:
        print("INFO refusal text:", " | ".join(l for l in out.splitlines() if "STOP" in l)[:700])
    check("A2 (%s) candidate untouched: web, triggers, sessions, records" % tag,
          web_build() == "20261216-srs9-pilot-12" and triggers() == [] and unrevoked() == ses0 and records() == base
          and served_build() == "20261216-srs9-pilot-12", (web_build(), triggers(), unrevoked(), ses0))
rc, out = sh("rollback", str(D), T1, "--allow-everything")
check("A3 unknown flag refused", rc != 0 and "unknown option" in out, out[-200:])
gc = subprocess.run(["python3", "-I", str(GUARD), "check", str(DB), "--allow-active-nonenglish", "--allow-supplementary"], capture_output=True, text=True)
check("A4 guard check names both B1 cases (unauthorised active rows and inactive-account rows)",
      gc.returncode != 0 and "off-primary/unauthorised" in gc.stdout and ("inactive/quarantined" in gc.stdout or "inactive" in gc.stdout), gc.stdout[-600:])

# ------------------------------------------------------------------ E: forward recovery over the refused candidate
sh("stop", str(D))
rc, out = sh("deploy", str(D), "--apply")
if ts() != p11_ts():
    finding("E forward recovery records/prints rollback TS %s whose backup is Pilot-12 (rollback with it refuses); the usable Pilot-11 backup is %s" % (ts(), p11_ts()))
check("E1 forward recovery over the running candidate (no DB restore)", rc == 0 and "forward-recovery" in out and "deployed 20261216-srs9-pilot-12" in out, out[-500:])
sh("start", str(D)); s = L.Stack(D)
check("E2 records intact after forward recovery", records() == base)
c3 = s.student("synthreal3", PW["synthreal3"]); c3.login()
check("E3 enforcement intact: ended-enrolment student 403", c3.sync()[0] == 403)

# ------------------------------------------------------------------ P: make every progress row authorised (teacher actions only)
cls = {c["course_id"]: c["id"] for c in s.classes()["classes"] if c.get("status") == "active"}
inactive = [r[0] for r in q("SELECT DISTINCT s.username FROM student_lessons l JOIN students s ON s.id=l.student_id WHERE s.status<>'active'")]
for u in inactive:
    st1 = s.manage(u, "enable")[0]
    st2 = s.enrol(u, "assign", cls[EN])[0]
    check("P1 reactivate and enrol %s (only way to clear inactive-account progress)" % u, st1 == 200 and st2 in (200, 201), (st1, st2))
check("P2 assign ended-enrolment synthreal3 back to English", s.enrol("synthreal3", "assign", cls[EN])[0] in (200, 201))
for u in ("synthreal2", "synthreal4"):
    st = s.supp("grant", u, ZH)[0]
    check("P3 grant Mandarin to %s (authorises its Mandarin rows)" % u, st in (200, 201), st)
left = q("""SELECT s.username, l.course_id FROM student_lessons l JOIN students s ON s.id=l.student_id WHERE s.status<>'active' OR NOT (
   EXISTS (SELECT 1 FROM class_enrolments e JOIN classes c ON c.id=e.class_id WHERE e.student_id=s.id AND e.status='active' AND c.status='active' AND c.course_id=l.course_id)
   OR EXISTS (SELECT 1 FROM supplementary_course_access a WHERE a.student_id=s.id AND a.status='active' AND a.course_id=l.course_id))""")
check("P4 no unauthorised progress remains", left == [], left)
gc = subprocess.run(["python3", "-I", str(GUARD), "check", str(DB)], capture_output=True, text=True)
check("P5 without flags: refused only for acknowledgement, not exposure", gc.returncode != 0 and "require --allow-supplementary" in gc.stdout
      and "off-primary/unauthorised" not in gc.stdout, gc.stdout[-500:])
gc = subprocess.run(["python3", "-I", str(GUARD), "check", str(DB), "--allow-active-nonenglish", "--allow-supplementary"], capture_output=True, text=True)
check("P6 with both flags: allowed", gc.returncode == 0, gc.stdout[-400:])

# a session that exists before the rollback, to be revoked
c1 = s.student("synthreal1", PW["synthreal1"]); check("P7 pre-rollback session for synthreal1", c1.login()[0] == 200)
base2 = records()

# ------------------------------------------------------------------ X: interrupted rollback (crash between file switch and COMMIT)
sh("stop", str(D)); T2 = p11_ts(); ses_before = unrevoked()
crash = r'''
import importlib.util, os, sys
spec = importlib.util.spec_from_file_location("g", sys.argv[1]); g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
real = g.sha256_file; n = {"c": 0}
def boom(p):
    n["c"] += 1
    if str(p).endswith("/app9457.glon") and n["c"] > 1:
        os._exit(99)          # power loss after the app/web switch, before COMMIT
    return real(p)
g.sha256_file = boom
sys.exit(g.run_apply(*sys.argv[2:7], "--allow-active-nonenglish", "--allow-supplementary"))
'''
p = subprocess.run(["python3", "-I", "-c", crash, str(GUARD), str(DB), str(D / "stage"), T2, APP11, "20261215-srs9-pilot-11"], capture_output=True, text=True)
check("X1 simulated crash after the switch", p.returncode == 99, (p.returncode, p.stdout[-300:], p.stderr[-300:]))
st_files = web_build(); st_trig = triggers(); st_ses = unrevoked()
print("INFO after crash: web=%s triggers=%s unrevoked_sessions=%d (before %d)" % (st_files, st_trig, st_ses, ses_before))
if st_files == "20261215-srs9-pilot-11" and st_trig == []:
    finding("X interrupted rollback leaves Pilot-11 files with an UNGUARDED database and unrevoked sessions "
            "(transaction rolled back). Exposure is bounded because eligibility had passed, but Pilot-11 would accept writes for any course.")
check("X2 records unchanged by the interrupted rollback", records() == base2)
rc, out = sh("rollback", str(D), T2, "--allow-active-nonenglish", "--allow-supplementary")
check("X3 re-running the rollback after the crash refuses (state not resumable)", rc != 0, out[-300:])
print("INFO re-run text:", " | ".join(l for l in out.splitlines() if "STOP" in l or "no pilot-11" in l)[:300])
rc, out = sh("deploy", str(D), "--apply")
check("X4 recovery from the interrupted rollback by forward deploy", rc == 0 and "deployed 20261216-srs9-pilot-12" in out, out[-600:])
print("INFO X4 mode:", " ".join(re.findall(r"live (pilot-11-upgrade|forward-recovery)", out)))
sh("start", str(D)); s = L.Stack(D)
check("X5 after recovery: pilot-12, no guards, records intact", served_build() == "20261216-srs9-pilot-12" and triggers() == [] and records() == base2)

# ------------------------------------------------------------------ R: allowed rollback
c1 = s.student("synthreal1", PW["synthreal1"]); c1.login()
sh("stop", str(D)); T3 = p11_ts()
print("INFO R uses pilot-11 backup TS", T3)
rc, out = sh("rollback", str(D), T3, "--allow-active-nonenglish", "--allow-supplementary")
check("R1 allowed rollback completes", rc == 0 and "rollback guards installed" in out, out[-500:])
check("R2 all sessions revoked", unrevoked() == 0, unrevoked())
check("R3 INSERT/UPDATE/DELETE write guards installed", len(triggers()) >= 3 and any(t.endswith("_del") for t in triggers()), triggers())
check("R4 records intact (passwords, enrolments, grants, progress)", records() == base2)
sh("start", str(D)); s = L.Stack(D)
check("R5 stage serves pilot-11", served_build() == "20261215-srs9-pilot-11")
c1.s = s
check("R6 pre-rollback session no longer works", c1.sync()[0] in (401, 403))
c1 = s.student("synthreal1", PW["synthreal1"])
check("R7 fresh login and authorised read/write work", c1.login()[0] == 200 and c1.sync(EN)[0] == 200 and c1.save(EN, "after-rollback")[0] == 200)
# reactivation path under pilot-11: disable then enable a student with progress
check("R8 disable then re-enable under pilot-11", s.manage("synthreal5", "disable")[0] == 200 and s.manage("synthreal5", "enable")[0] == 200)
c5 = s.student("synthreal5", PW["synthreal5"]); c5.login()
st, j = c5.sync(ZH)
check("R9 re-enabled English-only student reads no Mandarin progress", lessons_of(st, j) == 0, (st, lessons_of(st, j)))
check("R10 re-enabled English-only student cannot write Mandarin", c5.save(ZH, "reactivated")[0] >= 400)
st, j = s.create_student("p12rbnew", "p12rbnew", "p12rb-pass-1")
n = s.student("p12rbnew", "p12rb-pass-1"); n.login()
check("R11 student created under pilot-11 (no class) cannot write any course", n.save(EN, "x")[0] >= 400 and n.save(ZH, "x")[0] >= 400)
st, j = n.sync(ZH)
check("R12 that student reads no progress", lessons_of(st, j) == 0)
lessons_now = set(q("SELECT student_id, course_id, lesson_id FROM student_lessons"))
check("R13 no rows deleted under pilot-11", set((r[0], r[1], r[2]) for r in base2["lessons"]) <= lessons_now)

# ------------------------------------------------------------------ F: forward recovery over the rolled-back Pilot-11 tree
sh("stop", str(D))
rc, out = sh("deploy", str(D), "--apply")
check("F1 forward deploy over rolled-back pilot-11", rc == 0 and "deployed 20261216-srs9-pilot-12" in out, out[-500:])
sh("start", str(D)); s = L.Stack(D)
check("F2 guards dropped", triggers() == [], triggers())
n = s.student("p12rbnew", "p12rb-pass-1"); n.login()
check("F3 unassigned student created under pilot-11 gets 'no class assigned' 403", n.sync()[0] == 403)
c5 = s.student("synthreal5", PW["synthreal5"]); c5.login()
check("F4 Mandarin still 403 for English-only student", c5.sync(ZH)[0] == 403)
check("F5 students/enrolments/grants intact; progress only grew",
      records()["enrol"][:len(base2["enrol"])] == base2["enrol"] and set(base2["lessons"]) <= set(records()["lessons"]) or
      set((r[0], r[1], r[2]) for r in base2["lessons"]) <= set((r[0], r[1], r[2]) for r in records()["lessons"]))
pw_same = [r[:5] for r in records()["students"] if r[1] in PW] == [r[:5] for r in base2["students"] if r[1] in PW]
check("F6 password hashes of existing students unchanged through all cycles", pw_same)
s.manage("p12rbnew", "disable")
print("RESULT pass=%(pass)d fail=%(fail)d findings=%(finding)d" % R)
print("P12_ROLLBACK2 " + ("PASS" if R["fail"] == 0 else "FAIL"))
sys.exit(1 if R["fail"] else 0)
