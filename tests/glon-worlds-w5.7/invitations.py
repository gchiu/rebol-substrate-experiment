#!/usr/bin/env python3
"""W5.7.3: administrator invitations, redemption, expiry, revocation and groups."""

import hashlib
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
from urllib.parse import quote

ROOT = pathlib.Path(__file__).resolve().parents[2]
K3 = pathlib.Path(os.environ.get("GLON_K3_ROOT", str(ROOT / "tests/support/glon-worlds-w5.7.3")))
APP = ROOT / "examples/glon-worlds-g3b/server.glon"
WEB = ROOT / "examples/glon-worlds-g3b/web"
CERT = ROOT / "tests/https-g1/.cert/server.pem"
GLON = pathlib.Path(os.environ.get("GLON_BIN", ROOT / "glon"))
LIBS = [str(ROOT / "modules/web.glon"), str(ROOT / "modules/json.glon")]
MIGRATE = K3 / "scripts/w5.7.3-invites.py"
HOST = "127.0.0.1"
PORT = 8584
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
        HOST, PORT, context=ssl._create_unverified_context(), timeout=20)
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


class Client:
    def __init__(self, name, password="password123"):
        status, headers, body = request("POST", "/api/auth/login", json.dumps({
            "username": name, "password": password
        }), {"Content-Type": "application/json"})
        if status != 200:
            raise SystemExit("login %s: %s %s" % (name, status, body[:100]))
        self.csrf = json.loads(body)["csrf"]
        cookie = headers.get("Set-Cookie") or ""
        token = [x.strip()[len("gw_session="):] for x in cookie.split(";")
                 if x.strip().startswith("gw_session=")][0]
        self.cookie = "gw_session=" + token

    def call(self, method, path, body=None, csrf=True):
        headers = {"Cookie": self.cookie, "Content-Type": "application/json"}
        if csrf:
            headers["X-CSRF-Token"] = self.csrf
        return request(method, path, body, headers)


def jbody(response):
    status, _, body = response
    try:
        return status, json.loads(body)
    except ValueError:
        return status, None


def register(name, invite=None, display=None):
    payload = {
        "username": name,
        "password": "password123",
        "display_name": display if display is not None else name,
    }
    if invite is not None:
        payload["invite"] = invite
    return request("POST", "/api/auth/register", json.dumps(payload),
                   {"Content-Type": "application/json"})


def group_post(client, payload):
    return client.call("POST", "/api/groups", json.dumps(payload))


def invite_post(client, payload):
    return client.call("POST", "/api/invites", json.dumps(payload))


def create_invite(client, label="Invite", days=7, group=""):
    status, data = jbody(invite_post(client, {
        "action": "create", "label": label, "days": days, "group": group
    }))
    return status, data


def invite_rows(db):
    connection = sqlite3.connect(str(db))
    try:
        return connection.execute(
            "SELECT id,code_hash,label,created_at,expires_at,used_at,used_by,"
            "group_id,revoked_at FROM auth_invites ORDER BY id").fetchall()
    finally:
        connection.close()


def migration_test(tmp):
    db = tmp / "legacy.db"
    conn = sqlite3.connect(str(db))
    conn.executescript("""
        CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE groups(id INTEGER PRIMARY KEY AUTOINCREMENT,
            slug TEXT NOT NULL UNIQUE COLLATE NOCASE, name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL,
            archived_at TEXT, created_by INTEGER);
        CREATE TABLE users(id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE COLLATE NOCASE,
            display_name TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'user',
            status TEXT NOT NULL DEFAULT 'active', created_at TEXT NOT NULL);
        CREATE TABLE auth_invites(id INTEGER PRIMARY KEY AUTOINCREMENT,
            code_hash TEXT NOT NULL UNIQUE, label TEXT NOT NULL,
            created_at INTEGER NOT NULL, expires_at INTEGER NOT NULL,
            used_at INTEGER, used_by INTEGER);
    """)
    conn.execute("INSERT INTO meta VALUES('schema_version','w5.7a')")
    conn.execute("INSERT INTO groups(slug,name,created_at) VALUES('general','general','2026-01-01')")
    conn.execute("INSERT INTO auth_invites(code_hash,label,created_at,expires_at) "
                 "VALUES('legacyhash','legacy',1,9999999999)")
    conn.commit()
    conn.close()

    verify = subprocess.run([sys.executable, str(MIGRATE), "--db", str(db), "--verify"],
                            capture_output=True, text=True)
    expect("legacy verify refuses unmigrated schema", verify.returncode != 0,
           verify.stdout + verify.stderr)
    apply = subprocess.run([sys.executable, str(MIGRATE), "--db", str(db), "--apply"],
                           capture_output=True, text=True)
    expect("legacy additive migration applies", apply.returncode == 0,
           apply.stdout + apply.stderr)
    connection = sqlite3.connect(str(db))
    cols = {row[1] for row in connection.execute("PRAGMA table_info(auth_invites)")}
    rows = connection.execute(
        "SELECT id,code_hash,label,used_at,revoked_at FROM auth_invites").fetchall()
    meta = connection.execute(
        "SELECT value FROM meta WHERE key='invite_schema'").fetchone()
    connection.close()
    expect("migration adds group_id", "group_id" in cols, cols)
    expect("migration adds revoked_at", "revoked_at" in cols, cols)
    expect("migration preserves invite rows", rows == [(1, "legacyhash", "legacy", None, None)], rows)
    expect("migration records invite_schema", meta == ("w5.7.3",), meta)
    expect("migration writes a backup",
           len(list(tmp.glob("legacy.db.w5.7.3-backup-*"))) == 1)
    again = subprocess.run([sys.executable, str(MIGRATE), "--db", str(db), "--apply"],
                           capture_output=True, text=True)
    expect("migration is idempotent", again.returncode == 0 and
           "already at w5.7.3" in again.stdout, again.stdout[-200:])
    verify2 = subprocess.run([sys.executable, str(MIGRATE), "--db", str(db), "--verify"],
                             capture_output=True, text=True)
    expect("migration verify passes", verify2.returncode == 0, verify2.stderr)


def main():
    if not all(p.exists() for p in (GLON, CERT, APP, WEB / "index.html",
                                    WEB / "app-admin.js", MIGRATE)):
        fail("missing binary, certificate, app, asset or migration")
        return 1
    subprocess.run([str(ROOT / "tests/https-g1/make-cert.sh")],
                   check=True, stdout=subprocess.DEVNULL)
    td = pathlib.Path(tempfile.mkdtemp(prefix="w573-"))
    migration_test(td)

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
        expect("first administrator registration", register("alice", display="Alice")[0] == 201)
        srv.stop()

        phase_a = subprocess.run(
            [sys.executable, str(K3 / "scripts/w5.7-migrate.py"),
             "--io-root", str(io)], capture_output=True, text=True)
        expect("W5.7a group schema migration", phase_a.returncode == 0,
               phase_a.stdout + phase_a.stderr)
        migrate = subprocess.run(
            [sys.executable, str(MIGRATE), "--io-root", str(io), "--apply"],
            capture_output=True, text=True)
        expect("database invite migration", migrate.returncode == 0,
               migrate.stdout + migrate.stderr)
        verify = subprocess.run(
            [sys.executable, str(MIGRATE), "--io-root", str(io), "--verify"],
            capture_output=True, text=True)
        expect("database invite verify", verify.returncode == 0, verify.stderr)

        srv = Server(io, log, app)
        alice = Client("alice")

        # W5.7.3 hotfix: untrusted whitespace must not exhaust the return stack.
        for label, name, password, wanted in (
            ("spaced admin login", "  alice  ", "password123", 200),
            ("1000-space admin login", "alice" + " " * 1000, "password123", 200),
            ("1000-space wrong login", "alice" + " " * 1000, "wrong", 401),
        ):
            try:
                status, _, body = request("POST", "/api/auth/login", json.dumps({
                    "username": name, "password": password
                }), {"Content-Type": "application/json"})
                expect(label, status == wanted, (status, body[:100]))
            except Exception as exc:
                fail(label + " disconnected: " + repr(exc))
            expect("server survives " + label, srv.proc.poll() is None)
        status, data = jbody(alice.call("GET", "/api/groups?users=1&q=" + quote(" " * 100)))
        expect("100-space admin search", status == 200, (status, data))
        status, data = jbody(alice.call("GET", "/api/groups?users=1&q=%zz"))
        expect("malformed query handled", status == 200, (status, data))
        expect("server survives malformed query", srv.proc.poll() is None)
        status, data = jbody(alice.call("GET", "/api/groups?users=1&q=" + quote("a" * 1000)))
        expect("1000-char admin search", status == 200, (status, data))
        expect("server survives 1000-char search", srv.proc.poll() is None)

        status, data = jbody(group_post(alice, {
            "action": "create", "slug": "orchid", "name": "ORCHID"
        }))
        expect("create ORCHID", status == 201, (status, data))

        # Administrator creates an invitation for ORCHID.
        status, data = create_invite(alice, "ORCHID pilot", 7, "orchid")
        expect("create ORCHID invitation", status == 201, (status, data))
        invitation = data.get("invitation", {}) if isinstance(data, dict) else {}
        code = data.get("code", "") if isinstance(data, dict) else ""
        invite_id = invitation.get("id")
        expect("invitation returns one-time code", isinstance(code, str) and len(code) == 48, code)
        expect("invitation link carries code", data.get("link") == "/?invite=" + code,
               data.get("link"))
        expect("invitation group", invitation.get("group") == "orchid", invitation)
        rows = invite_rows(io / "users.db")
        expect("only invitation hash stored",
               rows and rows[0][1] == hashlib.sha256(code.encode()).hexdigest() and
               code not in (io / "users.db").read_bytes().decode("latin1"), rows)
        expect("create response returns the code", data.get("code") == code, data)
        status, data = create_invite(alice, " " * 1000, 7, "")
        expect("1000-space invite label", status == 201, (status, data))
        expect("server survives whitespace invite", srv.proc.poll() is None)

        status, data = jbody(alice.call("GET", "/api/invites"))
        expect("admin invite list", status == 200 and
               any(i.get("id") == invite_id and i.get("status") == "pending" and
                   i.get("group") == "orchid" for i in data.get("invitations", [])), (status, data))
        blob = json.dumps(data)
        expect("invite list exposes no code or hash",
               "code" not in blob and "hash" not in blob, blob[:300])

        # Ordinary user cannot use invitation administration.
        status, data = jbody(register("Bob", invite=code, display="Bob"))
        expect("redeem ORCHID invitation", status == 201, (status, data))
        bob = Client("bob")
        status, data = jbody(bob.call("GET", "/api/invites"))
        expect("ordinary invite list denied", status == 403, (status, data))
        status, data = jbody(invite_post(bob, {
            "action": "create", "label": "x", "days": 7, "group": "orchid"
        }))
        expect("ordinary invite create denied", status == 403, (status, data))
        status, data = jbody(invite_post(bob, {"action": "revoke", "id": invite_id}))
        expect("ordinary invite revoke denied", status == 403, (status, data))

        status, data = jbody(alice.call("GET", "/api/groups?members=orchid"))
        expect("invited user joined ORCHID", status == 200 and
               any(m.get("username") == "Bob" for m in data.get("members", [])), (status, data))
        status, data = jbody(bob.call("GET", "/api/groups"))
        expect("invited user also joined general", status == 200 and
               any(g.get("slug") == "general" for g in data.get("groups", [])), (status, data))

        status, data = jbody(register("bobby", invite=code))
        expect("invitation is single-use", status == 409 and "used" in str(data), (status, data))

        # Expired invitation.
        status, data = create_invite(alice, "Expired", 1, "")
        expired_code = data.get("code", "")
        connection = sqlite3.connect(str(io / "users.db"))
        connection.execute("UPDATE auth_invites SET expires_at=1 WHERE id=?",
                           (data["invitation"]["id"],))
        connection.commit()
        connection.close()
        status, data = jbody(register("Carol", invite=expired_code))
        expect("expired invitation rejected", status == 410 and "expired" in str(data),
               (status, data))

        # Revoked invitation.
        status, data = create_invite(alice, "Revoke me", 7, "")
        revoked_code = data.get("code", "")
        revoked_id = data["invitation"]["id"]
        status, data = jbody(invite_post(alice, {"action": "revoke", "id": revoked_id}))
        expect("revoke pending invitation", status == 200, (status, data))
        status, data = jbody(register("Dave", invite=revoked_code))
        expect("revoked invitation rejected", status == 403 and "revoked" in str(data),
               (status, data))
        status, data = jbody(invite_post(alice, {"action": "revoke", "id": revoked_id}))
        expect("double revoke rejected", status == 409, (status, data))
        status, data = jbody(invite_post(alice, {"action": "revoke", "id": invite_id}))
        expect("used invitation cannot be revoked", status == 409, (status, data))

        # Unknown code.
        status, data = jbody(register("Eve", invite="0" * 48))
        expect("unknown invitation rejected", status == 403 and "invalid" in str(data),
               (status, data))

        # Invalid and archived groups.
        status, data = create_invite(alice, "Missing group", 7, "missing")
        expect("unknown group invitation rejected", status == 404, (status, data))
        status, data = jbody(group_post(alice, {
            "action": "create", "slug": "old", "name": "Old"
        }))
        expect("create old group", status == 201, (status, data))
        status, data = jbody(group_post(alice, {"action": "archive", "slug": "old"}))
        expect("archive old group", status == 200, (status, data))
        status, data = create_invite(alice, "Archived group", 7, "old")
        expect("archived group invitation rejected", status == 409, (status, data))

        # General-only invitation.
        status, data = create_invite(alice, "General only", 7, "")
        general_code = data.get("code", "")
        status, data = jbody(register("Frank", invite=general_code))
        expect("general-only invitation redeems", status == 201, (status, data))
        status, data = jbody(alice.call("GET", "/api/groups?members=orchid"))
        expect("general-only user not in ORCHID", status == 200 and
               not any(m.get("username") == "Frank" for m in data.get("members", [])),
               (status, data))

        status, _ = create_invite(alice, "Still pending", 7, "")
        expect("fresh pending invitation", status == 201, status)
        status, data = jbody(alice.call("GET", "/api/invites"))
        states = {i.get("status") for i in data.get("invitations", [])}
        expect("invite list shows pending, used, expired, revoked",
               {"pending", "used", "expired", "revoked"} <= states, (status, states))
        expect("invite list shows redemption user",
               any(i.get("used_by") == "Bob" for i in data.get("invitations", [])), data)

        # UI and W5.7.2 regression markers.
        pwa = (K3 / "deploy/glon-worlds/pwa/index.html").read_text()
        admin_js = (WEB / "app-admin.js").read_text()
        expect("invite UI section", "Invite user" in admin_js and
               "invite-create" in admin_js and "loadInvites" in admin_js)
        expect("registration link prefill",
               "URLSearchParams(location.search).get(\"invite\")" in pwa)
        expect("invite API route", 'str-eq path "/api/invites"' in APP.read_text())
        expect("W5.7.2 external admin asset", 'src="/app-admin.js"' in pwa)
        sw = (K3 / "deploy/glon-worlds/pwa/sw.js").read_text()
        expect("service-worker cache bumped", 'CACHE_VERSION = "w5.7-c-4"' in sw)
    finally:
        if srv is not None:
            try:
                srv.stop()
            except Exception:
                pass
        shutil.rmtree(td, ignore_errors=True)
    print("W5.7.3_INVITATIONS PASS" if not FAILS else "W5.7.3_INVITATIONS FAIL")
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
