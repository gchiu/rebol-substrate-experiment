#!/usr/bin/env python3
"""GLON-TCP-03 combined acceptance.

Builds on tcp-g2: a live HTTPS request composes SQLite -> TCP -> file -> sec,
and a slow TCP operation's effect on unrelated HTTPS requests is measured.
Requires MODULES=file,http,tcp,sec,sqlite,net,loop (net is linked, not used in a
handler) and MEM_PROFILE=server.
"""
import hashlib
import http.client
import os
import signal
import socket
import socketserver
import sqlite3
import ssl
import subprocess
import sys
import tempfile
import threading
import time

HOST = "127.0.0.1"
HTTP_PORT = 9444
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CERT = os.path.join(ROOT, "tests", "https-g1", ".cert", "server.pem")
SHA_ABC = hashlib.sha256(b"abc").hexdigest()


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


def request(method, path, body=None, timeout=15.0):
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
        fail("build ./glon with MODULES=file,http,tcp,sec,sqlite,net,loop first")
    subprocess.run(["sh", os.path.join(ROOT, "tests", "https-g1", "make-cert.sh")],
                   check=True)

    echo = EchoServer((HOST, 0), EchoHandler)
    port = echo.server_address[1]
    threading.Thread(target=echo.serve_forever, daemon=True).start()

    work = tempfile.mkdtemp(prefix="tcp-g3-")
    with open(os.path.join(work, "chain.txt"), "w") as f:
        f.write("FILE-OK\n")
    src = open(os.path.join(HERE, "app.glon")).read().replace("_PORT_", str(port))
    app = os.path.join(work, "app.glon")
    with open(app, "w") as f:
        f.write(src)

    argv = [glon, "--http-cert", CERT, "--http-bridge",
            "--allow-tcp", "--tcp-allow-host", HOST, "--tcp-allow-port", str(port),
            "--allow-file-read", "--allow-file-write", "--io-root", work,
            "--tcp-report", app]
    proc = subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                            text=True)
    try:
        wait_tls()

        st, body = request("GET", "/all")
        expected = ("chain-all|FILE-OK\n|" + SHA_ABC).encode()
        if st != 200 or body != expected:
            fail(f"combined chain: status={st} body={body!r} expected={expected!r}")
        ok("SQLite -> TCP -> file -> sec -> HTTPS response")

        # A slow TCP operation holds the serialized evaluator; measure the
        # additive latency on an unrelated request that arrives meanwhile.
        slow_result = {}

        def slow():
            slow_result["r"] = request("GET", "/slow")
        t = threading.Thread(target=slow)
        t.start()
        time.sleep(0.15)
        t0 = time.monotonic()
        st, body = request("POST", "/echo", b"fast-probe")
        fast_ms = (time.monotonic() - t0) * 1000.0
        t.join(timeout=15)
        if slow_result.get("r") != (200, b"SLOW-DONE"):
            fail(f"slow request: {slow_result.get('r')!r}")
        if st != 200 or body != b"fast-probe":
            fail(f"fast request: status={st} body={body!r}")
        if not (400.0 <= fast_ms <= 3000.0):
            fail(f"fast request latency {fast_ms:.0f} ms outside expected additive range")
        ok(f"slow TCP delays unrelated HTTPS by {fast_ms:.0f} ms (serialized, bounded)")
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

    db = os.path.join(work, "chain.db")
    if not os.path.exists(db):
        fail("SQLite database was not created")
    con = sqlite3.connect(db)
    rows = con.execute("select v from t").fetchall()
    con.close()
    if ("tcp03",) not in rows:
        fail(f"SQLite row missing: {rows!r}")
    ok("SQLite insert committed before the response")

    print("tcp-g3: all checks passed")


if __name__ == "__main__":
    main()
