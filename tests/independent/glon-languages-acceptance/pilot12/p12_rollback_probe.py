#!/usr/bin/env python3
"""Independent Pilot-12 rollback exposure and forward-recovery probe (Claude).

usage: p12_rollback_probe.py STACK_DIR STACK_SCRIPT

Starts from the END STATE left by p12_probe.py:
  synthreal1  English primary + ACTIVE Mandarin grant (authorised both)
  synthreal2  English primary; Mandarin rows written while transferred to Mandarin (authorisation since removed)
  synthreal3  enrolment ENDED; English rows remain (authorisation removed)
  synthreal4  English primary; Mandarin rows under a REVOKED grant
  p12zh1      Mandarin primary
Phase A: the candidate's rollback guards (refusals).
Phase B: the overridden rollback, then what Pilot-11 actually serves to students whose
         course authorisation was removed (read exposure), and whether writes are blocked.
Phase C: re-deploy Pilot-12; data intact; enforcement restored.
Phase D: contained recovery: disable affected accounts, roll back, verify no exposure,
         re-deploy, re-enable; data intact.
"""
import json
import pathlib
import re
import sqlite3
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import p12lib as L  # noqa: E402

D = pathlib.Path(sys.argv[1]); STACK = sys.argv[2]
DB = D / "stage/private-card-accounts/accounts.db"
R = {"pass": 0, "fail": 0, "finding": 0}
EN, ZH = L.EN, L.ZH
PW = {"synthreal1": "synthpass1", "synthreal2": "synthpass2", "synthreal3": "synthpass3-new",
      "synthreal4": "synthpass4", "synthreal5": "synthpass5-new", "p12zh1": "p12zh-pass-1"}


def check(label, cond, detail=""):
    R["pass" if cond else "fail"] += 1
    print(("PASS: " if cond else "FAIL: ") + label + ("" if cond else " " + str(detail)[:400]), flush=True)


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


def lessons_fp():
    return q("SELECT student_id, course_id, lesson_id, started, completed, last_slide, version, state_json FROM student_lessons ORDER BY 1,2,3")


def build():
    return re.search(r"2026\d{4}-srs9-pilot-\d+", L.Stack(D).raw("GET", "/version.js")[2].decode()).group(0)


def ts():
    return (D / "stage/LAST-DEPLOY-class-enrolment").read_text().strip()


# ------------------------------------------------------------------ Phase A
sh("stop", str(D))
fp0 = lessons_fp()
T1 = ts()
rc, out = sh("rollback", str(D), T1)
check("A1 rollback without flags refuses", rc != 0 and "STOP" in out, out)
rc, out = sh("rollback", str(D), T1, "--allow-active-nonenglish", "--allow-supplementary")
check("A2 rollback with both flags still refuses while revoked-grant progress exists", rc != 0 and "revoked supplementary" in out, out)
check("A3 refusals changed nothing (pilot-12 app/web, no triggers)", (D / "stage/web/courses/mandarin").is_dir()
      and not q("SELECT name FROM sqlite_master WHERE type='trigger'") and lessons_fp() == fp0)
print("INFO A2 preflight output:", out.strip().splitlines()[0][:300])

# operator 'resolves' the revoked-grant exposure the way the script suggests is acceptable: regrant synthreal4
sh("start", str(D)); s = L.Stack(D)
st, j = s.supp("grant", "synthreal4", ZH)
check("A4 operator regrants synthreal4 (clears the non-overridable condition)", st in (200, 201), (st, j))
sh("stop", str(D))

# ------------------------------------------------------------------ Phase B
rc, out = sh("rollback", str(D), T1, "--allow-active-nonenglish", "--allow-supplementary")
check("B1 overridden rollback proceeds", rc == 0 and "rollback guards installed" in out, out)
print("INFO B1:", " | ".join(l for l in out.splitlines() if "preflight" in l or "revoked" in l)[:400])
sh("start", str(D)); s = L.Stack(D)
check("B2 stage now serves pilot-11", build() == "20261215-srs9-pilot-11", build())
live_sessions = q("SELECT s.username, COUNT(*) FROM sessions x JOIN students s ON s.id=x.student_id WHERE x.revoked_at IS NULL GROUP BY 1")
print("INFO unrevoked sessions after rollback:", live_sessions)

# synthreal3: enrolment ended -> no course authorised in pilot-12
c3 = s.student("synthreal3", PW["synthreal3"])
st, _ = c3.login()
check("B3 ended-enrolment student can sign in to pilot-11", st == 200, st)
st, j = c3.sync()
n = len(L.lessons_of(j)) if st == 200 else 0
if st == 200 and n:
    finding("B3 EXPOSURE: after the overridden rollback, synthreal3 (enrolment ended, no authorised course) reads %d English "
            "progress rows via pilot-11 /api/sync; the guards only block writes" % n)
else:
    check("B3 ended-enrolment student cannot read English progress", True)
st, j = c3.save(EN, "after-rollback")
check("B4 ended-enrolment student cannot write (guard)", st >= 400, (st, j))

# synthreal2: Mandarin rows from a transfer that was undone
c2 = s.student("synthreal2", PW["synthreal2"]); c2.login()
st, j = c2.sync(ZH)
n = len(L.lessons_of(j)) if st == 200 else 0
if st == 200 and n:
    finding("B5 EXPOSURE: after the overridden rollback, synthreal2 (transferred back to English; Mandarin no longer "
            "authorised) reads %d Mandarin rows via pilot-11 /api/sync?course=%s" % (n, ZH))
else:
    check("B5 transferred-back student cannot read the de-authorised course", True)
check("B6 transferred-back student cannot write Mandarin (guard)", c2.save(ZH, "after-rollback")[0] >= 400)

# synthreal1 / synthreal4: active grant; p12zh1: Mandarin primary (sessions revoked; may sign in again)
c1 = s.student("synthreal1", PW["synthreal1"]); c1.login()
check("B7 authorised supplementary read still works under pilot-11", c1.sync(ZH)[0] == 200)
z = s.student("p12zh1", PW["p12zh1"]); st, _ = z.login()
st2, j2 = z.sync(EN)
print("INFO p12zh1 under pilot-11: login", st, "English read", st2, "rows", len(L.lessons_of(j2)) if st2 == 200 else 0)
check("B8 rollback preserved all progress rows", lessons_fp()[:len(fp0)] == fp0 or set(fp0) <= set(lessons_fp()))

# ------------------------------------------------------------------ Phase C
sh("stop", str(D))
rc, out = sh("deploy", str(D), "--apply")
check("C1 re-deploy pilot-12 after rollback", rc == 0 and "deployed 20261216-srs9-pilot-12" in out, out[-400:])
sh("start", str(D)); s = L.Stack(D)
check("C2 rollback guards dropped", not q("SELECT name FROM sqlite_master WHERE type='trigger'"))
c3 = s.student("synthreal3", PW["synthreal3"]); c3.login()
check("C3 enforcement restored: ended student 403", c3.sync()[0] == 403)
c2 = s.student("synthreal2", PW["synthreal2"]); c2.login()
check("C4 enforcement restored: de-authorised course 403", c2.sync(ZH)[0] == 403)
check("C5 no progress lost across rollback + re-deploy", set(fp0) <= set(lessons_fp()))

# ------------------------------------------------------------------ Phase D: contained recovery
# Affected = any student holding progress in a course they are not currently authorised for.
aff = [r[0] for r in q("""SELECT DISTINCT s.username FROM student_lessons l JOIN students s ON s.id=l.student_id
   WHERE s.status='active' AND NOT EXISTS (SELECT 1 FROM class_enrolments e JOIN classes c ON c.id=e.class_id
     WHERE e.student_id=l.student_id AND e.status='active' AND c.course_id=l.course_id)
   AND NOT EXISTS (SELECT 1 FROM supplementary_course_access a WHERE a.student_id=l.student_id AND a.status='active' AND a.course_id=l.course_id)""")]
print("INFO affected accounts:", aff)
check("D1 affected-account query finds synthreal2 and synthreal3", set(aff) >= {"synthreal2", "synthreal3"}, aff)
for u in aff:
    check("D2 disable %s before rollback" % u, s.manage(u, "disable")[0] == 200)
sh("stop", str(D))
T2 = ts()
rc, out = sh("rollback", str(D), T2, "--allow-active-nonenglish", "--allow-supplementary")
check("D3 contained rollback proceeds", rc == 0, out[-300:])
sh("start", str(D)); s = L.Stack(D)
for u in aff:
    st, j = s.student(u, PW[u]).login()
    check("D4 disabled %s cannot sign in to pilot-11 (no exposure)" % u, st in (401, 403), (st, j))
c1 = s.student("synthreal1", PW["synthreal1"])
check("D5 unaffected students keep studying under pilot-11", c1.login()[0] == 200 and c1.save(EN, "contained-1")[0] == 200)
sh("stop", str(D))
rc, out = sh("deploy", str(D), "--apply")
check("D6 re-deploy after contained rollback", rc == 0, out[-300:])
sh("start", str(D)); s = L.Stack(D)
for u in aff:
    check("D7 re-enable %s after re-deploy" % u, s.manage(u, "enable")[0] == 200)
check("D8 re-enabled transferred-back student sees English, Mandarin still 403",
      (lambda c: c.login()[0] == 200 and c.sync(EN)[0] == 200 and c.sync(ZH)[0] == 403)(s.student("synthreal2", PW["synthreal2"])))
check("D9 no progress lost through the contained cycle", set(fp0) <= set(lessons_fp()))
print("RESULT pass=%(pass)d fail=%(fail)d findings=%(finding)d" % R)
print("P12_ROLLBACK_PROBE " + ("PASS" if R["fail"] == 0 else "FAIL"))
sys.exit(1 if R["fail"] else 0)
