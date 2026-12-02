#!/usr/bin/env python3
"""GLON-WORLDS-W5.4: verify the current host ceilings block image sharing."""

import http.client
import os
import pathlib
import shutil
import signal
import socket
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
HOST, PORT = "127.0.0.1", 8543


def fail(msg):
    print("FAIL:", msg)
    raise SystemExit(1)


def ok(msg):
    print("PASS:", msg)


def main():
    header = (ROOT / "glon_http.h").read_text()
    source = (ROOT / "glon_http.c").read_text()
    cli = (ROOT / "glon.c").read_text()
    if "#define GLON_HTTP_REQUEST_BODY_HARD    4096u" not in header:
        fail("request body hard cap is no longer 4096")
    if "#define GLON_HTTP_RESPONSE_CAP (64u * 1024u)" not in header:
        fail("response body cap is no longer 64 KiB")
    if "GLON_HTTP_REQUEST_BODY_HARD" not in source or "v > GLON_HTTP_REQUEST_BODY_HARD" not in cli:
        fail("host/CLI body-cap enforcement not found")
    ok("host source still caps request bodies at 4096 bytes and responses at 64 KiB")

    td = pathlib.Path(tempfile.mkdtemp(prefix="w54-limit-"))
    io = td / "io"
    (io / "web").mkdir(parents=True)
    shutil.copyfile(HTML, io / "web" / "index.html")
    app = td / "server.glon"
    app.write_text(APP.read_text().replace("gw/port: 8443", "gw/port: 8543"))
    log = open(td / "log", "a+")
    proc = subprocess.Popen(
        [str(GLON), "--host-bridge", "native", "--http-tasks", "--http-bind", HOST,
         "--http-cert", str(CERT), "--io-root", str(io),
         "--allow-file-read", "--allow-file-write", "--http-timeout-ms", "30000",
         "--http-max-body", "4096"] + LIBS + [str(app)],
        cwd=str(ROOT), stdout=log, stderr=subprocess.STDOUT,
        text=True, start_new_session=True)
    ctx = ssl._create_unverified_context()
    try:
        for _ in range(200):
            try:
                raw = socket.create_connection((HOST, PORT), timeout=0.3)
                raw.settimeout(0.5)
                ctx.wrap_socket(raw, server_hostname="localhost").close()
                break
            except OSError:
                time.sleep(0.05)
        else:
            fail("temporary server did not start")
        conn = http.client.HTTPSConnection(HOST, PORT, context=ctx, timeout=20)
        body = b"x" * 5000
        conn.request("POST", "/api/messages", body=body,
                     headers={"Content-Type": "application/octet-stream",
                              "Content-Length": str(len(body))})
        res = conn.getresponse()
        data = res.read()
        conn.close()
        if res.status != 413 or b"request body too large" not in data:
            fail(f"5000-byte POST was not rejected with 413: {res.status} {data[:80]!r}")
        ok("5000-byte request is rejected with 413 before any Glon handler runs")
    finally:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
        log.close()
        shutil.rmtree(td, ignore_errors=True)

    run = subprocess.run([str(GLON), "--http-max-body", "3000000"],
                         cwd=str(ROOT), capture_output=True, text=True)
    if run.returncode == 0:
        fail("CLI unexpectedly accepted --http-max-body above the hard cap")
    ok("CLI rejects --http-max-body above the hard cap")

    print("W5.4_HOST_LIMIT PASS")


if __name__ == "__main__":
    main()
