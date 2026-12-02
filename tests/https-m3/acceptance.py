#!/usr/bin/env python3
"""K2 M3 focused acceptance: pre-response pump, peer, callbacks, lifecycle.

Bounded and local-only: binds 127.0.0.1:8443 with a self-signed certificate and
standard-library TLS/HTTP clients.
"""

import argparse
import http.client
import os
import pathlib
import signal
import socket
import ssl
import subprocess
import sys
import tempfile
import time

HOST = "127.0.0.1"
PORT = 8443
ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = ROOT / "tests" / "https-m3" / "prepump-app.glon"
SHA_ABC = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def fail(msg):
    print("FAIL:", msg)
    raise SystemExit(1)


def ok(msg):
    print("PASS:", msg)


def request(path, timeout=8.0):
    ctx = ssl._create_unverified_context()
    conn = http.client.HTTPSConnection(HOST, PORT, context=ctx, timeout=timeout)
    conn.request("GET", path)
    resp = conn.getresponse()
    body = resp.read().decode("utf-8", "replace")
    status = resp.status
    ctype = resp.getheader("Content-Type")
    conn.close()
    return status, ctype, body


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
    def __init__(self, glon, cert, io_root):
        self.proc = subprocess.Popen(
            [glon, "--host-bridge", "native", "--http-cert", cert,
             "--io-root", io_root, "--allow-file-read", "--allow-file-write",
             str(APP)],
            cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
            text=True,
        )

    def wait_ready(self, timeout=12.0):
        end = time.time() + timeout
        ctx = ssl._create_unverified_context()
        while time.time() < end:
            if self.proc.poll() is not None:
                fail("server exited before listening:\n" + self.proc.stderr.read())
            try:
                raw = socket.create_connection((HOST, PORT), timeout=0.3)
                raw.settimeout(0.5)
                ss = ctx.wrap_socket(raw, server_hostname="localhost")
                ss.close()
                return
            except OSError:
                time.sleep(0.05)
        fail("server did not accept TLS within %.1fs" % timeout)

    def stop(self, timeout=10.0):
        if self.proc.poll() is None:
            self.proc.send_signal(signal.SIGTERM)
        try:
            self.proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(timeout=5)
            fail("server did not stop after SIGTERM")
        return self.proc.returncode


def expect(path, status, body, label, ctype_prefix=None):
    got_status, got_ctype, got_body = request(path)
    if got_status != status:
        fail("%s: status %s, expected %s (body %r)" % (label, got_status, status, got_body))
    if body is not None and got_body != body:
        fail("%s: body %r, expected %r" % (label, got_body, body))
    if ctype_prefix and not (got_ctype or "").startswith(ctype_prefix):
        fail("%s: content type %r, expected prefix %r" % (label, got_ctype, ctype_prefix))
    ok("%s -> %s %s" % (label, got_status, (got_body[:40] + "…") if len(got_body) > 40 else got_body))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--glon", default=str(ROOT / "glon"))
    ap.add_argument("--cert", default=str(ROOT / "tests" / "https-g1" / ".cert" / "server.pem"))
    args = ap.parse_args()

    if not wait_port_free():
        fail("port 8443 is already in use")

    with tempfile.TemporaryDirectory(prefix="k2-m3-") as td:
        srv = Server(args.glon, args.cert, td)
        try:
            srv.wait_ready()

            expect("/plain", 200, "plain", "immediate response",
                   "text/plain")
            expect("/peer", 200, None, "http/peer field", "text/plain")
            peer = request("/peer")[2]
            if peer not in ("127.0.0.1", "::1", "::ffff:127.0.0.1"):
                fail("peer %r is not a loopback address" % peer)
            expect("/sha", 200, SHA_ABC,
                   "async security callback completion", "text/plain")
            expect("/db", 200, "value",
                   "async SQLite callback completion", "text/plain")
            expect("/fail", 400, "rejected",
                   "service error callback", "text/plain")
            expect("/boom", 500, None, "handler SIN becomes 500",
                   "text/plain")
            expect("/capture", 200, "captured", "request capture", "text/plain")
            expect("/stale", 409, "stale",
                   "stale request rejected after response", "text/plain")
            expect("/plain", 200, "plain",
                   "server still healthy after all paths", "text/plain")

            if srv.stop() != 0:
                fail("server did not exit cleanly")
            ok("server stopped cleanly")
        finally:
            if srv.proc.poll() is None:
                srv.proc.kill()

    print("HTTPS_M3_ACCEPTANCE PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
