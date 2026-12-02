#!/usr/bin/env python3
"""M11A: conventional 32-row pagination through the real W5.7 routes.

For each of groups, members, admin users and invitations, seed a disposable
database with 0, 1, 32, 33 or 64 distinct records and request offset=0, 32 and
64.  Every response must be 200, report has_more correctly, and the union of the
pages must equal the expected set with no omissions or duplicates.

The same test also covers the non-admin groups/members SQL shapes.
"""

import http.client
import json
import os
import pathlib
import shutil
import signal
import socket
import sqlite3
import ssl
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
K3 = pathlib.Path(os.environ.get("GLON_K3_ROOT",
                                 str(ROOT / "tests/support/glon-worlds-w5.7.3")))
APP = ROOT / "examples/glon-worlds-g3b/server.glon"
WEB = ROOT / "examples/glon-worlds-g3b/web"
CERT = ROOT / "tests/https-g1/.cert/server.pem"
GLON = pathlib.Path(os.environ.get("GLON_BIN", ROOT / "glon"))
LIBS = [str(ROOT / "modules/web.glon"), str(ROOT / "modules/json.glon")]
HOST = "127.0.0.1"
PORT = 8591
COUNTS = (0, 1, 32, 33, 64)
FAILS = []
PEAK_RSS = []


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
    c = http.client.HTTPSConnection(
        HOST, PORT, context=ssl._create_unverified_context(), timeout=20)
    try:
        c.request(method, path, body, headers or {})
        r = c.getresponse()
        return r.status, dict(r.getheaders()), r.read()
    finally:
        c.close()


def wait_port(timeout=25):
    end = time.time() + timeout
    while time.time() < end:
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
            str(GLON), "--host-bridge", "native", "--http-tasks",
            "--http-threads", "3", "--http-bind", HOST,
            "--http-cert", str(CERT), "--io-root", str(io),
            "--allow-file-read", "--allow-file-write",
            "--http-timeout-ms", "30000", "--http-max-body", "4096",
        ] + LIBS + [str(app)], cwd=str(ROOT), stdout=self.out,
            stderr=subprocess.STDOUT, text=True, start_new_session=True)
        if not wait_port():
            trace = pathlib.Path(log).read_text()
            self.stop()
            fail("server did not start: " + trace[-600:])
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

    def peak_rss_kib(self):
        try:
            for line in pathlib.Path("/proc/%d/status" % self.proc.pid).read_text().splitlines():
                if line.startswith("VmHWM:"):
                    return int(line.split()[1])
        except (OSError, ValueError):
            pass
        return -1


class Client:
    def __init__(self, name, password="password123"):
        status, headers, body = request(
            "POST", "/api/auth/login",
            json.dumps({"username": name, "password": password}),
            {"Content-Type": "application/json"})
        if status != 200:
            raise SystemExit("login %s: %s %s" % (name, status, body[:100]))
        self.csrf = json.loads(body)["csrf"]
        cookie = headers.get("Set-Cookie") or ""
        token = [x.strip()[len("gw_session="):] for x in cookie.split(";")
                 if x.strip().startswith("gw_session=")][0]
        self.cookie = "gw_session=" + token

    def get(self, path):
        return request("GET", path, None, {"Cookie": self.cookie})


def register(name, display=None):
    return request(
        "POST", "/api/auth/register",
        json.dumps({"username": name, "password": "password123",
                    "display_name": display if display is not None else name}),
        {"Content-Type": "application/json"})


def jbody(response):
    status, _, body = response
    try:
        return status, json.loads(body)
    except ValueError:
        return status, None


def db(path):
    return sqlite3.connect(str(path))


def reset_groups(io, n):
    c = db(io / "users.db")
    try:
        c.execute("DELETE FROM group_members")
        c.execute("DELETE FROM media_groups")
        c.execute("DELETE FROM groups")
        bob = c.execute("SELECT id FROM users WHERE username='bob'").fetchone()
        for i in range(n):
            c.execute(
                "INSERT INTO groups(slug,name,description,created_at,archived_at,"
                "created_by) VALUES(?,?,?,?,NULL,1)",
                ("g%03d" % i, "Group %03d" % i, "desc %03d" % i,
                 "2026-01-01T00:00:00Z"))
        if bob and n:
            for gid in [r[0] for r in c.execute("SELECT id FROM groups")]:
                c.execute(
                    "INSERT OR IGNORE INTO group_members(group_id,user_id,role,"
                    "joined_at,added_by) VALUES(?,?,'member',"
                    "'2026-01-01T00:00:00Z',1)", (gid, bob[0]))
        c.commit()
        expected = {r[0] for r in c.execute("SELECT slug FROM groups")}
        return expected
    finally:
        c.close()


def reset_members(io, n):
    c = db(io / "users.db")
    try:
        c.execute("DELETE FROM group_members")
        c.execute("DELETE FROM media_groups")
        c.execute("DELETE FROM groups")
        gid = c.execute(
            "INSERT INTO groups(slug,name,description,created_at,archived_at,"
            "created_by) VALUES('mtest','Members','','2026-01-01T00:00:00Z',NULL,1)"
        ).lastrowid
        users = []
        if n:
            bob = c.execute("SELECT id,username FROM users WHERE username='bob'").fetchone()
            if bob:
                users.append(bob)
            for i in range(n - len(users)):
                uid = c.execute(
                    "INSERT INTO users(username,display_name,role,status,created_at) "
                    "VALUES(?,?,?,'active','2026-01-01T00:00:00Z')",
                    ("m%03d" % i, "Member %03d" % i, "user")).lastrowid
                users.append((uid, "m%03d" % i))
            for uid, _ in users:
                c.execute(
                    "INSERT INTO group_members(group_id,user_id,role,joined_at,"
                    "added_by) VALUES(?,?,'member','2026-01-01T00:00:00Z',1)",
                    (gid, uid))
        c.commit()
        expected = {r[0] for r in c.execute(
            "SELECT u.username FROM group_members gm JOIN users u ON u.id=gm.user_id "
            "WHERE gm.group_id=?", (gid,))}
        return expected
    finally:
        c.close()


def reset_users(io, n):
    c = db(io / "users.db")
    try:
        c.execute("DELETE FROM group_members")
        if n == 1:
            c.execute("DELETE FROM users WHERE username <> 'alice'")
        elif n >= 2:
            c.execute("DELETE FROM users WHERE username NOT IN ('alice','bob')")
            for i in range(n - 2):
                c.execute(
                    "INSERT INTO users(username,display_name,role,status,created_at) "
                    "VALUES(?,?,?,'active','2026-01-01T00:00:00Z')",
                    ("p%03d" % i, "Person %03d" % i, "user"))
        # n == 0 keeps the administrator login; the route is queried with a
        # filter that matches nothing.
        c.commit()
        if n == 0:
            return set()
        return {r[0] for r in c.execute("SELECT username FROM users")}
    finally:
        c.close()


def reset_invites(io, n):
    c = db(io / "users.db")
    try:
        c.execute("DELETE FROM auth_invites")
        for i in range(n):
            c.execute(
                "INSERT INTO auth_invites(code_hash,label,created_at,expires_at,"
                "used_at,used_by,group_id,revoked_at) VALUES(?,?,?,?,NULL,NULL,NULL,NULL)",
                ("hash%03d" % i, "Invite %03d" % i, 1700000000, 1900000000))
        c.commit()
        return {r[0] for r in c.execute("SELECT id FROM auth_invites")}
    finally:
        c.close()


def get_page(client, path, list_key, offset):
    sep = "&" if "?" in path else "?"
    status, data = jbody(client.get(path + sep + "offset=%d" % offset))
    if status != 200 or not isinstance(data, dict):
        return status, None, None, data
    rows = data.get(list_key)
    return status, rows, data.get("has_more"), data


def check_pages(label, client, path, list_key, item_key, expected, n):
    status, p0, m0, data = get_page(client, path, list_key, 0)
    expect(label + " offset=0 HTTP 200", status == 200, (status, data))
    expect(label + " offset=0 length " + str(min(n, 32)),
           isinstance(p0, list) and len(p0) == min(n, 32),
           (len(p0) if isinstance(p0, list) else p0, data))
    expect(label + " offset=0 has_more", m0 == (n > 32), (m0, n))

    status, p32, m32, data = get_page(client, path, list_key, 32)
    expect(label + " offset=32 HTTP 200", status == 200, (status, data))
    expect(label + " offset=32 length " + str(max(0, min(n - 32, 32))),
           isinstance(p32, list) and len(p32) == max(0, min(n - 32, 32)),
           (len(p32) if isinstance(p32, list) else p32, data))
    expect(label + " offset=32 has_more", m32 == (n > 64), (m32, n))

    status, p64, m64, data = get_page(client, path, list_key, 64)
    expect(label + " offset=64 HTTP 200", status == 200, (status, data))
    expect(label + " offset=64 empty", isinstance(p64, list) and len(p64) == max(0, n - 64),
           (len(p64) if isinstance(p64, list) else p64, data))
    expect(label + " offset=64 has_more false", m64 is False, (m64, n))

    if not all(isinstance(x, list) for x in (p0, p32, p64)):
        return
    union = p0 + p32 + p64
    keys = [item.get(item_key) for item in union]
    expect(label + " no duplicate records", len(keys) == len(set(keys)),
           (len(keys), len(set(keys))))
    expect(label + " complete coverage", set(keys) == expected,
           (sorted(set(keys))[:5], sorted(expected)[:5]))
    expect(label + " total records", len(union) == n, (len(union), n))


def run_case(name, io, app, seed, n, paths):
    expected = seed(io, n)
    srv = Server(io, io.parent / "log", app)
    try:
        alice = Client("alice")
        for label, path, list_key, item_key, client in paths(alice):
            check_pages("%s n=%d %s" % (name, n, label), client, path,
                        list_key, item_key, expected, n)
        expect("%s n=%d server alive" % (name, n), srv.proc.poll() is None,
               srv.proc.returncode)
        PEAK_RSS.append(srv.peak_rss_kib())
    finally:
        srv.stop()
        text = (io.parent / "log").read_text(errors="replace")
        for marker in ("[dump]", "uncaught", "machine stack-exhausted",
                       "sqlite/reply: ** halted"):
            if marker in text:
                fail("%s n=%d log contains %s" % (name, n, marker))


def main():
    if not all(p.exists() for p in (GLON, CERT, APP, WEB / "index.html",
                                    WEB / "app-admin.js")):
        fail("missing binary, certificate, app or assets")
        return 1
    subprocess.run([str(ROOT / "tests/https-g1/make-cert.sh")],
                   check=True, stdout=subprocess.DEVNULL)
    root = pathlib.Path(tempfile.mkdtemp(prefix="m11a-pages-"))
    app = root / "server.glon"
    app.write_text(APP.read_text().replace("gw/port: 8443", "gw/port: %d" % PORT))
    base_io = root / "base-io"
    (base_io / "web").mkdir(parents=True)
    for name in ("index.html", "app.css", "app-admin.js"):
        shutil.copyfile(WEB / name, base_io / "web" / name)
    srv = None
    try:
        srv = Server(base_io, root / "base-log", app)
        expect("first administrator registration", register("alice", "Alice")[0] == 201)
        expect("second user registration", register("bob", "Bob")[0] == 201)
        srv.stop()
        srv = None
        for cmd in (
            [sys.executable, str(K3 / "scripts/w5.7-migrate.py"),
             "--io-root", str(base_io)],
            [sys.executable, str(K3 / "scripts/w5.7.3-invites.py"),
             "--io-root", str(base_io), "--apply"],
        ):
            r = subprocess.run(cmd, capture_output=True, text=True)
            expect("migration %s" % pathlib.Path(cmd[1]).name, r.returncode == 0,
                   r.stdout[-200:] + r.stderr[-200:])

        def copy_io(tag):
            d = root / ("case-" + tag)
            shutil.copytree(base_io, d / "io")
            return d / "io"

        for n in COUNTS:
            io = copy_io("groups-%d" % n)
            run_case("groups", io, app, reset_groups, n,
                     lambda alice: [
                         ("admin", "/api/groups", "groups", "slug", alice),
                         ("member", "/api/groups", "groups", "slug", Client("bob")),
                     ])

        for n in COUNTS:
            io = copy_io("members-%d" % n)
            def member_paths(alice, n=n):
                paths = [("admin", "/api/groups?members=mtest", "members", "username", alice)]
                if n > 0:
                    paths.append(("member", "/api/groups?members=mtest",
                                  "members", "username", Client("bob")))
                return paths
            run_case("members", io, app, reset_members, n, member_paths)

        for n in COUNTS:
            io = copy_io("users-%d" % n)
            path = "/api/groups?users=1&q=" if n > 0 else "/api/groups?users=1&q=zzz"
            run_case("users", io, app, reset_users, n,
                     lambda alice, path=path: [("admin", path, "users", "username", alice)])

        for n in COUNTS:
            io = copy_io("invites-%d" % n)
            run_case("invitations", io, app, reset_invites, n,
                     lambda alice: [("admin", "/api/invites", "invitations", "id", alice)])
    finally:
        if srv is not None:
            try:
                srv.stop()
            except Exception:
                pass
        shutil.rmtree(root, ignore_errors=True)

    if PEAK_RSS:
        print("MEASURE: max server peak RSS = %d KiB" % max(PEAK_RSS))
    print("M11A_PAGINATION PASS" if not FAILS else "M11A_PAGINATION FAIL")
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
