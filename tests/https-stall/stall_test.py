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

usage: stall_test.py --glon ./glon
"""
import argparse, http.client, os, socket, ssl, subprocess, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CERT = os.path.join(ROOT, "tests", "https-g1", ".cert", "server.pem")
APP = os.path.join(HERE, "app.glon")
PORT = 8443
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
    p = subprocess.Popen([glon, "--http-cert", CERT, "--http-keep-alive", "--http-report", *flags, APP],
                         stderr=subprocess.PIPE, text=True)
    for _ in range(100):
        if not port_free(): return p
        if p.poll() is not None: break
        time.sleep(0.05)
    raise SystemExit("server did not start: " + (p.stderr.read() if p.stderr else ""))

def stop(p):
    p.send_signal(2)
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

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--glon", required=True); a = ap.parse_args()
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

    print("HTTPS_STALL %s (%d ok, %d failed)" % ("PASS" if failed == 0 else "FAIL", passed, failed))
    sys.exit(1 if failed else 0)

if __name__ == "__main__":
    main()
