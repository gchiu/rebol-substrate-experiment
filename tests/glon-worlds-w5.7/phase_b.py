#!/usr/bin/env python3
"""W5.7 Phase B: authenticated group APIs and group-scoped access control."""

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
SCRIPT = K3 / "scripts" / "w5.7-migrate.py"
APP = ROOT / "examples" / "glon-worlds-g3b" / "server.glon"
WEB = ROOT / "examples" / "glon-worlds-g3b" / "web" / "index.html"
CERT = ROOT / "tests" / "https-g1" / ".cert" / "server.pem"
GLON = pathlib.Path(os.environ.get("GLON_BIN", ROOT / "glon"))
LIBS = [str(ROOT / "modules" / "web.glon"), str(ROOT / "modules" / "json.glon")]
HOST = "127.0.0.1"
PORT = 8451
IMAGE = "a" * 32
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


def request(method, path, body=None, headers=None):
    ctx = ssl._create_unverified_context()
    c = http.client.HTTPSConnection(HOST, PORT, context=ctx, timeout=30)
    try:
        c.request(method, path, body=body, headers=dict(headers or {}))
        r = c.getresponse()
        return r.status, dict(r.getheaders()), r.read()
    finally:
        c.close()


def wait_port(timeout=25.0):
    end = time.time() + timeout
    while time.time() < end:
        try:
            raw = socket.create_connection((HOST, PORT), timeout=0.3)
            raw.settimeout(0.5)
            ssl._create_unverified_context().wrap_socket(raw, server_hostname="localhost").close()
            return True
        except OSError:
            time.sleep(0.05)
    return False


class Server:
    def __init__(self, io_root, log_path, app_path):
        self.out = open(log_path, "a+")
        self.proc = subprocess.Popen(
            [str(GLON), "--host-bridge", "native", "--http-tasks", "--http-threads", "3",
             "--http-bind", HOST, "--http-cert", str(CERT),
             "--io-root", str(io_root), "--allow-file-read",
             "--allow-file-write", "--http-timeout-ms", "30000",
             "--http-max-body", "4096"] + LIBS + [str(app_path)],
            cwd=str(ROOT), stdout=self.out, stderr=subprocess.STDOUT, text=True,
            start_new_session=True)
        if not wait_port():
            trace = pathlib.Path(self.out.name).read_text()
            self.stop()
            fail("server did not start: " + trace[-300:])
            raise SystemExit(1)

    def stop(self):
        if self.proc.poll() is None:
            try:
                os.killpg(self.proc.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                self.proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(self.proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        self.out.close()


def register(name):
    st, _, body = request("POST", "/api/auth/register", json.dumps({
        "username": name, "password": "password123", "display_name": name.title()}),
        {"Content-Type": "application/json"})
    return st, body





class Client:
    """One login exchange: keep the csrf token and the session cookie paired."""

    def __init__(self, name):
        self.name = name
        ctx = ssl._create_unverified_context()
        c = http.client.HTTPSConnection(HOST, PORT, context=ctx, timeout=30)
        try:
            c.request("POST", "/api/auth/login", json.dumps({
                "username": name, "password": "password123"}),
                {"Content-Type": "application/json"})
            r = c.getresponse()
            body = r.read()
            cookies = r.getheader("Set-Cookie") or ""
        finally:
            c.close()
        if r.status != 200:
            raise SystemExit(f"login {name} failed: {r.status} {body[:120]!r}")
        self.csrf = json.loads(body)["csrf"]
        token = ""
        for part in cookies.split(";"):
            part = part.strip()
            if part.startswith("gw_session="):
                token = part[len("gw_session="):]
        self.cookie = "gw_session=" + token
        if not token:
            raise SystemExit(f"no session cookie for {name}")

    def call(self, method, path, body=None, csrf=True):
        headers = {"Cookie": self.cookie, "Content-Type": "application/json"}
        if csrf:
            headers["X-CSRF-Token"] = self.csrf
        return request(method, path, body, headers)


def jbody(resp):
    st, _, body = resp
    try:
        return st, json.loads(body)
    except ValueError:
        return st, None


def main():
    if not all(p.exists() for p in (GLON, CERT, APP, WEB)):
        fail("missing binary, certificate, app or browser asset")
        raise SystemExit(1)
    subprocess.run([str(ROOT / "tests" / "https-g1" / "make-cert.sh")],
                   check=True, stdout=subprocess.DEVNULL)
    td = pathlib.Path(tempfile.mkdtemp(prefix="w57b-"))
    io = td / "io"
    (io / "web").mkdir(parents=True)
    shutil.copyfile(WEB, io / "web" / "index.html")
    app = td / "server.glon"
    app.write_text(APP.read_text().replace("gw/port: 8443", "gw/port: %d" % PORT))
    log = td / "server.log"
    srv = Server(io, log, app)
    try:
        for name in ("alice", "bob", "carol"):
            st, body = register(name)
            expect(f"register {name}", st in (201, 409), st)

        # Before migration the group API is explicitly unavailable.
        alice = Client("alice")
        st, _ = jbody(alice.call("GET", "/api/groups"))
        expect("group API gated before migration", st == 503, st)
        srv.stop()

        mig = subprocess.run([sys.executable, str(SCRIPT), "--io-root", str(io)],
                             capture_output=True, text=True, timeout=60)
        expect("migration succeeds", mig.returncode == 0, mig.stderr[-200:])

        srv = Server(io, log, app)
        alice = Client("alice")
        bob = Client("bob")
        carol = Client("carol")

        # Unauthenticated and unauthorised access.
        st, _ = jbody(request("GET", "/api/groups"))
        expect("groups require authentication", st == 401, st)
        st, _ = jbody(bob.call("GET", "/api/groups"))
        expect("member can list groups", st == 200, st)
        st, data = jbody(bob.call("POST", "/api/groups", json.dumps({
            "action": "create", "slug": "team", "name": "Team"})))
        expect("non-admin cannot create a group", st == 403, st)

        st, data = jbody(alice.call("GET", "/api/groups"))
        expect("admin lists groups", st == 200 and isinstance(data.get("groups"), list), data)
        expect("admin can create groups", data.get("can_create") is True, data)
        expect("general remains seeded", any(g["slug"] == "general" for g in data["groups"]), data)

        st, data = jbody(alice.call("POST", "/api/groups", json.dumps({
            "action": "create", "slug": "team", "name": "Team", "description": "d"})))
        expect("admin creates group", st == 201 and data["group"]["slug"] == "team", (st, data))
        st, _ = jbody(alice.call("POST", "/api/groups", json.dumps({
            "action": "create", "slug": "team", "name": "Team"})))
        expect("duplicate group rejected", st == 409, st)
        st, _ = jbody(alice.call("POST", "/api/groups", json.dumps({
            "action": "create", "slug": "bad slug", "name": "Bad"})))
        expect("invalid group slug rejected", st == 400, st)

        st, data = jbody(bob.call("GET", "/api/groups"))
        expect("private group hidden from non-member", not any(g["slug"] == "team" for g in data["groups"]), data)
        st, _ = jbody(bob.call("GET", "/api/groups?members=team"))
        expect("non-member cannot list members", st == 404, st)

        st, data = jbody(alice.call("POST", "/api/groups", json.dumps({
            "action": "add", "group": "team", "username": "bob"})))
        expect("admin adds member", st == 200, (st, data))
        st, data = jbody(bob.call("GET", "/api/groups"))
        expect("member now sees group", any(g["slug"] == "team" for g in data["groups"]), data)
        st, data = jbody(bob.call("GET", "/api/groups?members=team"))
        expect("member can list group members", st == 200 and data["group"] == "team", (st, data))

        st, msg = jbody(bob.call("POST", "/api/messages", json.dumps({
            "text": "team hello", "group": "team", "csrf": bob.csrf})))
        expect("member posts to group", st == 201 and msg["group"] == "team", (st, msg))
        team_id = msg.get("id") if isinstance(msg, dict) else None
        st, data = jbody(bob.call("GET", "/api/messages?group=team&latest=9"))
        expect("member lists group messages", st == 200 and any(m["id"] == team_id for m in data["messages"]), (st, data))
        st, _ = jbody(carol.call("GET", "/api/messages?group=team&latest=9"))
        expect("non-member cannot list group messages", st == 404, st)
        st, _ = jbody(carol.call("GET", "/api/messages?id=%s" % team_id))
        expect("non-member cannot fetch group message by id", st == 404, st)
        st, _ = jbody(carol.call("POST", "/api/messages", json.dumps({
            "text": "intrude", "group": "team", "csrf": carol.csrf})))
        expect("non-member cannot post to group", st == 404, st)

        # Media stays inside the group and is revoked with membership.
        (io / "media" / IMAGE).write_bytes(b"group-image")
        (io / "media" / (IMAGE + ".meta")).write_text("image/png\n1\n1\n11\n")
        st, img = jbody(bob.call("POST", "/api/messages", json.dumps({
            "text": "", "group": "team", "image": IMAGE, "csrf": bob.csrf})))
        expect("member posts group image", st == 201 and img.get("image") is not None, (st, img))
        st, _, _ = bob.call("GET", "/media/" + IMAGE)
        expect("member reads group media", st in (200, 204), st)
        st, _, _ = carol.call("GET", "/media/" + IMAGE)
        expect("non-member cannot read group media", st == 404, st)

        # Cross-group reply target rejection.
        st, gmsg = jbody(bob.call("POST", "/api/messages", json.dumps({
            "text": "general hello", "group": "general", "csrf": bob.csrf})))
        expect("legacy general post still works", st == 201, (st, gmsg))
        st, _ = jbody(bob.call("POST", "/api/messages", json.dumps({
            "text": "bad reply", "group": "team", "reply_to": gmsg["id"], "csrf": bob.csrf})))
        expect("cross-group reply rejected", st == 400, st)
        st, _ = jbody(bob.call("POST", "/api/messages", json.dumps({
            "text": "bad group", "group": "nope", "csrf": bob.csrf})))
        expect("unknown group rejected", st == 404, st)

        # Archived groups are read-only.
        st, _ = jbody(alice.call("POST", "/api/groups", json.dumps({
            "action": "archive", "slug": "team"})))
        expect("admin archives group", st == 200, st)
        st, _ = jbody(bob.call("POST", "/api/messages", json.dumps({
            "text": "late", "group": "team", "csrf": bob.csrf})))
        expect("archived group rejects posts", st == 409, st)
        st, data = jbody(bob.call("GET", "/api/messages?group=team&latest=9"))
        expect("archived group remains readable", st == 200, st)
        st, _ = jbody(bob.call("POST", "/api/groups", json.dumps({
            "action": "add", "group": "team", "username": "carol"})))
        expect("non-admin cannot add to archived group", st == 403, st)

        # Revocation is immediate for every scoped operation.
        st, _ = jbody(alice.call("POST", "/api/groups", json.dumps({
            "action": "remove", "group": "team", "username": "bob"})))
        expect("admin removes member", st == 200, st)
        st, _ = jbody(bob.call("GET", "/api/messages?group=team&latest=9"))
        expect("removed member loses message access", st == 404, st)
        st, _ = jbody(bob.call("GET", "/api/messages?id=%s" % team_id))
        expect("removed member loses by-id access", st == 404, st)
        st, _, _ = bob.call("GET", "/media/" + IMAGE)
        expect("removed member loses media access", st == 404, st)
        st, _ = jbody(bob.call("GET", "/api/groups?members=team"))
        expect("removed member loses member list", st == 404, st)
        st, data = jbody(alice.call("GET", "/api/groups?members=team"))
        expect("admin member list omits removed user",
               st == 200 and all(m["username"] != "bob" for m in data["members"]), (st, data))

        # General remains compatible after all group operations.
        st, data = jbody(bob.call("GET", "/api/messages?latest=9"))
        expect("general listing still works", st == 200, st)
        st, _ = jbody(bob.call("POST", "/api/messages", json.dumps({
            "text": "still here", "group": "general", "csrf": bob.csrf})))
        expect("general posting still works", st == 201, st)
        st, data = jbody(bob.call("GET", "/api/groups"))
        expect("general membership preserved", any(g["slug"] == "general" for g in data["groups"]), data)

        # CSRF is required on the new write endpoint.
        st, _ = jbody(bob.call("POST", "/api/groups", json.dumps({
            "action": "create", "slug": "x", "name": "X"}), csrf=False))
        expect("group write requires CSRF", st == 403, st)
    finally:
        try:
            srv.stop()
        except Exception:
            pass
        if FAILS:
            print("kept fixture:", td)
            try:
                print("--- server log tail ---")
                print(pathlib.Path(log).read_text()[-4000:])
            except OSError:
                pass
        else:
            shutil.rmtree(td, ignore_errors=True)

    if FAILS:
        print("W5.7B_GROUPS FAIL")
        raise SystemExit(1)
    print("W5.7B_GROUPS PASS")


if __name__ == "__main__":
    main()
