#!/usr/bin/env python3
"""Pilot-08: account isolation of the student app's local profiles (cloud.js).

usage: isolation_probe.py WORK      (GLA_* environment as for the suite;
                                     teacher login needed)

Drives the real student page in Chromium with five disposable accounts
(A-E, created through same-origin teacher POSTs, quarantined at the end) and
compares what the browser did with what the server stored:

  T1 shared browser: A completes a lesson, signs out; B signs in on the same
     browser: B's server rows and visible profile hold nothing of A's; A signs
     in again and has its lesson.
  T2 unsynchronised progress: A's lesson saves are blocked, A completes a
     lesson and signs out with changes pending; B signs in (saves unblocked):
     none of A's pending lesson reaches B; A's queue survives; A signs in
     again and the lesson reaches A.
  T3 two tabs: tab 1 signed in as A; in tab 2 A signs out and B signs in;
     tab 1 (still showing A) then completes a lesson: nothing reaches B.
  T4 progress made while signed out, then first sign-in as C: recorded
     (by design pilot-08 gives C a fresh profile; the signed-out profile
     must remain on the device).
  T5 a returning pilot-06 student: the browser already binds D to the
     profile D studied in: D keeps it and its progress reaches D.
  T6 poisoned binding (the pre-pilot-08 bug's state): D and E bound to the
     same profile; E signs in: E gets a fresh profile and none of D's
     progress reaches E.
"""
import json
import os
import secrets
import sys
import time
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import gl  # noqa: E402
import browser as B  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

W = sys.argv[1]
os.makedirs(W, exist_ok=True)
OWN = "https://" + gl.HOST + ("" if gl.PORT == 443 else ":%d" % gl.PORT)
SAME = {"Origin": OWN, "Sec-Fetch-Site": "same-origin", "Content-Type": "application/x-www-form-urlencoded"}
L1, L2, L3 = "fsi-01-day-01", "fsi-01-day-02", "fsi-01-day-03"
results = []


def check(name, ok, **d):
    results.append({"check": name, "ok": bool(ok), **d})
    print(("PASS " if ok else "FAIL ") + name + " " + json.dumps(d, ensure_ascii=False)[:300], flush=True)


def T(path, form):
    for _ in range(3):
        r = gl.req("POST", path, urllib.parse.urlencode(form), SAME, auth=gl.TEACHER)
        if r[0] != -1:
            return r
    return r


def create(tag):
    u = "p08" + tag + secrets.token_hex(2)
    pw = "Ga-" + secrets.token_urlsafe(12)
    st, b, _, _ = T("/api/teacher/hash", {"password": pw})
    h = gl.js(b) if st == 200 else {}
    st, b, _, _ = T("/api/teacher/students?" + urllib.parse.urlencode({"username": u, "display_name": "pilot08 " + tag}),
                    {"salt": h.get("salt", ""), "hash": h.get("hash", "")})
    return u, pw, st


def students():
    for _ in range(3):
        st, b, _, _ = gl.req("GET", "/api/teacher/students", auth=gl.TEACHER)
        if st == 200:
            d = gl.js(b)
            return d.get("students", d) if isinstance(d, dict) else d
    return []


def server(u, pw):
    s = gl.Student(u, pw)
    s.login()
    st, rows = s.sync()
    sv = gl.server_summary(rows)
    return {"completed": sv["completed"], "started": sorted(sv["lessons"]), "items": len(sv["items"]), "events": sv["events"]}


LOCAL = """(sid) => {
  const all = JSON.parse(localStorage.getItem('glon-l3-profiles-v1') || '[]');
  const bound = sid ? localStorage.getItem('glon-cloud-profile-v1:' + sid) : null;
  const done = p => { const c = ((p && p.courses) || []).find(x => x.courseId === 'cantonese-foundations') || {};
    return Object.entries(c.lessonProgress || {}).filter(([k, v]) => v && v.completed).map(([k]) => k).sort(); };
  const pend = {}; for (let i = 0; i < localStorage.length; i++) { const k = localStorage.key(i);
    if (k.startsWith('glon-cloud-pending-v1')) pend[k] = (JSON.parse(localStorage.getItem(k) || '[]')).length; }
  const binds = {}; for (let i = 0; i < localStorage.length; i++) { const k = localStorage.key(i);
    if (k.startsWith('glon-cloud-profile-v1')) binds[k] = localStorage.getItem(k); }
  return {profiles: all.map(p => ({id: p.id, name: p.name, done: done(p), items: Object.keys(p.items || {}).length})),
          bound, boundDone: done(all.find(p => p.id === bound)), pending: pend, binds,
          status: (document.querySelector('.cloud-status') || {}).textContent || ''};
}"""


def local(pg, sid=None):
    return pg.evaluate(LOCAL, str(sid) if sid else None)


def settle(pg, s=12):
    pg.wait_for_timeout(s * 1000)


acct = {}
for tag in "ABCDE":
    u, pw, st = create(tag.lower())
    acct[tag] = (u, pw)
    check(f"account {tag} created", st in (200, 201), status=st)
ids = {s["username"]: s["id"] for s in students()}
sid = {t: ids.get(u) for t, (u, _) in acct.items()}
with open(os.path.join(W, "accounts.json"), "w") as f:
    os.chmod(f.name, 0o600)
    json.dump({u: pw for u, pw in acct.values()}, f)
log = lambda *a: print(" ", *a, flush=True)  # noqa: E731

try:
    with sync_playwright() as p:
        # ---------------------------------------------------------- T1
        print("== T1 shared browser, A then B", flush=True)
        br, ctx = B.context(p, "desktop")
        pg = ctx.new_page()
        B.sign_in(pg, *acct["A"])
        check("T1 A lesson completed in browser", B.complete_lesson(pg, L1, log=log))
        settle(pg)
        a1 = server(*acct["A"])
        check("T1 A lesson reached A", L1 in a1["completed"], server=a1)
        B.sign_out(pg)
        B.sign_in(pg, *acct["B"])
        settle(pg)
        b1, lb = server(*acct["B"]), local(pg, sid["B"])
        check("T1 B server holds nothing of A", not b1["completed"] and not b1["started"] and b1["events"] == 0, server=b1)
        check("T1 B's profile shows nothing of A", not lb["boundDone"] and lb["bound"] != (local(pg, sid["A"])["bound"]), local=lb["boundDone"])
        B.sign_out(pg)
        B.sign_in(pg, *acct["A"])
        settle(pg, 5)
        la = local(pg, sid["A"])
        check("T1 A signs in again and sees its lesson", L1 in la["boundDone"], local=la["boundDone"])

        # ---------------------------------------------------------- T2
        print("== T2 unsynchronised progress at sign-out", flush=True)
        blocked = {"on": True, "n": 0}

        def block(route):
            if route.request.method == "PUT" and blocked["on"]:
                blocked["n"] += 1
                return route.fulfill(status=503, body="blocked by test")
            return route.continue_()
        ctx.route("**/api/lesson*", block)
        check("T2 A completes a lesson while saves fail", B.complete_lesson(pg, L2, log=log))
        settle(pg, 5)
        la = local(pg, sid["A"])
        pend_a = la["pending"].get(f"glon-cloud-pending-v1:{sid['A']}", 0)
        check("T2 A has pending changes", pend_a > 0 and blocked["n"] > 0, pending=la["pending"], blocked=blocked["n"])
        B.sign_out(pg)
        B.sign_in(pg, *acct["B"])
        blocked["on"] = False
        settle(pg, 20)
        b2 = server(*acct["B"])
        check("T2 none of A's pending lesson reached B", L2 not in b2["started"] and b2["events"] == 0, server=b2)
        lb = local(pg, sid["B"])
        check("T2 A's queue kept under A while B is signed in", lb["pending"].get(f"glon-cloud-pending-v1:{sid['A']}", 0) > 0, pending=lb["pending"])
        B.sign_out(pg)
        B.sign_in(pg, *acct["A"])
        settle(pg, 20)
        a2 = server(*acct["A"])
        check("T2 A's pending lesson reaches A on its next sign-in", L2 in a2["completed"], server=a2)
        ctx.unroute("**/api/lesson*")
        br.close()

        # ---------------------------------------------------------- T3
        print("== T3 two tabs", flush=True)
        br, ctx = B.context(p, "desktop")
        t1 = ctx.new_page()
        B.sign_in(t1, *acct["A"])
        t2 = ctx.new_page()
        t2.goto(B.APP, wait_until="networkidle")
        t2.wait_for_timeout(2000)
        B.sign_out(t2)
        B.sign_in(t2, *acct["B"])
        t1.bring_to_front()
        done3 = B.complete_lesson(t1, L3, log=log)
        check("T3 stale tab (A) completes a lesson after B signed in elsewhere", done3)
        settle(t1, 25)
        b3 = server(*acct["B"])
        check("T3 nothing from the stale A tab reached B", L3 not in b3["started"] and b3["events"] == 0, server=b3,
              tab1_status=local(t1)["status"])
        a3 = server(*acct["A"])
        check("T3 record: A's server after the stale tab", True, a_completed=a3["completed"], tab1=local(t1, sid["A"])["pending"])
        br.close()

        # ---------------------------------------------------------- T4
        print("== T4 progress made signed out, then first sign-in", flush=True)
        br, ctx = B.context(p, "desktop")
        pg = ctx.new_page()
        pg.goto(B.APP, wait_until="networkidle")
        pg.wait_for_timeout(2000)
        check("T4 signed-out lesson completed", B.complete_lesson(pg, L1, log=log))
        before = local(pg)
        B.sign_in(pg, *acct["C"])
        settle(pg)
        c4, lc = server(*acct["C"]), local(pg, sid["C"])
        anon_kept = any(L1 in pr["done"] and pr["id"] != lc["bound"] for pr in lc["profiles"])
        check("T4 signed-out profile still on the device", anon_kept, profiles=lc["profiles"])
        check("T4 record: what C's account received", True, server=c4, before=[pr["done"] for pr in before["profiles"]])
        br.close()

        # ---------------------------------------------------------- T5 and T6
        print("== T5 returning pilot-06 binding; T6 poisoned binding", flush=True)
        br, ctx = B.context(p, "desktop")
        pg = ctx.new_page()
        pg.goto(B.APP, wait_until="networkidle")
        pg.wait_for_timeout(2000)
        check("T5 lesson studied in the profile D used", B.complete_lesson(pg, L1, log=log))
        prof = local(pg)["profiles"]
        pid = next((pr["id"] for pr in prof if L1 in pr["done"]), None)
        pg.evaluate("([k, v]) => localStorage.setItem(k, v)", [f"glon-cloud-profile-v1:{sid['D']}", pid])
        B.sign_in(pg, *acct["D"])
        settle(pg, 20)
        d5, ld = server(*acct["D"]), local(pg, sid["D"])
        check("T5 D keeps its bound profile", ld["bound"] == pid, bound=ld["bound"], expected=pid)
        check("T5 D's progress reaches D", L1 in d5["completed"], server=d5)
        B.sign_out(pg)
        pg.evaluate("([k, v]) => localStorage.setItem(k, v)", [f"glon-cloud-profile-v1:{sid['E']}", pid])
        B.sign_in(pg, *acct["E"])
        settle(pg, 20)
        e6, le = server(*acct["E"]), local(pg, sid["E"])
        check("T6 E's poisoned binding replaced by a fresh profile", le["bound"] and le["bound"] != pid and not le["boundDone"], bound=le["bound"], done=le["boundDone"])
        check("T6 none of D's progress reached E", not e6["completed"] and e6["events"] == 0, server=e6)
        check("T6 D's account unchanged", server(*acct["D"]) == d5)
        br.close()
finally:
    for tag, (u, _) in acct.items():
        T("/api/teacher/manage?" + urllib.parse.urlencode({"username": u, "action": "disable"}), {})
    q = {s["username"]: s.get("status") for s in students() if s["username"] in {u for u, _ in acct.values()}}
    check("disposable accounts quarantined", len(q) == 5 and all(v == "quarantined" for v in q.values()), state=q)

json.dump(results, open(os.path.join(W, "isolation-probe.json"), "w"), indent=1, ensure_ascii=False)
bad = [r for r in results if not r["ok"]]
print(f"\nPILOT08_ISOLATION {'PASS' if not bad else 'FAIL'}: {len(results) - len(bad)} ok, {len(bad)} failed")
sys.exit(1 if bad else 0)
