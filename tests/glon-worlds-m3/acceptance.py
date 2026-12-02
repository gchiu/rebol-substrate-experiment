#!/usr/bin/env python3
"""K2 M3: run the W5.7 application on the K2 runtime.

Single-worker, synchronous HTTP with the native host bridge and prepump for
SQLite/security/file callbacks.  Uses a disposable database and web assets;
never touches a production database.  The K3 worktree is read-only input for
the application source, web assets and the Phase A migration script.
"""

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
DEFAULT_PORT = 8591
ROOT = pathlib.Path(__file__).resolve().parents[2]
K3_DEFAULT = ROOT / "tests/support/glon-worlds-w5.7.3"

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


def request(port, method, path, body=None, headers=None, timeout=30):
    conn = http.client.HTTPSConnection(
        HOST, port, context=ssl._create_unverified_context(), timeout=timeout)
    try:
        conn.request(method, path, body, headers or {})
        resp = conn.getresponse()
        return resp.status, dict(resp.getheaders()), resp.read()
    finally:
        conn.close()


def wait_port(port, timeout=25):
    end = time.time() + timeout
    while time.time() < end:
        try:
            socket.create_connection((HOST, port), timeout=0.3).close()
            return True
        except OSError:
            time.sleep(0.05)
    return False


class Server:
    def __init__(self, glon, port, io_root, libs, app, log):
        self.log = open(log, "a+")
        self.proc = subprocess.Popen(
            [str(glon), "--host-bridge", "native",
             "--http-bind", HOST, "--http-cert", str(CERT),
             "--io-root", str(io_root), "--allow-file-read", "--allow-file-write",
             "--http-timeout-ms", "30000", "--http-max-body", "4096"]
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
                self.proc.wait(timeout=10)
            except Exception:
                try:
                    os.killpg(self.proc.pid, signal.SIGKILL)
                except Exception:
                    pass
        self.log.close()
        return self.proc.returncode


def tail(path, n=2000):
    try:
        return pathlib.Path(path).read_text()[-n:]
    except OSError:
        return ""


class Client:
    def __init__(self, port, name, password="password123"):
        status, headers, body = request(
            port, "POST", "/api/auth/login",
            json.dumps({"username": name, "password": password}),
            {"Content-Type": "application/json"})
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


CERT = ROOT / "tests" / "https-g1" / ".cert" / "server.pem"


def register(port, name, display=None):
    return request(
        port, "POST", "/api/auth/register",
        json.dumps({"username": name, "password": "password123",
                    "display_name": display if display is not None else name}),
        {"Content-Type": "application/json"})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--glon", default=str(ROOT / "glon"))
    ap.add_argument("--k3", default=str(K3_DEFAULT))
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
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

    td = pathlib.Path(tempfile.mkdtemp(prefix="k2-m3-w57-"))
    io = td / "io"
    (io / "web").mkdir(parents=True)
    for name in ("index.html", "app.css", "app-admin.js"):
        shutil.copyfile(web / name, io / "web" / name)
    app = td / "server.glon"
    app.write_text(app_src.read_text().replace("gw/port: 8443", "gw/port: %d" % args.port))
    log = td / "server.log"
    srv = None
    try:
        srv = Server(args.glon, args.port, io, libs, app, log)
        status, headers, body = request(args.port, "GET", "/")
        expect("homepage delivered", status == 200 and b"Glon Worlds" in body,
               (status, body[:80]))
        expect("homepage content type", headers.get("Content-Type", "").startswith("text/html"),
               headers.get("Content-Type"))
        status, _, body = register(args.port, "alice", "Alice")
        expect("first user registration", status == 201, (status, body[:120]))
        srv.stop()

        migration = subprocess.run(
            [sys.executable, str(migrate), "--io-root", str(io)],
            capture_output=True, text=True)
        expect("Phase A migration", migration.returncode == 0,
               migration.stderr[-300:])
        messages_migration = subprocess.run(
            [sys.executable, str(migrate_messages), "--io-root", str(io)],
            capture_output=True, text=True)
        expect("messages schema migration", messages_migration.returncode == 0,
               messages_migration.stderr[-300:])

        srv = Server(args.glon, args.port, io, libs, app, log)

        status, _, body = request(
            args.port, "POST", "/api/auth/login",
            json.dumps({"username": "alice", "password": "wrong-password"}),
            {"Content-Type": "application/json"})
        expect("wrong password rejected", status == 401, status)

        alice = Client(args.port, "alice")
        status, _, body = alice.call("GET", "/api/auth/session")
        expect("session preserved", status == 200 and b"alice" in body,
               (status, body[:120]))

        status, _, body = alice.call("GET", "/api/messages?group=general")
        expect("message list before post", status == 200, (status, body[:120]))

        status, _, body = alice.call(
            "POST", "/api/messages",
            json.dumps({"text": "no csrf", "group": "general"}), csrf=False)
        expect("CSRF protection preserved", status == 403, (status, body[:80]))

        unique = "M3 K2 message %d" % int(time.time())
        status, _, body = alice.call(
            "POST", "/api/messages",
            json.dumps({"text": unique, "group": "general"}))
        expect("authenticated message post", status == 201, (status, body[:160]))

        status, _, body = alice.call("GET", "/api/messages?group=general")
        expect("message retrieval", status == 200 and unique.encode() in body,
               (status, body[:200]))

        status, _, body = register(args.port, "Bob", "Bob")
        expect("second user registration", status == 201, (status, body[:120]))
        bob = Client(args.port, "bob")
        status, _, body = bob.call("GET", "/api/messages?group=general")
        expect("second user reads messages", status == 200 and unique.encode() in body,
               (status, body[:200]))

        status, _, _ = request(args.port, "GET", "/")
        expect("server healthy after requests", status == 200 and srv.alive(), status)
    finally:
        if srv is not None and srv.alive():
            srv.stop()
        if FAILS:
            print("--- server log tail ---")
            print(tail(log, 4000))

    # Verify the disposable database kept the W5.7 schema and records.
    import sqlite3
    db = io / "users.db"
    try:
        conn = sqlite3.connect(str(db))
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
        print("DB tables:", tables)
        schema = conn.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
        migrated = conn.execute("SELECT value FROM meta WHERE key='messages_migrated'").fetchone()
        alice_row = conn.execute("SELECT id,username FROM users WHERE username='alice'").fetchone()
        row = conn.execute("SELECT author,text FROM messages ORDER BY id DESC LIMIT 1").fetchone()
        conn.close()
        expect("schema version preserved", schema == ("w5.7a",), schema)
        expect("messages migration preserved", migrated == ("w5.7e",), migrated)
        expect("first user id preserved", alice_row == (1, "alice"), alice_row)
        expect("message persisted", row is not None and row[0] == "alice"
               and row[1].startswith("M3 K2 message"), row)
    except Exception as e:
        fail("database check: %s" % e)

    if FAILS:
        print("kept disposable dir:", td)
    else:
        shutil.rmtree(td, ignore_errors=True)
    print("K2_W57_M3 PASS" if not FAILS else "K2_W57_M3 FAIL")
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
