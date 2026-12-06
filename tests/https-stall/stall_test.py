#!/usr/bin/env python3
"""HTTPS worker-stall regression (GL-OPS-1), independent of any application.

Root cause: the server ran one CivetWeb worker.  The worker owns a connection
from TLS handshake to close, so a connection that sends no request (a reverse
proxy's spare or pooled upstream connection, a browser preconnect) held it for
the whole request timeout while every other connection queued behind it:
12 clients x 4 requests behind 7 such connections took p95 71 s, all 200.

Checks (bounded, loopback only, port 8443, the G1 self-signed certificate):
  1 control: --http-threads 1 --http-timeout-ms 3000 with one silent
    connection delays the clients by about the timeout (the defect, so the
    test can see it)
  2 default workers: 7 silent TLS connections and 7 silent TCP connections,
    12 clients x 4 keep-alive requests: all 200, slowest well under the
    timeout
  3 Glon evaluation stays serialised: 64 concurrent /count requests return
    1..64 exactly once
  4 the server's report: requests = completed, no errors

usage: stall_test.py --glon ./glon [--bridge]
  --bridge runs every server with --http-bridge (ACCT-R R2): the same checks
  must hold when the main thread runs Glon for the workers.
"""
import argparse, http.client, os, socket, ssl, subprocess, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CERT = os.path.join(ROOT, "tests", "https-g1", ".cert", "server.pem")
APP = os.path.join(HERE, "app.glon")
PORT = 8443
# Windows: orderly stop through a named event (--http-stop-event), as the G1
# suite does; elsewhere SIGINT/SIGTERM.  Older trees lack the helper.
sys.path.insert(0, os.path.dirname(HERE))
try:
    from win_shutdown import create_stop_event, set_stop_event, close_stop_event
except ImportError:
    create_stop_event = lambda: (None, None)
    set_stop_event = close_stop_event = lambda h: None
EVENTS = {}
EXTRA = []                       # --bridge: ["--http-bridge"]
CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE

passed = failed = 0
def ok(m):
    global passed; passed += 1; print("  ok: " + m)
def bad(m):
    global failed; failed += 1; print("  FAIL: " + m)

def port_free():
    s = socket.socket()
    try: s.connect(("127.0.0.1", PORT)); return False
    except OSError: return True
    finally: s.close()

def start(glon, *flags):
    for _ in range(100):
        if port_free(): break
        time.sleep(0.1)
    name, handle = create_stop_event()
    ev = ["--http-stop-event", name] if name else []
    p = subprocess.Popen([glon, "--http-cert", CERT, "--http-keep-alive", "--http-report", *ev, *EXTRA, *flags, APP],
                         stderr=subprocess.PIPE, text=True)
    EVENTS[p.pid] = handle
    for _ in range(100):
        if not port_free(): return p
        if p.poll() is not None: break
        time.sleep(0.05)
    raise SystemExit("server did not start: " + (p.stderr.read() if p.stderr else ""))

def signal_stop(p, sig):
    """orderly stop: the named event on Windows, else the signal"""
    h = EVENTS.get(p.pid)
    if h: set_stop_event(h)
    else: p.send_signal(sig)

def stop(p):
    signal_stop(p, 2)
    try: _, err = p.communicate(timeout=20)
    except subprocess.TimeoutExpired: p.kill(); _, err = p.communicate()
    return err

def silent(n_tls, n_tcp, holders):
    for _ in range(n_tcp):
        holders.append(socket.create_connection(("127.0.0.1", PORT)))
    for _ in range(n_tls):
        s = socket.create_connection(("127.0.0.1", PORT)); holders.append(s)
        def hs(s=s):
            try: holders.append(CTX.wrap_socket(s))
            except Exception: pass
        threading.Thread(target=hs, daemon=True).start()
    time.sleep(0.3)

def clients(n, path="/status", per=4):
    lat, codes, bodies, lock = [], {}, [], threading.Lock()
    def one():
        c = http.client.HTTPSConnection("127.0.0.1", PORT, context=CTX, timeout=60)
        for _ in range(per):
            t = time.monotonic()
            try:
                c.request("GET", path); r = c.getresponse(); b = r.read(); code = r.status
            except Exception as e:
                code, b = type(e).__name__, b""
                c.close(); c = http.client.HTTPSConnection("127.0.0.1", PORT, context=CTX, timeout=60)
            with lock:
                lat.append(time.monotonic() - t); codes[code] = codes.get(code, 0) + 1; bodies.append(b)
        c.close()
    ts = [threading.Thread(target=one) for _ in range(n)]
    t0 = time.monotonic()
    for t in ts: t.start()
    for t in ts: t.join()
    return sorted(lat), codes, bodies, time.monotonic() - t0

def req(method, path, body=None, timeout=30):
    """One request on a fresh connection: (status or exception name, body)."""
    c = http.client.HTTPSConnection("127.0.0.1", PORT, context=CTX, timeout=timeout)
    try:
        c.request(method, path, body=body,
                  headers={"Content-Type": "text/plain"} if body is not None else {})
        r = c.getresponse(); return r.status, r.read()
    except Exception as e:
        return type(e).__name__, b""
    finally:
        c.close()

def parallel(fn, n):
    out, lock = [], threading.Lock()
    def run(i):
        v = fn(i)
        with lock: out.append(v)
    ts = [threading.Thread(target=run, args=(i,)) for i in range(n)]
    for t in ts: t.start()
    for t in ts: t.join()
    return out

def report(err):
    rep = [l for l in err.splitlines() if "requests=" in l]
    return dict(kv.split("=") for kv in rep[-1].split(": ", 2)[-1].split()) if rep else {}

def robustness(a):
    print("== 5 request isolation: 32 clients x 8 mixed GET/POST /echo")
    p = start(a.glon)
    try:
        def client(i):
            bad_ = []
            for k in range(8):
                tok = "c%d-k%d" % (i, k)
                if k % 2:
                    st, b = req("POST", "/echo?id=" + tok, body=("body-" + tok).encode())
                    want = ("POST|id=%s|body-%s" % (tok, tok)).encode()
                else:
                    st, b = req("GET", "/echo?id=" + tok)
                    want = ("GET|id=%s|" % tok).encode()
                if st != 200 or b != want: bad_.append((tok, st, b[:60]))
            return bad_
        errs = [e for r in parallel(client, 32) for e in r]
        (ok if not errs else bad)("256 requests each got their own method, query and body back"
                                  if not errs else "mismatched responses: %s" % errs[:3])

        print("== 6 handler SIN! under load")
        res = parallel(lambda i: req("GET", "/boom" if i % 4 == 0 else "/status"), 64)
        codes = {}
        for s, _ in res: codes[s] = codes.get(s, 0) + 1
        after = req("GET", "/status")
        (ok if codes == {500: 16, 200: 48} and after == (200, b"ok") else bad)(
            "16 x /boom -> 500, 48 x /status -> 200, server still serving (%s)" % codes)

        print("== 7 client disconnects mid-request")
        def abrupt(i):
            s = CTX.wrap_socket(socket.create_connection(("127.0.0.1", PORT)))
            s.sendall(b"GET /echo?gone HTTP/1.1\r\nHost: x\r\n\r\n"); s.close()
            return req("GET", "/status")
        res = parallel(abrupt, 24)
        (ok if all(r == (200, b"ok") for r in res) and req("GET", "/status") == (200, b"ok") else bad)(
            "24 clients closed right after sending; every following request answered")
    finally:
        err = stop(p)
    f = report(err)
    (ok if f and p.returncode == 0 and f.get("errors") == "0" else bad)(
        "server exited %s; report %s" % (p.returncode, {k: f.get(k) for k in ("requests", "completed", "errors", "rejected", "write_failures")}))

    print("== 8 http/stop under concurrent load")
    p = start(a.glon); stop_res = {}
    def loader(i):
        out = []
        for _ in range(20):
            out.append(req("GET", "/status", timeout=10)[0])
        return out
    t = threading.Thread(target=lambda: stop_res.setdefault("r", parallel(loader, 16)))
    t.start(); time.sleep(0.3)
    st = req("GET", "/stop")
    t.join()
    try: rc = p.wait(timeout=10)
    except subprocess.TimeoutExpired: p.kill(); rc = "hung"
    codes = {}
    for r in stop_res["r"]:
        for c in r: codes[c] = codes.get(c, 0) + 1
    (ok if st == (200, b"stopping") and rc == 0 and 500 not in codes else bad)(
        "/stop answered %s, server exited %s, other requests %s (200 before the stop; 503 or refused after; no 500)" % (st, rc, codes))

    print("== 9 --http-max-requests is exact under concurrency")
    p = start(a.glon, "--http-max-requests", "20")
    res = parallel(lambda i: req("GET", "/count", timeout=10), 48)
    try: rc = p.wait(timeout=10)
    except subprocess.TimeoutExpired: p.kill(); rc = "hung"
    err = p.stderr.read() if p.stderr else ""
    vals = sorted(int(b) for s, b in res if s == 200)
    others = sorted(set(str(s) for s, _ in res if s != 200))
    f = report(err)
    (ok if vals == list(range(1, 21)) and rc == 0 and f.get("completed") == "20" else bad)(
        "48 concurrent requests, limit 20: exactly 20 evaluated (1..20), others %s, exit %s, completed %s" % (others, rc, f.get("completed")))

    print("== 10 SIGTERM (Windows: the stop event) under load")
    p = start(a.glon)
    t = threading.Thread(target=lambda: parallel(loader, 16)); t.start(); time.sleep(0.3)
    signal_stop(p, 15)
    try: rc = p.wait(timeout=10)
    except subprocess.TimeoutExpired: p.kill(); rc = "hung"
    t.join()
    (ok if rc == 0 else bad)("SIGTERM during 16-client load: exit %s" % rc)

def static_files(a):
    import hashlib
    print("== 11 static files under load (--http-root %s) with silent connections" % a.static)
    files = sorted(f for f in os.listdir(a.static) if os.path.isfile(os.path.join(a.static, f)))
    want = {f: hashlib.sha256(open(os.path.join(a.static, f), "rb").read()).hexdigest() for f in files}
    p = start(a.glon, "--http-root", a.static); held = []
    try:
        silent(7, 0, held)
        def client(i):
            errs = []
            for f in files:
                st, b = req("GET", "/" + f)
                if st != 200 or hashlib.sha256(b).hexdigest() != want[f]: errs.append((f, st))
            return errs
        t0 = time.monotonic()
        errs = [e for r in parallel(client, 24) for e in r]
        dt = time.monotonic() - t0
        (ok if not errs and dt < 5 else bad)(
            "24 clients x %d files: all 200 and byte-identical (sha256), %.2f s with 7 silent connections" % (len(files), dt)
            if not errs else "static errors: %s" % errs[:3])
    finally:
        for s in held: s.close()
        stop(p)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--glon", required=True)
    ap.add_argument("--static", help="directory for --http-root (builds with static serving)")
    ap.add_argument("--bridge", action="store_true", help="run every server with --http-bridge")
    a = ap.parse_args()
    if a.bridge: EXTRA.append("--http-bridge")
    print("== 1 control: one worker, one silent connection, 3 s request timeout")
    p = start(a.glon, "--http-threads", "1", "--http-timeout-ms", "3000"); held = []
    try:
        silent(1, 0, held)
        lat, codes, _, _ = clients(12)
    finally:
        for s in held: s.close()
        stop(p)
    (ok if codes == {200: 48} and lat[-1] >= 2.5 else bad)(
        "single worker: slowest request %.2f s behind one silent connection (codes %s): the defect is visible" % (lat[-1], codes))

    print("== 2 default workers: 7 silent TLS + 7 silent TCP connections")
    p = start(a.glon, "--http-timeout-ms", "10000"); held = []
    try:
        silent(7, 7, held)
        lat, codes, _, total = clients(12)
        p95 = lat[int(0.95 * len(lat))]
        (ok if codes == {200: 48} and lat[-1] < 3.0 else bad)(
            "12 clients x 4 requests: %s, p95 %.2f s, max %.2f s, total %.2f s (was p95 ~71 s)" % (codes, p95, lat[-1], total))

        print("== 3 Glon evaluation stays serialised")
        _, codes, bodies, _ = clients(16, "/count", 4)
        vals = sorted(int(b) for b in bodies if b.isdigit())
        (ok if codes == {200: 64} and vals == list(range(1, 65)) else bad)(
            "64 concurrent /count requests returned 1..64 exactly once" if vals == list(range(1, 65))
            else "counter values %s (codes %s)" % (vals[:10], codes))
    finally:
        for s in held: s.close()
        err = stop(p)
    print("== 4 server report")
    rep = [l for l in err.splitlines() if "requests=" in l]
    fields = dict(kv.split("=") for kv in rep[-1].split(": ", 2)[-1].split()) if rep else {}
    (ok if fields and fields["requests"] == fields["completed"] and fields["errors"] == "0" else bad)(
        "report: %s" % (rep[-1] if rep else "missing"))

    robustness(a)
    if a.static:
        static_files(a)

    print("HTTPS_STALL %s (%d ok, %d failed)" % ("PASS" if failed == 0 else "FAIL", passed, failed))
    sys.exit(1 if failed else 0)

if __name__ == "__main__":
    main()
