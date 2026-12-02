#!/usr/bin/env python3
"""M10: bounded HTTP stack-exhaustion recovery acceptance.

Starts one disposable HTTPS worker in task mode and checks that a task which
exhausts its stack is terminated at a safe boundary: the owner answers 500,
keeps the first response when one already exists, releases the request and
continues serving.  It also exercises repeated exhaustion, concurrency (more
requests than task slots), client aborts, and SQLite use after exhaustion.

The build must include file, http, task, loop and sqlite modules.
"""

import argparse
import collections
import http.client
import os
import pathlib
import re
import shutil
import signal
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = ROOT / "tests" / "glon-worlds-m10" / "http-exhaust-app.glon"
CERT = ROOT / "tests" / "https-g1" / ".cert" / "server.pem"
HOST = "127.0.0.1"
PORT = 8694
WORKERS = 6
PER_WORKER = 20


def wait_port(timeout=20):
    end = time.time() + timeout
    while time.time() < end:
        try:
            socket.create_connection((HOST, PORT), timeout=0.3).close()
            return True
        except OSError:
            time.sleep(0.05)
    return False


def request(ctx, path, timeout=30):
    c = http.client.HTTPSConnection(HOST, PORT, context=ctx, timeout=timeout)
    try:
        c.request("GET", path)
        r = c.getresponse()
        return r.status, r.read().decode("latin1")
    finally:
        c.close()


def abort_request(ctx):
    """Send a request and close immediately (client cancellation)."""
    s = socket.create_connection((HOST, PORT), timeout=5)
    ss = ctx.wrap_socket(s, server_hostname="x")
    ss.sendall(b"GET /deep HTTP/1.1\r\nHost: x\r\n\r\n")
    ss.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--glon", default=str(ROOT / "glon"))
    args = ap.parse_args()
    fails = []

    subprocess.run([str(ROOT / "tests/https-g1/make-cert.sh")],
                   check=True, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    io_root = pathlib.Path(tempfile.mkdtemp(prefix="m10-http-"))
    log = io_root / "server.log"
    ctx = ssl._create_unverified_context()

    p = subprocess.Popen(
        [args.glon, "--host-bridge", "native", "--http-tasks",
         "--http-threads", "4", "--http-keep-alive", "--http-report",
         "--http-cert", str(CERT), "--io-root", str(io_root),
         "--allow-file-read", "--allow-file-write", str(APP)],
        cwd=str(ROOT), stdout=open(log, "w+"), stderr=subprocess.STDOUT,
        start_new_session=True)
    try:
        if not wait_port():
            raise SystemExit("server did not start")

        checks = [
            ("/dbinit", 200, "dbinit"),
            ("/ok", 200, "OK"),
            ("/deep", 500, "internal error"),
            ("/partial", 200, "partial"),
            ("/twice", 200, "twice"),
            ("/after", 200, "124750"),
            ("/db", 200, "alpha"),
        ]
        for path, want_status, want_body in checks:
            try:
                st, body = request(ctx, path)
            except Exception as e:  # noqa: BLE001 - report the failure
                fails.append("%s raised %s" % (path, e))
                continue
            if st != want_status or body != want_body:
                fails.append("%s -> %s %r, want %s %r" %
                             (path, st, body, want_status, want_body))
            else:
                print("PASS: %-9s -> %s %r" % (path, st, body))

        results = collections.Counter()
        errors = []

        def worker(w):
            for i in range(PER_WORKER):
                path = ["/deep", "/ok", "/db"][(w + i) % 3]
                try:
                    st, body = request(ctx, path)
                except Exception as e:  # noqa: BLE001
                    errors.append("%s raised %s" % (path, e))
                    continue
                results[(path, st)] += 1
                if path == "/deep":
                    if st != 500 or body != "internal error":
                        errors.append("/deep -> %s %r" % (st, body))
                elif path == "/db":
                    if st != 200 or body != "alpha":
                        errors.append("/db -> %s %r" % (st, body))
                elif st != 200 or body != "OK":
                    errors.append("/ok -> %s %r" % (st, body))

        threads = [threading.Thread(target=worker, args=(w,))
                   for w in range(WORKERS)]
        started = time.time()
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        elapsed = time.time() - started
        want = WORKERS * PER_WORKER
        done = sum(results.values())
        print("PASS: concurrent %d/%d requests in %.1fs: %s" %
              (done, want, elapsed, dict(results)))
        if done != want:
            fails.append("concurrent run completed %d/%d requests" % (done, want))
        if errors:
            fails.append("concurrent run errors: %s" % errors[:4])

        for _ in range(5):
            abort_request(ctx)
        time.sleep(1.0)
        for path, want_status, want_body in (
                ("/ok", 200, "OK"), ("/db", 200, "alpha"),
                ("/deep", 500, "internal error")):
            st, body = request(ctx, path)
            if st != want_status or body != want_body:
                fails.append("after abort %s -> %s %r" % (path, st, body))
        print("PASS: worker survived client aborts")

        alive = p.poll() is None
        if not alive:
            fails.append("server exited before shutdown (rc=%r)" % p.returncode)
    finally:
        if p.poll() is None:
            os.killpg(p.pid, signal.SIGTERM)
        try:
            p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
        text = log.read_text(errors="replace") if log.exists() else ""

    m = re.search(
        r"requests=(\d+) completed=(\d+) errors=(\d+) rejected=(\d+) "
        r"write_failures=(\d+)", text)
    if not m:
        fails.append("server report line missing")
    else:
        req_n, comp, err, rej, wf = (int(x) for x in m.groups())
        print("PASS: report requests=%d completed=%d errors=%d rejected=%d "
              "write_failures=%d" % (req_n, comp, err, rej, wf))
        if comp != req_n:
            fails.append("completed %d != requests %d" % (comp, req_n))
        if err:
            fails.append("%d server errors" % err)
        if rej:
            fails.append("%d rejected requests" % rej)
        if wf and wf != 5:
            fails.append("unexpected write_failures %d (want 5 aborts)" % wf)
    if "[dump]" in text or "halted" in text:
        fails.append("server log contains a machine fail-stop")

    shutil.rmtree(io_root, ignore_errors=True)
    for f in fails:
        print("FAIL:", f)
    print("M10_HTTP PASS" if not fails else "M10_HTTP FAIL")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
