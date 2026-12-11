#!/usr/bin/env python3
"""ACCT-R4 acceptance: student login, lesson progress, cross-device restore,
stale-save protection, teacher progress, backup, and 30-student classroom use.

The server runs on a private loopback port with a fresh --io-root.  The app is
copied and its fixed http/listen port is replaced for the test, so the live
service is never contacted.  Teacher routes are exercised directly here; in
deployment they sit behind the existing Caddy teacher basic-auth route.
"""

import argparse
import concurrent.futures
import http.client
import json
import os
import pathlib
import shutil
import signal
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = ROOT / "apps" / "glon-languages-accounts" / "app.glon"
WEB = ROOT / "modules" / "web.glon"
CERT = ROOT / "tests" / "https-g1" / ".cert" / "server.pem"
FAILS = []


def fail(msg):
    print("FAIL:", msg)
    FAILS.append(msg)


def ok(msg):
    print("PASS:", msg)


def expect(label, cond, detail=""):
    if cond:
        ok(label)
    else:
        fail(label + ((" " + str(detail)) if detail else ""))


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class Server:
    def __init__(self, glon, port, io, app_path, max_body=65536, threads=32):
        self.port = port
        self.out = open(io.parent / "server.log", "a+")
        self.p = subprocess.Popen(
            [str(glon), "--http-bridge", "--host-bridge", "native",
             "--http-cert", str(CERT), "--http-bind", "127.0.0.1",
             # WF-2: X-Glon-Teacher reaches the app only from a named proxy;
             # this test plays the proxy from loopback, as Caddy does.
             "--http-trusted-proxy", "127.0.0.1",
             "--http-max-body", str(max_body), "--http-threads", str(threads),
             "--http-max-requests", "100000",
             "--io-root", str(io), "--allow-file-read", "--allow-file-write",
             str(WEB), str(app_path)],
            cwd=str(io), stdout=self.out, stderr=subprocess.STDOUT,
            text=True, start_new_session=True)

    def wait(self, timeout=20):
        end = time.time() + timeout
        ctx = ssl._create_unverified_context()
        while time.time() < end:
            if self.p.poll() is not None:
                fail("server exited before listening")
                return False
            try:
                raw = socket.create_connection(("127.0.0.1", self.port), timeout=0.3)
                ss = ctx.wrap_socket(raw, server_hostname="localhost")
                ss.close()
                return True
            except OSError:
                time.sleep(0.05)
        fail("server did not listen")
        return False

    def rss_kib(self):
        try:
            with open("/proc/%d/status" % self.p.pid) as f:
                for line in f:
                    if line.startswith("VmHWM:"):
                        return int(line.split()[1])
        except OSError:
            pass
        return -1

    def stop(self):
        if self.p.poll() is None:
            os.killpg(self.p.pid, signal.SIGTERM)
        try:
            self.p.wait(timeout=15)
        except subprocess.TimeoutExpired:
            os.killpg(self.p.pid, signal.SIGKILL)
            self.p.wait(timeout=5)
            fail("server did not stop")
        self.out.close()


class Client:
    def __init__(self, port):
        self.port = port
        self.cookie = ""
        self.csrf = ""

    def request(self, method, path, body=None, headers=None, timeout=30):
        ctx = ssl._create_unverified_context()
        c = http.client.HTTPSConnection("127.0.0.1", self.port,
                                        context=ctx, timeout=timeout)
        h = dict(headers or {})
        if self.cookie:
            h["Cookie"] = self.cookie
        if self.csrf:
            h["X-CSRF-Token"] = self.csrf
        try:
            c.request(method, path, body=body, headers=h)
            r = c.getresponse()
            data = r.read()
            self._remember(r)
            return r.status, data
        finally:
            c.close()

    def _remember(self, r):
        for k, v in r.getheaders():
            if k.lower() == "set-cookie" and v.startswith("glsa_session="):
                self.cookie = v.split(";", 1)[0]

    def login(self, user, password):
        body = urllib.parse.urlencode({"username": user, "password": password})
        st, data = self.request("POST", "/api/login", body,
                                {"Content-Type": "application/x-www-form-urlencoded"})
        if st == 200:
            self.csrf = json.loads(data)["csrf"]
        return st, data

    def session(self):
        return self.request("GET", "/api/session")

    def sync(self, after="", course=""):
        rows = []
        cursor = after
        while True:
            q = "?after=" + urllib.parse.quote(cursor, safe="")
            if course:
                q += "&course=" + urllib.parse.quote(course, safe="")
            st, data = self.request("GET", "/api/sync" + q)
            if st != 200:
                return st, None, data
            obj = json.loads(data)
            rows.extend(obj.get("rows", []))
            cursor = obj.get("next", "")
            if obj.get("done") or not cursor:
                return 200, rows, data

    def save(self, lesson, state, version=0, started=1, completed=0, slide=0, course=""):
        fields = {"lesson": lesson, "started": started,
                  "completed": completed, "slide": slide, "version": version}
        if course:
            fields["course"] = course
        q = urllib.parse.urlencode(fields)
        body = json.dumps(state, separators=(",", ":"), ensure_ascii=False)
        return self.request("PUT", "/api/lesson?" + q,
                            body.encode("utf-8"),
                            {"Content-Type": "application/json"})


def teacher_create(port, user, display, password):
    c = Client(port)
    body = urllib.parse.urlencode({
        "username": user, "display_name": display, "password": password})
    return c.request("POST", "/api/teacher/students", body,
                     {"Content-Type": "application/x-www-form-urlencoded",
                      "X-Glon-Teacher": "1"})


def teacher_progress(port):
    c = Client(port)
    st, data = c.request("GET", "/api/teacher/progress",
                         headers={"X-Glon-Teacher": "1"})
    return st, json.loads(data) if st == 200 else None


def teacher_backup(port):
    c = Client(port)
    return c.request("POST", "/api/teacher/backup", b"",
                     {"Content-Type": "application/x-www-form-urlencoded",
                      "X-Glon-Teacher": "1"})


def state_for(lesson, slide, reviews=3):
    items = {}
    history = []
    key = lesson + ":vocab:v1"
    for i in range(20):
        for modality in ("reading", "listening", "recall", "character"):
            h = [{"ts": 1790000000 + j * 86400, "rating": (j + i) % 4}
                 for j in range(reviews)]
            items[key + ":" + str(i)] = items.get(key + str(i), {})
            items[key + ":" + str(i)][modality] = {
                "interval": 1, "ease100": 250, "reps": reviews,
                "due": 1790000000, "lapses": 0, "history": h}
    history.append({"ts": 1790000000, "itemKey": key, "modality": "reading",
                    "rating": 3, "interval": 1, "due": 1790000000})
    return {"id": "learner", "prefs": {"dailyNew": 10}, "items": items,
            "history": history, "slide": slide}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--glon", default=str(ROOT / "glon"))
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--max-rss-mib", type=int, default=100)
    args = ap.parse_args()

    glon = pathlib.Path(args.glon).resolve()
    if not glon.is_file():
        fail("missing glon binary %s" % glon)
        return 1
    if not CERT.is_file():
        fail("missing test certificate %s" % CERT)
        return 1

    td = pathlib.Path(tempfile.mkdtemp(prefix="acct-r4-"))
    io = td / "io"
    io.mkdir()
    port = free_port()
    app = td / "app.glon"
    src = APP.read_text()
    src = src.replace("http/listen 8443", "http/listen %d" % port)
    app.write_text(src)
    srv = None
    try:
        srv = Server(glon, port, io, app)
        if not srv.wait():
            return 1
        ok("server started on loopback port %d" % port)
        st, _ = Client(port).request("GET", "/api/teacher/progress")
        expect("teacher route requires teacher header", st == 403, st)

        # Teacher creates the classroom.
        students = ["student%02d" % i for i in range(1, 31)]
        for i, name in enumerate(students):
            st, data = teacher_create(port, name, "Student %02d" % (i + 1),
                                      "password123")
            if st != 201:
                fail("create %s: %s %r" % (name, st, data[:160]))
                return 1
        ok("teacher created 30 student accounts")

        # First device: login and save one lesson per student.
        clients = {}
        for i, name in enumerate(students):
            c = Client(port)
            st, data = c.login(name, "password123")
            if st != 200:
                fail("login %s: %s %r" % (name, st, data[:160]))
                return 1
            clients[name] = c
        ok("30 individual logins")

        for i, name in enumerate(students):
            completed = 1 if i % 2 == 0 else 0
            state = state_for("lesson-%02d" % (i + 1), slide=3 + i % 5)
            st, data = clients[name].save("lesson-%02d" % (i + 1), state,
                                          version=0, completed=completed,
                                          slide=3 + i % 5)
            if st != 200:
                fail("save %s: %s %r" % (name, st, data[:160]))
                return 1
            if json.loads(data).get("version") != 1:
                fail("save %s did not return version 1: %r" % (name, data[:160]))
        ok("lesson completion and resume position stored for 30 students")

        # Cross-device restore for one student.
        c2 = Client(port)
        st, _ = c2.login(students[0], "password123")
        expect("second-device login", st == 200, st)
        st, rows, data = c2.sync()
        expect("second-device sync", st == 200 and len(rows) == 1, (st, len(rows or [])))
        if rows:
            expect("second device sees lesson", rows[0]["lesson"] == "lesson-01", rows[0])
            expect("second device sees position", rows[0]["last_slide"] == 3, rows[0])
            expect("second device sees SRS JSON", rows[0]["state"]["items"], list(rows[0])[:6])

        # Course separation: the same stable lesson id in two courses.
        st, data = c2.save("lesson-01", state_for("lesson-01", slide=77),
                           version=0, completed=0, slide=77, course="course-b")
        expect("second course save", st == 200, (st, data[:120]))
        st, rows_a, _ = c2.sync(course="cantonese-foundations")
        st2, rows_b, _ = c2.sync(course="course-b")
        expect("course A sync excludes course B",
               st == 200 and st2 == 200 and len(rows_a) == 1 and len(rows_b) == 1,
               (len(rows_a or []), len(rows_b or [])))
        expect("course B row is separate", rows_b[0]["lesson"] == "lesson-01" and rows_b[0]["last_slide"] == 77,
               rows_b[0] if rows_b else None)

        # More than one sync page (the server pages lesson rows).
        for n in range(2, 13):
            lesson = "lesson-%02d" % n
            st, data = c2.save(lesson, state_for(lesson, slide=n), version=0)
            if st != 200:
                fail("paged save %s: %s %r" % (lesson, st, data[:120]))
                return 1
        st, rows, data = c2.sync()
        expect("sync pages restore >8 lessons", st == 200 and len(rows) >= 12,
               (st, len(rows or [])))
        expect("sync page cursor advances", rows and rows[-1]["lesson"] == "lesson-12",
               rows[-1] if rows else None)

        # A stale save must not overwrite the newer version.
        old = state_for("lesson-01", slide=99)
        st, data = c2.save("lesson-01", old, version=0, completed=1, slide=99)
        expect("stale save refused", st == 409, (st, data[:120]))
        st, rows, _ = c2.sync()
        expect("stale save did not overwrite", rows[0]["last_slide"] == 3, rows[0])

        # The teacher sees completion counts.
        st, prog = teacher_progress(port)
        expect("teacher progress query", st == 200 and len(prog.get("students", [])) == 30,
               (st, len(prog.get("students", [])) if prog else None))
        if prog:
            by_name = {s["username"]: s for s in prog["students"]}
            expect("teacher sees all started", all(s["started"] >= 1 for s in prog["students"]))
            expect("teacher sees completed count", sum(s["completed"] for s in prog["students"]) == 15,
                   sum(s["completed"] for s in prog["students"]))

        # Occasional simultaneous classroom use: 10 students at once.
        def one_concurrent(i):
            name = students[i]
            c = Client(port)
            st, _ = c.login(name, "password123")
            if st != 200:
                return (name, "login", st)
            st, data = c.save("lesson-%02d" % (i + 1),
                              state_for("lesson-%02d" % (i + 1), slide=20),
                              version=1, completed=1, slide=20)
            return (name, "save", st)

        started = time.time()
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
            results = list(ex.map(one_concurrent, range(10)))
        elapsed = time.time() - started
        bad = [r for r in results if r[2] != 200]
        expect("10 simultaneous students pass", not bad, bad)
        print("MEASURE concurrent 10 login+save: %.2f s" % elapsed)

        # Backup under the private working directory (--io-root in deployment).
        st, data = teacher_backup(port)
        expect("teacher backup", st == 200, (st, data[:120]))
        backups = sorted(io.glob("accounts-backup-*.db"))
        expect("backup file created under private cwd", len(backups) >= 1, backups)
        if backups:
            import sqlite3
            db = sqlite3.connect(str(backups[-1]))
            n = db.execute("select count(*) from students").fetchone()[0]
            rows = db.execute("select count(*) from student_lessons").fetchone()[0]
            db.close()
            expect("backup contains all students", n == 30, n)
            expect("backup contains lesson rows", rows >= 30, rows)

        # Logout revokes the session.
        c = Client(port)
        c.login(students[1], "password123")
        st, _ = c.request("POST", "/api/logout", b"",
                          {"Content-Type": "application/x-www-form-urlencoded"})
        expect("logout", st == 200, st)
        st, data = c.session()
        expect("session revoked", st == 200 and json.loads(data).get("student") is None,
               (st, data[:120]))

        # GL-RUNTIME-REQUEST-ISOLATION (web.glon): form decoding has bounded
        # stack depth.  Before the fix, a login form over about 70 bytes or a
        # lesson id of a few hundred bytes overflowed the stack and halted the
        # server for every student.
        def guarded(fn, *a):
            try:
                return fn(*a)
            except (OSError, http.client.HTTPException) as e:
                return type(e).__name__, b""

        def alive(label):
            st, _ = guarded(Client(port).session)
            expect("server still answers after " + label, st == 200, st)
            if st != 200:
                print("ACCT_R4 FAIL (%d failed; the server stopped)" % len(FAILS))
                raise SystemExit(1)

        long_pw = "Long pass+word %&=" + "x" * 100
        teacher_create(port, "longform", "Long Form", long_pw)
        st, _ = guarded(Client(port).login, "longform", long_pw)
        expect("login with a long password containing + % & =", st == 200, st)
        alive("a long password")
        for label, body in [
                ("64-character wrong password",
                 urllib.parse.urlencode({"username": "longform", "password": "p" * 64})),
                ("6 KB username",
                 urllib.parse.urlencode({"username": "u" * 6000, "password": "x"})),
                ("1,000 percent escapes",
                 "username=nosuch&password=" + "%41" * 1000),
                ("2,000 fields before the login fields",
                 "a=1&" * 2000 + "username=nosuch&password=x")]:
            st, _ = guarded(Client(port).request, "POST", "/api/login", body,
                            {"Content-Type": "application/x-www-form-urlencoded"})
            expect("login with a " + label + " is answered", st in (400, 401, 500), st)
            alive(label)
        for label, body in [("%zz in an unused field", "username=nosuch&password=x&junk=%zz"),
                            ("truncated escape at the end", "username=nosuch&password=x%4")]:
            st, data = guarded(Client(port).request, "POST", "/api/login", body,
                               {"Content-Type": "application/x-www-form-urlencoded"})
            expect("malformed form encoding (" + label + ") gives 400",
                   st == 400 and b"malformed form encoding" in data, (st, data[:80]))
        c = Client(port)
        c.login("longform", long_pw)
        st, _ = guarded(c.save, "__long_" + "z" * 400, state_for("lesson-01", 1))
        expect("400-byte lesson id is answered", st in (400, 413, 414), st)
        alive("400-byte lesson id")
        st, _ = c.save("lesson-01", state_for("lesson-01", 2))
        expect("valid save after the long inputs", st == 200, st)

        # Login rate limiting: five failures lock the username for 5 minutes.
        teacher_create(port, "rateuser", "Rate User", "password123")
        for i in range(5):
            st, _ = Client(port).login("rateuser", "wrong-password")
            if st != 401:
                fail("rate-limit failure %d: %s" % (i + 1, st))
        st, data = Client(port).login("rateuser", "password123")
        expect("login rate limit locks after five failures", st == 429, (st, data[:120]))

        hwm = srv.rss_kib()
        print("MEASURE peak RSS: %.1f MiB (VmHWM %d KiB)" % (hwm / 1024.0, hwm))
        expect("peak RSS within target", 0 < hwm <= args.max_rss_mib * 1024,
               "%d KiB > %d MiB" % (hwm, args.max_rss_mib))
    finally:
        if srv:
            srv.stop()
        if not args.keep:
            shutil.rmtree(td, ignore_errors=True)
        else:
            print("kept:", td)

    if FAILS:
        print("ACCT_R4 FAIL (%d failed)" % len(FAILS))
        return 1
    print("ACCT_R4 PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
