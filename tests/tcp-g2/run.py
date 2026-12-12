#!/usr/bin/env python3
"""GLON-TCP-02 acceptance: HTTPS handlers that call a separate loopback TCP
service, plus cross-service (TCP -> file) callbacks, aborted clients and
concurrent clients.

Bounded, local-only.  Requires a binary built with MODULES=file,http,tcp,loop.
"""

import concurrent.futures
import http.client
import os
import signal
import socket
import socketserver
import ssl
import subprocess
import sys
import tempfile
import threading
import time

HOST = "127.0.0.1"
HTTP_PORT = 9443
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CERT = os.path.join(ROOT, "tests", "https-g1", ".cert", "server.pem")


def fail(msg):
    print("FAIL:", msg)
    raise SystemExit(1)


def ok(msg):
    print("PASS:", msg)


class EchoHandler(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(5.0)
        try:
            data = self.request.recv(4096)
            if b"slow" in data:
                time.sleep(1.0)
                self.request.sendall(b"SLOW-DONE")
            else:
                self.request.sendall(data)
        except OSError:
            pass


class EchoServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def wait_tls(timeout=15.0):
    ctx = ssl._create_unverified_context()
    end = time.time() + timeout
    while time.time() < end:
        try:
            raw = socket.create_connection((HOST, HTTP_PORT), timeout=0.3)
            raw.settimeout(0.5)
            ss = ctx.wrap_socket(raw, server_hostname="localhost")
            ss.close()
            return
        except OSError:
            time.sleep(0.05)
    fail("HTTPS server did not accept TLS")


def request(method, path, body=None, timeout=10.0):
    ctx = ssl._create_unverified_context()
    c = http.client.HTTPSConnection(HOST, HTTP_PORT, context=ctx, timeout=timeout)
    c.request(method, path, body=body, headers={"Content-Type": "application/octet-stream"})
    r = c.getresponse()
    data = r.read()
    c.close()
    return r.status, data


def main():
    glon = os.path.join(ROOT, "glon")
    if not os.access(glon, os.X_OK):
        fail("build ./glon with MODULES=file,http,tcp,loop first")
    subprocess.run(["sh", os.path.join(ROOT, "tests", "https-g1", "make-cert.sh")],
                   check=True)

    echo = EchoServer((HOST, 0), EchoHandler)
    port = echo.server_address[1]
    threading.Thread(target=echo.serve_forever, daemon=True).start()

    work = tempfile.mkdtemp(prefix="tcp-g2-")
    with open(os.path.join(work, "chain.txt"), "w") as f:
        f.write("FILE-OK\n")
    src = open(os.path.join(HERE, "app.glon")).read().replace("_PORT_", str(port))
    app = os.path.join(work, "app.glon")
    with open(app, "w") as f:
        f.write(src)

    argv = [glon, "--http-cert", CERT, "--http-bridge",
            "--allow-tcp", "--tcp-allow-host", HOST, "--tcp-allow-port", str(port)]
    if "--no-file" not in sys.argv:
        argv += ["--allow-file-read", "--io-root", work]
    argv += ["--tcp-report", app]
    proc = subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                            text=True)
    try:
        wait_tls()

        st, body = request("POST", "/echo", b"HELLO")
        if st != 200 or body != b"HELLO":
            fail(f"echo: status={st} body={body!r}")
        ok("HTTPS handler -> TCP echo -> browser")

        st, body = request("GET", "/pair")
        if st != 200 or body != b"one|two":
            fail(f"pair: status={st} body={body!r}")
        ok("two independent TCP connections in one handler")

        if "--no-file" not in sys.argv:
            st, body = request("GET", "/chain")
            if st != 200 or body != b"chain:FILE-OK\n":
                fail(f"chain: status={st} body={body!r}")
            ok("TCP callback -> file callback -> response")

        # Abort an HTTPS client while the handler waits on a slow TCP peer.
        ctx = ssl._create_unverified_context()
        raw = socket.create_connection((HOST, HTTP_PORT), timeout=2.0)
        ss = ctx.wrap_socket(raw, server_hostname="localhost")
        ss.sendall(b"GET /slow HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n")
        time.sleep(0.15)
        ss.close()
        time.sleep(1.6)
        st, body = request("POST", "/echo", b"AFTER-ABORT")
        if st != 200 or body != b"AFTER-ABORT":
            fail(f"abort recovery: status={st} body={body!r}")
        ok("client disconnect during TCP wait; server stays live")

        def one(i):
            payload = f"client-{i}".encode()
            st, body = request("POST", "/echo", payload)
            return i, st, body, payload
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
            results = list(ex.map(one, range(8)))
        for i, st, body, payload in results:
            if st != 200 or body != payload:
                fail(f"concurrent {i}: status={st} body={body!r}")
        ok("8 concurrent HTTPS clients with independent TCP round trips")
    finally:
        if proc.poll() is None:
            proc.send_signal(signal.SIGTERM)
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        echo.shutdown()
        echo.server_close()
        err = proc.stderr.read()
        if proc.returncode not in (0, -signal.SIGTERM):
            fail(f"server exit={proc.returncode}\n{err}")
        if "tcp:" in err:
            print(err.strip())

    print("tcp-g2: all checks passed")


if __name__ == "__main__":
    main()
