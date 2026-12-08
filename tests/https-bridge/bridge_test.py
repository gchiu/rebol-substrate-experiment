#!/usr/bin/env python3
"""ACCT-R R2: the --http-bridge request bridge with deferred sec/SQLite work.

With --http-bridge a CivetWeb worker queues each request and waits; the main
thread runs http/dispatch, drains sec/SQLite (and file) work until none
remains, so a callback can still answer the request, then takes the response.
The worker writes it after the server lock is released.

Checks (loopback, port 8443, the G1 self-signed certificate; the binary must be
built with MODULES=http,loop,sec,sqlite on a profile whose managed heap is at
least 1,048,576 cells, e.g. MEM_PROFILE=server):
  1 deferred responses: sec/sha256, sec/scrypt and a chain of SQLite
    callbacks answer their request; the values match Python's
  2 callback errors: a sec callback that raises before responding gives 500
    "no response", one that responds first keeps its 200; the server goes on
  3 handler errors: a raising handler 500, a silent one 500 "no response"
  4 concurrency: 32 clients x 8 mixed /echo, /sha, /scrypt, /put, /count
    requests each get their own answer; /count values are 1..64 once each;
    SQLite stored every /put
  5 headers: 32 request headers reach Glon (X-CSRF-Token last); a 33rd is
    dropped
  6 bodies: the source bridge passes 511 bytes and refuses 512 with 413;
    --host-bridge native passes 65,536 bytes and refuses 65,537 with 413;
    --http-max-body above 65,536 is refused at startup
  7 every Glon response carries Cache-Control: no-store
  8 queue timeout: a request still queued behind a long one after
    --http-timeout-ms gets 503 and never runs; the long one still gets 200
  9 http/stop with requests queued behind it: they get 503, the server
    exits 0
 10 SIGTERM (Windows: the stop event) while a request runs and others wait:
    it finishes with 200, the queued ones get 503, the server exits 0
 11 the server's report: no errors beyond the deliberate ones
 12 request isolation (GL-RUNTIME-REQUEST-ISOLATION; native bridge): an
    SQLite bind over the 8192-byte field cap, a bind of an INTEGER, a sec
    input over the 1024-byte field cap and a response with an INTEGER content
    type each fail only their own request (413, 422, 500, 500) while 32
    concurrent clients store and hash valid data; every valid SQLite write is
    kept, the server goes on serving and exits 0, and stderr names each
    rejected request and never a drain failure

usage: bridge_test.py --glon ./glon
"""
import argparse, hashlib, http.client, os, socket, ssl, subprocess, sys, tempfile, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CERT = os.path.join(ROOT, "tests", "https-g1", ".cert", "server.pem")
APP = os.path.join(HERE, "app.glon")
PORT = 8443
sys.path.insert(0, os.path.dirname(HERE))
try:
    from win_shutdown import create_stop_event, set_stop_event, close_stop_event
except ImportError:
    create_stop_event = lambda: (None, None)
    set_stop_event = close_stop_event = lambda h: None
EVENTS = {}
CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE
TEXT = b"text/plain; charset=utf-8"

passed = failed = 0
def ok(m):
    global passed; passed += 1; print("  ok: " + m)
def bad(m):
    global failed; failed += 1; print("  FAIL: " + m)
def check(cond, m):
    (ok if cond else bad)(m)

def port_free():
    s = socket.socket()
    try: s.connect(("127.0.0.1", PORT)); return False
    except OSError: return True
    finally: s.close()

def start(glon, root, *flags):
    for _ in range(100):
        if port_free(): break
        time.sleep(0.1)
    name, handle = create_stop_event()
    ev = ["--http-stop-event", name] if name else []
    p = subprocess.Popen([glon, "--http-bridge", "--http-cert", CERT, "--http-report",
                          "--io-root", root, "--allow-file-read", "--allow-file-write",
                          *ev, *flags, APP], cwd=root, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True)
    EVENTS[p.pid] = handle
    for _ in range(200):
        if not port_free(): return p
        if p.poll() is not None: break
        time.sleep(0.05)
    raise SystemExit("server did not start: " + (p.stderr.read() if p.stderr else ""))

def signal_stop(p, sig=2):
    h = EVENTS.get(p.pid)
    if h: set_stop_event(h)
    else: p.send_signal(sig)

def finish(p, sig=None, timeout=30):
    """Stop the server (by signal when `sig` is given), wait; (rc, stderr)."""
    if sig is not None and p.poll() is None: signal_stop(p, sig)
    try: _, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired: p.kill(); _, err = p.communicate(); return "hung", err
    return p.returncode, err

def report(err):
    rep = [l for l in err.splitlines() if "requests=" in l]
    return dict(kv.split("=") for kv in rep[-1].split(": ", 2)[-1].split()) if rep else {}

def req(method, path, body=None, headers=None, timeout=60, full=False):
    """One request on a fresh connection: (status or exception name, body[, response headers])."""
    c = http.client.HTTPSConnection("127.0.0.1", PORT, context=CTX, timeout=timeout)
    try:
        c.request(method, path, body=body, headers=headers or {})
        r = c.getresponse(); b = r.read()
        return (r.status, b, dict((k.lower(), v) for k, v in r.getheaders())) if full else (r.status, b)
    except Exception as e:
        return (type(e).__name__, b"", {}) if full else (type(e).__name__, b"")
    finally:
        c.close()

def raw(lines, timeout=30):
    """Send a hand-built request (exact header list); (status, body)."""
    s = CTX.wrap_socket(socket.create_connection(("127.0.0.1", PORT), timeout=timeout))
    try:
        s.sendall(("\r\n".join(lines) + "\r\n\r\n").encode())
        data = b""
        while True:
            d = s.recv(65536)
            if not d: break
            data += d
    finally:
        s.close()
    head, _, body = data.partition(b"\r\n\r\n")
    return int(head.split()[1]), body

def parallel(fn, n):
    out, lock = [None] * n, threading.Lock()
    def run(i):
        v = fn(i)
        with lock: out[i] = v
    ts = [threading.Thread(target=run, args=(i,)) for i in range(n)]
    for t in ts: t.start()
    for t in ts: t.join()
    return out

def later(delay, fn):
    """Run fn after `delay` seconds on a thread; returns a getter for its result."""
    box = {}
    def run():
        time.sleep(delay); box["r"] = fn()
    t = threading.Thread(target=run); t.start()
    return lambda: (t.join(), box.get("r"))[1]

def scrypt_hex(pw):
    return hashlib.scrypt(pw.encode(), salt=b"bridge-salt", n=1024, r=8, p=1, dklen=32).hex().encode()

def slow_seconds():
    """How long /slow?<20 bytes> (200,000 loop steps) takes on this build."""
    t = time.monotonic(); st, b = req("GET", "/slow?" + "a" * 20); dt = time.monotonic() - t
    return dt if (st, b) == (200, b"slow") else None

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--glon", required=True)
    a = ap.parse_args()
    glon = os.path.abspath(a.glon)
    work = tempfile.mkdtemp(prefix="glon-bridge-")

    print("== startup: --http-max-body above the 64 KiB ceiling is refused")
    r = subprocess.run([glon, "--http-bridge", "--http-cert", CERT, "--http-max-body", "65537", APP],
                       cwd=work, capture_output=True, text=True, timeout=30)
    check(r.returncode != 0 and port_free(), "--http-max-body 65537 refused (exit %s)" % r.returncode)

    p = start(glon, work, "--http-threads", "32")
    try:
        print("== 1 deferred sec/SQLite responses")
        check(req("GET", "/sha?abc") == (200, hashlib.sha256(b"abc").hexdigest().encode()),
              "sec/sha256 answered from its callback")
        check(req("GET", "/scrypt?pw") == (200, scrypt_hex("pw")), "sec/scrypt answered from its callback")
        r1, r2 = req("GET", "/put?one"), req("GET", "/put?two")
        check((r1, r2) == ((200, b"1"), (200, b"2")), "SQLite insert + count chain answered (%s %s)" % (r1, r2))

        print("== 2 callback errors stay with their request")
        check(req("GET", "/cb-boom") == (500, b"no response"), "callback raised before responding: 500 no response")
        check(req("GET", "/cb-late") == (200, b"late"), "callback responded, then raised: 200 stands")
        check(req("GET", "/sha?after") == (200, hashlib.sha256(b"after").hexdigest().encode()),
              "sec still works after the callback errors")

        print("== 3 handler errors")
        check(req("GET", "/boom") == (500, b"internal error"), "raising handler: 500")
        check(req("GET", "/none") == (500, b"no response"), "handler without a response: 500 no response")

        print("== 4 concurrency: 32 clients x 8 mixed requests")
        before = int(req("GET", "/put?base")[1])
        def client(i):
            errs, counts = [], []
            for k in range(8):
                tok = "c%dk%d" % (i, k)
                kind = (i + k) % 5
                if kind == 0:
                    st, b = req("POST", "/echo?" + tok, body=("b-" + tok).encode(), headers={"X-CSRF-Token": "t-" + tok})
                    want = ("POST|%s|b-%s|t-%s" % (tok, tok, tok)).encode()
                elif kind == 1:
                    st, b = req("GET", "/sha?" + tok); want = hashlib.sha256(tok.encode()).hexdigest().encode()
                elif kind == 2:
                    st, b = req("GET", "/scrypt?" + tok); want = scrypt_hex(tok)
                elif kind == 3:
                    st, b = req("GET", "/put?" + tok); want = None
                    if st != 200 or not b.isdigit(): errs.append((tok, st, b[:40]))
                    continue
                else:
                    st, b = req("GET", "/count"); want = None
                    if st == 200 and b.isdigit(): counts.append(int(b))
                    else: errs.append((tok, st, b[:40]))
                    continue
                if (st, b) != (200, want): errs.append((tok, st, b[:40]))
            return errs, counts
        res = parallel(client, 32)
        errs = [e for r in res for e in r[0]]
        counts = sorted(c for r in res for c in r[1])
        check(not errs, "every echo/sha/scrypt/put answered with its own value" if not errs else "mismatches: %s" % errs[:3])
        n_count = sum(1 for i in range(32) for k in range(8) if (i + k) % 5 == 4)
        n_put = sum(1 for i in range(32) for k in range(8) if (i + k) % 5 == 3)
        check(counts == list(range(1, n_count + 1)), "%d concurrent /count values 1..%d once each" % (n_count, n_count))
        after = int(req("GET", "/put?final")[1])
        check(after == before + n_put + 1, "SQLite stored all %d concurrent inserts (%d -> %d)" % (n_put, before, after))

        print("== 5 request headers")
        fill = ["X-Fill-%02d: v" % i for i in range(30)]
        # Host + 29 fillers + Content-Length + X-CSRF-Token = 32 headers
        st, b = raw(["POST /echo?h HTTP/1.1", "Host: x", *fill[:29], "Content-Length: 0", "X-CSRF-Token: last-of-32"])
        check((st, b) == (200, b"POST|h||last-of-32"), "32 headers: X-CSRF-Token (32nd) reaches Glon (%s %r)" % (st, b))
        st, b = raw(["POST /echo?h HTTP/1.1", "Host: x", *fill, "Content-Length: 0", "X-CSRF-Token: 33rd"])
        check((st, b) == (200, b"POST|h||-"), "33 headers: the 33rd is dropped (%s %r)" % (st, b))

        print("== 6 bodies (source bridge)")
        check(req("POST", "/len", body=b"a" * 511) == (200, b"511"), "511-byte body passed")
        st, _ = req("POST", "/len", body=b"a" * 512)
        check(st == 413, "512-byte body refused with 413 (got %s)" % st)
        check(req("GET", "/count")[0] == 200, "server still serving")

        print("== 7 Cache-Control")
        hs = [req("GET", u, full=True)[2].get("cache-control") for u in ("/count", "/sha?x", "/none")]
        check(hs == ["no-store"] * 3, "no-store on direct, deferred and error responses (%s)" % hs)
    finally:
        rc, err = finish(p, sig=2)
    f = report(err)
    # /none's 500 is http.glon's own placeholder response, so no host errors;
    # the two callback SIN!s are reported as contained
    check(rc == 0 and f.get("errors") == "0" and err.count("callback error contained") == 2,
          "server exited %s; report %s" % (rc, {k: f.get(k) for k in ("requests", "completed", "errors", "rejected", "write_failures")}))

    print("== 6b bodies (--host-bridge native, --http-max-body 65536)")
    p = start(glon, work, "--host-bridge", "native", "--http-max-body", "65536")
    try:
        check(req("POST", "/len", body=b"a" * 65536) == (200, b"65536"), "65,536-byte body passed")
        st, _ = req("POST", "/len", body=b"a" * 65537)
        check(st == 413, "65,537-byte body refused with 413 (got %s)" % st)
        check(req("POST", "/echo?n", body=b"x", headers={"X-CSRF-Token": "nat"}) == (200, b"POST|n|x|nat"),
              "native bridge echo")

        print("== 12 request isolation")
        check(req("POST", "/putb", body=b"v" * 8192) == (200, b"stored"), "8,192-byte SQLite field stored")
        check(req("POST", "/putb", body=b"v" * 8193) == (413, b"field rejected"),
              "8,193-byte SQLite field: this request fails (413)")
        check(req("GET", "/put-int") == (422, b"field rejected"), "INTEGER SQLite field: this request fails (422)")
        check(req("POST", "/shab", body=b"s" * 1025) == (500, b"service failed"),
              "1,025-byte sec field: this request fails (500)")
        check(req("GET", "/bad-ctype") == (500, b"invalid response"), "INTEGER content type: 500 invalid response")
        st, b = req("GET", "/put?iso-base")
        if st != 200 or not b.isdigit():
            raise SystemExit("FAIL: the server stopped serving after the bad requests (%s); HTTPS_BRIDGE FAIL" % (st,))
        before = int(b)
        stop = threading.Event()
        bad_seen = []
        def attacker():
            k = 0
            # at least two of each kind, however fast the valid clients finish
            while k < 8 or not stop.is_set():
                path, body = [("/putb", b"x" * 9000), ("/put-int", None),
                              ("/shab", b"y" * 2000), ("/bad-ctype", None)][k % 4]
                bad_seen.append((path, req("POST" if body else "GET", path, body=body)[0])); k += 1
        at = threading.Thread(target=attacker); at.start()
        def good(i):
            errs = []
            for k in range(6):
                tok = "g%dk%d" % (i, k)
                if k % 2:
                    st, b = req("GET", "/sha?" + tok)
                    if (st, b) != (200, hashlib.sha256(tok.encode()).hexdigest().encode()): errs.append((tok, st, b[:40]))
                else:
                    st, b = req("POST", "/putb", body=tok.encode() * 50)
                    if (st, b) != (200, b"stored"): errs.append((tok, st, b[:40]))
            return errs
        res = parallel(good, 32)
        stop.set(); at.join()
        errs = [e for r in res for e in r]
        check(not errs, "32 clients x 6 valid requests answered during the bad ones" if not errs
              else "valid requests failed: %s" % errs[:3])
        want = {"/putb": 413, "/put-int": 422, "/shab": 500, "/bad-ctype": 500}
        wrong = [x for x in bad_seen if x[1] != want[x[0]]]
        check(len(bad_seen) >= 8 and not wrong,
              "%d concurrent bad requests each failed alone" % len(bad_seen) if not wrong else "bad requests: %s" % wrong[:3])
        after = int(req("GET", "/put?iso-final")[1])
        check(after == before + 32 * 3 + 1, "every valid SQLite write kept (%d -> %d)" % (before, after))
        check(req("POST", "/putb", body=b"z" * 100) == (200, b"stored"), "a valid write after the bad ones succeeds")
        n_bad_ctype = 1 + sum(1 for x in bad_seen if x[0] == "/bad-ctype")
    finally:
        rc, err = finish(p, sig=2)
    f = report(err)
    check(rc == 0, "native server exited %s" % rc)
    check("service drain failed" not in err and "dispatch" not in err,
          "no drain or dispatch failure reported")
    check(err.count("sqlite: request") >= 2 and "sec: request" in err and "rejected: response field is not a STRING!" in err,
          "stderr names the rejected SQLite, sec and response requests")
    check(f.get("errors") == str(n_bad_ctype),
          "report counts only the %d refused responses as errors (%s)" % (n_bad_ctype, f.get("errors")))

    print("== 8 queue timeout")
    p = start(glon, work, "--http-threads", "4")
    try:
        t = slow_seconds()
        if t is None:
            bad("/slow failed")
        else:
            # long enough that the queued request outlives the timeout by >= 4x
            reps = max(20, int(20 * 2.0 / t) + 1)
            timeout_ms = max(100, int(1000 * t * reps / 20 / 4))
            finish(p, sig=2)
            p = start(glon, work, "--http-threads", "4", "--http-timeout-ms", str(timeout_ms))
            slow = later(0, lambda: req("GET", "/slow?" + "a" * reps))
            time.sleep(0.15)
            queued = req("GET", "/count")
            check(queued[0] == 503, "request queued past %d ms: %s" % (timeout_ms, queued))
            check(slow() == (200, b"slow"), "the long request still finished with 200")
            check(req("GET", "/count") == (200, b"1"), "the timed-out request never ran (next /count is 1)")
    finally:
        rc, err = finish(p, sig=2)
    check(rc == 0, "server exited %s" % rc)

    print("== 9 http/stop with requests queued behind it")
    p = start(glon, work, "--http-threads", "8")
    slow = later(0, lambda: req("GET", "/slow?" + "a" * 20))
    time.sleep(0.1)
    stop = later(0, lambda: req("GET", "/stop"))
    time.sleep(0.1)
    rest = parallel(lambda i: req("GET", "/count", timeout=20)[0], 4)
    s1, s2 = slow(), stop()
    rc, _ = finish(p)
    check(s1 == (200, b"slow") and s2 == (200, b"stopping"), "running and /stop answered (%s, %s)" % (s1, s2))
    check(all(c in (503, "ConnectionResetError", "RemoteDisconnected", "ConnectionRefusedError") for c in rest),
          "requests behind /stop never ran: %s" % rest)
    check(rc == 0, "server exited %s" % rc)

    print("== 10 SIGTERM while a request runs and others wait")
    p = start(glon, work, "--http-threads", "8")
    slow = later(0, lambda: req("GET", "/slow?" + "a" * 20))
    time.sleep(0.1)
    queued = [later(0, lambda: req("GET", "/count")) for _ in range(3)]
    time.sleep(0.1)
    rc, err = finish(p, sig=15)
    s1, qs = slow(), [q()[0] for q in queued]
    check(s1 == (200, b"slow"), "the running request finished: %s" % (s1,))
    check(all(c == 503 for c in qs), "queued requests got 503: %s" % qs)
    check(rc == 0, "server exited %s" % rc)

    print("%d passed, %d failed" % (passed, failed))
    print("HTTPS_BRIDGE %s" % ("PASS" if failed == 0 else "FAIL"))
    sys.exit(0 if failed == 0 else 1)

if __name__ == "__main__":
    main()
