#!/usr/bin/env python3
"""Independent isolated acceptance for GL-LANGUAGES-ACCOUNT-MANAGEMENT-01.

Runs a fresh server on loopback with a temporary SQLite database. Exercises
student self-service password change, administrator temporary-password reset,
forced password change, session revocation, CSRF/auth/rate limits, progress/SRS
preservation, account isolation, privacy of responses/logs and safe migration
of a copied live database (the live database is only read via SQLite backup).
"""
import argparse
import base64
import hashlib
import http.client
import json
import os
import pathlib
import re
import shutil
import signal
import socket
import sqlite3
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = ROOT / "apps/glon-languages-accounts/app.glon"
WEBGLON = pathlib.Path("/var/tmp/glon-srs9-runtime/web.glon")
GLON_DEFAULT = pathlib.Path("/var/tmp/glon-srs9-runtime/glon-o2")
CERT = ROOT / "tests/https-g1/.cert/server.pem"
LIVE_DB = pathlib.Path("/var/tmp/glon-card-accounts-stage/private-card-accounts/accounts.db")
FAILS = []


def ok(label):
    print("PASS:", label)


def fail(msg):
    print("FAIL:", msg)
    FAILS.append(msg)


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
    def __init__(self, glon, port, io, app_path, web_root):
        self.port = port
        self.log_path = io.parent / "server.log"
        self.out = open(self.log_path, "a+")
        self.p = subprocess.Popen(
            [str(glon), "--http-bridge", "--host-bridge", "native",
             "--http-cert", str(CERT), "--http-bind", "127.0.0.1",
             "--http-max-body", "12288", "--http-threads", "8",
             "--http-max-requests", "100000",
             "--http-root", str(web_root),
             "--io-root", str(io), "--allow-file-read", "--allow-file-write",
             str(WEBGLON), str(app_path)],
            cwd=str(io), stdout=self.out, stderr=subprocess.STDOUT,
            text=True, start_new_session=True)

    def wait(self, timeout=25):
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

    def stop(self):
        if self.p.poll() is None:
            try:
                os.killpg(self.p.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        try:
            self.p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(self.p.pid, signal.SIGKILL)
            self.p.wait(timeout=5)
        self.out.close()


class Client:
    def __init__(self, port):
        self.port = port
        self.cookie = ""
        self.csrf = ""
        self.origin = "https://127.0.0.1:%d" % port

    def request(self, method, path, body=None, headers=None, cookie=None, csrf=None, timeout=30):
        ctx = ssl._create_unverified_context()
        c = http.client.HTTPSConnection("127.0.0.1", self.port, context=ctx, timeout=timeout)
        h = dict(headers or {})
        ck = cookie if cookie is not None else self.cookie
        if ck:
            h["Cookie"] = ck
        if csrf is not None:
            if csrf:
                h["X-CSRF-Token"] = csrf
        elif self.csrf and cookie is None:
            h["X-CSRF-Token"] = self.csrf
        try:
            c.request(method, path, body=body, headers=h)
            r = c.getresponse()
            data = r.read()
            set_cookie = None
            for k, v in r.getheaders():
                if k.lower() == "set-cookie" and v.startswith("glsa_session="):
                    set_cookie = v.split(";", 1)[0]
            return r.status, data, set_cookie
        finally:
            c.close()

    def login(self, user, password):
        body = urllib.parse.urlencode({"username": user, "password": password}).encode()
        st, data, ck = self.request(
            "POST", "/api/login", body,
            {"Content-Type": "application/x-www-form-urlencoded"}, cookie="", csrf="")
        if st == 200:
            d = json.loads(data)
            self.csrf = d.get("csrf", "")
            if ck:
                self.cookie = ck
        return st, data

    def json_request(self, method, path, body=None, headers=None):
        st, data, _ = self.request(method, path, body, headers)
        try:
            return st, json.loads(data)
        except Exception:
            return st, data

    def session(self):
        return self.json_request("GET", "/api/session")

    def save(self, lesson, state, version=0, started=1, completed=0, slide=0, course="cantonese-foundations"):
        q = urllib.parse.urlencode({"lesson": lesson, "course": course, "started": started,
                                    "completed": completed, "slide": slide, "version": version})
        return self.request("PUT", "/api/lesson?" + q, json.dumps(state, separators=(",", ":")).encode(),
                            {"Content-Type": "application/json"})

    def sync_rows(self, cookie=None, csrf=None):
        st, data, _ = self.request("GET", "/api/sync?after=", cookie=cookie, csrf=csrf)
        if st != 200:
            return st, None, data
        rows = []
        obj = json.loads(data)
        rows.extend(obj.get("rows", []))
        while not obj.get("done") and obj.get("next"):
            q = "?after=" + urllib.parse.quote(obj["next"], safe="")
            st, data, _ = self.request("GET", "/api/sync" + q, cookie=cookie, csrf=csrf)
            if st != 200:
                return st, None, data
            obj = json.loads(data)
            rows.extend(obj.get("rows", []))
        return 200, rows, data

    def change_password(self, current, new, confirm=None, cookie=None, csrf=None, origin=None):
        if confirm is None:
            confirm = new
        h = {"Content-Type": "application/x-www-form-urlencoded"}
        if origin is not None:
            h["Origin"] = origin
        return self.request("POST", "/api/account/password",
                            urllib.parse.urlencode({"current_password": current,
                                                    "new_password": new,
                                                    "confirm_password": confirm}).encode(),
                            h, cookie=cookie, csrf=csrf)


def teacher_hash(port, password):
    c = Client(port)
    st, data, _ = c.request("POST", "/api/teacher/hash",
                            urllib.parse.urlencode({"password": password}).encode(),
                            {"Content-Type": "application/x-www-form-urlencoded",
                             "Origin": c.origin, "X-Glon-Teacher": "1"})
    return st, json.loads(data) if st == 200 else data


def teacher_api(port, method, path, form=None, origin=None, header=True):
    c = Client(port)
    h = {"Origin": c.origin if origin is None else origin}
    if header:
        h["X-Glon-Teacher"] = "1"
    body = None
    if form is not None:
        h["Content-Type"] = "application/x-www-form-urlencoded"
        body = urllib.parse.urlencode(form).encode()
    st, data, _ = c.request(method, path, body, h, cookie="", csrf="")
    try:
        return st, json.loads(data)
    except Exception:
        return st, data


def create_student(port, username, display, password):
    st, h = teacher_hash(port, password)
    if st != 200:
        return st, h
    q = urllib.parse.urlencode({"username": username, "display_name": display})
    return teacher_api(port, "POST", "/api/teacher/students?" + q,
                       {"salt": h["salt"], "hash": h["hash"]})


def reset_student(port, username, temp_password):
    st, h = teacher_hash(port, temp_password)
    if st != 200:
        return st, h
    return teacher_api(port, "POST",
                       "/api/teacher/manage?" + urllib.parse.urlencode({"username": username, "action": "reset"}),
                       {"salt": h["salt"], "hash": h["hash"]})


def state_for(tag, slide, reviews=3):
    items = {}
    history = []
    key = tag + ":vocab:v1"
    for i in range(3):
        h = [{"ts": 1790000000 + j * 86400, "rating": (j + i) % 4} for j in range(reviews)]
        items[key + ":" + str(i)] = {
            "reading": {"interval": 1, "ease100": 250, "reps": reviews,
                        "due": 1790000000, "lapses": 0, "history": h}}
    history.append({"ts": 1790000000, "itemKey": key, "modality": "reading",
                    "rating": 3, "interval": 1, "due": 1790000000})
    return {"prefs": {"dailyNew": 10}, "items": items,
            "history": history, "lesson": {"best": "A", "reviewEnrolled": True}}


def db_student(io, username):
    db = sqlite3.connect(str(io / "accounts.db"))
    db.row_factory = sqlite3.Row
    row = db.execute("SELECT * FROM students WHERE username=?", (username,)).fetchone()
    db.close()
    return dict(row) if row else None


def db_events(io, student_id):
    db = sqlite3.connect(str(io / "accounts.db"))
    rows = db.execute("SELECT event_type,actor,detail FROM password_events WHERE student_id=? ORDER BY id",
                      (student_id,)).fetchall()
    db.close()
    return rows


def file_contains(path, text):
    data = pathlib.Path(path).read_bytes()
    return text.encode() in data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--glon", default=str(GLON_DEFAULT))
    ap.add_argument("--max-rss-mib", type=int, default=160)
    args = ap.parse_args()
    glon = pathlib.Path(args.glon)
    if not glon.is_file():
        fail("missing glon runtime %s" % glon)
        return 1
    if not WEBGLON.is_file():
        fail("missing web module %s" % WEBGLON)
        return 1
    if not CERT.is_file():
        fail("missing test certificate")
        return 1
    td = pathlib.Path(tempfile.mkdtemp(prefix="acct-mgmt-", dir="/var/tmp"))
    io = td / "io"
    io.mkdir()
    port = free_port()
    app = td / "app.glon"
    src = APP.read_text(encoding="utf-8")
    if "http/listen 8443" not in src:
        fail("app.glon does not contain http/listen 8443")
        return 1
    app.write_text(src.replace("http/listen 8443", "http/listen %d" % port), encoding="utf-8")
    # The server serves no static path in these API checks, but requires an
    # existing --http-root. Point it at the repository for a valid directory.
    srv = Server(glon, port, io, app, ROOT)
    try:
        if not srv.wait():
            return 1
        ok("isolated server started on loopback port %d" % port)
        base_c = Client(port)

        # Auth/teacher boundary and schema.
        st, data, _ = base_c.request("GET", "/api/teacher/students", cookie="", csrf="")
        expect("teacher list requires internal teacher header", st == 403, st)
        st, _, _ = base_c.change_password("x", "newpassword1", cookie="", csrf="")
        expect("password change requires authentication", st == 401, st)
        db = sqlite3.connect(str(io / "accounts.db"))
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        db.close()
        expect("new password-state and event tables created idempotently",
               {"student_password_state", "password_events"}.issubset(tables), sorted(tables))

        # Create two isolated students.
        st, r = create_student(port, "acct1", "Account One", "origpass123")
        expect("teacher creates acct1", st == 201, (st, r))
        st, r = create_student(port, "acct2", "Account Two", "origpass456")
        expect("teacher creates acct2", st == 201, (st, r))
        st, r = create_student(port, "acct3", "Rate Limited", "origpass789")
        expect("teacher creates acct3", st == 201, (st, r))

        c1 = Client(port)
        st, data = c1.login("acct1", "origpass123")
        expect("acct1 login returns must_change_password=0",
               st == 200 and json.loads(data)["student"].get("must_change_password") in (0, False),
               (st, data[:160]))
        st, s = c1.session()
        expect("session reports must_change_password=0",
               st == 200 and s.get("student") and s["student"].get("must_change_password") in (0, False), s)
        c1_other = Client(port)
        st, _ = c1_other.login("acct1", "origpass123")
        expect("second acct1 device login", st == 200, st)
        c2 = Client(port)
        st, _ = c2.login("acct2", "origpass456")
        expect("acct2 login", st == 200, st)

        # Seed distinct progress/SRS rows for both accounts.
        st, _, _ = c1.save("lesson-01", state_for("lesson-01", 6), version=0, completed=1, slide=6)
        expect("acct1 saves progress/SRS", st == 200, st)
        st, _, _ = c2.save("lesson-01", state_for("lesson-01", 22), version=0, completed=0, slide=22)
        expect("acct2 saves distinct progress/SRS", st == 200, st)
        st, rows1_before, _ = c1.sync_rows()
        st2, rows2_before, _ = c2.sync_rows()
        expect("baseline sync rows for both accounts",
               st == 200 and st2 == 200 and len(rows1_before) == 1 and len(rows2_before) == 1,
               (st, st2))
        before1 = json.dumps(rows1_before, sort_keys=True, ensure_ascii=False)
        before2 = json.dumps(rows2_before, sort_keys=True, ensure_ascii=False)

        # Validation and CSRF checks (no password mutation yet).
        st, data, _ = c1.request("POST", "/api/account/password",
                                 urllib.parse.urlencode({"new_password": "newpass123"}).encode(),
                                 {"Content-Type": "application/x-www-form-urlencoded"})
        expect("missing current/confirm rejected clearly",
               st == 400 and b"required" in data, (st, data[:120]))
        st, data, _ = c1.change_password("origpass123", "short", "short")
        expect("short new password rejected", st == 400 and b"8..128" in data, (st, data[:120]))
        st, data, _ = c1.change_password("origpass123", "newpass123", "newpass124")
        expect("new password confirmation mismatch rejected",
               st == 400 and b"do not match" in data, (st, data[:120]))
        st, data, _ = c1.change_password("origpass123", "origpass123", "origpass123")
        expect("same password rejected", st == 400 and b"different" in data, (st, data[:120]))
        st, data, _ = c1.change_password("origpass123", "newpass123", "newpass123", csrf="")
        expect("missing CSRF rejected", st == 403, (st, data[:120]))
        st, data, _ = c1.change_password("origpass123", "newpass123", "newpass123", csrf="wrong")
        expect("wrong CSRF rejected", st == 403, (st, data[:120]))
        st, data, _ = c1.change_password("origpass123", "newpass123", "newpass123",
                                         origin="https://evil.example")
        expect("foreign Origin rejected", st == 403, (st, data[:120]))
        st, data, _ = c1.change_password("wrongcurrent", "newpass123", "newpass123")
        expect("wrong current password rejected", st == 401 and b"current password" in data,
               (st, data[:120]))

        # Successful self-service change; current session kept, other sessions revoked.
        st, data, _ = c1.change_password("origpass123", "newpass123", "newpass123",
                                         origin=c1.origin)
        expect("self password change succeeds", st == 200 and json.loads(data).get("ok") == 1,
               (st, data[:160]))
        st, s = c1.session()
        expect("current session remains valid after self change",
               st == 200 and s.get("student") and s["student"]["username"] == "acct1", s)
        st, s = c1_other.session()
        expect("other self-change session revoked",
               st == 200 and s.get("student") is None, s)
        st, s = c2.session()
        expect("acct2 session unaffected by acct1 password change",
               st == 200 and s["student"]["username"] == "acct2", s)
        st, rows1_after, _ = c1.sync_rows()
        st2, rows2_after, _ = c2.sync_rows()
        expect("progress and SRS preserved for acct1 after self change",
               st == 200 and json.dumps(rows1_after, sort_keys=True, ensure_ascii=False) == before1)
        expect("progress and SRS preserved for acct2 after acct1 change",
               st2 == 200 and json.dumps(rows2_after, sort_keys=True, ensure_ascii=False) == before2)
        st, _ = Client(port).login("acct1", "origpass123")
        expect("old password fails login after self change", st == 401, st)
        st, data = Client(port).login("acct1", "newpass123")
        expect("new password works login after self change", st == 200, st)
        w1 = db_student(io, "acct1")
        expect("scrypt scheme preserved (16384/8/1, 32-byte salt/64-byte hash)",
               w1["password_algo"] == "scrypt" and (w1["n"], w1["r"], w1["p"]) == (16384, 8, 1)
               and len(w1["salt"]) == 32 and len(w1["hash"]) == 64, w1)
        expect("no plaintext password stored in database file",
               not file_contains(io / "accounts.db", "newpass123") and
               not file_contains(io / "accounts.db", "origpass123"))
        ev = db_events(io, w1["id"])
        expect("self password change event recorded without password",
               ("student_change", "acct1", "self_service") in ev, ev)

        # Rate limit on wrong current-password attempts.
        c3 = Client(port)
        st, _ = c3.login("acct3", "origpass789")
        expect("acct3 login", st == 200, st)
        for i in range(5):
            st, data, _ = c3.change_password("wrongpassword", "newpass789", "newpass789")
            if st != 401:
                fail("rate attempt %d expected 401, got %s" % (i + 1, st))
        st, data, _ = c3.change_password("origpass789", "newpass789", "newpass789")
        expect("sixth password attempt rate-limited with 429", st == 429, (st, data[:120]))

        # Admin temporary-password reset: revokes sessions, sets must-change,
        # does not reveal old password/hash.
        st, r = teacher_api(port, "POST",
                            "/api/teacher/manage?" + urllib.parse.urlencode({"username": "acct1", "action": "reset"}),
                            {"salt": "00" * 16, "hash": "00" * 32}, header=False)
        expect("teacher reset requires teacher header", st == 403, st)
        st, r = teacher_api(port, "POST",
                            "/api/teacher/manage?" + urllib.parse.urlencode({"username": "acct1", "action": "reset"}),
                            {"salt": "00" * 16, "hash": "00" * 32}, origin="https://evil.example")
        expect("teacher reset requires same-origin", st == 403, st)
        st, r = teacher_api(port, "POST",
                            "/api/teacher/manage?" + urllib.parse.urlencode({"username": "acct1", "action": "reset"}),
                            {"salt": "zz" * 16, "hash": "00" * 32})
        expect("teacher reset rejects invalid salt/hash", st == 400, (st, r))
        st, r = reset_student(port, "acct1", "temppass123")
        body = r if isinstance(r, dict) else {}
        expect("teacher reset succeeds without returning password/hash/salt",
               st == 200 and body.get("ok") == 1 and body.get("must_change_password") == 1
               and not any(k in body for k in ("password", "hash", "salt", "temporary_password")),
               (st, r))
        st, s = c1.session()
        expect("existing acct1 sessions revoked after reset",
               st == 200 and s.get("student") is None, s)
        st, data = Client(port).login("acct1", "newpass123")
        expect("old password rejected after admin reset", st == 401, st)
        ct = Client(port)
        st, data = ct.login("acct1", "temppass123")
        ld = json.loads(data) if st == 200 else {}
        expect("temporary password login works and reports must_change_password=1",
               st == 200 and ld.get("student", {}).get("must_change_password") in (1, True)
               and ld.get("must_change_password") in (1, True), (st, data[:200]))
        st, s = ct.session()
        expect("temporary session active with must_change_password=1",
               st == 200 and s.get("student", {}).get("must_change_password") in (1, True), s)
        st, data, _ = ct.request("GET", "/api/sync?after=")
        expect("temporary session cannot sync progress", st == 403 and b"password change required" in data,
               (st, data[:120]))
        st, data, _ = ct.save("lesson-02", state_for("lesson-02", 1), version=0)
        expect("temporary session cannot save lessons", st == 403, (st, data[:120]))
        st, data, _ = ct.change_password("wrongtemp", "finalpass123", "finalpass123")
        expect("wrong current temp password rejected", st == 401, (st, data[:120]))
        st, data, _ = ct.change_password("temppass123", "finalpass123", "finalpass123")
        expect("forced password change succeeds", st == 200, (st, data[:120]))
        st, s = ct.session()
        expect("must_change_password cleared after forced change",
               st == 200 and s.get("student", {}).get("must_change_password") in (0, False), s)
        st, rows1_forced, _ = ct.sync_rows()
        expect("progress/SRS preserved after admin reset and forced change",
               st == 200 and json.dumps(rows1_forced, sort_keys=True, ensure_ascii=False) == before1)
        st, _ = Client(port).login("acct1", "temppass123")
        expect("temporary password rejected after change", st == 401, st)
        st, _ = Client(port).login("acct1", "finalpass123")
        expect("new password works after forced change", st == 200, st)
        w1b = db_student(io, "acct1")
        ev = db_events(io, w1b["id"])
        expect("admin reset and temporary-password change events recorded",
               ("teacher_reset", "teacher", "temporary_password") in ev
               and ("student_change", "acct1", "temporary_password_changed") in ev, ev)
        for pw in ("newpass123", "temppass123", "finalpass123"):
            expect("database contains no plaintext %s" % pw, not file_contains(io / "accounts.db", pw))
        st, prog = teacher_api(port, "GET", "/api/teacher/progress")
        expect("teacher progress remains readable and lists no password material",
               st == 200 and isinstance(prog, dict) and
               all(not any(k in s for k in ("password", "hash", "salt", "must_change_password"))
                   for s in prog.get("students", [])), (st, prog))

        # Account isolation: acct3 was rate-limited but still has its own
        # session/progress; acct1 changes did not revoke acct3's session.
        st, s3 = c3.session()
        expect("acct3 session still isolated after acct1 reset/change",
               st == 200 and s3.get("student", {}).get("username") == "acct3", s3)
        st, _, _ = ct.save("lesson-03", state_for("lesson-03", 3), version=0)
        st, rows1_final, _ = ct.sync_rows()
        st2, rows2_final, _ = c2.sync_rows()
        expect("account isolation: acct1's new row is not visible to acct2",
               st == 200 and st2 == 200 and
               {r["lesson"] for r in rows1_final} == {"lesson-01", "lesson-03"} and
               {r["lesson"] for r in rows2_final} == {"lesson-01"},
               (st, st2, [r["lesson"] for r in rows1_final], [r["lesson"] for r in rows2_final]))
        expect("acct2 progress unchanged after acct1 reset/change",
               json.dumps(rows2_final, sort_keys=True, ensure_ascii=False) == before2)

        # Existing login rate-limit and logout behaviour still work, and an
        # admin temporary reset clears a login/password lock for the student.
        st, r = create_student(port, "acct4", "Locked Student", "lockpass123")
        expect("teacher creates acct4", st == 201, (st, r))
        for i in range(5):
            st, _ = Client(port).login("acct4", "wrongpass")
            if st != 401:
                fail("acct4 login rate attempt %d expected 401, got %s" % (i + 1, st))
        st, _ = Client(port).login("acct4", "lockpass123")
        expect("existing login rate limiter still locks after five failures", st == 429, st)
        st, r = reset_student(port, "acct4", "locktemp1234")
        expect("teacher reset works for a rate-locked student", st == 200, (st, r))
        st, data = Client(port).login("acct4", "locktemp1234")
        expect("admin reset clears login/password rate lock",
               st == 200 and json.loads(data)["student"]["must_change_password"] in (1, True),
               (st, data[:160]))
        c_logout = Client(port)
        st, _ = c_logout.login("acct2", "origpass456")
        expect("logout client login", st == 200, st)
        st, _, _ = c_logout.request("POST", "/api/logout", b"",
                                    {"Content-Type": "application/x-www-form-urlencoded"})
        st2, s_logout = c_logout.session()
        expect("existing logout revokes current session",
               st == 200 and st2 == 200 and s_logout.get("student") is None, (st, s_logout))
        cb = Client(port)
        st, bdata, _ = cb.request("POST", "/api/teacher/backup", b"",
                                  {"Content-Type": "application/x-www-form-urlencoded",
                                   "Origin": cb.origin, "X-Glon-Teacher": "1"},
                                  cookie="", csrf="")
        expect("teacher backup still works",
               st == 200 and len(list(io.glob("accounts-backup-*.db"))) >= 1, (st, bdata[:120]))

        # No password values in the server log.
        log_text = pathlib.Path(srv.log_path).read_text(errors="replace")
        expect("server log contains no password values",
               not any(p in log_text for p in ("origpass123", "origpass456", "origpass789",
                                               "newpass123", "newpass789", "temppass123",
                                               "finalpass123")))

        # Fresh-server migration check on an isolated copy of the live DB:
        # adding password tables must preserve every student/auth row, progress
        # row and session row byte-for-byte in content.
        if LIVE_DB.exists():
            mig = td / "migration"
            mig_io = mig / "io"
            mig_io.mkdir(parents=True)
            src_uri = "file:%s?mode=ro" % LIVE_DB
            sdb = sqlite3.connect(src_uri, uri=True)
            ddb = sqlite3.connect(str(mig_io / "accounts.db"))
            sdb.backup(ddb)
            sdb.close()
            def table_digest(db_path, table, order):
                con = sqlite3.connect(str(db_path))
                rows = con.execute("SELECT * FROM %s ORDER BY %s" % (table, order)).fetchall()
                con.close()
                return hashlib.sha256(json.dumps(rows, ensure_ascii=False, default=str).encode()).hexdigest(), len(rows)
            before = {t: table_digest(mig_io / "accounts.db", t, o) for t, o in [
                ("students", "id"), ("student_lessons", "student_id,course_id,lesson_id"), ("sessions", "id")]}
            before_active = None
            con = sqlite3.connect(str(mig_io / "accounts.db"))
            before_active = con.execute("SELECT COUNT(*) FROM students WHERE status='active'").fetchone()[0]
            con.close()
            p2 = free_port()
            app2 = mig / "app.glon"
            app2.write_text(src.replace("http/listen 8443", "http/listen %d" % p2), encoding="utf-8")
            srv2 = Server(glon, p2, mig_io, app2, ROOT)
            try:
                started = srv2.wait()
                expect("server starts against copied live accounts database", started)
                if started:
                    after = {t: table_digest(mig_io / "accounts.db", t, o) for t, o in [
                        ("students", "id"), ("student_lessons", "student_id,course_id,lesson_id"), ("sessions", "id")]}
                    expect("migration preserves all existing student/auth rows and progress/SRS rows",
                           before == after, (before, after))
                    con = sqlite3.connect(str(mig_io / "accounts.db"))
                    after_active = con.execute("SELECT COUNT(*) FROM students WHERE status='active'").fetchone()[0]
                    tables2 = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                    con.close()
                    expect("migration preserves active genuine student count",
                           before_active == after_active and after_active >= 4,
                           (before_active, after_active))
                    expect("migration creates password tables without dropping existing tables",
                           {"students", "student_lessons", "sessions", "login_rate",
                            "student_password_state", "password_events"}.issubset(tables2), sorted(tables2))
                    ok("migration check used a read-only backup copy of the live DB; live DB was not modified")
            finally:
                srv2.stop()

        rss = 0
        try:
            for line in open("/proc/%d/status" % srv.p.pid if srv.p.poll() is None else os.devnull):
                if line.startswith("VmHWM:"):
                    rss = int(line.split()[1])
        except Exception:
            pass
        print("MEASURE server process RSS/HWM: %.1f MiB" % (rss / 1024.0))
    finally:
        srv.stop()
        shutil.rmtree(td, ignore_errors=True)

    if FAILS:
        print("ACCOUNT_MANAGEMENT_API FAIL (%d failed)" % len(FAILS))
        return 1
    print("ACCOUNT_MANAGEMENT_API_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
