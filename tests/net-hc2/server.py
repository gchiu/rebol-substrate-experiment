#!/usr/bin/env python3
"""tests/net-hc2/server.py CERT_DIR STATE_DIR -- GPK-2 HC2 test servers.

Loopback only.  Starts one HTTP server and several HTTPS servers, each in its
own thread, and writes their ports to STATE_DIR/ports (NAME=PORT lines).
Every request line is appended to STATE_DIR/requests.log as
"NAME METHOD PATH", so a test can show that no request reached a server
(for example before TLS verification).  Runs until STATE_DIR/stop exists or
for 900 seconds.

Servers:
  http       plain HTTP on 127.0.0.1
  good       HTTPS, localhost + 127.0.0.1 certificate from the test CA
  wrong      HTTPS, certificate for other.example (test CA)
  self       HTTPS, self-signed
  expired    HTTPS, expired certificate (test CA)
  untrusted  HTTPS, certificate from a CA the client does not trust
  tls11      HTTPS, good certificate, TLS 1.0-1.1 only (if this OpenSSL allows it)
  blackhole  a listener whose backlog is full: connects hang (connect timeout)

Paths (all servers):
  /hello                       "hello world\\n", Content-Length
  /bytes                       bytes 0..255 twice (512), Content-Length
  /big?n=N                     N bytes of 'a'..'z', Content-Length
  /big-chunked?n=N             the same, chunked
  /frame?mode=length|chunked|close   the same 1,000-byte body three ways
                               (close: TLS close_notify; close-abrupt: none);
                               also length0, http10-length, http10-close, te-gzip
  /bodyless?code=204|304       a bodyless response with no length or chunking
  /redirect-close              a close-delimited 302 to /hello
  /status?code=C               status C, a short body
  /slow?ms=M                   wait M ms, then /hello
  /slow-body?ms=M              headers at once, the body after M ms
  /redirect?n=K                K redirects (302) ending at /hello
  /redir-to?url=U[&code=C]     one redirect (default 302) to U
  /slow-redirect?ms=M&n=K      K redirects, each after M ms, ending at /hello
  /relative                    302 with a relative Location (/hello)
  /many-headers?n=N            N extra response headers
  /huge-header?n=N             one response header of N bytes
  /echo                        the request headers as the body, one per line
  /json                        a small JSON document
"""
import http.server
import os
import socket
import ssl
import sys
import threading
import time
import urllib.parse

CERTS, STATE = sys.argv[1], sys.argv[2]
LOG_LOCK = threading.Lock()


def log_line(name, method, path):
    with LOG_LOCK:
        with open(os.path.join(STATE, "requests.log"), "a") as f:
            f.write(f"{name} {method} {path}\n")


def body_of(n):
    return bytes(97 + (i % 26) for i in range(n))


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_name_tag = "?"

    def log_message(self, fmt, *args):
        pass

    def send_body(self, code, body, ctype="application/octet-stream", extra=()):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def send_chunked(self, body, chunk=97):
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        for i in range(0, len(body), chunk):
            part = body[i:i + chunk]
            self.wfile.write(b"%x\r\n" % len(part) + part + b"\r\n")
        self.wfile.write(b"0\r\n\r\n")

    def raw_response(self, status_line, headers, body, close=False, abrupt=False):
        """Write a response byte for byte.  close: the body ends with the
        connection (no Content-Length, no chunking); then TLS ends with
        close_notify, as a correct server does, unless abrupt (truncation:
        a bare TCP close)."""
        out = status_line + b"\r\nContent-Type: application/octet-stream\r\n"
        for k, v in headers:
            out += ("%s: %s\r\n" % (k, v)).encode("latin-1")
        self.wfile.write(out + b"\r\n" + body)
        self.wfile.flush()
        if close:
            self.close_connection = True
            if not abrupt and isinstance(self.connection, ssl.SSLSocket):
                try:
                    self.connection.unwrap()
                except (ssl.SSLError, OSError):
                    pass

    def do_GET(self):
        log_line(self.server_name_tag, "GET", self.path)
        u = urllib.parse.urlsplit(self.path)
        q = dict(urllib.parse.parse_qsl(u.query))
        p = u.path
        if p == "/hello":
            self.send_body(200, b"hello world\n", "text/plain")
        elif p == "/bytes":
            self.send_body(200, bytes(range(256)) * 2)
        elif p == "/big":
            self.send_body(200, body_of(int(q["n"])))
        elif p == "/big-chunked":
            self.send_chunked(body_of(int(q["n"])), 4096)
        elif p == "/frame":
            body = body_of(1000)
            mode = q.get("mode", "length")
            if mode == "length":
                self.send_body(200, body)
            elif mode == "length0":
                self.send_body(200, b"")
            elif mode == "chunked":
                self.send_chunked(body)
            elif mode == "http10-length":
                self.raw_response(b"HTTP/1.0 200 OK", [("Content-Length", str(len(body)))], body)
            elif mode == "http10-close":
                self.raw_response(b"HTTP/1.0 200 OK", [], body, close=True)
            elif mode == "te-gzip":   # a last coding other than chunked: close-delimited
                self.raw_response(b"HTTP/1.1 200 OK", [("Transfer-Encoding", "gzip")], body, close=True)
            else:   # close-delimited: no length, no chunking
                self.raw_response(b"HTTP/1.1 200 OK", [("Connection", "close")], body,
                                  close=True, abrupt=(mode == "close-abrupt"))
        elif p == "/bodyless":
            # 204 and 304 end at the header block: no length, no chunking
            code = int(q["code"])
            reason = {204: b"No Content", 304: b"Not Modified"}[code]
            self.raw_response(b"HTTP/1.1 %d %s" % (code, reason), [("X-Bodyless", "1")], b"")
        elif p == "/redirect-close":
            # a close-delimited 302; Location /hello (length-framed)
            self.raw_response(b"HTTP/1.1 302 Found", [("Location", "/hello"), ("Connection", "close")],
                              b"moved\n", close=True)
        elif p == "/status":
            code = int(q["code"])
            self.send_body(code, b"status %d\n" % code, "text/plain")
        elif p == "/slow":
            time.sleep(int(q["ms"]) / 1000)
            self.send_body(200, b"hello world\n", "text/plain")
        elif p == "/slow-body":
            body = b"late body\n"
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.flush()
            time.sleep(int(q["ms"]) / 1000)
            self.wfile.write(body)
        elif p == "/redirect":
            n = int(q["n"])
            loc = "/hello" if n <= 1 else "/redirect?n=%d" % (n - 1)
            self.send_body(302, b"", extra=[("Location", loc)])
        elif p == "/redir-to":
            self.send_body(int(q.get("code", "302")), b"", extra=[("Location", q["url"])])
        elif p == "/slow-redirect":
            time.sleep(int(q["ms"]) / 1000)
            n = int(q["n"])
            loc = "/hello" if n <= 1 else "/slow-redirect?ms=%s&n=%d" % (q["ms"], n - 1)
            self.send_body(302, b"", extra=[("Location", loc)])
        elif p == "/relative":
            self.send_body(302, b"", extra=[("Location", "/hello")])
        elif p == "/many-headers":
            self.send_body(200, b"ok\n", extra=[("X-H%d" % i, "v") for i in range(int(q["n"]))])
        elif p == "/huge-header":
            self.send_body(200, b"ok\n", extra=[("X-Huge", "h" * int(q["n"]))])
        elif p == "/echo":
            lines = "".join("%s: %s\n" % (k.lower(), v) for k, v in self.headers.items())
            self.send_body(200, lines.encode("latin-1"), "text/plain")
        elif p == "/json":
            self.send_body(200, b'{"name": "glon", "version": 2, "ok": true}', "application/json")
        else:
            self.send_body(404, b"not found\n", "text/plain")


def serve(name, ctx):
    cls = type("H_" + name, (Handler,), {"server_name_tag": name})
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), cls)
    srv.daemon_threads = True
    if ctx is not None:
        srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv.server_address[1]


def tls_ctx(pem, max_tls11=False):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(pem)
    if max_tls11:
        ctx.set_ciphers("DEFAULT:@SECLEVEL=0")
        ctx.minimum_version = ssl.TLSVersion.TLSv1
        ctx.maximum_version = ssl.TLSVersion.TLSv1_1
    return ctx


def main():
    ports = {"http": serve("http", None)}
    for name, pem in [("good", "good.pem"), ("wrong", "wrong-host.pem"), ("self", "self.pem"),
                      ("expired", "expired.pem"), ("untrusted", "untrusted.pem")]:
        ports[name] = serve(name, tls_ctx(os.path.join(CERTS, pem)))
    try:
        ports["tls11"] = serve("tls11", tls_ctx(os.path.join(CERTS, "good.pem"), True))
    except (ssl.SSLError, ValueError) as e:
        print("tls11 server unavailable: %s" % e, file=sys.stderr)
    # blackhole: backlog 0, never accepted, filled by idle connections
    bh = socket.socket()
    bh.bind(("127.0.0.1", 0))
    bh.listen(0)
    fillers = []
    for _ in range(8):
        c = socket.socket()
        c.setblocking(False)
        try:
            c.connect(bh.getsockname())
        except BlockingIOError:
            pass
        fillers.append(c)
    ports["blackhole"] = bh.getsockname()[1]
    with open(os.path.join(STATE, "ports.tmp"), "w") as f:
        for k, v in ports.items():
            f.write("%s=%d\n" % (k, v))
    os.replace(os.path.join(STATE, "ports.tmp"), os.path.join(STATE, "ports"))
    end = time.time() + 900
    while time.time() < end and not os.path.exists(os.path.join(STATE, "stop")):
        time.sleep(0.2)


main()
