#!/usr/bin/env python3
"""GLON-WEB-FOUNDATION-01 WF-3: sqlite/run, sqlite/one, sqlite/do.

  1 sqlite_run.glon with --host-bridge source and native: basic use (types,
    NULL, BLOB with NUL and 0xFF, order, empty results), injection regression
    (pilot-06 B2 shape, DROP inside a value), every error path (prepare, bad
    parameter, params not a block, too many parameters, UNIQUE, row limit,
    bad max-rows, a row from sqlite/do) calling on-error exactly once, three
    levels of nesting, 300 mixed operations and errors with allocation
    pressure (more than the 32 statement slots), 10 concurrent calls;
    --sqlite-report must show no statement left open (finalized_stmts=0),
    and the database is read back with Python's sqlite3
  2 the same program with --gc-report (file module present) shows
    collections ran during the run
  3 sqlite_http.glon with --http-bridge: handlers return before the database
    answers and the callbacks respond; 32 clients x 25 mixed requests (insert,
    lookup, list of at most 20 rows, bad parameter); every response correct, no statement left
    open, the server stops cleanly

usage: sqlite_test.py --glon ./glon [--glon-file ./glon-with-file]
"""
import argparse, http.client, os, re, socket, sqlite3, ssl, subprocess, sys, tempfile, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CERT = os.path.join(ROOT, "tests", "https-g1", ".cert", "server.pem")
PORT = 8443
CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE
passed = failed = 0
def check(c, m):
    global passed, failed
    if c: passed += 1; print("  ok: " + m)
    else: failed += 1; print("  FAIL: " + m)

def run_program(glon, bridge, extra=()):
    with tempfile.TemporaryDirectory() as td:
        r = subprocess.run([glon, "--host-bridge", bridge, "--sqlite-report", *extra, "--io-root", td,
                            "--allow-file-read", "--allow-file-write", os.path.join(HERE, "sqlite_run.glon")],
                           capture_output=True, text=True, timeout=300)
        rows = None
        db = os.path.join(td, "wf3.db")
        if os.path.exists(db):
            c = sqlite3.connect(db)
            rows = (c.execute("SELECT count(*) FROM t").fetchone()[0],
                    c.execute("SELECT data FROM t WHERE id=1").fetchone()[0],
                    c.execute("SELECT name FROM t WHERE id=3").fetchone()[0])
            c.close()
        return r, rows

def program(glon, bridge):
    r, rows = run_program(glon, bridge)
    for line in r.stdout.splitlines():
        if line.startswith("FAIL"): check(False, f"{bridge}: {line}")
    m = re.search(r"WF3_GLON_DONE ok=(\d+) bad=(\d+)", r.stdout)
    check(r.returncode == 0 and m and m.group(2) == "0" and int(m.group(1)) >= 25,
          f"{bridge}: Glon checks ({m.group(0) if m else r.stderr[-300:]})")
    check("finalized_stmts=0" in r.stderr, f"{bridge}: no statement left open at exit ({r.stderr.strip().splitlines()[-1] if r.stderr.strip() else ''})")
    check(rows == (103, b"\x00b\xffc", "x'); DROP TABLE t; --"),
          f"{bridge}: database read back: 103 rows, BLOB bytes intact, injected text stored as data ({rows!r})")

def port_free():
    s = socket.socket()
    try: s.connect(("127.0.0.1", PORT)); return False
    except OSError: return True
    finally: s.close()

def req(method, path):
    c = http.client.HTTPSConnection("127.0.0.1", PORT, context=CTX, timeout=60)
    try:
        c.request(method, path, body=b"" if method == "POST" else None)
        r = c.getresponse(); return r.status, r.read().decode()
    finally: c.close()

def http_case(glon):
    for _ in range(100):
        if port_free(): break
        time.sleep(0.1)
    with tempfile.TemporaryDirectory() as td:
        p = subprocess.Popen([glon, "--http-bridge", "--host-bridge", "native", "--http-cert", CERT, "--sqlite-report",
                              "--io-root", td, "--allow-file-read", "--allow-file-write",
                              os.path.join(HERE, "sqlite_http.glon")], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        for _ in range(200):
            if not port_free() or p.poll() is not None: break
            time.sleep(0.05)
        errors = []; lk = threading.Lock()
        def client(k):
            for j in range(25):
                n = k * 100 + j
                for method, path, want in (("POST", f"/add?{n}", (200, "added")),
                                           ("GET", f"/get?{n}", (200, f"name-{n}")),
                                           ("GET", f"/get?{n + 50}", (200, "none")),
                                           ("GET", "/bad", (400, "error 1"))):
                    got = req(method, path)
                    if got != want:
                        with lk: errors.append((path, got, want))
                if j % 8 == 0:
                    st, body = req("GET", "/list")
                    if st != 200 or not body.isdigit() or int(body) > 20:
                        with lk: errors.append(("/list", st, body))
        ts = [threading.Thread(target=client, args=(k,)) for k in range(32)]
        t0 = time.time(); [t.start() for t in ts]; [t.join() for t in ts]; el = time.time() - t0
        check(not errors, f"http: 32 clients x 25 rounds (insert, hit, miss, bad parameter, list): {len(errors)} wrong {errors[:3]} ({el:.1f} s)")
        st, body = req("GET", "/count")
        check((st, body) == (200, "800"), f"http: every insert stored (count = {body})")
        st, body = req("GET", "/list")
        check((st, body) == (200, "20"), f"http: list bounded by LIMIT and max-rows ({body})")
        req("GET", "/stop")
        try: out, err = p.communicate(timeout=30)
        except subprocess.TimeoutExpired: p.kill(); out, err = p.communicate()
        check(p.returncode == 0, f"http: server stopped cleanly (rc {p.returncode})")
        check("finalized_stmts=0" in err, "http: no statement left open at exit")

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--glon", required=True); ap.add_argument("--glon-file")
    a = ap.parse_args()
    print("== 1 sqlite/run, one, do")
    for b in ("source", "native"): program(os.path.abspath(a.glon), b)
    if a.glon_file:
        print("== 2 under garbage collection")
        r, _ = run_program(os.path.abspath(a.glon_file), "native", ["--gc-report"])
        m = re.findall(r"collect=(\d+)", r.stderr)
        check(m and int(m[-1]) > 0 and "WF3_GLON_DONE ok=" in r.stdout and " bad=0" in r.stdout and "finalized_stmts=0" in r.stderr,
              f"all checks pass while the collector runs ({m[-1] if m else 0} collections)")
    print("== 3 bridged HTTP handlers")
    http_case(os.path.abspath(a.glon))
    print(f"\nWEB_FOUNDATION_SQLITE {'PASS' if not failed else 'FAIL'}: {passed} ok, {failed} failed")
    sys.exit(1 if failed else 0)

if __name__ == "__main__":
    main()
