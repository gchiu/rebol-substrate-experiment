#!/usr/bin/env python3
"""GLON-WORLDS-W5.4B: bounded metadata previews and cached OG images."""

import base64
import http.client
import re
import http.server
import json
import os
import pathlib
import shutil
import signal
import socket
import ssl
import subprocess
import tempfile
import threading
import time
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parents[2]
K3 = pathlib.Path(os.environ.get("GLON_K3_ROOT", str(ROOT / "tests/support/glon-worlds-w5.7.3")))
GLON = pathlib.Path(os.environ.get("GLON_BIN", ROOT / "glon"))
CERT = ROOT / "tests" / "https-g1" / ".cert" / "server.pem"
APP = ROOT / "examples" / "glon-worlds-g3b" / "server.glon"
HTML = ROOT / "examples" / "glon-worlds-g3b" / "web" / "index.html"
LIBS = [str(ROOT / "modules" / "web.glon"), str(ROOT / "modules" / "json.glon")]
HOST, PORT, FIXTURE = "127.0.0.1", 8570, 8571
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
    "+A8AAQUBAScY42YAAAAASUVORK5CYII=")
PAGE = (b'<html><head><title>Fixture Title</title>'
        b'<meta name="description" content="Desc &amp; more">'
        b'<meta property="og:image" content="/img.png"></head></html>')
counts = {}


class Fixture(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        counts[self.path] = counts.get(self.path, 0) + 1
        if self.path == "/page":
            self.reply(200, "text/html; charset=utf-8", PAGE)
        elif self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "/page")
            self.end_headers()
        elif self.path == "/private-redirect":
            self.send_response(302)
            self.send_header("Location", "http://169.254.169.254/latest/meta-data")
            self.end_headers()
        elif self.path == "/img.png":
            self.reply(200, "image/png", PNG)
        elif self.path == "/concurrent":
            self.reply(200, "text/html; charset=utf-8", PAGE)
        elif self.path == "/long":
            body = (b"<html><head><title>" + b"T" * 900 +
                    b"</title><meta name=\"description\" content=\"" +
                    b"D" * 3000 + b"\"></head></html>")
            self.reply(200, "text/html; charset=utf-8", body)
        elif self.path == "/missing":
            self.reply(200, "text/html; charset=utf-8", b"<html></html>")
        elif self.path == "/malformed":
            self.reply(200, "text/html; charset=utf-8", b"<html><title>unterminated")
        elif self.path.startswith("/slow"):
            time.sleep(7)
            self.reply(200, "text/html; charset=utf-8", PAGE)
        else:
            self.send_response(404)
            self.end_headers()

    def reply(self, status, ctype, body):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except BrokenPipeError:
            pass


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


class Server:
    def __init__(self, io_root, log_path, app_path):
        self.out = open(log_path, "a+")
        self.proc = subprocess.Popen(
            [str(GLON), "--host-bridge", "native", "--http-tasks", "--http-threads", "4",
             "--preview-test-allow-loopback", "--http-bind", HOST,
             "--http-cert", str(CERT), "--io-root", str(io_root),
             "--allow-file-read", "--allow-file-write",
             "--http-timeout-ms", "30000"] + LIBS + [str(app_path)],
            cwd=str(ROOT), stdout=self.out, stderr=subprocess.STDOUT,
            text=True, start_new_session=True)
        if not wait_port():
            trace = self.trace()
            self.stop()
            fail("server did not start: " + trace)

    def trace(self):
        self.out.flush()
        try:
            return pathlib.Path(self.out.name).read_text()
        except OSError:
            return ""

    def stop(self):
        try:
            with open("/proc/%d/status" % self.proc.pid) as f:
                for line in f:
                    if line.startswith("VmHWM:"):
                        print("MEASURE: server peak RSS = %s KiB" % line.split()[1])
        except OSError:
            pass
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
        fail(f"registration failed: {st} {body[:120]!r}")
    st, h, body = request(
        "POST", "/api/auth/login",
        json.dumps({"username": name, "password": "password123"}),
        {"Content-Type": "application/json"})
    if st != 200:
        fail(f"login failed: {st} {body[:120]!r}")
    return h.get("Set-Cookie", "").split(";", 1)[0], json.loads(body)["csrf"]


def link(url):
    return "http://127.0.0.1:%d%s" % (FIXTURE, url)


def preview(url, cookie):
    st, _, body = request(
        "POST", "/api/preview?url=" + urllib.parse.quote(url, safe=""),
        headers={"Accept": "application/json", "Cookie": cookie})
    data = json.loads(body) if body.startswith(b"{") else None
    return st, data


def main():
    if not all(p.exists() for p in (GLON, CERT, APP, HTML)):
        fail("missing binary, certificate, app or browser asset")
    if not any(m in GLON.read_bytes() for m in (b"GlonWorldsPreview",)):
        fail("glon binary does not contain the preview host")
    subprocess.run([str(ROOT / "tests" / "https-g1" / "make-cert.sh")],
                   check=True, stdout=subprocess.DEVNULL)
    fixture = http.server.ThreadingHTTPServer((HOST, FIXTURE), Fixture)
    threading.Thread(target=fixture.serve_forever, daemon=True).start()
    td = pathlib.Path(tempfile.mkdtemp(prefix="w54b-preview-"))
    io_root = td / "io"
    (io_root / "web").mkdir(parents=True)
    shutil.copyfile(HTML, io_root / "web" / "index.html")
    app_path = td / "server.glon"
    app_path.write_text(APP.read_text().replace("gw/port: 8443",
                                                "gw/port: 8570"))
    srv = None
    try:
        srv = Server(io_root, td / "server.log", app_path)
        cookie, csrf = account("previewuser")

        st, meta = preview(link("/page"), cookie)
        if st != 200 or not meta["ok"] or meta["title"] != "Fixture Title":
            fail(f"page metadata failed: {st} {meta}")
        if meta["host"] != "127.0.0.1" or not meta["image"]:
            fail(f"page host/image missing: {meta}")
        st, h, image = request("GET", "/media/" + meta["image"],
                               headers={"Cookie": cookie})
        if st != 200 or image != PNG:
            fail("preview image is not retrievable")
        ok("metadata, hostname and Open Graph image are fetched and stored")

        st, long_meta = preview(link("/long"), cookie)
        if st != 200 or long_meta["title"].__len__() > 200 or \
                long_meta["description"].__len__() > 400:
            fail("oversized metadata was not bounded")
        payload = {"text": "long metadata", "group": "general",
                   "csrf": csrf, "preview": long_meta}
        st, _, body = request(
            "POST", "/api/messages", json.dumps(payload),
            {"Content-Type": "application/json", "X-CSRF-Token": csrf,
             "Cookie": cookie})
        if st != 201:
            fail(f"bounded preview broke message size: {st} {body[:120]!r}")
        ok("oversized metadata is bounded and keeps messages under 4 KiB")

        first = counts.get("/page", 0)
        st, cached = preview(link("/page"), cookie)
        if st != 200 or cached["title"] != "Fixture Title":
            fail("cached preview failed")
        if cached["image"] != meta["image"] or counts.get("/page", 0) != first:
            fail("repeated URL was not served from cache")
        ok("successful previews are cached without refetching the page")

        st, redir = preview(link("/redirect"), cookie)
        if st != 200 or redir["title"] != "Fixture Title":
            fail(f"redirect preview failed: {st} {redir}")
        st, missing = preview(link("/missing"), cookie)
        if st != 200 or not missing["ok"] or missing["title"] != "":
            fail(f"missing metadata was not handled: {st} {missing}")
        st, malformed = preview(link("/malformed"), cookie)
        if st not in (200, 502) or (malformed and malformed.get("ok") and
                                    malformed.get("title")):
            fail(f"malformed page was not contained: {st} {malformed}")
        ok("redirects and missing/malformed metadata are handled")

        for bad in ("http://10.0.0.1/", "http://169.254.169.254/latest/meta-data",
                    "http://[::1]/", "file:///etc/passwd", "ftp://example.com/",
                    "http://user:pass@example.com/"):
            st, data = preview(bad, cookie)
            if st == 200 and data and data.get("ok"):
                fail(f"unsafe URL was accepted: {bad}")
        st, data = preview(link("/private-redirect"), cookie)
        if st == 200 and data and data.get("ok"):
            fail("redirect to a private address was accepted")
        st, _ = preview(link("/slow"), cookie)
        if st == 200:
            fail("slow page exceeded the preview timeout")
        st, data = preview("http://127.0.0.1:1/", cookie)
        if st == 200 and data and data.get("ok"):
            fail("unreachable website was reported as a preview")
        ok("SSRF, protocol, credentials, redirect and timeout protections hold")

        st, _, _ = request(
            "POST", "/api/preview?url=" + urllib.parse.quote(link("/page"), safe=""))
        if st != 401:
            fail(f"unauthenticated preview returned {st}")
        ok("preview generation requires an authenticated session")

        # Two slow previews may occupy the bounded preview slots, but must not
        # block ordinary messaging traffic on the configured worker pool.
        slow_cookie_a, _ = account("slowpreviewa")
        slow_cookie_b, _ = account("slowpreviewb")
        slow_results = {}

        def slow_preview(key, slow_cookie):
            st, data = preview(link("/slow") + "?n=" + key, slow_cookie)
            slow_results[key] = st

        ta = threading.Thread(target=slow_preview, args=("a", slow_cookie_a))
        tb = threading.Thread(target=slow_preview, args=("b", slow_cookie_b))
        ta.start()
        tb.start()
        time.sleep(0.25)
        started = time.time()
        # W5.7 Phase A makes /api/groups require a migrated schema.  Probe the
        # ordinary message page instead; it exercises the same authenticated
        # request path without requiring a group schema in this preview fixture.
        st, _, _ = request("GET", "/api/messages?group=general&latest=9",
                           headers={"Cookie": cookie})
        elapsed = time.time() - started
        if st != 200 or elapsed > 2.0:
            fail(f"slow preview blocked ordinary request: {st} {elapsed:.2f}s")
        ta.join()
        tb.join()
        if any(st not in (200, 502) for st in slow_results.values()):
            fail(f"slow preview requests did not complete cleanly: {slow_results}")
        ok("slow previews are bounded and do not block unrelated traffic")

        c1, _ = account("concurrenta")
        c2, _ = account("concurrentb")
        concurrent_results = {}

        def concurrent_preview(key, account_cookie):
            st, data = preview(link("/concurrent"), account_cookie)
            concurrent_results[key] = (st, data)

        ta = threading.Thread(target=concurrent_preview, args=("a", c1))
        tb = threading.Thread(target=concurrent_preview, args=("b", c2))
        ta.start()
        tb.start()
        ta.join()
        tb.join()
        if any(st != 200 or not data or data.get("title") != "Fixture Title"
               for st, data in concurrent_results.values()):
            fail(f"concurrent cache miss failed: {concurrent_results}")
        ok("concurrent requests for the same URL remain consistent")

        payload = {"text": link("/page"), "group": "general", "csrf": csrf,
                   "preview": meta}
        st, _, body = request(
            "POST", "/api/messages", json.dumps(payload),
            {"Content-Type": "application/json", "X-CSRF-Token": csrf,
             "Cookie": cookie})
        if st != 201:
            fail(f"message with preview failed: {st} {body[:160]!r}")
        msg = json.loads(body)
        if msg.get("preview", {}).get("title") != "Fixture Title":
            fail("message did not persist the preview")
        st, _, body = request(
            "GET", "/api/messages?group=general&latest=1&limit=9",
            headers={"Cookie": cookie})
        history = json.loads(body)["messages"][-1]
        if history.get("preview", {}).get("title") != "Fixture Title":
            fail("history did not preserve the preview")
        ok("messages persist preview metadata")

        srv.stop()
        srv = Server(io_root, td / "server.log", app_path)
        st, _, body = request(
            "GET", "/api/messages?group=general&latest=1&limit=9",
            headers={"Cookie": cookie})
        persisted = json.loads(body)["messages"][-1]
        if persisted.get("preview", {}).get("title") != "Fixture Title":
            fail("preview did not survive restart")
        st, _, image = request("GET", "/media/" + meta["image"],
                               headers={"Cookie": cookie})
        if st != 200 or image != PNG:
            fail("preview image did not survive restart")
        ok("preview metadata, image and cache survive restart")

        html = HTML.read_text()
        for marker in ("appendPreview", "fetchPreview", "firstUrl",
                       'className = "preview"', 'img.loading = "lazy"'):
            if marker not in html:
                fail(f"preview UI marker missing: {marker!r}")
        if re.search(r"\.innerHTML\s*=", html) or re.search(
                r"\[[\"']innerHTML[\"']\]\s*=", html):
            fail("preview UI must not use innerHTML")
        ok("compact preview UI uses safe DOM construction")

        st, _, _ = request("POST", "/api/messages", b"x" * 5000,
                           {"Content-Type": "application/json"})
        if st != 413:
            fail(f"ordinary 5000-byte POST returned {st}, expected 413")
        ok("ordinary 4 KiB JSON limit remains in force")
    finally:
        if srv is not None:
            srv.stop()
        fixture.shutdown()
        shutil.rmtree(td, ignore_errors=True)
    print("W5.4B_PREVIEW PASS")


if __name__ == "__main__":
    main()
