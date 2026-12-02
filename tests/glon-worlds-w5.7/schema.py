#!/usr/bin/env python3
"""W5.7 Phase A: schema migration, preservation, admin gate and rollback."""

import hashlib
import http.client
import json
import os
import pathlib
import shutil
import signal
import socket
import ssl
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
K3 = pathlib.Path(os.environ.get("GLON_K3_ROOT", str(ROOT / "tests/support/glon-worlds-w5.7.3")))
SCRIPT = K3 / "scripts" / "w5.7-migrate.py"
APP = ROOT / "examples" / "glon-worlds-g3b" / "server.glon"
WEB = ROOT / "examples" / "glon-worlds-g3b" / "web" / "index.html"
CERT = ROOT / "tests" / "https-g1" / ".cert" / "server.pem"
GLON = pathlib.Path(os.environ.get("GLON_BIN", ROOT / "glon"))
LIBS = [str(ROOT / "modules" / "web.glon"), str(ROOT / "modules" / "json.glon")]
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
        fail(label + (" " + detail if detail else ""))


def run(io, *args):
    return subprocess.run([sys.executable, str(SCRIPT), "--io-root", str(io)] + list(args),
                          capture_output=True, text=True, timeout=60)


def sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def legacy_db(path):
    conn = sqlite3.connect(str(path))
    conn.executescript("""
        CREATE TABLE users(id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL UNIQUE COLLATE NOCASE, display_name TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'user', status TEXT NOT NULL DEFAULT 'active', created_at TEXT NOT NULL);
        CREATE TABLE user_passwords(user_id INTEGER PRIMARY KEY, algo TEXT NOT NULL, salt TEXT NOT NULL, hash TEXT NOT NULL, n INTEGER NOT NULL, r INTEGER NOT NULL, p INTEGER NOT NULL);
        CREATE TABLE auth_sessions_v2(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, token_hash TEXT NOT NULL UNIQUE, csrf_token TEXT NOT NULL, created_at INTEGER NOT NULL, expires_at INTEGER NOT NULL, revoked_at INTEGER);
        CREATE TABLE auth_invites(id INTEGER PRIMARY KEY AUTOINCREMENT, code_hash TEXT NOT NULL UNIQUE, label TEXT NOT NULL, created_at INTEGER NOT NULL, expires_at INTEGER NOT NULL, used_at INTEGER, used_by INTEGER);
        CREATE TABLE auth_rate(key TEXT PRIMARY KEY, failures INTEGER NOT NULL, expires_at INTEGER NOT NULL);
    """)
    conn.execute("INSERT INTO users(username,display_name,role,status,created_at) VALUES('alice','Alice','user','active','2026-01-01T00:00:00+00:00')")
    conn.execute("INSERT INTO users(username,display_name,role,status,created_at) VALUES('bob','Bob','user','active','2026-01-01T00:00:01+00:00')")
    conn.execute("INSERT INTO user_passwords VALUES(1,'scrypt','s1','h1',16384,8,1)")
    conn.execute("INSERT INTO user_passwords VALUES(2,'scrypt','s2','h2',16384,8,1)")
    conn.execute("INSERT INTO auth_sessions_v2(user_id,token_hash,csrf_token,created_at,expires_at,revoked_at) VALUES(1,'t1','c1',1,9999999999,NULL)")
    conn.execute("INSERT INTO auth_invites(code_hash,label,created_at,expires_at,used_at,used_by) VALUES('usedhash','used',1,9999999999,2,2)")
    conn.execute("INSERT INTO auth_invites(code_hash,label,created_at,expires_at,used_at,used_by) VALUES('newhash','new',1,9999999999,NULL,NULL)")
    conn.execute("INSERT INTO auth_rate(key,failures,expires_at) VALUES('ip:test',1,9999999999)")
    conn.commit()
    conn.close()


def make_io(tmp, name="io"):
    io = tmp / name
    (io / "media" / "tmp").mkdir(parents=True)
    (io / "media" / "pending").mkdir(parents=True)
    legacy_db(io / "users.db")
    a, b, c = "a" * 32, "b" * 32, "c" * 32
    (io / "media" / a).write_bytes(b"image-a")
    (io / "media" / b).write_bytes(b"image-b")
    (io / "media" / "tmp" / "junk").write_bytes(b"tmp")
    (io / "media" / "pending" / "junk").write_bytes(b"pending")
    (io / "media" / "nothex").write_bytes(b"ignore")
    msgs = [
        {"id": 1, "author": "alice", "text": "one", "created_at": "2026-01-01T00:00:00Z",
         "group": "general", "user_id": 1, "legacy": True, "preview": None, "reply": None,
         "preview_pending": False, "youtube": None, "image": {"id": a, "url": "/media/" + a},
         "html": "<p>one</p>"},
        {"id": 2, "author": "bob", "text": "two", "created_at": "2026-01-01T00:00:01Z",
         "group": "general", "user_id": 2, "legacy": True,
         "preview": {"url": "https://example.com", "host": "example.com", "title": "T",
                     "description": "D", "image": b},
         "reply": None, "preview_pending": False, "youtube": None, "image": None,
         "html": "<p>two</p>"},
        {"id": 3, "author": "alice", "text": "three", "created_at": "2026-01-01T00:00:02Z",
         "group": "general", "user_id": 1, "legacy": True, "preview": None, "reply": None,
         "preview_pending": False, "youtube": None, "image": {"id": c, "url": "/media/" + c},
         "html": "<p>three</p>"},
    ]
    with (io / "messages.ndjson").open("w") as f:
        for m in msgs:
            f.write(json.dumps(m, separators=(",", ":")) + "\n")
    return io


def rows(path):
    conn = sqlite3.connect(str(path))
    try:
        out = {
            "users": conn.execute("SELECT id,username,display_name,role,status,created_at FROM users ORDER BY id").fetchall(),
            "passwords": conn.execute("SELECT * FROM user_passwords ORDER BY user_id").fetchall(),
            "sessions": conn.execute("SELECT * FROM auth_sessions_v2 ORDER BY id").fetchall(),
            "invites": conn.execute("SELECT id,code_hash,label,created_at,expires_at,used_at,used_by FROM auth_invites ORDER BY id").fetchall(),
            "rate": conn.execute("SELECT * FROM auth_rate ORDER BY key").fetchall(),
        }
        return out
    finally:
        conn.close()


def schema(path):
    conn = sqlite3.connect(str(path))
    try:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        cols = {r[1] for r in conn.execute("PRAGMA table_info(auth_invites)")}
        meta = dict(conn.execute("SELECT key,value FROM meta").fetchall()) if "meta" in tables else {}
        gid = conn.execute("SELECT id FROM groups WHERE slug='general'").fetchone()[0] if "groups" in tables else None
        return tables, cols, meta, gid
    finally:
        conn.close()


def test_migrate(tmp):
    io = make_io(tmp, "migrate")
    before = rows(io / "users.db")
    mh, ah, bh = sha(io / "messages.ndjson"), sha(io / "media" / ("a" * 32)), sha(io / "media" / ("b" * 32))
    p = run(io)
    expect("migration exits 0", p.returncode == 0, (p.stdout + p.stderr)[-500:])
    tables, cols, meta, gid = schema(io / "users.db")
    for t in ("groups", "group_members", "media_groups", "meta"):
        expect("schema has " + t, t in tables)
    expect("auth_invites has group_id", "group_id" in cols)
    expect("general group exists exactly once", gid is not None and
           sqlite3.connect(str(io / "users.db")).execute("SELECT COUNT(*) FROM groups WHERE slug='general'").fetchone()[0] == 1)
    expect("all users are general members",
           sqlite3.connect(str(io / "users.db")).execute("SELECT COUNT(*) FROM group_members WHERE group_id=?", (gid,)).fetchone()[0] == 2)
    conn = sqlite3.connect(str(io / "users.db"))
    media = {r[0] for r in conn.execute("SELECT media_id FROM media_groups")}
    invites = conn.execute("SELECT id,group_id FROM auth_invites ORDER BY id").fetchall()
    conn.close()
    expect("media files and referenced ids mapped to general",
           {("a" * 32), ("b" * 32), ("c" * 32)} <= media, repr(sorted(media)))
    expect("existing invitations preserved with NULL group",
           [r[0] for r in invites] == [1, 2] and all(r[1] is None for r in invites), repr(invites))
    expect("schema_version w5.7a", meta.get("schema_version") == "w5.7a", repr(meta))
    expect("no automatic admin promotion", meta.get("admin_migration") == "pending" and
           all(r[3] == "user" for r in before["users"]))
    expect("users/passwords/sessions/invites/rate preserved", rows(io / "users.db") == before)
    expect("messages.ndjson unchanged", sha(io / "messages.ndjson") == mh)
    expect("media bytes unchanged", sha(io / "media" / ("a" * 32)) == ah and sha(io / "media" / ("b" * 32)) == bh)
    backups = list(io.glob("users.db.w5.7a-backup-*"))
    expect("backup created", len(backups) == 1, repr(backups))
    p2 = run(io)
    expect("rerun is idempotent", p2.returncode == 0 and "already at w5.7a" in p2.stdout, p2.stdout[-300:])
    expect("rerun does not create another backup", len(list(io.glob("users.db.w5.7a-backup-*"))) == 1)


def test_admin(tmp):
    io = make_io(tmp, "admin")
    p = run(io, "--admin-user", "alice", "--approve-admin")
    expect("explicit admin migration succeeds", p.returncode == 0, p.stderr[-300:])
    conn = sqlite3.connect(str(io / "users.db"))
    roles = dict(conn.execute("SELECT username,role FROM users"))
    meta = dict(conn.execute("SELECT key,value FROM meta").fetchall())
    conn.close()
    expect("alice admin, bob unchanged", roles.get("alice") == "admin" and roles.get("bob") == "user", repr(roles))
    expect("admin migration recorded explicit", meta.get("admin_migration") == "explicit" and meta.get("admin_user") == "alice")
    p2 = run(io, "--admin-user", "alice", "--approve-admin")
    expect("explicit admin rerun idempotent", p2.returncode == 0 and
           "explicit admin migration" in p2.stdout, p2.stdout[-300:])

    io2 = make_io(tmp, "admin-gate")
    before = sha(io2 / "users.db")
    p3 = run(io2, "--admin-user", "alice")
    expect("admin-user without approval rejected", p3.returncode != 0, p3.stdout)
    expect("rejected admin gate leaves db unchanged", sha(io2 / "users.db") == before)
    p4 = run(io2, "--approve-admin")
    expect("approval without admin-user rejected", p4.returncode != 0)
    p5 = run(io2, "--admin-user", "nobody", "--approve-admin")
    expect("unknown admin user rejected", p5.returncode != 0, p5.stdout)
    tables, cols, meta, _ = schema(io2 / "users.db")
    expect("failed admin migration rolls back schema", "groups" not in tables and meta.get("schema_version") is None)


def test_bootstrap(tmp):
    io = make_io(tmp, "bootstrap")
    p = run(io, "--bootstrap-admin", "--approve-admin")
    expect("bootstrap admin succeeds", p.returncode == 0, (p.stdout + p.stderr)[-400:])
    conn = sqlite3.connect(str(io / "users.db"))
    roles = dict(conn.execute("SELECT username,role FROM users"))
    meta = dict(conn.execute("SELECT key,value FROM meta").fetchall())
    conn.close()
    expect("bootstrap promotes earliest active user", roles.get("alice") == "admin" and roles.get("bob") == "user", repr(roles))
    expect("bootstrap recorded in meta", meta.get("admin_migration") == "bootstrap" and meta.get("admin_user") == "alice", repr(meta))
    p2 = run(io, "--bootstrap-admin", "--approve-admin")
    expect("repeated bootstrap is a no-op", p2.returncode == 0 and "no-op" in p2.stdout, p2.stdout[-300:])

    io2 = make_io(tmp, "bootstrap-existing")
    conn = sqlite3.connect(str(io2 / "users.db")); conn.execute("UPDATE users SET role='admin' WHERE username='bob'"); conn.commit(); conn.close()
    p3 = run(io2, "--bootstrap-admin", "--approve-admin")
    conn = sqlite3.connect(str(io2 / "users.db")); roles = dict(conn.execute("SELECT username,role FROM users")); conn.close()
    expect("bootstrap preserves an existing admin", p3.returncode == 0 and roles.get("bob") == "admin" and roles.get("alice") == "user", repr(roles))

    io3 = make_io(tmp, "bootstrap-disabled")
    conn = sqlite3.connect(str(io3 / "users.db")); conn.execute("UPDATE users SET status='disabled' WHERE username='alice'"); conn.commit(); conn.close()
    p4 = run(io3, "--bootstrap-admin", "--approve-admin")
    conn = sqlite3.connect(str(io3 / "users.db")); roles = dict(conn.execute("SELECT username,role FROM users")); conn.close()
    expect("bootstrap skips disabled users", p4.returncode == 0 and roles.get("bob") == "admin" and roles.get("alice") == "user", repr(roles))

    io4 = make_io(tmp, "bootstrap-none")
    conn = sqlite3.connect(str(io4 / "users.db")); conn.execute("UPDATE users SET status='disabled'"); conn.commit(); conn.close()
    p5 = run(io4, "--bootstrap-admin", "--approve-admin")
    expect("bootstrap rejects no active user", p5.returncode != 0, p5.stdout)
    tables, _, meta, _ = schema(io4 / "users.db")
    expect("failed bootstrap rolls back schema", "groups" not in tables)

    io5 = make_io(tmp, "bootstrap-gate")
    before = sha(io5 / "users.db")
    p6 = run(io5, "--bootstrap-admin")
    expect("bootstrap requires approval", p6.returncode != 0)
    expect("unapproved bootstrap leaves db unchanged", sha(io5 / "users.db") == before)


def start_app(io):
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    app = io.parent / ("server-%d.glon" % port)
    app.write_text(APP.read_text().replace("gw/port: 8443", "gw/port: %d" % port))
    log = open(io.parent / ("app-%d.log" % port), "a+")
    proc = subprocess.Popen(
        [str(GLON), "--host-bridge", "native", "--http-tasks", "--http-threads", "3", "--http-bind", "127.0.0.1",
         "--http-cert", str(CERT), "--io-root", str(io), "--allow-file-read",
         "--allow-file-write", "--http-timeout-ms", "30000", "--http-max-body", "4096"] +
        LIBS + [str(app)], cwd=str(ROOT), stdout=log, stderr=subprocess.STDOUT,
        text=True, start_new_session=True)
    ctx = ssl._create_unverified_context()
    end = time.time() + 20
    while time.time() < end:
        try:
            c = http.client.HTTPSConnection("127.0.0.1", port, context=ctx, timeout=2)
            c.request("GET", "/api/auth/session"); r = c.getresponse(); r.read(); c.close()
            if r.status == 200:
                return proc, port, log
        except OSError:
            time.sleep(0.05)
    return proc, port, log


def register(port, name):
    ctx = ssl._create_unverified_context()
    c = http.client.HTTPSConnection("127.0.0.1", port, context=ctx, timeout=30)
    try:
        c.request("POST", "/api/auth/register",
                  json.dumps({"username": name, "password": "password123", "display_name": name}),
                  {"Content-Type": "application/json"})
        r = c.getresponse(); body = r.read()
        return r.status, json.loads(body) if body else None
    finally:
        c.close()


def stop_app(proc, log):
    try:
        os.killpg(proc.pid, signal.SIGKILL); proc.wait(timeout=5)
    except Exception:
        pass
    log.close()


def test_first_admin(tmp):
    if not GLON.is_file() or not CERT.is_file():
        print("SKIP: first-admin test needs a built glon and certificate")
        return
    io = tmp / "fresh-admin"; (io / "web").mkdir(parents=True)
    shutil.copyfile(WEB, io / "web" / "index.html")
    proc, port, log = start_app(io)
    try:
        st1, u1 = register(port, "alice")
        st2, u2 = register(port, "bob")
        expect("first fresh registration is admin", st1 == 201 and u1["role"] == "admin", repr((st1, u1)))
        expect("second fresh registration is user", st2 == 201 and u2["role"] == "user", repr((st2, u2)))
    finally:
        stop_app(proc, log)

    io2 = tmp / "concurrent-admin"; (io2 / "web").mkdir(parents=True)
    shutil.copyfile(WEB, io2 / "web" / "index.html")
    proc, port, log = start_app(io2)
    results = []
    lock = threading.Lock()
    barrier = threading.Barrier(2)
    def worker(name):
        barrier.wait()
        for _ in range(20):
            try:
                st, body = register(port, name)
                if st == 503:
                    time.sleep(0.05); continue
                with lock: results.append((name, st, body))
                return
            except Exception as e:
                with lock: results.append((name, 0, repr(e)))
                return
    ts = [threading.Thread(target=worker, args=(n,)) for n in ("cc1", "cc2")]
    for t in ts: t.start()
    for t in ts: t.join()
    try:
        roles = [r[2]["role"] for r in results if r[1] == 201 and r[2]]
        expect("concurrent first registrations both succeed", len(roles) == 2, repr(results))
        expect("exactly one concurrent first user is admin", roles.count("admin") == 1 and roles.count("user") == 1, repr(roles))
    finally:
        stop_app(proc, log)


def test_rollback(tmp):
    io = make_io(tmp, "rollback")
    before = rows(io / "users.db")
    mh = sha(io / "messages.ndjson")
    p = run(io)
    expect("migration before rollback", p.returncode == 0)
    backups = list(io.glob("users.db.w5.7a-backup-*"))
    expect("backup path available", len(backups) == 1)
    p2 = run(io, "--rollback", str(backups[0]))
    expect("rollback succeeds", p2.returncode == 0, p2.stderr[-300:])
    tables, cols, meta, _ = schema(io / "users.db")
    expect("rollback removes w5.7 tables/column", "groups" not in tables and "group_id" not in cols)
    expect("rollback restores users/auth/invites/rate rows", rows(io / "users.db") == before)
    expect("rollback leaves messages unchanged", sha(io / "messages.ndjson") == mh)
    p3 = run(io, "--rollback", str(io / "missing.db.bak"))
    expect("missing rollback backup rejected", p3.returncode != 0)


def app_smoke(tmp):
    if not GLON.is_file() or not CERT.is_file():
        print("SKIP: app smoke needs a built glon and certificate")
        return
    io = make_io(tmp, "app")
    (io / "web").mkdir()
    shutil.copyfile(WEB, io / "web" / "index.html")
    p = run(io)
    expect("migrated DB for app smoke", p.returncode == 0, p.stderr[-300:])
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    app = tmp / "server.glon"
    app.write_text(APP.read_text().replace("gw/port: 8443", "gw/port: %d" % port))
    log = open(tmp / "app.log", "a+")
    proc = subprocess.Popen(
        [str(GLON), "--http-tasks", "--http-threads", "3", "--http-bind", "127.0.0.1",
         "--http-cert", str(CERT), "--io-root", str(io), "--allow-file-read",
         "--allow-file-write", "--http-timeout-ms", "30000", "--http-max-body", "4096"] +
        LIBS + [str(app)], cwd=str(ROOT), stdout=log, stderr=subprocess.STDOUT,
        text=True, start_new_session=True)
    ctx = ssl._create_unverified_context()
    try:
        end = time.time() + 20
        ready = False
        while time.time() < end:
            try:
                c = http.client.HTTPSConnection("127.0.0.1", port, context=ctx, timeout=2)
                c.request("GET", "/api/auth/session")
                r = c.getresponse(); r.read(); c.close()
                if r.status == 200:
                    ready = True; break
            except OSError:
                time.sleep(0.05)
        expect("app starts against the migrated schema", ready,
               pathlib.Path(log.name).read_text()[-400:])
        if ready:
            c = http.client.HTTPSConnection("127.0.0.1", port, context=ctx, timeout=10)
            c.request("GET", "/api/messages"); r = c.getresponse(); r.read(); c.close()
            expect("app keeps API auth on migrated DB", r.status == 401, repr(r.status))
    finally:
        try:
            os.killpg(proc.pid, signal.SIGKILL); proc.wait(timeout=5)
        except Exception:
            pass
        log.close()


def main():
    if not SCRIPT.is_file():
        print("FAIL: migration script missing")
        return 1
    subprocess.run([str(ROOT / "tests" / "https-g1" / "make-cert.sh")],
                   check=True, stdout=subprocess.DEVNULL)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="w5.7a-"))
    try:
        test_migrate(tmp)
        test_admin(tmp)
        test_bootstrap(tmp)
        test_first_admin(tmp)
        test_rollback(tmp)
        app_smoke(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if FAILS:
        print("\nW5.7A_SCHEMA FAIL (%d)" % len(FAILS))
        for f in FAILS:
            print("  -", f)
        return 1
    print("\nW5.7A_SCHEMA PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
