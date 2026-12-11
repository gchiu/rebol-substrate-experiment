#!/usr/bin/env python3
"""WF-4 measurement: server CPU per request for the web-auth flows.

Starts tests/web-foundation/auth_app.glon, then for each kind of request sends
N of them one at a time and reads the server's CPU time (utime + stime from
/proc/PID/stat) before and after; also the median wall latency and the
server's peak RSS.  Kinds:
  plain    GET /api/notes          one sqlite/one, no authentication
  require  GET /api/me             session lookup (SHA-256 + one SELECT)
  write    POST /api/note          lookup + CSRF ct-eq + one INSERT
  login    POST /api/login         rate check, scrypt (N=16384, r=8, p=1),
                                   ct-eq, rate clear, session create (3 writes)
usage: auth_bench.py --glon ./glon [--n 200] [--logins 40]   (Linux only)
"""
import argparse, os, re, statistics, subprocess, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import auth_test as A

def cpu(pid):
    f = open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()
    return (int(f[11]) + int(f[12])) / os.sysconf("SC_CLK_TCK")

def rss(pid):
    m = re.search(r"VmHWM:\s+(\d+) kB", open(f"/proc/{pid}/status").read()); return int(m.group(1)) / 1024

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--glon", required=True)
    ap.add_argument("--n", type=int, default=200); ap.add_argument("--logins", type=int, default=40)
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as td:
        p = A.start(os.path.abspath(a.glon), td, ["--http-max-body", "8192"])
        try:
            A.create("bench", A.PW)
            _, tok, cs = A.login("bench", A.PW)
            kinds = {
                "plain": lambda: A.req("GET", "/api/notes"),
                "require": lambda: A.req("GET", "/api/me", token=tok),
                "write": lambda: A.req("POST", "/api/note", "x", token=tok, csrf=cs),
                "login": lambda: A.login("bench", A.PW, xff="10.9.9.9")[0],
            }
            out = {}
            for k, f in kinds.items():
                n = a.logins if k == "login" else a.n
                lat = []; c0 = cpu(p.pid)
                for _ in range(n):
                    t0 = time.perf_counter(); r = f(); lat.append(time.perf_counter() - t0)
                    assert r.status == 200, (k, r.status, r.body)
                out[k] = ((cpu(p.pid) - c0) / n * 1000, statistics.median(lat) * 1000)
            for k, (c, l) in out.items():
                extra = f"  (+{c - out['plain'][0]:.2f} ms over plain)" if k != "plain" else ""
                print(f"  {k:8s} server CPU {c:7.2f} ms/request   median latency {l:7.1f} ms{extra}")
            print(f"  peak RSS {rss(p.pid):.1f} MiB")
        finally:
            A.stop(p)

if __name__ == "__main__":
    main()
