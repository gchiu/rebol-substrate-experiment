#!/usr/bin/env python3
"""W5.9: persistent one-to-one private messages, three-user privacy checks.

The application stores a private conversation as a reserved two-member group
(@pm-<low-id>-<high-id>) and reuses the ordinary message/reply/media paths.
This suite verifies that only the two participants can list, read, post or
fetch attachments, and that administrators get no automatic access.
"""

import base64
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
K3 = pathlib.Path(os.environ.get("GLON_K3_ROOT", str(ROOT / "tests/support/glon-worlds-w5.7.3")))
APP = ROOT / "examples" / "glon-worlds-g3b" / "server.glon"
WEB = ROOT / "examples" / "glon-worlds-g3b" / "web"
CERT = ROOT / "tests" / "https-g1" / ".cert" / "server.pem"
GLON = pathlib.Path(os.environ.get("GLON_BIN", ROOT / "glon"))
LIBS = [str(ROOT / "modules" / "web.glon"), str(ROOT / "modules" / "json.glon")]
HOST = "127.0.0.1"
PORT = 8593
FAILS = []

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Y9Z1ZkAAAAASUVORK5CYII="
)


def fail(message):
    print("FAIL:", message)
    FAILS.append(message)


def ok(message):
    print("PASS:", message)


def expect(label, condition, detail=""):
    if condition:
        ok(label)
    else:
        fail(label + ((" " + str(detail)) if detail != "" else ""))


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
    def __init__(self, io_root, log_path, app_path):
        self.out = open(log_path, "a+")
        self.proc = subprocess.Popen([
            str(GLON), "--host-bridge", "native", "--http-tasks", "--http-threads", "3",
            "--http-bind", HOST, "--http-cert", str(CERT),
            "--io-root", str(io_root), "--allow-file-read", "--allow-file-write",
            "--http-timeout-ms", "30000", "--http-max-body", "4096"] + LIBS + [str(app_path)],
            cwd=str(ROOT), stdout=self.out, stderr=subprocess.STDOUT,
            text=True, start_new_session=True)
        if not wait_port():
            trace = pathlib.Path(self.out.name).read_text()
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
    def __init__(self, name):
        connection = http.client.HTTPSConnection(
            HOST, PORT, context=ssl._create_unverified_context(), timeout=30)
        try:
            connection.request("POST", "/api/auth/login", json.dumps({
                "username": name, "password": "password123"}),
                {"Content-Type": "application/json"})
            response = connection.getresponse()
            body = response.read()
            cookie = response.getheader("Set-Cookie") or ""
        finally:
            connection.close()
        if response.status != 200:
            raise SystemExit("login %s: %s %s" % (name, response.status, body[:160]))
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


def register(name):
    status, _, body = request("POST", "/api/auth/register", json.dumps({
        "username": name, "password": "password123", "display_name": name.title()}),
        {"Content-Type": "application/json"})
    return status, body


def static_checks():
    admin = (WEB / "app-admin.js").read_text()
    css = (WEB / "app.css").read_text()
    for marker in ("pm-section", "Private messages", "@pm", "pm-new", "pm-list",
                   "pm-item", "openPM", "pmCommand", "Management", "pm-draft"):
        expect("static PM marker " + marker, marker in admin)
    for marker in (".pm-section", ".pm-item", ".pm-new-form", ".pm-list",
                   "grid-template-columns: minmax(0, 1fr) auto",
                   ".pm-new-form input", "#text.pm-draft"):
        expect("static PM CSS " + marker, marker in css)


def main():
    if not all(p.exists() for p in (GLON, CERT, APP, WEB / "index.html",
                                    WEB / "app-admin.js", WEB / "app.css")):
        fail("missing binary, certificate, application or assets")
        return 1
    static_checks()
    subprocess.run([str(ROOT / "tests" / "https-g1" / "make-cert.sh")],
                   check=True, stdout=subprocess.DEVNULL)
    td = pathlib.Path(tempfile.mkdtemp(prefix="w59pm-"))
    io = td / "io"
    (io / "web").mkdir(parents=True)
    for name in ("index.html", "app.css", "app-admin.js"):
        shutil.copyfile(WEB / name, io / "web" / name)
    app = td / "server.glon"
    app.write_text(APP.read_text().replace("gw/port: 8443", "gw/port: %d" % PORT))
    log = td / "log"
    srv = None
    try:
        # Registration before the group migration is the established bootstrap.
        srv = Server(io, log, app)
        for name in ("alice", "bob", "carol"):
            expect("register " + name, register(name)[0] in (201, 409))
        srv.stop()

        migrate = subprocess.run(
            [sys.executable, str(K3 / "scripts/w5.7-migrate.py"), "--io-root", str(io)],
            capture_output=True, text=True, timeout=60)
        expect("Phase A migration", migrate.returncode == 0, migrate.stderr[-300:])
        messages = subprocess.run(
            [sys.executable, str(K3 / "scripts/w5.7e-messages.py"), "--io-root", str(io)],
            capture_output=True, text=True, timeout=60)
        expect("Phase E migration", messages.returncode == 0, messages.stderr[-300:])

        # Make Carol an administrator who is not a participant in Alice/Bob's PM.
        conn = sqlite3.connect(str(io / "users.db"))
        conn.execute("UPDATE users SET role='admin' WHERE username='carol'")
        conn.commit()
        conn.close()

        srv = Server(io, log, app)
        alice = Client("alice")
        bob = Client("bob")
        carol = Client("carol")

        st, opened = jbody(alice.call("POST", "/api/groups", json.dumps({
            "action": "pm", "username": "bob"})))
        expect("A opens B conversation", st == 200 and opened and
               opened.get("slug", "").startswith("@pm-"), (st, opened))
        slug = opened.get("slug") if opened else ""
        st, reversed_open = jbody(bob.call("POST", "/api/groups", json.dumps({
            "action": "pm", "username": "alice"})))
        expect("reversed participant order converges", st == 200 and
               reversed_open and reversed_open.get("slug") == slug, (st, reversed_open))

        st, listed = jbody(alice.call("GET", "/api/groups?pm=1"))
        expect("A PM list has B by display name", st == 200 and any(
            x.get("slug") == slug and x.get("display_name") == "Bob"
            for x in listed.get("conversations", [])), (st, listed))
        st, listed = jbody(bob.call("GET", "/api/groups?pm=1"))
        expect("B PM list has A by display name", st == 200 and any(
            x.get("slug") == slug and x.get("display_name") == "Alice"
            for x in listed.get("conversations", [])), (st, listed))
        st, listed = jbody(carol.call("GET", "/api/groups?pm=1"))
        expect("C PM list is empty", st == 200 and listed.get("conversations") == [], (st, listed))

        st, groups = jbody(alice.call("GET", "/api/groups"))
        expect("PM hidden from participant group list", st == 200 and
               not any(g.get("slug") == slug for g in groups.get("groups", [])), (st, groups))
        st, groups = jbody(carol.call("GET", "/api/groups"))
        expect("PM hidden from admin group list", st == 200 and
               not any(g.get("slug") == slug for g in groups.get("groups", [])), (st, groups))
        st, users = jbody(carol.call("GET", "/api/groups?users=1"))
        expect("admin user list hides PM slugs", st == 200 and all(
            "@pm-" not in (u.get("groups") or "") for u in users.get("users", [])), (st, users))

        st, first = jbody(alice.call("POST", "/api/messages", json.dumps({
            "text": "hello bob", "group": slug, "csrf": alice.csrf})))
        expect("A posts private message", st == 201 and first and
               first.get("group") == slug, (st, first))
        first_id = first.get("id") if first else 0
        st, page = jbody(bob.call("GET", "/api/messages?group=%s&latest=9" % slug))
        expect("B reads private message", st == 200 and any(
            m.get("text") == "hello bob" for m in page.get("messages", [])), (st, page))
        st, _ = jbody(carol.call("GET", "/api/messages?group=%s&latest=9" % slug))
        expect("C cannot read PM", st == 404, st)
        st, _ = jbody(carol.call("GET", "/api/messages?id=%s" % first_id))
        expect("C cannot fetch PM by id", st == 404, st)
        st, _ = jbody(carol.call("POST", "/api/messages", json.dumps({
            "text": "intrude", "group": slug, "csrf": carol.csrf})))
        expect("C cannot post PM", st == 404, st)
        st, _ = jbody(carol.call("POST", "/api/messages", json.dumps({
            "text": "reply attack", "group": slug, "reply_to": first_id,
            "csrf": carol.csrf})))
        expect("C cannot reply to PM", st == 404, st)
        st, _ = jbody(carol.call("POST", "/api/messages", json.dumps({
            "text": "cross reply", "group": "general", "reply_to": first_id,
            "csrf": carol.csrf})))
        expect("cross-group reply to PM rejected", st == 400, st)

        st, reply = jbody(bob.call("POST", "/api/messages", json.dumps({
            "text": "hi alice", "group": slug, "reply_to": first_id,
            "csrf": bob.csrf})))
        expect("B replies in PM", st == 201 and reply and
               reply.get("reply", {}).get("id") == first_id, (st, reply))

        st, _ = jbody(alice.call("GET", "/api/groups?members=" + slug))
        expect("PM member list is private", st == 404, st)
        st, _ = jbody(carol.call("GET", "/api/groups?members=" + slug))
        expect("admin member list cannot inspect PM", st == 404, st)
        st, _ = jbody(carol.call("GET", "/api/groups?members=" + slug.upper()))
        expect("case-variant PM member list refused", st == 404, st)
        st, _ = jbody(carol.call("POST", "/api/groups", json.dumps({
            "action": "add", "group": slug, "username": "carol"})))
        expect("PM membership cannot be changed", st in (400, 403, 404), st)
        st, _ = jbody(carol.call("POST", "/api/groups", json.dumps({
            "action": "archive", "slug": slug})))
        expect("PM cannot be archived", st in (400, 403, 404), st)
        st, _ = jbody(carol.call("POST", "/api/invites", json.dumps({
            "action": "create", "group": slug, "label": "x"})))
        expect("PM cannot be an invitation group", st in (400, 404), st)
        st, invites = jbody(carol.call("GET", "/api/invites"))
        expect("PM absent from invitations", st == 200 and all(
            (x.get("group") or "") != slug for x in invites.get("invitations", [])), (st, invites))
        st, _ = jbody(carol.call("POST", "/api/groups", json.dumps({
            "action": "create", "slug": "@pm-9-10", "name": "x"})))
        expect("reserved PM slug cannot be created", st == 400, st)

        # Attachments use the ordinary media claim and membership check.
        st, _, prep_body = alice.call("POST", "/api/images/prepare", json.dumps({
            "csrf": alice.csrf}))
        prep = json.loads(prep_body) if st == 200 else {}
        st, _, upload_body = request("PUT", prep.get("upload", ""), PNG, {
            "Cookie": alice.cookie, "Content-Type": "image/png",
            "X-CSRF-Token": alice.csrf})
        meta = json.loads(upload_body) if st in (200, 201) else {}
        image_id = meta.get("id")
        expect("PM image upload", st in (200, 201) and isinstance(image_id, str), (st, meta))
        if image_id:
            st, image_msg = jbody(alice.call("POST", "/api/messages", json.dumps({
                "text": "", "group": slug, "image": image_id, "csrf": alice.csrf})))
            expect("PM image post", st == 201 and image_msg and
                   image_msg.get("image", {}).get("id") == image_id, (st, image_msg))
            st, _, _ = bob.call("GET", "/media/" + image_id)
            expect("B can fetch PM attachment", st in (200, 204), st)
            st, _, _ = carol.call("GET", "/media/" + image_id)
            expect("C cannot fetch PM attachment", st == 404, st)
            st, _ = jbody(carol.call("POST", "/api/messages", json.dumps({
                "text": "", "group": slug, "image": image_id, "csrf": carol.csrf})))
            expect("C cannot claim PM attachment in PM", st == 404, st)
            st, _ = jbody(carol.call("POST", "/api/messages", json.dumps({
                "text": "", "group": "general", "image": image_id, "csrf": carol.csrf})))
            expect("C cannot re-claim PM attachment in a public group", st == 400, st)
            st, preview_msg = jbody(alice.call("POST", "/api/messages", json.dumps({
                "text": "link", "group": slug, "csrf": alice.csrf,
                "preview": {"url": "https://example.com/", "host": "example.com",
                            "title": "Example", "description": "D", "image": image_id}})))
            expect("PM link preview post", st == 201 and preview_msg and
                   preview_msg.get("preview", {}).get("image") == image_id,
                   (st, preview_msg))
            st, _, _ = bob.call("GET", "/media/" + image_id)
            expect("B can fetch PM preview image", st in (200, 204), st)
            st, _, _ = carol.call("GET", "/media/" + image_id)
            expect("C cannot fetch PM preview image", st == 404, st)

        # Ordinary @mentions are text, not a server-side command.
        st, public = jbody(alice.call("POST", "/api/messages", json.dumps({
            "text": "hello @pm bob", "group": "general", "csrf": alice.csrf})))
        expect("ordinary @mention posts publicly", st == 201 and public and
               public.get("group") == "general", (st, public))
        st, page = jbody(bob.call("GET", "/api/messages?group=general&latest=9"))
        expect("ordinary @mention is visible in general", st == 200 and any(
            m.get("text") == "hello @pm bob" for m in page.get("messages", [])), (st, page))
        expect("PM content absent from public group page", st == 200 and all(
            m.get("text") != "hello bob" for m in page.get("messages", [])), (st, page))
        st, _ = jbody(bob.call("GET", "/api/messages?id=%s" % public.get("id")))
        expect("public message id remains readable", st == 200, st)

        # Malformed input / authentication.
        st, _ = jbody(alice.call("POST", "/api/groups", json.dumps({
            "action": "pm", "username": ""})))
        expect("empty PM username rejected", st == 400, st)
        st, _ = jbody(alice.call("POST", "/api/groups", json.dumps({
            "action": "pm", "username": "nobody"})))
        expect("unknown PM username rejected", st == 404, st)
        st, _ = jbody(alice.call("POST", "/api/groups", json.dumps({
            "action": "pm", "username": "alice"})))
        expect("self PM rejected", st == 400, st)
        st, _ = jbody(alice.call("POST", "/api/groups", "{"))
        expect("malformed PM open rejected", st == 400, st)
        st, _ = jbody(alice.call("POST", "/api/messages", json.dumps({
            "text": "x" * 1025, "group": slug, "csrf": alice.csrf})))
        expect("PM text limit enforced", st == 400, st)
        st, _ = jbody(alice.call("POST", "/api/messages", json.dumps({
            "text": "x", "group": slug, "image": "not-an-image", "csrf": alice.csrf})))
        expect("PM invalid attachment rejected", st == 400, st)
        st, _ = jbody(alice.call("POST", "/api/messages", json.dumps({
            "text": "no csrf", "group": slug}), csrf=False))
        expect("PM post requires CSRF", st in (401, 403), st)
        st, _, _ = request("GET", "/api/groups?pm=1")
        expect("unauthenticated PM list rejected", st == 401, st)
        st, _, _ = request("GET", "/api/messages?group=" + slug)
        expect("unauthenticated PM read rejected", st == 401, st)

        # Persistence and login cycle.
        srv.stop()
        srv = Server(io, log, app)
        bob = Client("bob")
        st, page = jbody(bob.call("GET", "/api/messages?group=%s&latest=9" % slug))
        expect("PM survives server restart", st == 200 and len(page.get("messages", [])) >= 2,
               (st, page))
        bob.call("POST", "/api/auth/logout", json.dumps({"csrf": bob.csrf}))
        bob = Client("bob")
        st, listed = jbody(bob.call("GET", "/api/groups?pm=1"))
        expect("PM survives logout/login", st == 200 and any(
            x.get("slug") == slug for x in listed.get("conversations", [])), (st, listed))
        conn = sqlite3.connect(str(io / "users.db"))
        members = conn.execute(
            "SELECT user_id FROM group_members WHERE group_id="
            "(SELECT id FROM groups WHERE slug=?) ORDER BY user_id", (slug,)).fetchall()
        count = conn.execute("SELECT COUNT(*) FROM groups WHERE slug=?", (slug,)).fetchone()[0]
        conn.close()
        expect("exactly two PM participants", len(members) == 2, members)
        expect("one conversation row per pair", count == 1, count)
    finally:
        try:
            srv.stop()
        except Exception:
            pass
        if FAILS:
            print("LOG:", log)
            try:
                print(pathlib.Path(log).read_text()[-2000:])
            except Exception:
                pass
        else:
            shutil.rmtree(td, ignore_errors=True)

    if FAILS:
        print("W5.9_PRIVATE_MESSAGES FAIL")
        return 1
    print("W5.9_PRIVATE_MESSAGES PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
