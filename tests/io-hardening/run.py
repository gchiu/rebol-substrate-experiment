#!/usr/bin/env python3
"""GLON-IO-HARDENING-01 acceptance: T2 and F2.

T2: an HTTPS application that never names the TCP module must work on a
binary built with tcp (the TCP drain runs only once tcp.glon is loaded).
F2: under --http-bridge a file completion callback that raises fails only its
own request (HTTP 500), the host releases the handle that completion named
(closed, or discarded for a temp file), and the server keeps serving,
including concurrent clients.  Without the bridge a raising callback still
stops the CLI.

Usage: run.py <glon>   (built with MODULES=file,http[,tcp],loop)
Local only, bounded.  Port 9443.
"""
import concurrent.futures
import http.client
import os
import socket
import ssl
import subprocess
import sys
import tempfile
import time
from collections import Counter

HOST, PORT = "127.0.0.1", 9443
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CERT = os.path.join(ROOT, "tests", "https-g1", ".cert", "server.pem")
ATOMIC = os.path.join(ROOT, "modules", "file-atomic.glon")
FAILS = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else " " + str(detail)))
    if not cond:
        FAILS.append(name)


def request(path, timeout=10.0):
    ctx = ssl._create_unverified_context()
    try:
        c = http.client.HTTPSConnection(HOST, PORT, context=ctx, timeout=timeout)
        c.request("GET", path)
        r = c.getresponse()
        body = r.read().decode(errors="replace")
        c.close()
        return r.status, body
    except Exception as e:  # connection refused/reset: the server stopped
        return "ERR", type(e).__name__


def wait_listening(proc, timeout=15.0):
    end = time.time() + timeout
    while time.time() < end and proc.poll() is None:
        try:
            socket.create_connection((HOST, PORT), 0.2).close()
            return True
        except OSError:
            time.sleep(0.05)
    return False


def start(glon, work, bridge=True, max_handles=4):
    argv = [glon, "--http-cert", CERT]
    if bridge:
        argv.append("--http-bridge")
    argv += ["--allow-file-read", "--allow-file-write", "--io-root", work,
             "--io-max-handles", str(max_handles), ATOMIC,
             os.path.join(HERE, "app.glon")]
    proc = subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    if not wait_listening(proc):
        proc.kill()
        print(proc.communicate()[1])
        raise SystemExit("FAIL: server did not start")
    return proc


def stop(proc):
    if proc.poll() is None:
        proc.terminate()
    try:
        return proc.communicate(timeout=20)[1]
    except subprocess.TimeoutExpired:
        proc.kill()
        return proc.communicate()[1]


def main():
    glon = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "glon"))
    subprocess.run(["sh", os.path.join(ROOT, "tests", "https-g1", "make-cert.sh")],
                   check=True, stdout=subprocess.DEVNULL)
    work = tempfile.mkdtemp(prefix="glon-io-hardening-",
                            dir="/var/tmp" if os.path.isdir("/var/tmp") else None)
    with open(os.path.join(work, "data.txt"), "w") as f:
        f.write("hello file")

    proc = start(glon, work, max_handles=4)
    try:
        # T2: no tcp/ word anywhere in the application
        check("T2: HTTPS app without TCP answers", request("/ok") == (200, "hello file"), request("/ok"))

        # F2: raising whole-file read callback -> 500 for that request only
        st = request("/fail-read")
        check("F2: raising file/read callback answers 500", st[0] == 500, st)
        check("F2: server continues after file/read failure", request("/ok") == (200, "hello file"))

        # F2: raising after OPEN, more times than --io-max-handles: each handle
        # must be released, or /open-close would get no handle
        codes = Counter(request("/fail-open")[0] for _ in range(10))
        check("F2: 10 raising open callbacks answer 500", codes == Counter({500: 10}), codes)
        check("F2: open handles released (limit 4, after 10 failures)",
              request("/open-close") == (200, "opened"), request("/open-close"))

        # F2: raising in a READ completion on a held handle: closed by the host
        st = request("/fail-chunk")
        check("F2: raising read-chunk callback answers 500", st[0] == 500, st)
        st = request("/use-held")
        check("F2: the abandoned handle is closed (later use is stale)",
              st[0] == 200 and st[1].startswith("stale"), st)

        # F2: raising after TEMP_OPEN, more times than the handle limit: temp
        # files are discarded, not left in the I/O root
        codes = Counter(request("/fail-temp")[0] for _ in range(6))
        check("F2: 6 raising temp-open callbacks answer 500", codes == Counter({500: 6}), codes)
        leftovers = [n for n in os.listdir(work) if n != "data.txt"]
        check("F2: no temp files left after contained failures", leftovers == [], leftovers)
        check("F2: handles still available after temp failures",
              request("/open-close") == (200, "opened"))

        # concurrent clients while some requests fail
        paths = ["/fail-read" if i % 3 == 0 else "/ok" for i in range(60)]
        with concurrent.futures.ThreadPoolExecutor(12) as ex:
            res = list(ex.map(request, paths))
        ok = [r for p, r in zip(paths, res) if p == "/ok"]
        bad = [r for p, r in zip(paths, res) if p != "/ok"]
        check("F2: concurrent good requests unaffected (40/40)",
              all(r == (200, "hello file") for r in ok) and len(ok) == 40,
              Counter(map(str, ok)))
        check("F2: concurrent failing requests answer 500 (20/20)",
              all(r[0] == 500 for r in bad), Counter(map(str, bad)))
        check("server still running", proc.poll() is None)
    finally:
        err = stop(proc)
    check("contained errors were reported", err.count("callback error contained") >= 37,
          err.count("callback error contained"))
    check("server exited cleanly", proc.returncode == 0, proc.returncode)

    # Without the bridge, a raising callback still stops the CLI (unchanged).
    proc = start(glon, work, bridge=False)
    try:
        request("/fail-read")
        time.sleep(0.5)
        request("/ok")
        time.sleep(0.5)
    finally:
        err = stop(proc)
    check("without --http-bridge a raising file callback still stops the server",
          proc.returncode not in (0, None) and "contained" not in err, (proc.returncode, err[-300:]))

    print("io-hardening: %s (%d failed)" % ("all checks passed" if not FAILS else "FAILED", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
