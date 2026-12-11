#!/usr/bin/env python3
"""WF-3 measurement: sqlite/do, sqlite/one, sqlite/run against the same
operation written as a direct prepare/bind-*/step/finalize chain.

Each variant is its own Glon program doing N operations in sequence on a
10-row table; wall time minus a setup-only program, median of R runs.
usage: sqlite_bench.py --glon ./glon [--n 400] [--runs 5] [--bridge native]
"""
import argparse, os, statistics, subprocess, tempfile, time

SETUP = '''[
b/n: %d
b/k: 0
sqlite/open "bench.db" func [db] [
  sqlite/exec db "CREATE TABLE t(id INTEGER PRIMARY KEY, name TEXT); WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM c WHERE x<10) INSERT INTO t SELECT x, 'row' || x FROM c" func [x] [
    b/db: db
    %s
    b/go
  ] func [e] [ s/print "FAIL setup" ]
] func [e] [ s/print "FAIL open" ]
]'''

DONE = 'either >= b/k b/n [ s/print "BENCH_DONE" ] [ b/go ]'
V = {
 "setup": 'b/go: func [] [ s/print "BENCH_DONE" ]',
 "insert-direct": '''b/go: func [] [ b/k: + b/k 1
   sqlite/prepare b/db "INSERT INTO t(id,name) VALUES (?,?)" func [st] [
     sqlite/bind-int st 1 + 100 b/k func [x] [
       sqlite/bind-text st 2 "name" func [x] [
         sqlite/step st func [r] [
           sqlite/finalize st func [f] [ %s ] func [e] [ s/print "FAIL" ]
         ] func [e] [ s/print "FAIL" ]
       ] func [e] [ s/print "FAIL" ]
     ] func [e] [ s/print "FAIL" ]
   ] func [e] [ s/print "FAIL" ] ]''' % DONE,
 "insert-do": '''b/go: func [] [ b/k: + b/k 1
   sqlite/do b/db "INSERT INTO t(id,name) VALUES (?,?)" reduce [ + 100 b/k "name" ]
     func [x] [ %s ] func [e] [ s/print "FAIL" ] ]''' % DONE,
 "lookup-direct": '''b/go: func [] [ b/k: + b/k 1
   sqlite/prepare b/db "SELECT name FROM t WHERE id=?" func [st] [
     sqlite/bind-int st 1 5 func [x] [
       sqlite/step st func [row] [
         sqlite/finalize st func [f] [ %s ] func [e] [ s/print "FAIL" ]
       ] func [e] [ s/print "FAIL" ]
     ] func [e] [ s/print "FAIL" ]
   ] func [e] [ s/print "FAIL" ] ]''' % DONE,
 "lookup-one": '''b/go: func [] [ b/k: + b/k 1
   sqlite/one b/db "SELECT name FROM t WHERE id=?" reduce [ 5 ]
     func [row] [ %s ] func [e] [ s/print "FAIL" ] ]''' % DONE,
 "rows10-direct": '''b/steps: func [st acc] [
     sqlite/step st func [row] [
       either = row none [ sqlite/finalize st func [f] [ %s ] func [e] [ s/print "FAIL" ] ]
                         [ b/steps st reduce [ row acc ] ]
     ] func [e] [ s/print "FAIL" ] ]
   b/go: func [] [ b/k: + b/k 1
   sqlite/prepare b/db "SELECT id,name FROM t WHERE id <= ?" func [st] [
     sqlite/bind-int st 1 10 func [x] [ b/steps st none ] func [e] [ s/print "FAIL" ]
   ] func [e] [ s/print "FAIL" ] ]''' % DONE,
 "rows10-run": '''b/go: func [] [ b/k: + b/k 1
   sqlite/run b/db "SELECT id,name FROM t WHERE id <= ?" reduce [ 10 ] 10
     func [rows] [ %s ] func [e] [ s/print "FAIL" ] ]''' % DONE,
}

def once(glon, bridge, n, name):
    with tempfile.TemporaryDirectory() as td:
        src = os.path.join(td, "b.glon")
        open(src, "w").write(SETUP % (n, V[name]))
        t = time.perf_counter()
        r = subprocess.run([glon, "--host-bridge", bridge, "--io-root", td, "--allow-file-read",
                            "--allow-file-write", src], capture_output=True, text=True, timeout=600)
        el = time.perf_counter() - t
        assert "BENCH_DONE" in r.stdout and "FAIL" not in r.stdout, (name, r.stdout[-200:], r.stderr[-300:])
        return el

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--glon", required=True)
    ap.add_argument("--n", type=int, default=400); ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--bridge", default="native"); a = ap.parse_args()
    g = os.path.abspath(a.glon)
    med = {k: statistics.median(once(g, a.bridge, a.n, k) for _ in range(a.runs)) for k in V}
    base = med["setup"]
    print(f"bridge={a.bridge} n={a.n} runs={a.runs} setup={base*1000:.0f} ms")
    for op in ("insert", "lookup", "rows10"):
        names = [k for k in V if k.startswith(op)]
        d, h = (med[names[0]] - base) / a.n * 1e6, (med[names[1]] - base) / a.n * 1e6
        print(f"{op:7s} direct {d:8.0f} us/op   {names[1].split('-')[1]:4s} {h:8.0f} us/op   overhead {h - d:+6.0f} us ({(h / d - 1) * 100:+5.1f}%)")

if __name__ == "__main__":
    main()
