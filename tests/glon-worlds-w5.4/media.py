#!/usr/bin/env python3
"""GLON-WORLDS-W5.4A: bounded binary image uploads, storage and delivery."""

import base64
import http.client
import json
import os
import pathlib
import shutil
import signal
import socket
import threading
import re
import ssl
import subprocess
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
K3 = pathlib.Path(os.environ.get("GLON_K3_ROOT", str(ROOT / "tests/support/glon-worlds-w5.7.3")))
GLON = ROOT / "glon"
CERT = ROOT / "tests" / "https-g1" / ".cert" / "server.pem"
APP = ROOT / "examples" / "glon-worlds-g3b" / "server.glon"
HTML = ROOT / "examples" / "glon-worlds-g3b" / "web" / "index.html"
LIBS = [str(ROOT / "modules" / "web.glon"), str(ROOT / "modules" / "json.glon")]
HOST, PORT = "127.0.0.1", 8549
MAX_IMAGE = 2 * 1024 * 1024

FIXTURES = {
    "png": ("image/png",
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
            "+A8AAQUBAScY42YAAAAASUVORK5CYII="),
    "gif": ("image/gif", "R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw=="),
    "jpeg": ("image/jpeg",
             "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAP//////////////////////////////////////////////////////////////////////////////////////2wBDAf//////////////////////////////////////////////////////////////////////////////////////wAARCAABAAEDASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAAAAX/xAAUEAEAAAAAAAAAAAAAAAAAAAAA/9oADAMBAAIQAxAAAAF//8QAFBABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQABBQJ//8QAFBEBAAAAAAAAAAAAAAAAAAAAAP/aAAgBAwEBPwF//8QAFBEBAAAAAAAAAAAAAAAAAAAAAP/aAAgBAgEBPwF//8QAFBABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQAGPwJ//8QAFBABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQABPyF//9oADAMBAAIAAwAAABD/xAAUEQEAAAAAAAAAAAAAAAAAAAAA/9oACAEDAQE/EH//xAAUEQEAAAAAAAAAAAAAAAAAAAAA/9oACAECAQE/EH//xAAUEAEAAAAAAAAAAAAAAAAAAAAA/9oACAEBAAE/EH//2Q=="),
    "webp": ("image/webp",
             "UklGRiIAAABXRUJQVlA4IBYAAAAwAQCdASoBAAEADsD+JaQAA3AAAAAA"),
}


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


def wait_port_free(timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(0.2)
        try:
            s.connect((HOST, PORT))
        except OSError:
            s.close()
            return True
        s.close()
        time.sleep(0.05)
    return False


class Server:
    def __init__(self, io_root, log_path, extra=None, app=APP):
        self.out = open(log_path, "a+")
        self.proc = subprocess.Popen(
            [str(GLON), "--host-bridge", "native", "--http-tasks", "--http-bind", HOST,
             "--http-cert", str(CERT), "--io-root", str(io_root),
             "--allow-file-read", "--allow-file-write",
             "--http-timeout-ms", "30000"] + (extra or []) + LIBS + [str(app)],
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
    c = http.client.HTTPSConnection(HOST, PORT, context=ctx, timeout=60)
    try:
        c.request(method, path, body=body, headers=dict(headers or {}))
        r = c.getresponse()
        return r.status, dict(r.getheaders()), r.read()
    finally:
        c.close()


def raw_status(request_bytes):
    ctx = ssl._create_unverified_context()
    raw = socket.create_connection((HOST, PORT), timeout=20)
    s = ctx.wrap_socket(raw, server_hostname="localhost")
    try:
        s.sendall(request_bytes)
        data = b""
        while b"\r\n\r\n" not in data:
            chunk = s.recv(4096)
            if not chunk:
                break
            data += chunk
        return int(data.split(b" ", 2)[1]) if data.startswith(b"HTTP/") else 0
    finally:
        s.close()


def read_response(sock):
    data = b""
    while b"\r\n\r\n" not in data:
        chunk = sock.recv(4096)
        if not chunk:
            return 0, b""
        data += chunk
    head, rest = data.split(b"\r\n\r\n", 1)
    status = int(head.split(b" ", 2)[1])
    length = 0
    for line in head.split(b"\r\n")[1:]:
        if line.lower().startswith(b"content-length:"):
            length = int(line.split(b":", 1)[1].strip())
    while len(rest) < length:
        chunk = sock.recv(4096)
        if not chunk:
            break
        rest += chunk
    return status, rest[:length]


def mk_account(name):
    st, _, body = request(
        "POST", "/api/auth/register",
        json.dumps({"username": name, "password": "password123",
                    "display_name": name.title()}),
        {"Content-Type": "application/json"})
    if st not in (201, 409):
        fail(f"register {name}: {st} {body[:120]!r}")
    st, h, body = request(
        "POST", "/api/auth/login",
        json.dumps({"username": name, "password": "password123"}),
        {"Content-Type": "application/json"})
    if st != 200:
        fail(f"login {name}: {st} {body[:120]!r}")
    return h.get("Set-Cookie", "").split(";", 1)[0], json.loads(body)["csrf"]


def prepare(cookie, csrf, expect=200):
    st, _, body = request(
        "POST", "/api/images/prepare", json.dumps({"csrf": csrf}),
        {"Content-Type": "application/json", "X-CSRF-Token": csrf,
         "Cookie": cookie})
    if st != expect:
        fail(f"prepare expected {expect}, got {st}: {body[:160]!r}")
    return json.loads(body) if st == 200 else None


def upload(path, data, csrf, cookie, ctype="image/png", expect=201,
           chunked=False):
    if chunked:
        ctx = ssl._create_unverified_context()
        c = http.client.HTTPSConnection(HOST, PORT, context=ctx, timeout=60)
        try:
            chunks = [data[i:i + 4096] for i in range(0, len(data), 4096)]
            c.request("PUT", path, body=iter(chunks),
                      headers={"Content-Type": ctype, "X-CSRF-Token": csrf,
                               "Cookie": cookie, "Accept": "application/json"},
                      encode_chunked=True)
            r = c.getresponse()
            return r.status, dict(r.getheaders()), r.read()
        finally:
            c.close()
    return request("PUT", path, data,
                   {"Content-Type": ctype, "X-CSRF-Token": csrf,
                    "Cookie": cookie, "Accept": "application/json"})


def post_message(cookie, csrf, text, image=None):
    payload = {"text": text, "group": "general", "csrf": csrf}
    if image is not None:
        payload["image"] = image
    return request("POST", "/api/messages", json.dumps(payload),
                   {"Content-Type": "application/json", "X-CSRF-Token": csrf,
                    "Cookie": cookie})


def files_in(path):
    return [p for p in path.rglob("*") if p.is_file()]


def main():
    if not all(p.exists() for p in (GLON, CERT, APP, HTML)):
        fail("missing binary, certificate, app or browser asset")
    subprocess.run([str(ROOT / "tests" / "https-g1" / "make-cert.sh")],
                   check=True, stdout=subprocess.DEVNULL)

    # Ordinary request ceilings remain in force.
    header = (ROOT / "glon_http.h").read_text()
    if "#define GLON_HTTP_REQUEST_BODY_HARD    4096u" not in header:
        fail("ordinary request body hard cap changed")
    if "#define GLON_HTTP_RESPONSE_CAP (64u * 1024u)" not in header:
        fail("ordinary response cap changed")
    run = subprocess.run([str(GLON), "--http-max-body", "3000000"],
                         cwd=str(ROOT), capture_output=True, text=True)
    if run.returncode == 0:
        fail("CLI accepted --http-max-body above the hard cap")
    ok("ordinary 4 KiB request and 64 KiB response limits remain")

    html = HTML.read_text()
    for marker in ('type="file"', 'accept="image/png,image/jpeg,image/gif,image/webp"',
                   'MAX_IMAGE_BYTES = 2 * 1024 * 1024', 'appendImage',
                   'async function uploadImage', '/api/images/prepare',
                   'imageEl.value = ""'):
        if marker not in html:
            fail(f"browser image-upload marker missing: {marker!r}")
    # Detect an assignment/use, not the W5.5 renderer comment that says
    # innerHTML is never used.
    if re.search(r"\.innerHTML\s*=", html) or re.search(r"\[[\"']innerHTML[\"']\]\s*=", html):
        fail("browser image UI must not use innerHTML")
    ok("browser UI exposes bounded image selection and safe image rendering")

    td = pathlib.Path(tempfile.mkdtemp(prefix="w54a-media-"))
    io_root = td / "io"
    (io_root / "web").mkdir(parents=True)
    shutil.copyfile(HTML, io_root / "web" / "index.html")
    app_path = td / "server.glon"
    app_path.write_text(APP.read_text().replace("gw/port: 8443", "gw/port: 8549"))
    log_path = td / "server.log"
    access_log = td / "access.log"
    srv = None
    try:
        if not wait_port_free():
            fail("port 8549 is already in use before start")
        srv = Server(io_root, log_path,
                     ["--http-threads", "2", "--http-log", str(access_log)],
                     app=app_path)
        cookie_a, csrf_a = mk_account("imgalice")

        st, _, body = request("POST", "/api/messages", b"x" * 5000,
                              {"Content-Type": "application/json"})
        if st != 413:
            fail(f"oversized ordinary JSON was not rejected with 413: {st}")
        st, _, body = request("PUT", "/api/messages", b"x" * 5000,
                              {"Content-Type": "image/png"})
        if st != 413:
            fail(f"oversized alternative-path request was not rejected: {st}")
        ok("oversized ordinary and alternative-path bodies still receive 413")

        st, _, _ = request("POST", "/api/images/prepare",
                           json.dumps({"csrf": csrf_a}),
                           {"Content-Type": "application/json",
                            "X-CSRF-Token": csrf_a})
        if st != 401:
            fail(f"prepare without a session returned {st}, expected 401")
        st, _, _ = request("POST", "/api/images/prepare",
                           json.dumps({}),
                           {"Content-Type": "application/json",
                            "Cookie": cookie_a})
        if st != 403:
            fail(f"prepare without CSRF returned {st}, expected 403")
        st, _, _ = request("POST", "/api/images/prepare",
                           json.dumps({"csrf": csrf_a}),
                           {"Content-Type": "application/json",
                            "X-CSRF-Token": "0" * 32,
                            "Cookie": cookie_a})
        if st != 403:
            fail(f"prepare with wrong CSRF returned {st}, expected 403")
        st, _, _ = upload("/api/images/upload/" + "0" * 64,
                          b"x", csrf_a, cookie_a, expect=403)
        if st != 403:
            fail(f"unknown upload token returned {st}, expected 403")
        ok("prepare and upload enforce session and CSRF")

        # W5.1 fallback regression: browser-like requests can push X-CSRF-Token
        # beyond the 16-header Glon bridge window.  The app validates CSRF from
        # the bounded JSON body, and the host now receives that validated value
        # through its internal prepare response header.
        def browser_headers(cookie, csrf, include_csrf):
            h = {
                "Cookie": cookie,
                "Content-Type": "application/json",
                "Accept": "application/json",
                "Accept-Language": "en-GB,en;q=0.9",
                "Accept-Encoding": "gzip, deflate, br",
                "User-Agent": "Mozilla/5.0 browser-test",
                "Origin": "https://worlds.example",
                "Referer": "https://worlds.example/",
                "Sec-Fetch-Site": "same-origin",
                "Sec-Fetch-Mode": "cors",
                "Sec-Fetch-Dest": "empty",
                "X-Glon-Client-IP": "203.0.113.50",
            }
            for i in range(8):
                h[f"X-Browser-Test-{i}"] = "x"
            if include_csrf:
                h["X-CSRF-Token"] = csrf
            return h

        data = base64.b64decode(FIXTURES["png"][1])
        st, hdr, body = request(
            "POST", "/api/images/prepare", json.dumps({"csrf": csrf_a}),
            browser_headers(cookie_a, csrf_a, True))
        if st != 200:
            fail(f"prepare with CSRF header after header window failed: {st} "
                 f"{body[:120]!r}")
        if "X-Glon-Media-CSRF" in hdr:
            fail("host-only prepare CSRF header leaked to the client")
        late = json.loads(body)
        st, _, body = upload(late["upload"], data, csrf_a, cookie_a)
        if st != 201:
            fail(f"upload after late CSRF header failed: {st} {body[:120]!r}")
        late_info = json.loads(body)

        st, hdr, body = request(
            "POST", "/api/images/prepare", json.dumps({"csrf": csrf_a}),
            browser_headers(cookie_a, csrf_a, False))
        if st != 200:
            fail(f"body-only CSRF prepare failed: {st} {body[:120]!r}")
        if "X-Glon-Media-CSRF" in hdr:
            fail("host-only prepare CSRF header leaked to the client")
        body_only = json.loads(body)
        st, _, body = upload(body_only["upload"], data, csrf_a, cookie_a)
        if st != 201:
            fail(f"upload after body-only prepare failed: {st} {body[:120]!r}")
        body_only_info = json.loads(body)
        ok("prepare supports the W5.1 body CSRF fallback beyond 16 headers")

        # The prepared token remains the upload capability; the transfer path
        # still rejects a missing/wrong CSRF header.
        st, _, _ = upload(body_only["upload"], data, "0" * 32, cookie_a)
        if st != 403:
            fail(f"token replay without the matching CSRF returned {st}")

        uploaded = {}
        for kind, (ctype, enc) in FIXTURES.items():
            data = base64.b64decode(enc)
            meta = prepare(cookie_a, csrf_a)
            st, _, body = upload(meta["upload"], data, csrf_a, cookie_a,
                                 ctype=ctype)
            if st != 201:
                fail(f"{kind} upload failed: {st} {body[:160]!r}")
            info = json.loads(body)
            if info["content_type"] != ctype or info["bytes"] != len(data):
                fail(f"{kind} upload metadata is wrong: {info}")
            st, h, got = request("GET", info["url"], headers={"Cookie": cookie_a})
            if st != 200 or got != data or h.get("Content-Type") != ctype:
                fail(f"{kind} retrieval mismatch: {st} {h.get('Content-Type')} "
                     f"{len(got)}")
            if not files_in(io_root / "media" / "tmp"):
                pass
            else:
                fail(f"{kind} left a temporary file")
            uploaded[kind] = (info, data)
        ok("PNG, JPEG, GIF and WebP upload, validate, store and stream")

        st, _, _ = request("GET", uploaded["png"][0]["url"])
        if st != 401:
            fail(f"unauthenticated image retrieval returned {st}, expected 401")
        st, _, _ = request("GET", "/media/" + "0" * 32,
                           headers={"Cookie": cookie_a})
        if st != 404:
            fail(f"missing image returned {st}, expected 404")
        ok("image retrieval requires auth and rejects unknown ids")

        bad = {
            "truncated png": base64.b64decode(FIXTURES["png"][1])[:20],
            "truncated jpeg": base64.b64decode(FIXTURES["jpeg"][1])[:-2],
            "truncated gif": base64.b64decode(FIXTURES["gif"][1])[:-1],
            "html": b"<html><script>alert(1)</script></html>",
            "random": b"\x00\x01\x02" * 100,
        }
        for name, data in bad.items():
            meta = prepare(cookie_a, csrf_a)
            st, _, body = upload(meta["upload"], data, csrf_a, cookie_a,
                                 ctype="image/png")
            if st != 415:
                fail(f"{name} returned {st}, expected 415: {body[:120]!r}")
            if files_in(io_root / "media" / "tmp"):
                fail(f"{name} left a temporary file")
        ok("malformed and truncated images are rejected and cleaned up")

        meta = prepare(cookie_a, csrf_a)
        declared = (
            f"PUT {meta['upload']} HTTP/1.1\r\n"
            f"Host: {HOST}:{PORT}\r\n"
            f"Content-Length: {MAX_IMAGE + 1}\r\n"
            "Content-Type: image/png\r\n"
            f"X-CSRF-Token: {csrf_a}\r\n"
            f"Cookie: {cookie_a}\r\n\r\n").encode()
        st = raw_status(declared)
        if st != 413:
            fail(f"declared oversized upload returned {st}, expected 413")
        if files_in(io_root / "media" / "tmp"):
            fail("oversized declared upload left a temporary file")

        meta = prepare(cookie_a, csrf_a)
        chunked = (
            f"PUT {meta['upload']} HTTP/1.1\r\n"
            f"Host: {HOST}:{PORT}\r\n"
            "Content-Type: image/png\r\n"
            f"X-CSRF-Token: {csrf_a}\r\n"
            f"Cookie: {cookie_a}\r\n"
            "Transfer-Encoding: chunked\r\n\r\n").encode()
        try:
            st = raw_status(chunked + (b"4000\r\n" + b"x" * 0x4000 + b"\r\n") * 129)
        except OSError:
            st = 413
        if st != 413:
            fail(f"chunked oversized upload returned {st}, expected 413")
        if files_in(io_root / "media" / "tmp"):
            fail("oversized chunked upload left a temporary file")
        ok("declared and chunked oversized uploads receive 413")

        meta = prepare(cookie_a, csrf_a)
        data = base64.b64decode(FIXTURES["png"][1])
        ambiguous = (
            f"PUT {meta['upload']} HTTP/1.1\r\n"
            f"Host: {HOST}:{PORT}\r\n"
            f"Content-Length: {len(data)}\r\n"
            "Content-Type: image/png\r\n"
            f"X-CSRF-Token: {csrf_a}\r\n"
            f"Cookie: {cookie_a}\r\n"
            "Transfer-Encoding: chunked\r\n\r\n").encode()
        ambiguous += (f"{len(data):x}\r\n").encode() + data + b"\r\n0\r\n\r\n"
        st = raw_status(ambiguous)
        if st != 400:
            fail(f"ambiguous Content-Length/Transfer-Encoding returned {st}")
        st, _, body = upload(meta["upload"], data, csrf_a, cookie_a)
        if st != 201:
            fail(f"ambiguous framing consumed the upload token: {st}")
        ok("ambiguous body framing is rejected without consuming the token")

        meta = prepare(cookie_a, csrf_a)
        data = base64.b64decode(FIXTURES["png"][1])
        st, _, body = upload(meta["upload"], data, csrf_a, cookie_a,
                             ctype="image/png", chunked=True)
        if st != 201:
            fail(f"valid chunked upload failed: {st} {body[:160]!r}")
        info = json.loads(body)
        st, _, got = request("GET", info["url"], headers={"Cookie": cookie_a})
        if st != 200 or got != data:
            fail("chunked upload was not retrievable intact")
        ok("valid chunked upload is accepted and retrievable")

        meta = prepare(cookie_a, csrf_a)
        st, _, _ = upload(meta["upload"], data, csrf_a, cookie_a,
                          ctype="text/html")
        if st != 415:
            fail(f"unsupported declared content type returned {st}")
        ok("unsupported declared content type is rejected")

        meta = prepare(cookie_a, csrf_a)
        st, _, _ = upload(meta["upload"], data, csrf_a, cookie_a)
        if st != 201:
            fail(f"replay setup upload failed: {st}")
        st, _, _ = upload(meta["upload"], data, csrf_a, cookie_a)
        if st != 403:
            fail(f"replayed upload token returned {st}, expected 403")
        ok("upload tokens are single-use")

        meta = prepare(cookie_a, csrf_a)
        ctx = ssl._create_unverified_context()
        raw = socket.create_connection((HOST, PORT), timeout=20)
        s = ctx.wrap_socket(raw, server_hostname="localhost")
        try:
            s.sendall((
                f"PUT {meta['upload']} HTTP/1.1\r\n"
                f"Host: {HOST}:{PORT}\r\n"
                f"Content-Length: {MAX_IMAGE}\r\n"
                "Content-Type: image/png\r\n"
                f"X-CSRF-Token: {csrf_a}\r\n"
                f"Cookie: {cookie_a}\r\n\r\n").encode() + data)
        finally:
            s.close()
        time.sleep(0.7)
        if files_in(io_root / "media" / "tmp"):
            fail("interrupted upload left a temporary file")
        if any(p.name.endswith(".active")
               for p in (io_root / "media" / "pending").iterdir()):
            fail("interrupted upload left an active token")
        ok("interrupted upload is cleaned up")

        # Preparing another upload must not disturb an in-progress temporary
        # file.  Before the W5.4A audit fix, prepare swept media/tmp and broke
        # concurrent uploads of other users.
        cookie_x, csrf_x = mk_account("imgdisturb")
        meta = prepare(cookie_a, csrf_a)
        hold = ssl._create_unverified_context().wrap_socket(
            socket.create_connection((HOST, PORT), timeout=20),
            server_hostname="localhost")
        hold.sendall((
            f"PUT {meta['upload']} HTTP/1.1\r\n"
            f"Host: {HOST}:{PORT}\r\n"
            f"Content-Length: {len(data)}\r\n"
            "Content-Type: image/png\r\n"
            f"X-CSRF-Token: {csrf_a}\r\n"
            f"Cookie: {cookie_a}\r\n\r\n").encode() + data[:len(data) // 2])
        time.sleep(0.25)
        prepare(cookie_x, csrf_x)
        prepare(cookie_x, csrf_x)
        hold.sendall(data[len(data) // 2:])
        st, body = read_response(hold)
        hold.close()
        if st != 201:
            fail(f"prepare disturbed an active upload: {st} {body[:120]!r}")
        info = json.loads(body)
        st, _, got = request("GET", info["url"], headers={"Cookie": cookie_a})
        if st != 200 or got != data:
            fail("upload interrupted by prepare was not stored correctly")
        ok("concurrent prepare does not disturb another active upload")

        # A second upload for the same user is refused while one is active.
        hold_meta = prepare(cookie_a, csrf_a)
        hold = ssl._create_unverified_context().wrap_socket(
            socket.create_connection((HOST, PORT), timeout=20),
            server_hostname="localhost")
        hold.sendall((
            f"PUT {hold_meta['upload']} HTTP/1.1\r\n"
            f"Host: {HOST}:{PORT}\r\n"
            f"Content-Length: {MAX_IMAGE}\r\n"
            "Content-Type: image/png\r\n"
            f"X-CSRF-Token: {csrf_a}\r\n"
            f"Cookie: {cookie_a}\r\n\r\n").encode() + data[:128])
        try:
            time.sleep(0.3)
            second = prepare(cookie_a, csrf_a)
            st, _, body = upload(second["upload"], data, csrf_a, cookie_a)
            if st != 429:
                fail(f"concurrent per-user upload returned {st}, expected 429")
        finally:
            hold.close()
        time.sleep(0.7)
        st, _, body = upload(second["upload"], data, csrf_a, cookie_a)
        if st != 201:
            fail(f"upload after concurrency release failed: {st} {body[:120]!r}")
        ok("simultaneous uploads are limited per user")

        # Pending-token bound, using a fresh user so earlier prepares do not
        # consume this user's prepare rate window.
        cookie_p, csrf_p = mk_account("imgpending")
        for i in range(8):
            prepare(cookie_p, csrf_p)
        st, _, body = request(
            "POST", "/api/images/prepare", json.dumps({"csrf": csrf_p}),
            {"Content-Type": "application/json", "X-CSRF-Token": csrf_p,
             "Cookie": cookie_p})
        if st != 503:
            fail(f"ninth pending upload returned {st}, expected 503")
        ok("pending upload tokens are bounded per user")

        # A valid token with the wrong CSRF is rejected without consuming it.
        meta = prepare(cookie_a, csrf_a)
        st, _, _ = upload(meta["upload"], data, "0" * 32, cookie_a)
        if st != 403:
            fail(f"upload with wrong CSRF returned {st}, expected 403")
        st, _, body = upload(meta["upload"], data, csrf_a, cookie_a)
        if st != 201:
            fail(f"upload after wrong CSRF failed: {st} {body[:120]!r}")
        ok("upload CSRF is checked before the token is consumed")

        # Use the new attachment for the message/two-client/persistence tests.
        info = json.loads(body)
        st, _, body = post_message(cookie_a, csrf_a, "image message",
                                   info["id"])
        if st != 201:
            fail(f"image message post failed: {st} {body[:160]!r}")
        message = json.loads(body)
        if message.get("image", {}).get("id") != info["id"]:
            fail("message did not preserve the attachment reference")
        ndjson = (io_root / "messages.ndjson").read_bytes()
        if data in ndjson or b"base64" in ndjson:
            fail("binary image data leaked into NDJSON")
        ok("messages store only an attachment reference")

        cookie_b, csrf_b = mk_account("imgbob")
        st, _, body = request(
            "GET", "/api/messages?group=general&latest=1&limit=9",
            headers={"Cookie": cookie_b})
        if st != 200:
            fail(f"second client history failed: {st}")
        got = json.loads(body)
        found = [m for m in got["messages"] if m.get("image")]
        if not found or found[-1]["image"]["id"] != info["id"]:
            fail("second client did not receive the image reference")
        st, _, got_image = request("GET", found[-1]["image"]["url"],
                                   headers={"Cookie": cookie_b})
        if st != 200 or got_image != data:
            fail("second client could not retrieve the image")
        ok("two clients receive the attachment and its bytes")

        log_text = access_log.read_text()
        if re.search(r"/api/images/upload/[0-9a-f]{64}", log_text):
            fail("access log contains a raw upload token")
        if "/api/images/upload/<redacted>" not in log_text:
            fail("access log does not show the redacted upload route")
        ok("access log redacts one-time upload tokens")

        st, _, body = request("PUT", "/api/messages", b"x" * 5000,
                              {"Content-Type": "application/json"})
        if st != 413:
            fail("ordinary JSON ceiling changed after image support")
        ok("ordinary JSON ceiling remains 4 KiB after media use")

        old_pending = io_root / "media" / "pending" / ("a" * 64)
        old_pending.write_text("csrf\n1\n1\n")
        os.utime(old_pending, (time.time() - 700, time.time() - 700))
        srv.stop()
        srv = Server(io_root, log_path,
                     ["--http-threads", "2", "--http-log", str(access_log)],
                     app=app_path)
        if old_pending.exists():
            fail("stale pending token was not swept at startup")
        st, _, body = request(
            "GET", "/api/messages?group=general&latest=1&limit=9",
            headers={"Cookie": cookie_a})
        if st != 200:
            fail(f"history after restart failed: {st}")
        got = json.loads(body)
        if not any(m.get("image", {}).get("id") == info["id"]
                   for m in got["messages"]):
            fail("attachment reference did not survive restart")
        st, _, got_image = request("GET", info["url"], headers={"Cookie": cookie_a})
        if st != 200 or got_image != data:
            fail("image did not survive restart")
        ok("attachments persist across restart and stale tokens are swept")

        srv.stop()
        srv = None
    finally:
        if srv is not None:
            srv.stop()
        shutil.rmtree(td, ignore_errors=True)

    # Quota enforcement uses a fresh media tree.
    td = pathlib.Path(tempfile.mkdtemp(prefix="w54a-quota-"))
    io_root = td / "io"
    (io_root / "web").mkdir(parents=True)
    shutil.copyfile(HTML, io_root / "web" / "index.html")
    app_path = td / "server.glon"
    app_path.write_text(APP.read_text().replace("gw/port: 8443", "gw/port: 8549"))
    srv = None
    try:
        srv = Server(io_root, td / "server.log",
                     ["--http-threads", "4", "--media-quota", "100"],
                     app=app_path)
        qa = mk_account("imgquota1")
        qb = mk_account("imgquota2")
        ma = prepare(*qa)
        mb = prepare(*qb)
        data = base64.b64decode(FIXTURES["png"][1])
        results = {}

        def quota_upload(key, meta, acct):
            st, _, _ = upload(meta["upload"], data, acct[1], acct[0])
            results[key] = st

        ta = threading.Thread(target=quota_upload, args=("a", ma, qa))
        tb = threading.Thread(target=quota_upload, args=("b", mb, qb))
        ta.start()
        tb.start()
        ta.join()
        tb.join()
        if sorted(results.values()) != [201, 507]:
            fail(f"concurrent quota result was {results}, expected one 201/one 507")
        if files_in(io_root / "media" / "tmp"):
            fail("quota rejection left a temporary file")
        if len(files_in(io_root / "media")) != 2:
            fail("concurrent quota commit produced unexpected media files")
        ok("concurrent users cannot overcommit the disk quota")
    finally:
        if srv is not None:
            srv.stop()
        shutil.rmtree(td, ignore_errors=True)

    print("W5.4A_MEDIA PASS")


if __name__ == "__main__":
    main()
