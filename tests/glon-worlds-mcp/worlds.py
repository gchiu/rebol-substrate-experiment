"""A disposable Glon Worlds with the MCP connector, for the tests beside it."""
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
WORLDS = ROOT / "examples/glon-worlds-g3b"
SCRIPTS = ROOT / "tests/support/glon-worlds-w5.7.3/scripts"
CERT = ROOT / "tests/https-g1/.cert/server.pem"
GLON = os.environ.get("GLON_BIN", str(ROOT / "glon"))
CONTEXT = ssl._create_unverified_context()   # the test's own certificate
FAILS = []


def expect(label, condition, detail=""):
    print("PASS:" if condition else "FAIL:", label, "" if condition else detail, flush=True)
    if not condition:
        FAILS.append(label)


class World:
    """People: carol administers, alice takes part.  Rooms: general, lab, private."""

    def __init__(self, port):
        self.port = port
        self.base = pathlib.Path(tempfile.mkdtemp(prefix="glon-mcp-"))
        self.io = self.base / "io"
        (self.io / "web").mkdir(parents=True)
        for name in ("index.html", "app.css", "app-admin.js"):
            shutil.copyfile(WORLDS / "web" / name, self.io / "web" / name)
        self.app = self.base / "server.glon"
        self.app.write_text((WORLDS / "server.glon").read_text().replace("gw/port: 8443", "gw/port: %d" % port))
        self.log = self.base / "log"
        self.process = None
        subprocess.run([str(ROOT / "tests/https-g1/make-cert.sh")], check=True, stdout=subprocess.DEVNULL)

    def start(self):
        self.process = subprocess.Popen(
            [GLON, "--host-bridge", "native", "--http-tasks", "--http-threads", "3", "--http-bind", "127.0.0.1",
             "--http-cert", str(CERT), "--io-root", str(self.io), "--allow-file-read", "--allow-file-write",
             "--http-timeout-ms", "30000", "--http-max-body", "4096",
             str(ROOT / "modules/web.glon"), str(ROOT / "modules/json.glon"), str(self.app),
             str(ROOT / "examples/glon-worlds-mcp/mcp.glon")],
            cwd=ROOT, stdout=open(self.log, "a"), stderr=subprocess.STDOUT, start_new_session=True)
        for _ in range(400):
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=0.3).close()
                return
            except OSError:
                time.sleep(0.05)
        raise SystemExit("the server did not start: " + self.log.read_text()[-600:])

    def stop(self):
        if self.process and self.process.poll() is None:
            os.killpg(self.process.pid, signal.SIGTERM)
            try:
                self.process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                os.killpg(self.process.pid, signal.SIGKILL)

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPSConnection("127.0.0.1", self.port, context=CONTEXT, timeout=30)
        try:
            data = json.dumps(body) if isinstance(body, (dict, list)) else body
            connection.request(method, path, data, {"Content-Type": "application/json", **(headers or {})})
            answer = connection.getresponse()
            text = answer.read()
        finally:
            connection.close()
        try:
            value = json.loads(text)
        except ValueError:
            value = text
        return answer.status, value, answer

    def db(self, sql, *values):
        with sqlite3.connect(self.io / "users.db", timeout=5) as db:
            return db.execute(sql, values).fetchall()

    def people(self):
        self.start()
        for name in ("alice", "bob", "carol"):
            self.request("POST", "/api/auth/register", {"username": name, "password": "password123",
                                                        "display_name": name.title()})
        self.stop()
        for script in ("w5.7-migrate.py", "w5.7e-messages.py"):
            subprocess.run([sys.executable, str(SCRIPTS / script), "--io-root", str(self.io)],
                           check=True, capture_output=True, timeout=60)
        self.db("UPDATE users SET role='user'")
        self.db("UPDATE users SET role='admin' WHERE username='carol'")
        self.start()
        self.carol, self.alice = Person(self, "carol"), Person(self, "alice")
        for slug in ("lab", "private", "old"):
            self.carol.post("/api/groups", {"action": "create", "slug": slug, "name": slug.title()})
        self.carol.post("/api/groups", {"action": "add", "group": "lab", "username": "alice"})

    def agent(self, name, rooms, scopes=("read", "join", "send"), **more):
        status, value, _ = self.carol.post("/api/agents", {"action": "create", "username": name,
                                                           "rooms": rooms, "scopes": list(scopes), **more})
        if status != 201:
            raise SystemExit("no credential for %s: %s %s" % (name, status, value))
        return Agent(self, value)

    def close(self):
        died = self.process and self.process.poll()
        if died is not None and self.process:
            FAILS.append("the server ended by itself: %s" % died)
            print(FAILS[-1])
        self.stop()
        if FAILS:
            print(self.log.read_text()[-1500:])
        shutil.rmtree(self.base)


class Person:
    """Somebody in the browser: session cookie and CSRF token."""

    def __init__(self, world, name):
        self.world = world
        status, value, answer = world.request("POST", "/api/auth/login", {"username": name, "password": "password123"})
        if status != 200:
            raise SystemExit("login of %s: %s %s" % (name, status, value))
        self.headers = {"Cookie": answer.getheader("Set-Cookie").split(";")[0], "X-CSRF-Token": value["csrf"]}

    def get(self, path):
        return self.world.request("GET", path, None, self.headers)

    def post(self, path, body):
        return self.world.request("POST", path, body, self.headers)


class Agent:
    """An agent that speaks the 2025-11-25 protocol with nothing but HTTP."""

    def __init__(self, world, made):
        self.world, self.id, self.token, self.name = world, made["id"], made["token"], made["username"]
        self.next = 0

    def http(self, body, headers=None, method="POST"):
        return self.world.request(method, "/mcp", body, {
            "Authorization": "Bearer " + self.token, "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": "2025-11-25", **(headers or {})})

    def rpc(self, method, params=None):
        self.next += 1
        return self.http({"jsonrpc": "2.0", "id": self.next, "method": method, "params": params or {}})

    def call(self, tool, **arguments):
        """(1, structured result) or (0, what went wrong)"""
        status, value, _ = self.rpc("tools/call", {"name": tool, "arguments": arguments})
        if status != 200 or not isinstance(value, dict) or "result" not in value:
            return 0, (status, value)
        result = value["result"]
        if result["isError"]:
            return 0, result["content"][0]["text"]
        if json.loads(result["content"][0]["text"]) != result["structuredContent"]:
            return 0, "text and structured content differ"
        return 1, result["structuredContent"]
