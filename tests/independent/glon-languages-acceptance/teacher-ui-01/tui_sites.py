#!/usr/bin/env python3
"""Measure remaining func-site headroom of an app under the deployed runtime (Claude, independent).

usage: tui_sites.py STACK_DIR APP_FILE LABEL

Func sites are assigned at parse time, one per `func` literal (R0-ARCHITECTURE). The app file is one
block ending in `app/start ]`; the test inserts K trivial `func` literals inside that block, just before
`app/start`, in a copy of APP_FILE. (Earlier attempts were invalid: a line prepended outside the block
stops the file being run as an app, and text appended after the block is never parsed because app/start
blocks in http/listen.) It starts it on a spare loopback port against a
private copy of the stack database, and binary-searches the largest K for which the app still loads and
serves /version.js. Remaining headroom = that K. Everything is written under STACK_DIR/sites/; the
backend is stopped by exact PID after each try.
"""
import os
import pathlib
import shutil
import signal
import socket
import ssl
import subprocess
import sys
import time
import urllib.request

D = pathlib.Path(sys.argv[1]); APP = pathlib.Path(sys.argv[2]); LABEL = sys.argv[3]
GLON = "/var/tmp/glon-srs9-runtime/glon-o2"; WEBGLON = "/var/tmp/glon-srs9-runtime/web.glon"
CERT = "/home/graham/repos/glon-acct-r/tests/https-g1/.cert/server.pem"
W = D / "sites" / (LABEL + "-inside"); (W / "io").mkdir(parents=True, exist_ok=True)
shutil.copyfile(D / "dbs/n100.db", W / "io/accounts.db")
src = APP.read_text()
CTX = ssl._create_unverified_context()


def port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def tries(k):
    p = port()
    extra = "".join("tui-site-probe-%d: func [] [ %d ]\n" % (i, i) for i in range(k))
    app = W / ("app-%d.glon" % k)
    body = src.replace("http/listen 9455", "http/listen %d" % p)
    assert body.rstrip().endswith("app/start\n]"), "unexpected app tail"
    cut = body.rstrip().rfind("app/start\n]")
    app.write_text(body[:cut] + extra + body[cut:])
    log = open(W / ("log-%d.txt" % k), "wb")
    pr = subprocess.Popen([GLON, "--http-bridge", "--host-bridge", "native", "--http-cert", CERT, "--http-bind", "127.0.0.1",
                           "--http-max-body", "12288", "--http-root", str(D / "stage/web"), "--io-root", str(W / "io"),
                           "--allow-file-read", "--allow-file-write", WEBGLON, str(app)],
                          cwd=str(W), stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    ok = False
    for _ in range(40):
        if pr.poll() is not None:
            break
        try:
            with urllib.request.urlopen("https://127.0.0.1:%d/version.js" % p, context=CTX, timeout=2) as r:
                ok = r.status == 200; break
        except Exception:
            time.sleep(0.25)
    if pr.poll() is None:
        os.kill(pr.pid, signal.SIGTERM)
        try:
            pr.wait(10)
        except subprocess.TimeoutExpired:
            os.kill(pr.pid, signal.SIGKILL); pr.wait()
    log.close()
    return ok


assert tries(0), "unmodified app does not start"
# exponential search for the first failing K (every bound reported is one that was actually tried)
lo, hi = 0, 1
while tries(hi):
    lo, hi = hi, hi * 2
    assert hi <= 65536, "no failure up to 65536 added funcs: probes are not being parsed"
while lo + 1 < hi:
    mid = (lo + hi) // 2
    if tries(mid):
        lo = mid
    else:
        hi = mid
best = lo
tail = (W / ("log-%d.txt" % hi)).read_text(errors="replace").strip().splitlines()[-3:]
print("SITES %s: app loads with up to %d additional func literals; %d fails (%s)" % (LABEL, best, hi, " | ".join(tail)[:200]))
