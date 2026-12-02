#!/usr/bin/env python3
"""M6: large-input and boundary checks for the W5.7 app on K2."""

import argparse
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
PORT = 8595
ROOT = pathlib.Path(__file__).resolve().parents[2]
K3 = pathlib.Path(os.environ.get("GLON_K3_ROOT",
                                 str(ROOT / "tests/support/glon-worlds-w5.7.3")))
CERT = ROOT / "tests" / "https-g1" / ".cert" / "server.pem"
FAILS = []


def fail(m):
    print("FAIL:", m); FAILS.append(m)


def ok(m):
    print("PASS:", m)


def expect(label, cond, detail=""):
    ok(label) if cond else fail(label + (" " + str(detail) if detail else ""))


def request(method, path, body=None, headers=None, timeout=30):
    c = http.client.HTTPSConnection(HOST, PORT,
                                    context=ssl._create_unverified_context(),
                                    timeout=timeout)
    try:
        c.request(method, path, body, headers or {})
        r = c.getresponse()
        return r.status, dict(r.getheaders()), r.read()
    finally:
        c.close()


def retry(fn, attempts=80, delay=0.05):
    for _ in range(attempts):
        res = fn()
        if res[0] != 503 or b"authentication busy" not in res[2]:
            return res
        time.sleep(delay)
    return res


def wait_port(timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        try:
            socket.create_connection((HOST, PORT), timeout=0.3).close()
            return True
        except OSError:
            time.sleep(0.05)
    return False


class Server:
    def __init__(self, io, app, log, threads):
        self.log_path = log
        self.out = open(log, "a+")
        self.proc = subprocess.Popen(
            [str(ROOT / "glon"), "--host-bridge", "native", "--http-tasks",
             "--http-threads", str(threads), "--http-bind", HOST,
             "--http-cert", str(CERT), "--io-root", str(io),
             "--allow-file-read", "--allow-file-write",
             "--http-timeout-ms", "30000", "--http-max-body", "4096",
             "--http-report",
             str(ROOT / "modules/web.glon"), str(ROOT / "modules/json.glon"),
             str(app)],
            cwd=str(ROOT), stdout=self.out, stderr=subprocess.STDOUT,
            text=True, start_new_session=True)
        if not wait_port():
            self.stop()
            raise SystemExit("server did not start:\n" + tail(log))

    def alive(self):
        return self.proc.poll() is None

    def stop(self):
        if self.proc.poll() is None:
            try:
                os.killpg(self.proc.pid, signal.SIGTERM)
                self.proc.wait(timeout=10)
            except Exception:
                try:
                    os.killpg(self.proc.pid, signal.SIGKILL)
                except Exception:
                    pass
        self.out.close()

    def report(self):
        text = tail(self.log_path, 20000)
        lines = [x for x in text.splitlines() if "http: requests=" in x]
        return lines[-1] if lines else ""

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
    def __init__(self, name, password="password123"):
        st, h, b = retry(lambda: request(
            "POST", "/api/auth/login",
            json.dumps({"username": name, "password": password}),
            {"Content-Type": "application/json"}))
        if st != 200:
            raise RuntimeError("login %s: %s %s" % (name, st, b[:120]))
        self.csrf = json.loads(b)["csrf"]
        cookie = h.get("Set-Cookie", "")
        tok = [x.strip()[len("gw_session="):] for x in cookie.split(";")
               if x.strip().startswith("gw_session=")]
        self.cookie = "gw_session=" + tok[0]

    def call(self, method, path, body=None, csrf=True):
        h = {"Cookie": self.cookie, "Content-Type": "application/json"}
        if csrf:
            h["X-CSRF-Token"] = self.csrf
        return request(method, path, body, h)


def register(name, display="X"):
    return retry(lambda: request(
        "POST", "/api/auth/register",
        json.dumps({"username": name, "password": "password123",
                    "display_name": display}),
        {"Content-Type": "application/json"}))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--glon", default=str(ROOT / "glon"))
    args = ap.parse_args()
    if not (ROOT / "examples/glon-worlds-g3b/server.glon").exists():
        fail("missing K2 app")
        return 1
    subprocess.run([str(ROOT / "tests/https-g1/make-cert.sh")],
                   check=True, stdout=subprocess.DEVNULL)
    td = pathlib.Path(tempfile.mkdtemp(prefix="k2-m6-"))
    io = td / "io"
    (io / "web").mkdir(parents=True)
    shutil.copyfile(ROOT / "examples/glon-worlds-g3b/web/index.html",
                    io / "web/index.html")
    app = td / "server.glon"
    app.write_text((ROOT / "examples/glon-worlds-g3b/server.glon").read_text()
                   .replace("gw/port: 8443", "gw/port: %d" % PORT))
    log = td / "server.log"
    srv = None
    try:
        srv = Server(io, app, log, 1)
        expect("first registration", register("alice", "Alice")[0] == 201)
        srv.stop()
        for script, extra in (("w5.7-migrate.py", []),
                              ("w5.7e-messages.py", [])):
            r = subprocess.run([sys.executable, str(K3 / "scripts" / script),
                                "--io-root", str(io)] + extra,
                               capture_output=True, text=True)
            expect(script, r.returncode == 0, r.stderr[-200:])
        srv = Server(io, app, log, 4)
        alice = Client("alice")

        big = "a" * 1024
        st, _, body = retry(lambda: alice.call(
            "POST", "/api/messages",
            json.dumps({"text": big, "group": "general"})))
        expect("1024-byte message accepted", st == 201, (st, body[:80]))

        st, _, body = retry(lambda: alice.call(
            "POST", "/api/messages",
            json.dumps({"text": big + "a", "group": "general"})))
        expect("1025-byte message rejected", st == 400, (st, body[:80]))

        long_q = "a" * 1000
        st, _, body = retry(lambda: alice.call(
            "GET", "/api/groups?users=1&q=" + long_q))
        expect("1000-byte query accepted", st == 200, (st, body[:80]))

        many = "&x=" * 200
        st, _, body = retry(lambda: alice.call(
            "GET", "/api/groups?users=1&q=" + many))
        expect("200-separator query controlled", st in (200, 400), (st, body[:80]))

        st, _, body = retry(lambda: alice.call(
            "GET", "/api/groups?users=1&q=%zz"))
        expect("malformed query handled", st == 200, (st, body[:80]))

        st, _, body = register(" " * 1000, "Blank")
        expect("1000-space username rejected", st == 400, (st, body[:80]))
        st, _, body = register("x" * 65, "Long")
        expect("65-byte username rejected", st == 400, (st, body[:80]))

        expect("server alive after boundaries", srv.alive())
        st, _, _ = request("GET", "/")
        expect("homepage still served", st == 200)
    finally:
        if srv is not None:
            rss = srv.peak_rss_kb()
            if srv.alive():
                srv.stop()
            if rss:
                print("MEASURE: server peak RSS (VmHWM) = %d KiB" % rss)
            report = srv.report()
            if report:
                print("MEASURE:", report)
                if " errors=0 " not in report:
                    fail("server reported errors: " + report)
        if FAILS:
            print("--- server log tail ---")
            print(tail(log, 4000))

    import sqlite3
    try:
        conn = sqlite3.connect(str(io / "users.db"))
        row = conn.execute(
            "SELECT author,length(text) FROM messages WHERE text LIKE 'a%' "
            "ORDER BY length(text) DESC LIMIT 1").fetchone()
        conn.close()
        expect("boundary message persisted", row == ("alice", 1024), row)
    except Exception as e:
        fail("database check: %s" % e)

    if FAILS:
        print("kept fixture:", td)
    else:
        shutil.rmtree(td, ignore_errors=True)
    print("M6_LARGE_INPUTS PASS" if not FAILS else "M6_LARGE_INPUTS FAIL")
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
