#!/usr/bin/env python3
"""K2 M4: concurrent W5.7 requests in task-mode HTTP.

Runs the real W5.7 application on K2 with --http-tasks and a disposable
database, then exercises concurrent registration, login, session checks,
message posting, reads, CSRF failures, unauthenticated requests, a client
disconnect and a revoked session.  The K3 worktree is read-only input.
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

HOST = "127.0.0.1"
DEFAULT_PORT = 8592
ROOT = pathlib.Path(__file__).resolve().parents[2]
K3_DEFAULT = ROOT / "tests/support/glon-worlds-w5.7.3"
CERT = ROOT / "tests" / "https-g1" / ".cert" / "server.pem"
FAILS = []


def fail(msg):
    print("FAIL:", msg)
    FAILS.append(msg)


def ok(msg):
    print("PASS:", msg)


def expect(label, condition, detail=""):
    if condition:
        ok(label)
    else:
        fail(label + (" " + str(detail) if detail else ""))


def retry(fn, attempts=80, delay=0.05):
    """Retry W5.7's explicit single-flight 503 while the sec queue is busy."""
    result = None
    for _ in range(attempts):
        result = fn()
        status = result[0]
        body = result[2] if len(result) > 2 else b""
        if status != 503 or b"authentication busy" not in body:
            return result
        time.sleep(delay)
    return result


def request(port, method, path, body=None, headers=None, timeout=30):
    conn = http.client.HTTPSConnection(
        HOST, port, context=ssl._create_unverified_context(), timeout=timeout)
    try:
        conn.request(method, path, body, headers or {})
        resp = conn.getresponse()
        return resp.status, dict(resp.getheaders()), resp.read()
    finally:
        conn.close()


def wait_port(port, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        try:
            socket.create_connection((HOST, port), timeout=0.3).close()
            return True
        except OSError:
            time.sleep(0.05)
    return False


class Server:
    def __init__(self, glon, port, io_root, libs, app, log, threads):
        self.log_path = log
        self.log = open(log, "a+")
        self.proc = subprocess.Popen(
            [str(glon), "--host-bridge", "native", "--http-tasks",
             "--http-threads", str(threads),
             "--http-bind", HOST, "--http-cert", str(CERT),
             "--io-root", str(io_root), "--allow-file-read", "--allow-file-write",
             "--http-timeout-ms", "5000", "--http-max-body", "4096",
             "--http-report"]
            + [str(x) for x in libs] + [str(app)],
            cwd=str(ROOT), stdout=self.log, stderr=subprocess.STDOUT,
            text=True, start_new_session=True)
        if not wait_port(port):
            self.stop()
            raise SystemExit("server did not start; log tail:\n" + tail(log))

    def alive(self):
        return self.proc.poll() is None

    def stop(self):
        if self.proc.poll() is None:
            try:
                os.killpg(self.proc.pid, signal.SIGTERM)
                self.proc.wait(timeout=12)
            except Exception:
                try:
                    os.killpg(self.proc.pid, signal.SIGKILL)
                except Exception:
                    pass
        self.log.close()
        return self.proc.returncode

    def report(self):
        text = tail(self.log_path, 20000)
        line = [ln for ln in text.splitlines() if "http: requests=" in ln]
        return line[-1] if line else ""

    def peak_rss_kb(self):
        try:
            with open("/proc/%d/status" % self.proc.pid) as f:
                for line in f:
                    if line.startswith("VmHWM:"):
                        return int(line.split()[1])
        except OSError:
            pass
        return None


def tail(path, n=4000):
    try:
        return pathlib.Path(path).read_text()[-n:]
    except OSError:
        return ""


class Client:
    def __init__(self, port, name, password="password123"):
        status, headers, body = retry(lambda: request(
            port, "POST", "/api/auth/login",
            json.dumps({"username": name, "password": password}),
            {"Content-Type": "application/json"}))
        if status != 200:
            raise RuntimeError("login %s: %s %s" % (name, status, body[:120]))
        self.csrf = json.loads(body)["csrf"]
        cookie = headers.get("Set-Cookie", "")
        token = [x.strip()[len("gw_session="):] for x in cookie.split(";")
                 if x.strip().startswith("gw_session=")]
        if not token:
            raise RuntimeError("login %s: no gw_session cookie" % name)
        self.cookie = "gw_session=" + token[0]
        self.port = port

    def call(self, method, path, body=None, csrf=True):
        headers = {"Cookie": self.cookie, "Content-Type": "application/json"}
        if csrf:
            headers["X-CSRF-Token"] = self.csrf
        return request(self.port, method, path, body, headers)


def register(port, name, display=None):
    return retry(lambda: request(
        port, "POST", "/api/auth/register",
        json.dumps({"username": name, "password": "password123",
                    "display_name": display if display is not None else name}),
        {"Content-Type": "application/json"}))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--glon", default=str(ROOT / "glon"))
    ap.add_argument("--k3", default=str(K3_DEFAULT))
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--threads", type=int, default=8)
    args = ap.parse_args()

    k3 = pathlib.Path(args.k3).resolve()
    app_src = ROOT / "examples/glon-worlds-g3b/server.glon"
    web = ROOT / "examples/glon-worlds-g3b/web"
    migrate = k3 / "scripts/w5.7-migrate.py"
    migrate_messages = k3 / "scripts/w5.7e-messages.py"
    libs = [ROOT / "modules/web.glon", ROOT / "modules/json.glon"]

    missing = [p for p in (app_src, web / "index.html", web / "app.css",
                           web / "app-admin.js", migrate, migrate_messages,
                           pathlib.Path(args.glon), CERT) if not p.exists()]
    if missing:
        fail("missing inputs: %s" % ", ".join(str(p) for p in missing))
        return 1
    subprocess.run([str(ROOT / "tests/https-g1/make-cert.sh")],
                   check=True, stdout=subprocess.DEVNULL)

    td = pathlib.Path(tempfile.mkdtemp(prefix="k2-m4-w57-"))
    io = td / "io"
    (io / "web").mkdir(parents=True)
    for name in ("index.html", "app.css", "app-admin.js"):
        shutil.copyfile(web / name, io / "web" / name)
    app = td / "server.glon"
    app.write_text(app_src.read_text().replace("gw/port: 8443", "gw/port: %d" % args.port))
    log = td / "server.log"
    srv = None
    try:
        # Bootstrap the first administrator and the schema without tasks.
        srv = Server(args.glon, args.port, io, libs, app, log, 1)
        expect("homepage delivered", request(args.port, "GET", "/")[0] == 200)
        status, _, body = register(args.port, "alice", "Alice")
        expect("first user registration", status == 201, (status, body[:120]))
        srv.stop()
        m1 = subprocess.run([sys.executable, str(migrate), "--io-root", str(io)],
                            capture_output=True, text=True)
        expect("Phase A migration", m1.returncode == 0, m1.stderr[-300:])
        m2 = subprocess.run([sys.executable, str(migrate_messages), "--io-root", str(io)],
                            capture_output=True, text=True)
        expect("messages migration", m2.returncode == 0, m2.stderr[-300:])

        # Now run in task mode with a bounded worker pool.
        srv = Server(args.glon, args.port, io, libs, app, log, args.threads)
        alice = Client(args.port, "alice")

        # Concurrent registration of distinct users.
        names = ["m4user%d" % i for i in range(4)]
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
            results = list(ex.map(lambda n: register(args.port, n, n), names))
        expect("concurrent registration", all(r[0] == 201 for r in results),
               [(r[0], r[2][:60]) for r in results])

        # Concurrent login + authenticated post.
        stamp = int(time.time())
        texts = ["M4 concurrent %d-%d" % (stamp, i) for i in range(6)]

        def login_and_post(i):
            c = Client(args.port, "alice")
            status, _, body = retry(lambda: c.call(
                "POST", "/api/messages",
                json.dumps({"text": texts[i], "group": "general"})))
            return status, body

        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
            posts = list(ex.map(login_and_post, range(6)))
        expect("concurrent login and post", all(p[0] == 201 for p in posts),
               [(p[0], p[1][:60]) for p in posts])

        # Concurrent session checks with distinct sessions.
        def login_and_check(_):
            c = Client(args.port, "alice")
            status, _, body = retry(lambda: c.call("GET", "/api/auth/session"))
            return status, b"alice" in body

        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
            checks = list(ex.map(login_and_check, range(6)))
        expect("concurrent session refresh", all(s == 200 and good for s, good in checks),
               checks)

        # Concurrent reads see every posted message.
        def read_messages(_):
            status, _, body = retry(
                lambda: alice.call("GET", "/api/messages?group=general"))
            return status, body

        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
            reads = list(ex.map(read_messages, range(6)))
        expect("concurrent message reads",
               all(s == 200 and all(t.encode() in b for t in texts)
                   for s, b in reads),
               [s for s, _ in reads])

        # Concurrent CSRF failures and unauthenticated requests.
        def no_csrf(_):
            return alice.call(
                "POST", "/api/messages",
                json.dumps({"text": "blocked", "group": "general"}),
                csrf=False)[0]

        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
            csrf_status = list(ex.map(no_csrf, range(6)))
        expect("concurrent CSRF rejection",
               all(s == 403 for s in csrf_status), csrf_status)

        def unauth(_):
            return request(args.port, "GET", "/api/messages?group=general")[0]

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
            unauth_status = list(ex.map(unauth, range(4)))
        expect("concurrent unauthenticated rejection",
               all(s == 401 for s in unauth_status), unauth_status)

        # The session probe is deliberately 200 with a null user when no
        # session exists (W5.7 behaviour); the protected route is the 401 test.
        status, _, body = request(args.port, "GET", "/api/auth/session")
        expect("anonymous session probe", status == 200 and b'"user":null' in body,
               (status, body[:80]))

        # A client that disconnects mid-request must not wedge the server.
        ctx = ssl._create_unverified_context()
        raw = socket.create_connection((HOST, args.port), timeout=3)
        raw.settimeout(3)
        ss = ctx.wrap_socket(raw, server_hostname="localhost")
        ss.sendall(b"POST /api/messages HTTP/1.1\r\nHost: localhost\r\n")
        ss.close()
        time.sleep(0.2)
        expect("server survives client disconnect",
               request(args.port, "GET", "/")[0] == 200 and srv.alive())

        # Revoked session: logout, then the old cookie must be rejected.
        status, _, _ = retry(lambda: alice.call("POST", "/api/auth/logout"))
        expect("logout accepted", status in (200, 204), status)
        status, _, body = alice.call("GET", "/api/auth/session")
        expect("revoked session not authenticated",
               status == 200 and b'"user":null' in body, (status, body[:80]))
        status, _, _ = alice.call("GET", "/api/messages?group=general")
        expect("revoked session rejected on protected route", status == 401, status)

        status, _, _ = request(args.port, "GET", "/")
        expect("server healthy after all concurrent cases", status == 200 and srv.alive())
    finally:
        if srv is not None:
            rss = srv.peak_rss_kb()
            if srv.alive():
                srv.stop()
            report = srv.report()
            if rss:
                print("MEASURE: server peak RSS (VmHWM) = %d KiB" % rss)
            if report:
                print("MEASURE:", report)
                if " errors=0 " not in report:
                    fail("server reported errors: " + report)
        if FAILS:
            print("--- server log tail ---")
            print(tail(log, 6000))

    import sqlite3
    db = io / "users.db"
    try:
        conn = sqlite3.connect(str(db))
        schema = conn.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
        alice_row = conn.execute("SELECT id,username FROM users WHERE username='alice'").fetchone()
        rows = conn.execute(
            "SELECT author,text FROM messages WHERE text LIKE 'M4 concurrent %'").fetchall()
        users = conn.execute("SELECT COUNT(*) FROM users WHERE username LIKE 'm4user%'").fetchone()
        conn.close()
        expect("schema preserved", schema == ("w5.7a",), schema)
        expect("first user id preserved", alice_row == (1, "alice"), alice_row)
        expect("all concurrent messages persisted",
               len(rows) == 6 and all(r[0] == "alice" for r in rows), rows)
        expect("concurrent users persisted", users == (4,), users)
    except Exception as e:
        fail("database check: %s" % e)

    if FAILS:
        print("kept disposable dir:", td)
    else:
        shutil.rmtree(td, ignore_errors=True)
    print("K2_W57_M4 PASS" if not FAILS else "K2_W57_M4 FAIL")
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
