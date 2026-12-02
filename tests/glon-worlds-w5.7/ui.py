#!/usr/bin/env python3
"""W5.7 Phase C: group navigation, administration and PWA/UI regressions."""

import http.client
import json
import os
import pathlib
import re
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
PWA_SHELL = K3 / "deploy" / "glon-worlds" / "pwa" / "index.html"
CERT = ROOT / "tests" / "https-g1" / ".cert" / "server.pem"
HARNESS = ROOT / "tests" / "glon-worlds-w5.7" / "group_ui_harness.js"
GLON = pathlib.Path(os.environ.get("GLON_BIN", ROOT / "glon"))
LIBS = [str(ROOT / "modules" / "web.glon"), str(ROOT / "modules" / "json.glon")]
HOST = "127.0.0.1"
PORT = 8452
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


class Client:
    def __init__(self, name):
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
        self.name = name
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


def register(name):
    st, _, body = request("POST", "/api/auth/register", json.dumps({
        "username": name, "password": "password123", "display_name": name.title()}),
        {"Content-Type": "application/json"})
    return st, body


def static_checks():
    html = WEB.read_text()
    for marker in (
        'id="group-list"', 'id="group-new"', 'id="group-manage"',
        'id="admin-panel"', 'id="create-group-form"', 'id="member-list"',
        'id="archive-group"', 'id="group-archived"',
        "function selectGroup(", "const groupStates = new Map()",
        "saveView()", "loadView(", "aria-current", "dataset.slug",
        "Archived group — read-only", "not a member",
        "X-CSRF-Token", "/api/groups",
    ):
        if marker not in html:
            fail(f"UI marker missing: {marker!r}")
    if re.search(r"\.(?:innerHTML|outerHTML)\s*=|insertAdjacentHTML\s*\(", html):
        fail("group UI must not use HTML string interpolation")
    if "invite" in html.lower() and "invite_to_group" in html.lower():
        fail("group invitation UI must not be present in Phase C")
    if not PWA_SHELL.is_file():
        fail("PWA shell copy is missing")
    elif PWA_SHELL.read_bytes() != WEB.read_bytes():
        fail("PWA shell copy differs from the application UI")
    ok("group UI markers, DOM-only rendering and PWA shell copy")


def harness_check():
    node = shutil.which("node")
    if not node:
        fail("node is required for the group UI state harness")
        return
    proc = subprocess.run([node, str(HARNESS), str(WEB)],
                          text=True, capture_output=True, timeout=60)
    if proc.returncode != 0:
        fail("group UI harness failed: " + (proc.stderr or proc.stdout)[-500:])
        return
    for line in proc.stdout.strip().splitlines():
        print(line)
    ok("group UI state harness: switching, reply context, archived, revoked")


def main():
    if not all(p.exists() for p in (GLON, CERT, APP, WEB, HARNESS)):
        fail("missing binary, certificate, app, UI or harness")
        raise SystemExit(1)
    subprocess.run([str(ROOT / "tests" / "https-g1" / "make-cert.sh")],
                   check=True, stdout=subprocess.DEVNULL)
    static_checks()
    harness_check()

    td = pathlib.Path(tempfile.mkdtemp(prefix="w57c-ui-"))
    io = td / "io"
    (io / "web").mkdir(parents=True)
    shutil.copyfile(WEB, io / "web" / "index.html")
    shutil.copyfile(WEB.parent / "app.css", io / "web" / "app.css")
    app = td / "server.glon"
    app.write_text(APP.read_text().replace("gw/port: 8443", "gw/port: %d" % PORT))
    log = td / "server.log"
    srv = Server(io, log, app)
    try:
        for name in ("alice", "bob", "carol"):
            st, body = register(name)
            expect(f"register {name}", st in (201, 409), st)
        srv.stop()

        mig = subprocess.run([sys.executable, str(SCRIPT), "--io-root", str(io)],
                             capture_output=True, text=True, timeout=60)
        expect("migration succeeds", mig.returncode == 0, mig.stderr[-200:])

        srv = Server(io, log, app)
        alice = Client("alice")
        bob = Client("bob")
        carol = Client("carol")

        # Registration after migration must join general automatically.
        st, body = register("dave")
        expect("post-migration registration", st in (201, 409), st)
        dave = Client("dave")
        st, data = jbody(dave.call("GET", "/api/groups"))
        expect("new user sees general", st == 200 and
               any(g["slug"] == "general" for g in data["groups"]), (st, data))
        st, data = jbody(dave.call("GET", "/api/messages?group=general&latest=9"))
        expect("new user can read general", st == 200, st)

        st, data = jbody(alice.call("GET", "/api/groups"))
        expect("admin group list and create flag",
               st == 200 and data.get("can_create") is True, (st, data))
        expect("general is the default group",
               any(g["slug"] == "general" for g in data["groups"]), data)

        st, data = jbody(alice.call("POST", "/api/groups", json.dumps({
            "action": "create", "slug": "team", "name": "Team", "description": "d"})))
        expect("admin creates group", st == 201, (st, data))
        st, _ = jbody(alice.call("POST", "/api/groups", json.dumps({
            "action": "add", "group": "team", "username": "bob"})))
        expect("admin adds member", st == 200, st)

        st, data = jbody(bob.call("GET", "/api/groups"))
        expect("member sees team", any(g["slug"] == "team" for g in data["groups"]), data)
        st, data = jbody(carol.call("GET", "/api/groups"))
        expect("private group hidden", not any(g["slug"] == "team" for g in data["groups"]), data)
        st, _ = jbody(carol.call("GET", "/api/groups?members=team"))
        expect("private members hidden", st == 404, st)

        st, msg = jbody(bob.call("POST", "/api/messages", json.dumps({
            "text": "team hello", "group": "team", "csrf": bob.csrf})))
        expect("member posts to team", st == 201 and msg.get("group") == "team", (st, msg))
        team_id = msg.get("id")
        st, _ = jbody(carol.call("GET", "/api/messages?id=%s" % team_id))
        expect("guessed private message id rejected", st == 404, st)

        st, data = jbody(alice.call("GET", "/api/groups?members=team"))
        expect("admin views membership", st == 200 and
               any(m["username"] == "bob" for m in data["members"]), (st, data))

        st, _ = jbody(alice.call("POST", "/api/groups", json.dumps({
            "action": "archive", "slug": "team"})))
        expect("admin archives group", st == 200, st)
        st, data = jbody(bob.call("GET", "/api/groups"))
        team = next((g for g in data["groups"] if g["slug"] == "team"), None)
        expect("archived flag visible", team is not None and team.get("archived") is True, data)
        st, _ = jbody(bob.call("POST", "/api/messages", json.dumps({
            "text": "late", "group": "team", "csrf": bob.csrf})))
        expect("archived group read-only", st == 409, st)

        st, _ = jbody(alice.call("POST", "/api/groups", json.dumps({
            "action": "remove", "group": "team", "username": "bob"})))
        expect("admin removes member", st == 200, st)
        st, _ = jbody(bob.call("GET", "/api/messages?group=team&latest=9"))
        expect("revoked member loses access", st == 404, st)

        # General is the shared default group: membership is automatic.
        st, _ = jbody(alice.call("POST", "/api/groups", json.dumps({
            "action": "add", "group": "general", "username": "carol"})))
        expect("general add rejected", st == 400, st)
        st, _ = jbody(alice.call("POST", "/api/groups", json.dumps({
            "action": "remove", "group": "general", "username": "carol"})))
        expect("general remove rejected", st == 400, st)
        st, _ = jbody(alice.call("POST", "/api/groups", json.dumps({
            "action": "archive", "slug": "general"})))
        expect("general archive rejected", st == 400, st)
        st, _ = jbody(carol.call("POST", "/api/groups", json.dumps({
            "action": "create", "slug": "x", "name": "X"})))
        expect("ordinary user has no admin API", st == 403, st)
        st, _ = jbody(alice.call("POST", "/api/groups", json.dumps({
            "action": "create", "slug": "y", "name": "Y"}), csrf=False))
        expect("group writes require CSRF", st == 403, st)

        st, _, body = request("GET", "/")
        expect("UI is served", st == 200 and b'id="group-list"' in body, st)
    finally:
        try:
            srv.stop()
        except Exception:
            pass
        shutil.rmtree(td, ignore_errors=True)

    if FAILS:
        print("W5.7C_UI FAIL")
        raise SystemExit(1)
    print("W5.7C_UI PASS")


if __name__ == "__main__":
    main()
