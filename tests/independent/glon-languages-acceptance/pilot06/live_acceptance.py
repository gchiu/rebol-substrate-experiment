#!/usr/bin/env python3
"""Independent post-deployment acceptance of the classroom (GL-LANGUAGES-PILOT06-FINAL-ACCEPTANCE).

usage: live_acceptance.py WORK [--lesson ID] [--reviews N]

Uses ONE disposable student created through the teacher API and leaves it
quarantined with every session revoked. Genuine accounts are only read (list
and progress snapshots before and after, which must be identical).

Environment (see ../README.md): GLA_HOST, GLA_PORT, GLA_SITE_USER/GLA_SITE_PASS
(any value when the student site has no shared login), GLA_TEACHER_USER/
GLA_TEACHER_PASS, GLA_VERIFY_TLS=1 for a public certificate. Credentials are
never printed; the disposable password is kept only in WORK/disposable.json
(mode 0600).

Checks:
  A  account creation: valid 201, duplicate 409, invalid username 400, login
  B  desktop browser: complete a lesson, grade reviews (ledger), "Synced." never
     shown with pending changes, pending drains
  C  server rows = ledger: events, unique ids, Again count, lesson completed
  D  fresh phone browser restores items, history and lessons; further grading
     syncs and the server total = ledger total
  E  teacher progress and the dashboard's active / archived / all filter
  F  account management: edit, password reset, disable (login refused and
     sessions revoked), enable
  G  manage-route safety on the disposable account only: username quoting and
     cross-site requests
  H  final quarantine, sessions revoked, genuine accounts unchanged
"""
import argparse
import hashlib
import json
import os
import random
import secrets
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import gl  # noqa: E402
import browser as B  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("work")
ap.add_argument("--lesson", default="")
ap.add_argument("--reviews", type=int, default=15)
a = ap.parse_args()
os.makedirs(a.work, exist_ok=True)
log = B.logger(os.path.join(a.work, "live.log"))
results, failures = [], []


def check(name, ok, **detail):
    results.append({"check": name, "ok": bool(ok), **detail})
    if not ok:
        failures.append(name)
    log("PASS" if ok else "FAIL", name, json.dumps(detail, ensure_ascii=False)[:300])


def teacher(method, path, body=None, headers=None):
    h = dict(gl.FORM) if body is not None else {}
    h.update(headers or {})
    return gl.req(method, path, body, h, auth=gl.TEACHER)


def students():
    st, b, _, _ = teacher("GET", "/api/teacher/students")
    d = gl.js(b) or {}
    return st, d.get("students", d if isinstance(d, list) else [])


def progress():
    st, b, _, _ = teacher("GET", "/api/teacher/progress")
    return st, (gl.js(b) or {}).get("students", [])


def manage(user, action, extra=None, query=None, headers=None):
    q = urllib.parse.urlencode({"username": user, "action": action, **(query or {})})
    st, b, _, _ = teacher("POST", "/api/teacher/manage?" + q, urllib.parse.urlencode(extra or {}), headers)
    return st, b


def genuine_snapshot(exclude):
    _, lst = students()
    _, prog = progress()
    act = sorted((s["username"], s.get("status"), s.get("display_name")) for s in lst if s.get("status") == "active" and s["username"] != exclude)
    pr = sorted(json.dumps(p, sort_keys=True) for p in prog if p.get("username") != exclude)
    return {"active": act, "progress_sha": hashlib.sha256("\n".join(pr).encode()).hexdigest(), "total": len(lst)}


# ---------------------------------------------------------------- A
st, lst = students()
check("A teacher list reachable", st == 200, status=st, accounts=len(lst))
user = "p06x" + secrets.token_hex(3)
pw = "Ga-" + secrets.token_urlsafe(12)
before = genuine_snapshot(user)
check("A genuine active accounts present", len(before["active"]) >= 1, active=len(before["active"]))
st, b = gl.create_student(user, pw, "Pilot06 acceptance")
cred = os.path.join(a.work, "disposable.json")
with open(os.open(cred, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
    json.dump({user: pw}, f)
check("A disposable account created", st == 201, status=st, user=user)
if st != 201:
    sys.exit(2)
st, _ = gl.create_student(user, "Ga-" + secrets.token_urlsafe(12))
check("A duplicate username refused", st == 409, status=st)
st, _ = gl.create_student("p06 bad/..", "Ga-" + secrets.token_urlsafe(12))
check("A invalid username refused", st == 400, status=st)
api = gl.Student(user, pw)
st, _, _ = api.login()
check("A disposable login", st == 200 and api.csrf, status=st)

# ---------------------------------------------------------------- B
cur = json.loads(gl.req("GET", "/student/curriculum.json")[1])
lesson = a.lesson or cur["units"][0]["lessons"][0]["id"]
rnd = random.Random(606)
led = B.Ledger(os.path.join(a.work, "ledger.jsonl"), user, "desktop")
with B.sync_playwright() as p:
    br, ctx = B.context(p, "desktop")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    B.sign_in(pg, user, pw)
    ok = B.complete_lesson(pg, lesson, led, log=log)
    check("B lesson completed in browser", ok, lesson=lesson)
    n, grades = B.review(pg, a.reviews, rnd, led, log=log)
    check("B review cards graded", n >= min(a.reviews, 10), graded=n, grades=grades)
    waited = B.wait_synced(pg)
    sa = B.local_state(pg)
    pg.wait_for_timeout(1500)
    sa = B.local_state(pg)
    check("B pending changes drain", waited is not None and sa["pending"] == 0, seconds=waited, status=sa["status"])
    pr = sa["probe"] or {}
    check("B 'Synced.' never shown with pending changes", pr.get("samples", 0) > 100 and pr.get("violations") == 0,
          samples=pr.get("samples"), violations=pr.get("violations"))
    check("B status reads Synced.", sa["status"].strip().startswith("Synced"), status=sa["status"])
    check("B no page errors", not errs, errors=errs[:3])
    br.close()

    # ------------------------------------------------------------ C
    ledger = [json.loads(x) for x in open(os.path.join(a.work, "ledger.jsonl"))]
    lg = [x for x in ledger if x["kind"] == "grade"]
    st, rows = api.sync()
    sv = gl.server_summary(rows)
    check("C server events = ledger grades", st == 200 and sv["events"] == len(lg), server=sv["events"], ledger=len(lg))
    check("C no duplicate or missing event ids", sv["unique_ids"] == sv["events"] and sv["null_ids"] == 0,
          unique=sv["unique_ids"], null=sv["null_ids"])
    check("C Again count matches", sv["again"] == sum(1 for x in lg if x["rating"] == 0), server=sv["again"])
    check("C lesson completion stored", lesson in sv["completed"], completed=sv["completed"])
    check("C stored rows within limits", sv["max_row_bytes"] < 16384, max_row_bytes=sv["max_row_bytes"], rows=sv["rows"])

    # ------------------------------------------------------------ D
    led2 = B.Ledger(os.path.join(a.work, "ledger.jsonl"), user, "phone")
    br, ctx = B.context(p, "phone")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    B.sign_in(pg, user, pw)
    pg.wait_for_timeout(3000)
    sb = B.local_state(pg)
    check("D fresh browser restores item states", sv["items"] and sb["items"] == sv["items"], local=len(sb["items"]), server=len(sv["items"]))
    check("D fresh browser restores history", sv["events"] > 0 and sorted(i for i in sb["ids"] if i) == sorted(i for i in sv["ids"] if i),
          local=len(sb["ids"]), server=sv["events"])
    lp = sb["lessons"].get(lesson) or {}
    check("D fresh browser restores lesson completion", bool(lp.get("completed") or lp.get("done") or lp.get("complete")), lesson=lp)
    n2, g2 = B.review(pg, 5, rnd, led2, log=log)
    B.wait_synced(pg)
    pg.wait_for_timeout(1500)
    sc = B.local_state(pg)
    check("D grading after restore syncs", n2 >= 1 and sc["pending"] == 0, graded=n2, status=sc["status"])
    check("D no page errors", not errs, errors=errs[:3])
    br.close()
    ledger = [json.loads(x) for x in open(os.path.join(a.work, "ledger.jsonl"))]
    lg = [x for x in ledger if x["kind"] == "grade"]
    st, rows = api.sync()
    sv = gl.server_summary(rows)
    check("D server total = ledger total, no duplicates", sv["events"] == len(lg) and sv["unique_ids"] == sv["events"],
          server=sv["events"], ledger=len(lg))

    # ------------------------------------------------------------ E
    st, prog = progress()
    me = [x for x in prog if x.get("username") == user]
    check("E teacher progress lists the disposable student", st == 200 and len(me) == 1,
          entry={k: v for k, v in (me[0] if me else {}).items() if k != "display_name"})
    _, lst = students()
    cnt = {"active": sum(1 for s in lst if s.get("status") == "active"), "all": len(lst)}
    cnt["inactive"] = cnt["all"] - cnt["active"]
    tb = p.chromium.launch()
    tc = tb.new_context(http_credentials={"username": gl.TEACH[0], "password": gl.TEACH[1]},
                        ignore_https_errors=os.environ.get("GLA_VERIFY_TLS") != "1")
    tp = tc.new_page()
    tp.goto(gl.BASE + "/classroom/progress.html", wait_until="networkidle")
    tp.wait_for_timeout(2000)
    shown = {}
    for v in ("active", "inactive", "all"):
        tp.select_option("#manage-filter", v)
        tp.wait_for_timeout(500)
        shown[v] = tp.locator("#manage-status").inner_text()
    ok = all(f"Showing {cnt[v]} of {cnt['all']}" in shown[v] for v in shown)
    check("E dashboard filter counts match the API", ok, shown=shown, api=cnt)
    head = tp.locator("#status").inner_text()
    check("E dashboard progress loads", "active students" in head, status=head)
    tb.close()

# ---------------------------------------------------------------- F
st, _ = manage(user, "edit", query={"new_username": user, "display_name": "Pilot06 acceptance edited"})
_, lst = students()
d = [s for s in lst if s["username"] == user]
check("F edit display name", st == 200 and d and d[0].get("display_name") == "Pilot06 acceptance edited", status=st)
pw2 = "Ga-" + secrets.token_urlsafe(12)
h = gl.js(teacher("POST", "/api/teacher/hash", urllib.parse.urlencode({"password": pw2}))[1])
st, _ = manage(user, "reset", {"salt": h["salt"], "hash": h["hash"]})
with open(cred, "w") as f:
    json.dump({user: pw2}, f)
old = gl.Student(user, pw).login()[0]
new_s = gl.Student(user, pw2)
new = new_s.login()[0]
check("F password reset: new password works, old refused", st == 200 and new == 200 and old == 401, reset=st, new=new, old=old)
check("F reset revokes existing sessions", api.sync()[0] == 401)
st, _ = manage(user, "disable")
check("F disable refuses login and revokes sessions", st == 200 and gl.Student(user, pw2).login()[0] == 401 and new_s.sync()[0] == 401, status=st)
_, lst = students()
check("F disabled account listed as quarantined", [s.get("status") for s in lst if s["username"] == user] == ["quarantined"])
st, _ = manage(user, "enable")
again = gl.Student(user, pw2)
check("F enable restores login", st == 200 and again.login()[0] == 200, status=st)

# ---------------------------------------------------------------- G (disposable account only)
# 1. Quoting: a username that would also match the disposable account if it were spliced into SQL.
st, b = manage("p06-nobody' OR username='" + user, "disable")
_, lst = students()
spliced = [s.get("status") for s in lst if s["username"] == user] == ["quarantined"]
check("G manage username is not spliced into SQL", st == 404 and not spliced, status=st, disposable_quarantined=spliced)
if spliced:
    manage(user, "enable")
# 2. Cross-site request carrying the teacher's Basic login (what a browser sends from another site's form).
xs = {"Origin": "https://attacker.example", "Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate", "Referer": "https://attacker.example/"}
st, _ = manage(user, "edit", query={"new_username": user, "display_name": "cross-site"}, headers=xs)
_, lst = students()
changed = [s.get("display_name") for s in lst if s["username"] == user] == ["cross-site"]
check("G cross-site manage request refused", st in (401, 403) and not changed, status=st, applied=changed)

# ---------------------------------------------------------------- H
st, _ = manage(user, "disable")
_, lst = students()
final = [s.get("status") for s in lst if s["username"] == user]
check("H disposable account quarantined", st == 200 and final == ["quarantined"], status=st, final=final)
check("H disposable login refused", gl.Student(user, pw2).login()[0] == 401)
check("H disposable sessions revoked", again.sync()[0] == 401)
after = genuine_snapshot(user)
check("H genuine accounts unchanged", after["active"] == before["active"] and after["progress_sha"] == before["progress_sha"],
      active=len(after["active"]), progress_sha_equal=after["progress_sha"] == before["progress_sha"])

out = os.path.join(a.work, "live-acceptance.json")
json.dump({"user": user, "lesson": lesson, "results": results, "failures": failures,
           "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, open(out, "w"), ensure_ascii=False, indent=1)
log(f"{len(results) - len(failures)}/{len(results)} passed; {out}")
sys.exit(1 if failures else 0)
