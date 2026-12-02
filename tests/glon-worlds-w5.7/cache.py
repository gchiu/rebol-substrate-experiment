#!/usr/bin/env python3
"""W5.7.3 hotfix: the session cache must stay bounded.

Before hotfix.2, gw/auth-cache was a cons list whose length check used
block-len (always 2), so gw/auth-cache-get recursed once per cached token and
exhausted the task return stack at IP=9954.  This test fills the old cache
window (128 successful logins), then uses the oldest token.
"""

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

ROOT = pathlib.Path(__file__).resolve().parents[2]
K3 = pathlib.Path(os.environ.get("GLON_K3_ROOT", str(ROOT / "tests/support/glon-worlds-w5.7.3")))
APP = ROOT / "examples/glon-worlds-g3b/server.glon"
WEB = ROOT / "examples/glon-worlds-g3b/web"
CERT = ROOT / "tests/https-g1/.cert/server.pem"
GLON = pathlib.Path(os.environ.get("GLON_BIN", ROOT / "glon"))
LIBS = [str(ROOT / "modules/web.glon"), str(ROOT / "modules/json.glon")]
HOST = "127.0.0.1"
PORT = 8586
LOGINS = 128
FAILS = []


def fail(message):
    print("FAIL:", message)
    FAILS.append(message)


def ok(message):
    print("PASS:", message)


def expect(label, condition, detail=""):
    if condition:
        ok(label)
    else:
        fail(label + (" " + str(detail) if detail else ""))


def request(method, path, body=None, headers=None):
    connection = http.client.HTTPSConnection(
        HOST, PORT, context=ssl._create_unverified_context(), timeout=30)
    try:
        connection.request(method, path, body, headers or {})
        response = connection.getresponse()
        return response.status, dict(response.getheaders()), response.read()
    finally:
        connection.close()


def wait_port(timeout=25):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            socket.create_connection((HOST, PORT), timeout=0.3).close()
            return True
        except OSError:
            time.sleep(0.05)
    return False


class Server:
    def __init__(self, io, log, app):
        self.log = log
        self.out = open(log, "a+")
        self.proc = subprocess.Popen([
            str(GLON), "--host-bridge", "native", "--http-tasks", "--http-threads", "3",
            "--http-bind", HOST, "--http-cert", str(CERT),
            "--io-root", str(io), "--allow-file-read", "--allow-file-write",
            "--http-timeout-ms", "30000", "--http-max-body", "4096"] + LIBS + [str(app)],
            cwd=str(ROOT), stdout=self.out, stderr=subprocess.STDOUT,
            text=True, start_new_session=True)
        if not wait_port():
            trace = pathlib.Path(log).read_text()
            self.stop()
            fail("server did not start: " + trace[-400:])
            raise SystemExit(1)

    def stop(self):
        if self.proc.poll() is None:
            try:
                os.killpg(self.proc.pid, signal.SIGTERM)
                self.proc.wait(timeout=8)
            except Exception:
                try:
                    os.killpg(self.proc.pid, signal.SIGKILL)
                except Exception:
                    pass
        self.out.close()


def login():
    status, headers, body = request("POST", "/api/auth/login", json.dumps({
        "username": "alice", "password": "password123"
    }), {"Content-Type": "application/json"})
    if status != 200:
        raise SystemExit("login: %s %s" % (status, body[:100]))
    return (headers.get("Set-Cookie") or "").split(";", 1)[0]


def main():
    if not all(p.exists() for p in (GLON, CERT, APP, WEB / "index.html",
                                    WEB / "app-admin.js")):
        fail("missing binary, certificate, app or assets")
        return 1
    subprocess.run([str(ROOT / "tests/https-g1/make-cert.sh")],
                   check=True, stdout=subprocess.DEVNULL)
    td = pathlib.Path(tempfile.mkdtemp(prefix="w573cache-"))
    io = td / "io"
    (io / "web").mkdir(parents=True)
    for name in ("index.html", "app.css", "app-admin.js"):
        shutil.copyfile(WEB / name, io / "web" / name)
    app = td / "server.glon"
    app.write_text(APP.read_text().replace("gw/port: 8443", "gw/port: %d" % PORT))
    log = td / "log"
    srv = None
    try:
        srv = Server(io, log, app)
        status, _, body = request("POST", "/api/auth/register", json.dumps({
            "username": "alice", "password": "password123", "display_name": "Alice"
        }), {"Content-Type": "application/json"})
        expect("first administrator registration", status == 201, (status, body[:100]))

        cookies = []
        started = time.time()
        for i in range(LOGINS):
            try:
                cookies.append(login())
            except SystemExit as exc:
                fail("login %d failed: %s" % (i, exc))
                break
        expect("128 successful logins", len(cookies) == LOGINS, len(cookies))
        expect("server alive after login burst", srv.proc.poll() is None)
        print("login burst: %.1fs" % (time.time() - started))

        for index in (0, 1, 64, LOGINS - 1):
            try:
                status, _, body = request("GET", "/api/auth/session", None, {
                    "Cookie": cookies[index], "Accept": "application/json"
                })
                expect("cache token %d survives" % index, status == 200,
                       (status, body[:100]))
            except Exception as exc:
                fail("cache token %d disconnected: %r" % (index, exc))
            expect("server alive after token %d" % index, srv.proc.poll() is None)
    finally:
        if srv is not None:
            try:
                srv.stop()
            except Exception:
                pass
        shutil.rmtree(td, ignore_errors=True)
    print("W5.7.3_CACHE PASS" if not FAILS else "W5.7.3_CACHE FAIL")
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
