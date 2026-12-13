#!/usr/bin/env python3
"""GLON-FIREBIRD-WIRE-02 live evidence against a Firebird 5 server.

The driver is pure Glon over the accepted tcp/bin/fb capabilities.  This
runner needs a reachable Firebird 5.0.x server that offers Srp256 and
ChaCha64, the synthetic database, and the SYSDBA/masterkey login used by the
local oracle.  It creates and drops its own table, so it is safe to repeat.

Environment:
    FB_HOST        default 127.0.0.1
    FB_PORT        default 3051
    FB_DATABASE    default /var/tmp/fb5/test.fdb
    FB_USER        default SYSDBA
    FB_PASSWORD    default masterkey

Usage: python3 tests/fb-wire-g1/run.py ./glon
"""

import os
import subprocess
import sys
import tempfile

HOST = os.environ.get("FB_HOST", "127.0.0.1")
PORT = os.environ.get("FB_PORT", "3051")
DATABASE = os.environ.get("FB_DATABASE", "/var/tmp/fb5/test.fdb")
USER = os.environ.get("FB_USER", "SYSDBA")
PASSWORD = os.environ.get("FB_PASSWORD", "masterkey")

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GLON = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "glon"))
LIBS = [
    "glon-lib/strings-ext.glon",
    "glon-lib/loop.glon",
    "glon-lib/bin.glon",
    "glon-lib/tcp.glon",
    "glon-lib/fb.glon",
    "modules/firebird.glon",
]
RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, ok))
    print(("PASS " if ok else "FAIL ") + name + ((" " + detail) if detail else ""))


def run(script, tmpdir):
    path = os.path.join(tmpdir, "case.glon")
    with open(path, "w") as f:
        f.write(script)
    args = [GLON, "--allow-tcp", "--tcp-allow-host", HOST,
            "--tcp-allow-port", PORT] + LIBS + [path]
    try:
        p = subprocess.run(args, cwd=ROOT, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, text=True, timeout=60)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired as e:
        return 124, (e.stdout or ""), (e.stderr or "") + "\nTIMEOUT"


def connect_block(body):
    return f"""
show: func [e] [
  either sin? e [
    either = sin-id e 'gds [ s/print s/+ "GDS=" s/from-int sin-arg e ] [
      either = sin-id e 'firebird [ s/print "FBERR" ] [
        either = sin-id e 'closed [ s/print "CLOSED-ERR" ] [
          either = sin-id e 'tcp [ s/print "TCP-ERR" ] [ s/print "OTHER-ERR" ] ] ] ]
  ] [ s/print "NOT-SIN" ]
]
fdb/connect reduce [ 'host "{HOST}" 'port {PORT} 'database "{DATABASE}" 'user "{USER}" 'password "{PASSWORD}" ]
  func [c] [
{body}
  ]
  func [e] [ s/print "CONNFAIL" show e ]
"""


def case_select_const(tmp):
    script = connect_block("""
    fdb/start c func [t] [
      fdb/query-int c "SELECT 1 FROM RDB$DATABASE"
        func [v] [ s/print s/+ "VAL=" s/from-int v fdb/commit c func [z] [ s/print "COMMITTED" fdb/close c func [q] [ s/print "CLOSED" ] func [q] [ s/print "CLOSEFAIL" ] ] func [e] [ s/print "CFAIL" show e ] ]
        func [e] [ s/print "QFAIL" show e ]
    ] func [e] [ s/print "SFAIL" show e ]
""")
    rc, out, err = run(script, tmp)
    check("connect, transaction, SELECT 1, commit, detach",
          rc == 0 and "VAL=1" in out and "COMMITTED" in out and "CLOSED" in out,
          f"rc={rc} out={out!r} err={err!r}")


def case_ddl_dml(tmp):
    table = "GW_%d" % os.getpid()
    script = connect_block(f"""
    fdb/start c func [t] [
      fdb/exec c "CREATE TABLE {table}(i INTEGER)"
        func [z] [
          fdb/commit c func [z2] [
            fdb/start c func [t2] [
              fdb/exec c "INSERT INTO {table} VALUES (7)"
                func [z3] [
                  fdb/commit c func [z4] [
                    fdb/start c func [t3] [
                      fdb/query-int c "SELECT i FROM {table}"
                        func [v] [
                          s/print s/+ "VAL=" s/from-int v
                          fdb/commit c func [z5] [
                            fdb/start c func [t4] [
                              fdb/exec c "DROP TABLE {table}"
                                func [z6] [ fdb/commit c func [z7] [ s/print "DROPPED" fdb/close c func [q] [ s/print "CLOSED" ] func [q] [ s/print "CLOSEFAIL" ] ] func [e] [ s/print "C6" show e ] ]
                                func [e] [ s/print "DROPFAIL" show e ]
                            ] func [e] [ s/print "S4" show e ]
                          ] func [e] [ s/print "C3" show e ]
                        ]
                        func [e] [ s/print "QFAIL" show e ]
                    ] func [e] [ s/print "S3" show e ]
                  ] func [e] [ s/print "C2" show e ]
                ]
                func [e] [ s/print "IFAIL" show e ]
            ] func [e] [ s/print "S2" show e ]
          ] func [e] [ s/print "C1" show e ]
        ]
        func [e] [ s/print "CREATEERR" show e ]
    ] func [e] [ s/print "SFAIL" show e ]
""")
    rc, out, err = run(script, tmp)
    check("DDL, INSERT, commit, SELECT i, DROP",
          rc == 0 and "VAL=7" in out and "DROPPED" in out and "CLOSED" in out,
          f"rc={rc} out={out!r} err={err!r}")


def case_bad_password(tmp):
    script = f"""
fdb/connect reduce [ 'host "{HOST}" 'port {PORT} 'database "{DATABASE}" 'user "{USER}" 'password "definitely-wrong" ]
  func [c] [ s/print "UNEXPECTED-CONNECT" ]
  func [e] [ s/print either sin? e [ either = sin-id e 'gds [ "REJECTED" ] [ "OTHER" ] ] [ "NOTSIN" ] ]
"""
    rc, out, err = run(script, tmp)
    check("wrong password is rejected", rc == 0 and "REJECTED" in out and "UNEXPECTED" not in out,
          f"rc={rc} out={out!r} err={err!r}")


def case_refusals(tmp):
    ok_blob = "000953796d6d657472696301144368614368613634204368614368612041726334031143686143686136340043d2522ee68c44bb"
    arc_blob = "000953796d6d6574726963010b436861436861204172633403054172633400"
    emp_blob = "000953796d6d6574726963"
    script = f"""
idn: func [e] [ either sin? e [ either = sin-id e 'firebird [ "firebird" ] [ either = sin-id e 'tcp [ "tcp" ] [ either = sin-id e 'fb [ "fb" ] [ "other" ] ] ] ] [ "none" ] ]
w1: fdb/wire-pick bin/unhex "{ok_blob}"
s/print either w1 [ s/+ "PLUGIN=" block-at w1 0 ] [ "NONE" ]
w2: fdb/wire-pick bin/unhex "{arc_blob}"
s/print either w2 [ "UNEXPECTED-ARC4" ] [ "ARC4-REFUSED" ]
w3: fdb/wire-pick bin/unhex "{emp_blob}"
s/print either w3 [ "UNEXPECTED-EMPTY" ] [ "EMPTY-REFUSED" ]
fdb/connect reduce [ 'host "{HOST}" 'port {PORT} 'database "{DATABASE}" 'user "{USER}" 'password "{PASSWORD}" ]
  func [c] [
    fdb/close c
      func [q] [
        s/print "CLOSED"
        fdb/start c func [t] [ s/print "UNEXPECTED-STALE" ] func [e] [ s/print "STALE-REFUSED" ]
      ]
      func [q] [ s/print "CLOSEFAIL" ]
  ]
  func [e] [ s/print "CONNFAIL" ]
"""
    rc, out, err = run(script, tmp)
    ok = (rc == 0 and "PLUGIN=ChaCha64" in out and "ARC4-REFUSED" in out
          and "EMPTY-REFUSED" in out and "STALE-REFUSED" in out
          and "UNEXPECTED" not in out)
    check("ChaCha64 selected; Arc4/plaintext/stale refused", ok,
          f"rc={rc} out={out!r} err={err!r}")


def server_reachable():
    import socket
    try:
        s = socket.create_connection((HOST, int(PORT)), timeout=2)
    except OSError:
        return False
    s.close()
    return True


def main():
    if not server_reachable():
        print("SKIP: no Firebird server at %s:%s" % (HOST, PORT))
        return 2
    with tempfile.TemporaryDirectory(prefix="fb-wire-g1-") as tmp:
        case_select_const(tmp)
        case_ddl_dml(tmp)
        case_bad_password(tmp)
        case_refusals(tmp)
    passed = sum(1 for _, ok in RESULTS if ok)
    total = len(RESULTS)
    print("\n%d/%d checks passed" % (passed, total))
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
