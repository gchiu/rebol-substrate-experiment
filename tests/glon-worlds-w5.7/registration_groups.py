#!/usr/bin/env python3
"""W5.7.2: trimmed registration, group membership and admin user list."""

import http.client, json, os, pathlib, shutil, signal, socket, sqlite3, ssl, subprocess, sys, tempfile, time

ROOT = pathlib.Path(__file__).resolve().parents[2]
K3 = pathlib.Path(os.environ.get("GLON_K3_ROOT", str(ROOT / "tests/support/glon-worlds-w5.7.3")))
APP = ROOT / "examples/glon-worlds-g3b/server.glon"
WEB = ROOT / "examples/glon-worlds-g3b/web"
CERT = ROOT / "tests/https-g1/.cert/server.pem"
GLON = pathlib.Path(os.environ.get("GLON_BIN", ROOT / "glon"))
LIBS = [str(ROOT / "modules/web.glon"), str(ROOT / "modules/json.glon")]
HOST = "127.0.0.1"
PORT = 8582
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
        connection = http.client.HTTPSConnection(
            HOST, PORT, context=ssl._create_unverified_context(), timeout=20)
        try:
            connection.request("POST", "/api/auth/login",
                               json.dumps({"username": name, "password": password}),
                               {"Content-Type": "application/json"})
            response = connection.getresponse()
            body = response.read()
            cookie = response.getheader("Set-Cookie") or ""
        finally:
            connection.close()
        if response.status != 200:
            raise SystemExit("login %s: %s %s" % (name, response.status, body[:100]))
        self.csrf = json.loads(body)["csrf"]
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


def register(name, display=None):
    return request("POST", "/api/auth/register", json.dumps({
        "username": name, "password": "password123",
        "display_name": display if display is not None else name
    }), {"Content-Type": "application/json"})


def post_group(client, payload):
    return client.call("POST", "/api/groups", json.dumps(payload))


def main():
    if not all(p.exists() for p in (GLON, CERT, APP, WEB / "index.html",
                                    WEB / "app-admin.js")):
        fail("missing binary, certificate, app or assets")
        return 1
    subprocess.run([str(ROOT / "tests/https-g1/make-cert.sh")],
                   check=True, stdout=subprocess.DEVNULL)
    td = pathlib.Path(tempfile.mkdtemp(prefix="w572-"))
    io = td / "io"
    (io / "web").mkdir(parents=True)
    for name in ("index.html", "app.css", "app-admin.js"):
        shutil.copyfile(WEB / name, io / "web" / name)
    app = td / "server.glon"
    app.write_text(APP.read_text().replace("gw/port: 8443", "gw/port: %d" % PORT))
    log = td / "log"
    srv = None
    try:
        # Create the base schema and first administrator, then apply Phase A.
        srv = Server(io, log, app)
        expect("first user registration", register("alice", "Alice")[0] == 201)
        old_alice = Client("alice")
        old_session = old_alice.call("GET", "/api/auth/session")
        srv.stop()
        migration = subprocess.run(
            [sys.executable, str(K3 / "scripts/w5.7-migrate.py"), "--io-root", str(io)],
            capture_output=True, text=True)
        expect("Phase A migration", migration.returncode == 0, migration.stderr[-300:])

        srv = Server(io, log, app)
        alice = Client("alice")
        status, _ = jbody(old_alice.call("GET", "/api/auth/session"))
        expect("pre-migration session preserved", status == 200, status)

        # Seed the existing Morgan/ORCHID state.
        status, data = jbody(post_group(alice, {"action": "create", "slug": "orchid", "name": "ORCHID"}))
        expect("create ORCHID", status == 201, (status, data))
        status, data = jbody(register("Morgan", "Morgan"))
        expect("register Morgan", status == 201, (status, data))
        morgan = Client("morgan")
        for label, name in (
            ("Morgan exact login", "Morgan"),
            ("Morgan spaced login", "  Morgan  "),
            ("Morgan 1000-space login", "Morgan" + " " * 1000),
        ):
            status, _, body = request("POST", "/api/auth/login", json.dumps({
                "username": name, "password": "password123"
            }), {"Content-Type": "application/json"})
            expect(label, status == 200, (status, body[:80]))
            expect("server survives " + label, srv.proc.poll() is None)
        status, data = jbody(post_group(alice, {"action": "add", "group": "orchid", "username": "Morgan"}))
        expect("add Morgan to ORCHID", status == 200, (status, data))

        # Registration trim and duplicate protection.
        status, data = jbody(register("  Bob  ", "Bob"))
        expect("register spaced Bob", status == 201, (status, data))
        expect("Bob stored trimmed", isinstance(data, dict) and data.get("username") == "Bob", data)
        expect("Bob login lowercase", Client("bob") is not None)
        expect("Bob login spaced uppercase", Client(" BOB ") is not None)
        status, data = jbody(register(" bob "))
        expect("duplicate spaced lowercase", status == 409, (status, data))
        status, data = jbody(register("BOB"))
        expect("duplicate uppercase", status == 409, (status, data))
        status, data = jbody(register("   "))
        expect("empty trimmed rejected", status == 400, (status, data))
        status, data = jbody(register(" a "))
        expect("short trimmed rejected", status == 400, (status, data))
        status, data = jbody(register("x" * 65))
        expect("long rejected", status == 400, (status, data))

        bob = Client("bob")
        status, data = jbody(post_group(alice, {"action": "add", "group": "orchid", "username": "Bob"}))
        expect("add Bob to ORCHID", status == 200, (status, data))
        status, data = jbody(post_group(alice, {"action": "add", "group": "orchid", "username": " bob "}))
        expect("already member message", status == 409 and "already" in str(data), (status, data))
        status, data = jbody(post_group(alice, {"action": "add", "group": "orchid", "username": "nobody"}))
        expect("unknown user message", status == 404 and "not found" in str(data), (status, data))

        status, data = jbody(bob.call("GET", "/api/groups?members=orchid"))
        expect("Morgan and Bob members", status == 200 and
               any(m.get("username") == "Morgan" for m in data.get("members", [])) and
               any(m.get("username") == "Bob" for m in data.get("members", [])), (status, data))

        status, data = jbody(alice.call("GET", "/api/groups?users=1&q=bo"))
        expect("admin user list", status == 200 and
               any(u.get("username") == "Bob" for u in data.get("users", [])), (status, data))
        sample = data.get("users", [{}])[0] if isinstance(data, dict) else {}
        expect("admin list fields", all(k in sample for k in
               ("username", "display_name", "status", "groups")), sample)
        blob = json.dumps(data).lower()
        expect("no credentials in user list", all(k not in blob for k in
               ("hash", "password", "invite", "token")), blob[:300])

        status, data = jbody(bob.call("GET", "/api/groups?users=1"))
        expect("ordinary user admin list denied", status == 403, status)
        status, data = jbody(post_group(bob, {"action": "add", "group": "orchid", "username": "Bob"}))
        expect("ordinary add denied", status == 403, (status, data))

        # Existing IDs, username and membership remain intact.
        connection = sqlite3.connect(str(io / "users.db"))
        rows = connection.execute("SELECT id,username FROM users ORDER BY id").fetchall()
        connection.close()
        expect("IDs and usernames preserved", rows == [(1, "alice"), (2, "Morgan"), (3, "Bob")], rows)
        status, data = jbody(alice.call("GET", "/api/groups?members=orchid"))
        expect("ORCHID Morgan intact", status == 200 and
               any(m.get("username") == "Morgan" for m in data.get("members", [])), (status, data))

        # W5.7.1 UI regression markers.
        pwa = (K3 / "deploy/glon-worlds/pwa/index.html").read_text()
        css = (K3 / "deploy/glon-worlds/pwa/app.css").read_text()
        sw = (K3 / "deploy/glon-worlds/pwa/sw.js").read_text()
        expect("W5.7.1 scroll fix", "min-height: 0" in css and ".chat-main" in css)
        expect("W5.7.1 refresh fix", "refreshEl.addEventListener(\"click\", () => refresh())" in pwa)
        expect("W5.7.1 timeout fix", "AbortSignal.timeout(10000)" in pwa)
        expect("W5.7.1 keyboard viewport", "interactive-widget=resizes-content" in pwa)
        expect("W5.7.2 external admin asset", 'src="/app-admin.js"' in pwa and
               "loadAdminUsers" in (WEB / "app-admin.js").read_text())
        expect("W5.7.3 cache version", 'CACHE_VERSION = "w5.7-c-4"' in sw and
               '"/app-admin.js"' in sw)
    finally:
        if srv is not None:
            try:
                srv.stop()
            except Exception:
                pass
        shutil.rmtree(td, ignore_errors=True)
    print("W5.7.2_REGISTRATION_GROUPS PASS" if not FAILS else "W5.7.2_REGISTRATION_GROUPS FAIL")
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
