#!/usr/bin/env python3
"""GLON-WORLDS-W5.6: message replies, storage, validation and UI markers."""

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
import tempfile
import threading
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
GLON = ROOT / "glon"
CERT = ROOT / "tests" / "https-g1" / ".cert" / "server.pem"
APP = ROOT / "examples" / "glon-worlds-g3b" / "server.glon"
HTML = ROOT / "examples" / "glon-worlds-g3b" / "web" / "index.html"
LIBS = [str(ROOT / "modules" / "web.glon"), str(ROOT / "modules" / "json.glon")]
HOST, PORT = "127.0.0.1", 8574
IMAGE = "a" * 32


def fail(msg):
    print("FAIL:", msg)
    raise SystemExit(1)


def ok(msg):
    print("PASS:", msg)


def wait_port(timeout=25.0):
    ctx = ssl._create_unverified_context()
    end = time.time() + timeout
    while time.time() < end:
        try:
            raw = socket.create_connection((HOST, PORT), timeout=0.3)
            raw.settimeout(0.5)
            ctx.wrap_socket(raw, server_hostname="localhost").close()
            return True
        except OSError:
            time.sleep(0.05)
    return False


def request(method, path, body=None, headers=None):
    ctx = ssl._create_unverified_context()
    c = http.client.HTTPSConnection(HOST, PORT, context=ctx, timeout=30)
    try:
        c.request(method, path, body=body, headers=dict(headers or {}))
        r = c.getresponse()
        return r.status, dict(r.getheaders()), r.read()
    finally:
        c.close()


def account(name):
    st, _, body = request(
        "POST", "/api/auth/register",
        json.dumps({"username": name, "password": "password123",
                    "display_name": name.title()}),
        {"Content-Type": "application/json"})
    if st not in (201, 409):
        fail(f"registration failed: {st} {body[:160]!r}")
    st, h, body = request(
        "POST", "/api/auth/login",
        json.dumps({"username": name, "password": "password123"}),
        {"Content-Type": "application/json"})
    if st != 200:
        fail(f"login failed: {st} {body[:160]!r}")
    return h.get("Set-Cookie", "").split(";", 1)[0], json.loads(body)["csrf"]


def send(cookie, csrf, text="", group="general", **extra):
    payload = {"text": text, "group": group, "csrf": csrf}
    payload.update(extra)
    st, _, body = request(
        "POST", "/api/messages", json.dumps(payload),
        {"Content-Type": "application/json", "X-CSRF-Token": csrf,
         "Cookie": cookie})
    try:
        data = json.loads(body)
    except ValueError:
        data = None
    return st, data


def history(cookie, query):
    st, _, body = request("GET", "/api/messages?" + query,
                          headers={"Cookie": cookie})
    return st, json.loads(body)


class Server:
    def __init__(self, io_root, log_path, app_path):
        self.out = open(log_path, "a+")
        self.proc = subprocess.Popen(
            [str(GLON), "--http-tasks", "--http-threads", "3",
             "--http-bind", HOST, "--http-cert", str(CERT),
             "--io-root", str(io_root), "--allow-file-read",
             "--allow-file-write", "--http-timeout-ms", "30000",
             "--http-max-body", "4096"] + LIBS + [str(app_path)],
            cwd=str(ROOT), stdout=self.out, stderr=subprocess.STDOUT, text=True,
            start_new_session=True)
        if not wait_port():
            trace = pathlib.Path(self.out.name).read_text()
            self.stop()
            fail("server did not start: " + trace[-400:])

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


def main():
    if not all(p.exists() for p in (GLON, CERT, APP, HTML)):
        fail("missing binary, certificate, app or browser asset")
    subprocess.run([str(ROOT / "tests" / "https-g1" / "make-cert.sh")],
                   check=True, stdout=subprocess.DEVNULL)
    td = pathlib.Path(tempfile.mkdtemp(prefix="w56-replies-"))
    io_root = td / "io"
    (io_root / "web").mkdir(parents=True)
    shutil.copyfile(HTML, io_root / "web" / "index.html")
    app = APP.read_text().replace("gw/port: 8443", "gw/port: %d" % PORT)
    app_path = td / "server.glon"
    app_path.write_text(app)
    # A pre-W5.6 record with no reply/image/preview fields must keep working.
    (io_root / "messages.ndjson").write_text(json.dumps({
        "id": 1, "author": "legacy", "text": "legacy **text**",
        "created_at": "2026-01-01T00:00:00Z", "group": "general",
        "user_id": 0, "legacy": True}) + "\n")
    log = td / "server.log"
    srv = Server(io_root, log, app_path)
    try:
        a_cookie, a_csrf = account("alice")
        b_cookie, b_csrf = account("bob")

        # Ordinary text, Markdown, image-only and preview-only parents.
        st, m1 = send(a_cookie, a_csrf, "Hello **world**")
        if st != 201:
            fail(f"plain message failed: {st}")
        st, m2 = send(a_cookie, a_csrf, "L" * 300)
        if st != 201:
            fail("long message failed")
        st, m3 = send(a_cookie, a_csrf, "", image=IMAGE)
        if st != 201:
            fail(f"image message failed: {st}")
        st, m4 = send(a_cookie, a_csrf, "", preview={
            "url": "https://example.com/x", "host": "example.com",
            "title": "T", "description": "D", "image": None})
        if st != 201:
            fail(f"preview message failed: {st}")

        st, r1 = send(a_cookie, a_csrf, "reply **one**", reply_to=m1["id"])
        if st != 201 or not r1.get("reply"):
            fail(f"reply failed: {st} {r1}")
        if r1["reply"]["id"] != m1["id"] or r1["reply"]["author"] != "alice":
            fail(f"reply snapshot wrong: {r1['reply']}")
        if r1["reply"]["text"] != "Hello **world**" or r1["text"] != "reply **one**":
            fail("reply snapshot or stored body altered")
        ok("reply to ordinary Markdown text stores author, excerpt and body")

        st, ri = send(a_cookie, a_csrf, "see image", reply_to=m3["id"])
        if st != 201 or ri["reply"].get("text") != "[image]":
            fail(f"image reply snapshot wrong: {st} {ri}")
        st, rp = send(a_cookie, a_csrf, "see link", reply_to=m4["id"])
        if st != 201 or rp["reply"].get("text") != "[link preview]":
            fail(f"preview reply snapshot wrong: {st} {rp}")
        ok("replies to image-only and preview-only messages use safe labels")

        st, rl = send(a_cookie, a_csrf, "long parent", reply_to=m2["id"])
        if st != 201 or len(rl["reply"]["text"]) > 120:
            fail(f"excerpt not bounded: {rl and rl.get('reply')}")
        ok("excerpt length is bounded")

        st, accented = send(a_cookie, a_csrf, "\u00e9" * 100)
        st, ar = send(a_cookie, a_csrf, "accent", reply_to=accented["id"])
        if st != 201 or ar["reply"]["text"] != "\u00e9" * 60:
            fail("2-byte UTF-8 excerpt is not cut on a character boundary")
        st, emoji = send(a_cookie, a_csrf, "\U0001F600" * 40)
        st, er = send(a_cookie, a_csrf, "emoji", reply_to=emoji["id"])
        if st != 201 or er["reply"]["text"] != "\U0001F600" * 30:
            fail("4-byte UTF-8 excerpt is not cut on a character boundary")
        ok("UTF-8 excerpts are cut on character boundaries")

        st, _, body = request("GET", "/api/messages?id=1",
                              headers={"Cookie": a_cookie})
        if st != 200 or json.loads(body).get("author") != "legacy":
            fail("legacy record without reply fields is not readable")
        st, lr = send(b_cookie, b_csrf, "legacy reply", reply_to=1)
        if st != 201 or lr["reply"]["author"] != "legacy" or \
                lr["reply"]["text"] != "legacy **text**":
            fail(f"reply to a legacy record failed: {st} {lr}")
        ok("pre-W5.6 records remain readable and replyable")

        st, cross = send(b_cookie, b_csrf, "cross-user", reply_to=m1["id"])
        if st != 201 or cross["reply"]["author"] != "alice":
            fail("a second user cannot reply across users in the same group")
        ok("replies work across users in the same group")

        # Push the first message out of the newest nine-message page.
        for i in range(10):
            st, _ = send(a_cookie, a_csrf, f"filler {i}")
            if st != 201:
                fail("filler message failed")
        st, latest = history(a_cookie, "latest=9")
        ids = [m["id"] for m in latest["messages"]]
        if m1["id"] in ids:
            fail("test setup did not push the original out of the page")
        if ids != sorted(ids):
            fail("latest page is not ordered")
        st, _, body = request("GET", "/api/messages?id=%d" % m1["id"],
                              headers={"Cookie": a_cookie})
        if st != 200 or json.loads(body)["id"] != m1["id"]:
            fail("single-message lookup failed")
        st, older_reply = send(a_cookie, a_csrf, "older reply", reply_to=m1["id"])
        if st != 201 or older_reply["reply"]["id"] != m1["id"]:
            fail("reply to an older message outside the page failed")
        ok("single-message lookup and replies to older messages work")

        # Persistence across restart and two-client polling.
        srv.stop()
        srv = Server(io_root, log, app_path)
        st, latest = history(b_cookie, "latest=9")
        all_msgs = latest["messages"]
        found = [m for m in all_msgs if m.get("reply", {}) and
                 m["reply"].get("id") == m1["id"]]
        if not found or found[-1]["reply"].get("author") != "alice":
            fail("reply metadata did not survive restart")
        st, after = history(b_cookie, "after=%d" % (older_reply["id"] - 1))
        if not any(m["id"] == older_reply["id"] for m in after["messages"]):
            fail("two-client after-cursor did not include the reply")
        ok("replies persist across restart and two-client polling")

        # Validation of bad targets and groups.
        for bad in (0, -1, 999999):
            st, _ = send(a_cookie, a_csrf, "bad", reply_to=bad)
            if st != 400:
                fail(f"invalid reply_to {bad} returned {st}")
        st, _ = send(a_cookie, a_csrf, "bad", reply_to="abc")
        if st != 400:
            fail("string reply_to was accepted")
        st, _ = send(a_cookie, a_csrf, "bad", reply_to=1.5)
        if st != 400:
            fail("fractional reply_to was accepted")
        st, _ = send(a_cookie, a_csrf, "cross", group="other", reply_to=m1["id"])
        if st != 400:
            fail("cross-group reply was accepted")
        st, plain = send(a_cookie, a_csrf, "no reply", reply_to=None)
        if st != 201 or plain.get("reply") is not None:
            fail("null reply_to did not produce a plain message")
        ok("nonexistent, malformed and cross-group reply targets are rejected")

        # XSS payload as a parent: stored and returned as inert text.
        st, xss = send(a_cookie, a_csrf, "<img src=x onerror=alert(1)>")
        if st != 201:
            fail("xss parent failed")
        st, xr = send(a_cookie, a_csrf, "quoted back", reply_to=xss["id"])
        if st != 201 or xr["reply"]["text"] != "<img src=x onerror=alert(1)>":
            fail("xss parent snapshot changed")
        if set(xr["reply"].keys()) != {"id", "author", "text"}:
            fail("reply object contains unexpected nested fields")
        st, _, _ = request("GET", "/api/messages?id=%d" % xss["id"])
        if st != 401:
            fail("single-message lookup is not authenticated")
        st, _, _ = request("GET", "/api/messages?id=0",
                        headers={"Cookie": a_cookie})
        if st != 400:
            fail("invalid id lookup was accepted")
        st, _, _ = request("GET", "/api/messages?id=999999",
                        headers={"Cookie": a_cookie})
        if st != 404:
            fail("nonexistent id lookup was not 404")
        ok("quoted text is inert, reply objects are flat and lookup is guarded")

        results = []
        def racer(cookie, csrf, label):
            stx, data = send(cookie, csrf, "race " + label, reply_to=m1["id"])
            results.append((stx, data))
        ts = [threading.Thread(target=racer, args=(a_cookie, a_csrf, "a")),
              threading.Thread(target=racer, args=(b_cookie, b_csrf, "b"))]
        for t in ts: t.start()
        for t in ts: t.join()
        statuses = [stx for stx, _ in results]
        if any(stx not in (201, 503) for stx in statuses):
            fail(f"concurrent replies returned unexpected statuses: {statuses}")
        okids = [d["id"] for stx, d in results if stx == 201]
        if len(okids) < 1 or len(okids) != len(set(okids)):
            fail(f"concurrent replies duplicated ids: {okids}")
        for stx, d in results:
            if stx == 201 and (not d.get("reply") or d["reply"]["id"] != m1["id"]):
                fail("concurrent reply lost its snapshot")
        st, latest2 = history(a_cookie, "latest=9")
        if [m["id"] for m in latest2["messages"]] != sorted(
                m["id"] for m in latest2["messages"]):
            fail("store ordering broke after concurrent replies")
        ok("concurrent replies are serialised without id duplication")

        # 4 KiB JSON limit remains host-level.
        st, _ = send(a_cookie, a_csrf, "x" * 5000)
        if st != 413:
            fail(f"4 KiB limit changed: {st}")
        ok("ordinary 4 KiB JSON request limit remains in force")
    finally:
        srv.stop()
        shutil.rmtree(td, ignore_errors=True)

    text = HTML.read_text()
    for marker in ("function setReply", "function appendReplyQuote",
                   "function jumpToMessage", 'id="reply-banner"',
                   "payload.reply_to", "clearReply()",
                   'btn.className = "reply-quote"'):
        if marker not in text:
            fail(f"reply UI marker missing: {marker!r}")
    if re.search(r"\.(?:innerHTML|outerHTML)\s*=|insertAdjacentHTML\s*\(", text):
        fail("reply UI uses HTML string interpolation")
    if "appendReplyExcerpt(text" not in text:
        fail("quoted text does not use the bounded excerpt renderer")
    ok("reply UI uses safe DOM construction and quote navigation")
    print("W5.6_REPLIES PASS")


if __name__ == "__main__":
    main()
