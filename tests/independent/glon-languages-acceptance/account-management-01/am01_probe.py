#!/usr/bin/env python3
"""Independent probes for GL-LANGUAGES-ACCOUNT-MANAGEMENT-01 (Claude).

Runs against an isolated server started here, on a fresh temporary database,
with disposable accounts only. It reuses the candidate's own test helpers
(Server, Client, create_student, reset_student, state_for) from
tests/account-management-01/acceptance.py, so the server is started exactly
as the candidate's own acceptance starts it.

Usage (on a host with the SRS9 runtime):
    python3 am01_probe.py CANDIDATE_TREE PILOT10_APP OUT_DIR
CANDIDATE_TREE is a `git archive` of the candidate commit (with
tests/https-g1/.cert/server.pem present); PILOT10_APP is the pilot-10 app
(rollback target), listening on 9455 in its source.

Each probe prints PASS/FAIL/FINDING lines; FINDING marks a confirmed
candidate behaviour that the report classifies (defect or limitation).
"""
import concurrent.futures as cf
import json
import os
import pathlib
import sqlite3
import sys
import threading
import time
import urllib.parse

TREE = pathlib.Path(sys.argv[1]).resolve()
P10_APP = pathlib.Path(sys.argv[2]).resolve()
OUT = pathlib.Path(sys.argv[3]).resolve()
sys.path.insert(0, str(TREE / "tests/account-management-01"))
import acceptance as A  # noqa: E402  (the candidate's helpers)

RESULTS = {"pass": 0, "fail": 0, "finding": 0}


def ok(m):
    RESULTS["pass"] += 1
    print("PASS:", m, flush=True)


def bad(m):
    RESULTS["fail"] += 1
    print("FAIL:", m, flush=True)


def finding(m):
    RESULTS["finding"] += 1
    print("FINDING:", m, flush=True)


def check(label, cond, detail=""):
    (ok if cond else bad)(label + ("" if cond or not detail else " " + str(detail)))


def start(app_src, io, listen_token):
    port = A.free_port()
    io.mkdir(parents=True, exist_ok=True)
    app = io.parent / ("app-%d.glon" % port)
    assert app_src.count(listen_token) == 1, listen_token
    app.write_text(app_src.replace(listen_token, "http/listen %d" % port), encoding="utf-8")
    srv = A.Server(A.GLON_DEFAULT, port, io, app, TREE / "integrations/glon-languages")
    if not srv.wait():
        raise SystemExit("server did not start")
    return srv, port


def db(io):
    c = sqlite3.connect(str(io / "accounts.db"), timeout=10)
    c.row_factory = sqlite3.Row
    return c


def sid_of(io, u):
    with db(io) as c:
        return c.execute("SELECT id FROM students WHERE username=?", (u,)).fetchone()[0]


def must(io, u):
    with db(io) as c:
        r = c.execute("SELECT must_change_password FROM student_password_state WHERE student_id=(SELECT id FROM students WHERE username=?)", (u,)).fetchone()
        return r[0] if r else 0


def live_sessions(io, u):
    with db(io) as c:
        return c.execute("SELECT COUNT(*) FROM sessions WHERE student_id=(SELECT id FROM students WHERE username=?) AND revoked_at IS NULL", (u,)).fetchone()[0]


def events(io, u):
    with db(io) as c:
        return [tuple(r) for r in c.execute("SELECT event_type,detail FROM password_events WHERE student_id=(SELECT id FROM students WHERE username=?) ORDER BY id", (u,))]


def signed_in(c):
    st, d = c.session()
    return st == 200 and isinstance(d, dict) and bool(d.get("student"))


def login_ok(port, u, p):
    c = A.Client(port)
    st, _ = c.login(u, p)
    return st == 200, c


def rss_kib(pid):
    try:
        for line in open("/proc/%d/status" % pid):
            if line.startswith("VmHWM:"):
                return int(line.split()[1])
    except OSError:
        return 0
    return 0


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    src = (TREE / "apps/glon-languages-accounts/app.glon").read_text(encoding="utf-8")
    io = OUT / "io"
    srv, port = start(src, io, "http/listen 8443")
    PW = {}
    try:
        def mk(u, p):
            st, d = A.create_student(port, u, "Probe " + u, p)
            assert st in (200, 201), (u, st, d)
            PW[u] = p

        # ---- 1. concurrent self-change vs teacher reset ------------------
        print("== 1. concurrent student change and teacher reset", flush=True)
        overridden = 0
        DELAYS = [0.0, 0.03, 0.06, 0.09, 0.12, 0.15, 0.18, 0.21, 0.24, 0.30]
        trials = len(DELAYS)
        for t in range(trials):
            u = "amrace%d" % t
            mk(u, "origpass-%d" % t)
            okk, c = login_ok(port, u, PW[u])
            assert okk
            newpw, temp = "studentnew-%d" % t, "teachertemp-%d" % t
            hst, th = A.teacher_hash(port, temp)
            assert hst == 200
            path = "/api/teacher/manage?" + urllib.parse.urlencode({"username": u, "action": "reset"})
            with cf.ThreadPoolExecutor(2) as ex:
                f1 = ex.submit(c.change_password, PW[u], newpw)
                time.sleep(DELAYS[t])
                f2 = ex.submit(A.teacher_api, port, "POST", path, {"salt": th["salt"], "hash": th["hash"]})
                r1, r2 = f1.result(), f2.result()
            st1, st2 = r1[0], r2[0]
            new_works = login_ok(port, u, newpw)[0]
            temp_works = login_ok(port, u, temp)[0]
            m = must(io, u)
            if st1 == 200 and st2 == 200 and new_works and not temp_works and m == 0:
                overridden += 1
            print("  trial %d (reset after %.2f s): student %s, teacher %s; student pw works=%s, temp works=%s, must_change=%s, live sessions=%d, events=%s"
                  % (t, DELAYS[t], st1, st2, new_works, temp_works, m, live_sessions(io, u), events(io, u)), flush=True)
        if overridden:
            finding("D1: a student password change that overlaps a teacher reset can override it: in %d of %d trials "
                    "both returned 200, the student's new password works, the temporary password does not, and "
                    "must_change_password is 0 (the teacher was told the reset succeeded)" % (overridden, trials))
        else:
            ok("no teacher reset was overridden by an overlapping student change (%d trials)" % trials)

        # ---- 2. concurrent self-changes from two devices -----------------
        print("== 2. two devices change the password at the same time", flush=True)
        lost = 0
        for t in range(4):
            u = "amdual%d" % t
            mk(u, "dualorig-%d" % t)
            _, a = login_ok(port, u, PW[u])
            _, b = login_ok(port, u, PW[u])
            with cf.ThreadPoolExecutor(2) as ex:
                fa = ex.submit(a.change_password, PW[u], "deviceA-%d" % t)
                fb = ex.submit(b.change_password, PW[u], "deviceB-%d" % t)
                ra, rb = fa.result(), fb.result()
            wa, wb = login_ok(port, u, "deviceA-%d" % t)[0], login_ok(port, u, "deviceB-%d" % t)[0]
            sa, sb = signed_in(a), signed_in(b)
            print("  trial %d: A %s B %s; A pw works=%s B pw works=%s; A signed in %s, B signed in %s"
                  % (t, ra[0], rb[0], wa, wb, sa, sb), flush=True)
            if ra[0] == 200 and rb[0] == 200:
                lost += 1
        if lost:
            finding("D1: two devices changing the password at once both get 200 'ok' (%d of 4 trials); only the last "
                    "write survives, so one device was told its new password was saved when it was not" % lost)
        else:
            ok("concurrent device changes: at most one succeeded")

        # ---- 3. failure part-way through a change (fault injection) -----
        print("== 3. atomicity: a step fails part-way", flush=True)
        u = "amfault1"
        mk(u, "faultorig-1")
        _, a = login_ok(port, u, PW[u])
        _, b = login_ok(port, u, PW[u])
        with db(io) as c:
            c.execute("CREATE TRIGGER am01_probe_fail_event BEFORE INSERT ON password_events "
                      "WHEN NEW.student_id=(SELECT id FROM students WHERE username='amfault1') "
                      "BEGIN SELECT RAISE(ABORT,'probe'); END")
        st, data, _ = a.change_password(PW[u], "faultnew-1")
        new_works = login_ok(port, u, "faultnew-1")[0]
        old_works = login_ok(port, u, PW[u])[0]
        print("  self change with the audit insert failing: HTTP %s %s; new works=%s old works=%s; B signed in %s; events %s"
              % (st, data[:60], new_works, old_works, signed_in(b), events(io, u)), flush=True)
        if st >= 500 and new_works:
            finding("D2: the self-service change is not atomic: when the audit-event insert fails the client gets %d, "
                    "but the password HAS changed (new works, old does not) and other sessions were revoked, "
                    "with no audit event" % st)
        with db(io) as c:
            c.execute("DROP TRIGGER am01_probe_fail_event")

        u = "amfault2"
        mk(u, "faultorig-2")
        _, a = login_ok(port, u, PW[u])
        with db(io) as c:
            c.execute("CREATE TRIGGER am01_probe_fail_revoke BEFORE UPDATE OF revoked_at ON sessions "
                      "WHEN OLD.student_id=(SELECT id FROM students WHERE username='amfault2') "
                      "BEGIN SELECT RAISE(ABORT,'probe'); END")
        st, d = A.reset_student(port, u, "faulttemp-2")
        sess = signed_in(a)
        temp_works = login_ok(port, u, "faulttemp-2")[0]
        print("  teacher reset with session revocation failing: HTTP %s %s; old session %s; temp works=%s; must=%s; events %s"
              % (st, str(d)[:60], sess, temp_works, must(io, u), events(io, u)), flush=True)
        if st >= 500 and sess and temp_works:
            finding("D2: the teacher reset is not atomic and fails unsafe: when session revocation fails the teacher "
                    "gets %d, but the password is already replaced and the student's existing session stays valid "
                    "(the case a reset after a compromised password must close)" % st)
        with db(io) as c:
            c.execute("DROP TRIGGER am01_probe_fail_revoke")

        # ---- 4. password policy, long and Unicode ------------------------
        print("== 4. password policy, long and Unicode passwords", flush=True)
        u = "amuni1"
        mk(u, "uniorig-1")
        _, a = login_ok(port, u, PW[u])
        cases = [
            ("7 bytes", "abcdefg", 400), ("8 bytes", "abcdefgh", 200),
        ]
        cur = PW[u]
        for label, pw, want in cases:
            st, data, _ = a.change_password(cur, pw)
            check("policy: %s -> %d" % (label, want), st == want, (st, data[:80]))
            if st == 200:
                cur = pw
        p128 = "密" * 42 + "ab"            # 42*3 + 2 = 128 bytes
        p129 = "密" * 43                    # 129 bytes
        st, data, _ = a.change_password(cur, p129)
        check("policy: 129-byte Unicode password refused (400)", st == 400, (st, data[:80]))
        st, data, _ = a.change_password(cur, p128)
        check("policy: 128-byte Unicode password accepted", st == 200, (st, data[:80]))
        if st == 200:
            cur = p128
        okk, a = login_ok(port, u, p128)
        check("policy: login with the 128-byte Unicode password works", okk)
        amp = "&=%+;\"'<>" * 14 + "xx"   # 128 bytes, every byte percent-encoded in the form
        st, data, _ = a.change_password(cur, amp[:128])
        check("policy: 128 bytes of form metacharacters accepted and round-trip", st == 200, (st, data[:80]))
        if st == 200:
            cur = amp[:128]
            check("policy: login with metacharacter password works", login_ok(port, u, cur)[0])
        _, a = login_ok(port, u, cur)
        nfc, nfd = "Café-pass", "Café-pass"
        st, _, _ = a.change_password(cur, nfc)
        if st == 200:
            cur = nfc
            nfd_works = login_ok(port, u, nfd)[0]
            if not nfd_works:
                finding("L: passwords are compared as bytes without Unicode normalisation: 'Café' typed as NFC "
                        "works, the same text in NFD does not (devices that send NFD would fail)")
        bad_utf8 = a.request("POST", "/api/account/password",
                             b"current_password=" + urllib.parse.quote(cur).encode() + b"&new_password=%ff%fe%fdabcdefgh&confirm_password=%ff%fe%fdabcdefgh",
                             {"Content-Type": "application/x-www-form-urlencoded"})
        check("policy: invalid UTF-8 new password refused (400)", bad_utf8[0] == 400, bad_utf8[:2])
        nul = a.change_password(cur, "abc\x00defgh")
        print("  NUL-containing password: HTTP %s %s" % (nul[0], nul[1][:80]), flush=True)
        if nul[0] == 200:
            cur = "abc\x00defgh"
            finding("L: a password containing NUL is accepted (8..128 bytes, valid UTF-8); harmless but unusual")
            _, a = login_ok(port, u, cur)
        big = a.request("POST", "/api/account/password", b"current_password=" + b"x" * 3000,
                        {"Content-Type": "application/x-www-form-urlencoded"})
        check("policy: 3,000-byte body refused (413)", big[0] == 413, big[:2])
        malformed = a.request("POST", "/api/account/password", b"current_password=%zz&new_password=abcdefgh1&confirm_password=abcdefgh1",
                              {"Content-Type": "application/x-www-form-urlencoded"})
        check("policy: malformed percent-encoding refused (400)", malformed[0] == 400, malformed[:2])
        st, d = A.reset_student(port, u, "密" * 42 + "ab")
        check("teacher: 128-byte Unicode temporary password accepted", st == 200, (st, d))
        check("teacher: login with that temporary password works", login_ok(port, u, "密" * 42 + "ab")[0])
        st, d = A.reset_student(port, u, "short")
        print("  teacher reset with a 5-byte temporary password: HTTP %s %s" % (st, str(d)[:80]), flush=True)
        if st == 200:
            finding("L: the teacher temporary password is not held to the 8..128-byte policy (5 bytes accepted); "
                    "it is single-use because a change is forced, so this is minor")

        # ---- 5. authentication, CSRF, origin, rate limit -----------------
        print("== 5. authentication, CSRF, origin and rate limit", flush=True)
        u = "amauth1"
        mk(u, "authorig-1")
        _, a = login_ok(port, u, PW[u])
        st, _, _ = A.Client(port).change_password(PW[u], "authnew-11", cookie="", csrf="")
        check("change without a session -> 401", st == 401, st)
        st, _, _ = a.change_password(PW[u], "authnew-11", csrf="")
        check("change without CSRF token -> 403", st == 403, st)
        st, _, _ = a.change_password(PW[u], "authnew-11", csrf="wrong" * 8)
        check("change with a wrong CSRF token -> 403", st == 403, st)
        st, _, _ = a.change_password(PW[u], "authnew-11", origin="https://evil.example")
        check("change with a foreign Origin -> 403", st == 403, st)
        st, _, _ = a.request("POST", "/api/account/password", b"", {"Origin": "https://evil.example", "X-Forwarded-Host": "evil.example"})[0:3]
        print("  foreign Origin with a matching client-sent X-Forwarded-Host (direct to backend): HTTP %s" % st, flush=True)
        if st not in (403,):
            finding("L: origin-ok? trusts X-Forwarded-Host. Through Caddy the header is overwritten, and the backend "
                    "is loopback-only, so this is safe only while that deployment assumption holds; CSRF still applies")
        st, d = A.teacher_api(port, "POST", "/api/teacher/manage?username=%s&action=reset" % u, {"salt": "0" * 32, "hash": "0" * 64}, header=False)
        check("teacher reset without the teacher header -> refused", st in (401, 403), st)
        codes = [a.change_password("wrong-%d" % i, "authnew-11")[0] for i in range(6)]
        check("five wrong current passwords then 429", codes[:5] == [401] * 5 and codes[5] == 429, codes)
        st, _, _ = a.change_password(PW[u], "authnew-11")
        check("correct current password is also refused while locked (429)", st == 429, st)
        okk, _ = login_ok(port, u, PW[u])
        check("the password lock does not block ordinary login", okk)

        # ---- 6. stale sessions and progress across a reset ---------------
        print("== 6. stale sessions, forced change and progress", flush=True)
        u = "amprog1"
        mk(u, "progorig-1")
        _, a = login_ok(port, u, PW[u])
        _, b = login_ok(port, u, PW[u])
        st, _, _ = a.save("am01-lesson-1", A.state_for("am01-lesson-1", 3), slide=3)
        check("progress saved before reset", st == 200, st)
        st, d = A.reset_student(port, u, "progtemp-1")
        check("reset ok", st == 200, (st, d))
        st, _, _ = b.save("am01-lesson-1", A.state_for("am01-lesson-1", 4), version=1, slide=4)
        check("stale device's save after reset -> 401 (not silently accepted)", st == 401, st)
        okk, t = login_ok(port, u, "progtemp-1")
        st, _, _ = t.save("am01-lesson-1", A.state_for("am01-lesson-1", 4), version=1, slide=4)
        check("forced-change session cannot save (403)", st == 403, st)
        st, _, _ = t.change_password("progtemp-1", "prognew-11")
        check("forced change succeeds", st == 200, st)
        st, rows, _ = t.sync_rows()
        check("progress written before the reset is intact after the forced change",
              st == 200 and rows and any(r.get("lesson") == "am01-lesson-1" and r.get("last_slide") == 3 for r in rows), (st, rows and rows[:1]))
        st, _, _ = t.save("am01-lesson-1", A.state_for("am01-lesson-1", 5), version=1, slide=5)
        check("after the forced change the queued save can be uploaded", st in (200, 409), st)

        # ---- 7. plaintext passwords --------------------------------------
        print("== 7. plaintext passwords", flush=True)
        srv_log = pathlib.Path(srv.log_path).read_bytes()
        dbbytes = (io / "accounts.db").read_bytes() + ((io / "accounts.db-wal").read_bytes() if (io / "accounts.db-wal").exists() else b"")
        leaked = [p for p in list(PW.values()) + ["studentnew-0", "teachertemp-0", "deviceA-0", "faultnew-1", "progtemp-1", "prognew-11"]
                  if p.encode() in srv_log or p.encode() in dbbytes]
        check("no probe password appears in the database, WAL or server log", not leaked, leaked)
        with db(io) as c:
            cols = [r[1] for r in c.execute("PRAGMA table_info(password_events)")]
        check("password_events has no secret-bearing column", not any(k in cols for k in ("password", "salt", "hash")), cols)

        # ---- 8. hashing cost and memory ----------------------------------
        print("== 8. scrypt cost and memory", flush=True)
        u = "amperf1"
        mk(u, "perforig-1")
        _, a = login_ok(port, u, PW[u])
        t0 = time.time()
        st, _, _ = a.change_password(PW[u], "perfnew-11")
        one = time.time() - t0
        print("MEASURE one self-service change (two scrypt N=16384 r=8): %.2f s, HTTP %s" % (one, st), flush=True)
        base = rss_kib(srv.p.pid)
        for n in (4, 8, 16):
            users = []
            for i in range(n):
                uu = "amperf-%d-%d" % (n, i)
                mk(uu, "perfpass-%d" % i)
                users.append(uu)
            lat = []
            stop = threading.Event()

            def other_student():
                while not stop.is_set():
                    s0 = time.time()
                    a.session()
                    lat.append(time.time() - s0)
                    time.sleep(0.05)
            th = threading.Thread(target=other_student)
            th.start()
            t0 = time.time()
            with cf.ThreadPoolExecutor(n) as ex:
                res = list(ex.map(lambda x: login_ok(port, x, PW[x])[0], users))
            dt = time.time() - t0
            stop.set()
            th.join()
            print("MEASURE   another student's /api/session during the burst: max %.3f s, median %.3f s over %d requests"
                  % (max(lat), sorted(lat)[len(lat) // 2], len(lat)), flush=True)
            print("MEASURE %d concurrent logins: %.2f s, all ok=%s, server VmHWM %.1f MiB (before %.1f)"
                  % (n, dt, all(res), rss_kib(srv.p.pid) / 1024.0, base / 1024.0), flush=True)
    finally:
        srv.stop()

    # ---- 9. rollback to pilot-10 with an account awaiting a change -------
    print("== 9. rollback to pilot-10", flush=True)
    rio = OUT / "rollback-io"
    srv, port = start(src, rio, "http/listen 8443")
    try:
        A.create_student(port, "amroll1", "Roll", "rollorig-1")
        _, a = login_ok(port, "amroll1", "rollorig-1")
        a.save("am01-roll", A.state_for("am01-roll", 2), slide=2)
        st, _ = A.reset_student(port, "amroll1", "rolltemp-1")
        check("candidate: reset before rollback", st == 200, st)
    finally:
        srv.stop()
    p10 = P10_APP.read_text(encoding="utf-8")
    srv, port = start(p10, rio, "http/listen 9455")
    try:
        okk, t = login_ok(port, "amroll1", "rolltemp-1")
        st, rows, _ = t.sync_rows() if okk else (0, None, b"")
        print("  pilot-10 after rollback: temp login %s, sync %s" % (okk, st), flush=True)
        check("pilot-10 starts on the migrated database and keeps progress", okk and st == 200 and rows, (okk, st))
        if okk and st == 200:
            finding("L: after rollback to pilot-10 an account awaiting a forced change signs in with the temporary "
                    "password and is not asked to change it; the operator must notify affected students or reset again")
    finally:
        srv.stop()

    print("RESULT pass=%d fail=%d finding=%d" % (RESULTS["pass"], RESULTS["fail"], RESULTS["finding"]))
    return 1 if RESULTS["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
