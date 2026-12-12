#!/usr/bin/env python3
"""GLON-TCP-01 acceptance tests.

Starts small loopback servers, runs the built ./glon with MODULES=tcp,loop, and
checks the Glon-visible behaviour: fragmented reads, embedded NUL bytes,
partial reads/writes, disconnects, timeouts, cancellation, limits, nested
callbacks, multiple connections and repeated close (GC/resource reuse).

Usage: make tcp-test   (or python3 tests/tcp-g1/run.py ./glon)
"""
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time

GLON = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "./glon")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, ok, detail))
    print(("PASS " if ok else "FAIL ") + name + ((" " + detail) if detail else ""))


class Server:
    def __init__(self, handler, accepts=1):
        self.handler = handler
        self.accepts = accepts
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("127.0.0.1", 0))
        self.port = self.sock.getsockname()[1]
        self.sock.listen(accepts)
        self.sock.settimeout(1.0)
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        for _ in range(self.accepts):
            try:
                conn, _ = self.sock.accept()
            except socket.timeout:
                break
            t = threading.Thread(target=self._one, args=(conn,), daemon=True)
            t.start()

    def _one(self, conn):
        try:
            self.handler(conn)
        finally:
            try:
                conn.close()
            except OSError:
                pass

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass


def run_glon(script, port=None, extra=None):
    extra = extra or []
    args = [GLON]
    if port is not None:
        args += ["--allow-tcp", "--tcp-allow-host", "127.0.0.1",
                 "--tcp-allow-port", str(port)]
    args += extra
    tmp = "/var/tmp" if os.path.isdir("/var/tmp") else tempfile.gettempdir()
    fd, path = tempfile.mkstemp(prefix="glon-tcp-", suffix=".glon", dir=tmp)
    with os.fdopen(fd, "w") as f:
        f.write(script)
    try:
        p = subprocess.run(args + [path], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=15, text=True)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired as e:
        return 124, (e.stdout or ""), (e.stderr or "") + "\nTIMEOUT"
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def case_open_block(port_expr, body):
    return f"""tcp/open reduce [ 'host "127.0.0.1" 'port {port_expr} ]
    func [h] [
{body}
    ]
    func [e] [s/print "OPEN-ERR"]
"""


def test_frag():
    def handler(c):
        c.sendall(b"A")
        time.sleep(0.12)
        c.sendall(b"B\x00")
        time.sleep(0.12)
        c.sendall(b"C")
        time.sleep(0.08)
    srv = Server(handler)
    script = """
acc: ""
rmore: func [h] [
    tcp/read h 16
        func [r] [
            acc: s/+ acc block-at r 0
            s/print s/+ "CHUNK " s/from-int s/length block-at r 0
            either < s/length acc 4 [rmore h] [
                either str-eq acc mk-string [65 66 0 67] [s/print "BYTES-ok"] [s/print "BYTES-bad"]
                tcp/close h func [z] [s/print "CLOSED"] func [e] [s/print "CLOSE-ERR"]
            ]
        ]
        func [e] [s/print "READ-ERR"]
]
""" + case_open_block(srv.port, "        rmore h")
    rc, out, err = run_glon(script, srv.port)
    srv.close()
    check("fragmented reads and embedded NUL", rc == 0 and "BYTES-ok" in out and "CLOSED" in out,
          f"rc={rc} out={out!r} err={err!r}")


def test_disconnect():
    def handler(c):
        pass
    srv = Server(handler)
    script = case_open_block(srv.port, """
        tcp/read h 8
            func [r] [
                either = block-at r 1 'eof [s/print "EOF-ok"] [s/print "EOF-bad"]
                tcp/close h func [z] [s/print "CLOSED"] func [e] [s/print "CLOSE-ERR"]
            ]
            func [e] [s/print "READ-ERR"]
""")
    rc, out, err = run_glon(script, srv.port)
    srv.close()
    check("unexpected disconnection reports EOF", rc == 0 and "EOF-ok" in out and "CLOSED" in out,
          f"rc={rc} out={out!r} err={err!r}")


def test_timeout():
    def handler(c):
        time.sleep(0.8)
    srv = Server(handler)
    script = case_open_block(srv.port, """
        tcp/set-timeout h 200
            func [z] [
                tcp/read h 8
                    func [r] [s/print "READ-OK"]
                    func [e] [
                        either = sin-id e 'timeout [s/print "TIMEOUT-ok"] [s/print "TIMEOUT-bad"]
                        tcp/close h func [q] [s/print "CLOSED"] func [q] [s/print "CLOSE-ERR"]
                    ]
            ]
            func [e] [s/print "SET-ERR"]
""")
    rc, out, err = run_glon(script, srv.port)
    srv.close()
    check("read timeout", rc == 0 and "TIMEOUT-ok" in out and "CLOSED" in out,
          f"rc={rc} out={out!r} err={err!r}")


def test_cancel():
    def handler(c):
        time.sleep(0.8)
    srv = Server(handler)
    script = case_open_block(srv.port, """
        tcp/read h 8
            func [r] [s/print "READ-OK"]
            func [e] [either = sin-id e 'cancelled [s/print "CANCELLED-ok"] [s/print "CANCEL-bad"]]
        tcp/cancel h func [z] [s/print "CANCEL-ok"] func [e] [s/print "CANCEL-ERR"]
        tcp/close h func [z] [s/print "CLOSED"] func [e] [s/print "CLOSE-ERR"]
""")
    rc, out, err = run_glon(script, srv.port)
    srv.close()
    check("cancel pending read", rc == 0 and "CANCELLED-ok" in out and "CANCEL-ok" in out and "CLOSED" in out,
          f"rc={rc} out={out!r} err={err!r}")


def test_multi():
    def handler(c):
        time.sleep(0.25)
    srv = Server(handler, accepts=2)
    script = f"""
ha: none
hb: none
opened: 0
close-both: func [] [
    s/print "BOTH-OPEN"
    tcp/close ha func [z] [s/print "CLOSED-A"] func [e] [s/print "CLOSE-A-ERR"]
    tcp/close hb func [z] [s/print "CLOSED-B"] func [e] [s/print "CLOSE-B-ERR"]
]
on-open: func [h] [
    either = ha none [ha: h] [hb: h]
    opened: + opened 1
    either = opened 2 [close-both] [none]
]
on-err: func [e] [s/print "OPEN-ERR"]
tcp/open reduce [ 'host "127.0.0.1" 'port {srv.port} ] :on-open :on-err
tcp/open reduce [ 'host "127.0.0.1" 'port {srv.port} ] :on-open :on-err
"""
    rc, out, err = run_glon(script, srv.port)
    srv.close()
    check("two independent connections", rc == 0 and "BOTH-OPEN" in out and "CLOSED-A" in out and "CLOSED-B" in out,
          f"rc={rc} out={out!r} err={err!r}")


def test_nested():
    def handler(c):
        time.sleep(0.25)
    srv = Server(handler, accepts=2)
    script = f"""
ha: none
close-both: func [] [
    s/print "NESTED-BOTH"
    tcp/close ha func [z] [s/print "CLOSED-A"] func [e] [s/print "CLOSE-A-ERR"]
]
tcp/open reduce [ 'host "127.0.0.1" 'port {srv.port} ]
    func [h] [
        ha: h
        s/print "A-OPEN"
        tcp/open reduce [ 'host "127.0.0.1" 'port {srv.port} ]
            func [h2] [s/print "B-OPEN" close-both]
            func [e] [s/print "B-ERR" close-both]
    ]
    func [e] [s/print "A-ERR"]
"""
    rc, out, err = run_glon(script, srv.port)
    srv.close()
    check("nested callback opens a second connection", rc == 0 and "A-OPEN" in out and "B-OPEN" in out and "NESTED-BOTH" in out,
          f"rc={rc} out={out!r} err={err!r}")


def test_denied():
    script = """tcp/open reduce [ 'host "127.0.0.1" 'port 1 ]
    func [h] [s/print "OPENED"]
    func [e] [either = sin-id e 'denied [s/print "DENIED-ok"] [s/print "DENIED-bad"]]
"""
    rc, out, err = run_glon(script, None)
    check("network denied by default", rc == 0 and "DENIED-ok" in out,
          f"rc={rc} out={out!r} err={err!r}")


def test_limit():
    def handler(c):
        time.sleep(0.6)
    srv = Server(handler, accepts=1)
    script = f"""
tcp/open reduce [ 'host "127.0.0.1" 'port {srv.port} ]
    func [h] [
        s/print "A-OK"
        tcp/open reduce [ 'host "127.0.0.1" 'port {srv.port} ]
            func [h2] [s/print "B-UNEXPECTED"]
            func [e] [either = sin-id e 'limit [s/print "LIMIT-ok"] [s/print "LIMIT-bad"]]
        tcp/close h func [z] [s/print "CLOSED"] func [e] [s/print "CLOSE-ERR"]
    ]
    func [e] [s/print "OPEN-ERR"]
"""
    rc, out, err = run_glon(script, srv.port, extra=["--tcp-max-conns", "1"])
    srv.close()
    check("connection limit", rc == 0 and "A-OK" in out and "LIMIT-ok" in out and "CLOSED" in out,
          f"rc={rc} out={out!r} err={err!r}")


def test_too_large_read():
    def handler(c):
        time.sleep(0.5)
    srv = Server(handler, accepts=1)
    script = case_open_block(srv.port, """
        tcp/read h 999999
            func [r] [s/print "READ-UNEXPECTED"]
            func [e] [either = sin-id e 'too-large [s/print "TOO-LARGE-ok"] [s/print "TOO-LARGE-bad"]]
        tcp/close h func [z] [s/print "CLOSED"] func [e] [s/print "CLOSE-ERR"]
""")
    rc, out, err = run_glon(script, srv.port)
    srv.close()
    check("read size limit", rc == 0 and "TOO-LARGE-ok" in out and "CLOSED" in out,
          f"rc={rc} out={out!r} err={err!r}")


def test_gc():
    def handler(c):
        pass
    srv = Server(handler, accepts=10)
    script = f"""
cycle: func [n] [
    either > n 0 [
        tcp/open reduce [ 'host "127.0.0.1" 'port {srv.port} ]
            func [h] [tcp/close h func [z] [cycle - n 1] func [e] [s/print "CLOSE-ERR"]]
            func [e] [s/print "OPEN-ERR"]
    ] [s/print "GC-done"]
]
cycle 10
"""
    rc, out, err = run_glon(script, srv.port, extra=["--tcp-max-conns", "1"])
    srv.close()
    check("repeated open/close (GC/reuse)", rc == 0 and "GC-done" in out and "OPEN-ERR" not in out,
          f"rc={rc} out={out!r} err={err!r}")


def test_binary_echo():
    def handler(c):
        d = c.recv(3)
        c.sendall(d)
    srv = Server(handler)
    script = case_open_block(srv.port, """
        tcp/write h mk-string [65 0 66]
            func [n] [
                s/print s/+ "WROTE " s/from-int n
                tcp/read h 8
                    func [r] [
                        either str-eq block-at r 0 mk-string [65 0 66] [s/print "BIN-ok"] [s/print "BIN-bad"]
                        tcp/close h func [z] [s/print "CLOSED"] func [e] [s/print "CLOSE-ERR"]
                    ]
                    func [e] [s/print "READ-ERR"]
            ]
            func [e] [s/print "WRITE-ERR"]
""")
    rc, out, err = run_glon(script, srv.port)
    srv.close()
    check("binary write/read with NUL", rc == 0 and "WROTE 3" in out and "BIN-ok" in out,
          f"rc={rc} out={out!r} err={err!r}")


def test_256_echo():
    def handler(c):
        buf = b""
        while len(buf) < 256:
            d = c.recv(256 - len(buf))
            if not d:
                break
            buf += d
        c.sendall(buf)
    srv = Server(handler)
    script = f"""
chunk: "0123456789abcdef0123456789abcdef"
payload: ""
fill: func [n] [either > n 0 [payload: s/+ payload chunk fill - n 1] [payload]]
fill 8
acc: ""
read-all: func [h] [
    tcp/read h 256
        func [r] [
            acc: s/+ acc block-at r 0
            either >= s/length acc 256 [s/print s/+ "READ-TOTAL " s/from-int s/length acc] [read-all h]
        ]
        func [e] [s/print "READ-ERR"]
]
send-all: func [h bytes] [
    tcp/write h bytes
        func [n] [
            either = n s/length bytes [s/print "WRITE-all" read-all h] [
                s/print s/+ "PARTIAL " s/from-int n
                send-all h s/span bytes n s/length bytes
            ]
        ]
        func [e] [s/print "WRITE-ERR"]
]
tcp/open reduce [ 'host "127.0.0.1" 'port {srv.port} ]
    func [h] [send-all h payload]
    func [e] [s/print "OPEN-ERR"]
"""
    rc, out, err = run_glon(script, srv.port, extra=["--tcp-short-write", "64"])
    srv.close()
    check("256-byte partial read/write path", rc == 0 and "WRITE-all" in out and "READ-TOTAL 256" in out,
          f"rc={rc} out={out!r} err={err!r}")


def test_resolver_timeout():
    script = """
tcp/open reduce [ 'host "127.0.0.1" 'port 9 'connect-timeout 200 ]
    func [h] [ s/print "UNEXPECTED-OPEN" tcp/close h func [z] [none] func [e] [none] ]
    func [e] [ s/print "RESOLVER-TIMEOUT" ]
"""
    t0 = time.monotonic()
    rc, out, err = run_glon(script, extra=[
        "--allow-tcp", "--tcp-allow-host", "127.0.0.1", "--tcp-allow-port", "9",
        "--tcp-resolver-delay", "2000"])
    elapsed = time.monotonic() - t0
    check("async DNS bounded by connect deadline",
          rc == 0 and "RESOLVER-TIMEOUT" in out and "UNEXPECTED-OPEN" not in out and elapsed < 1.5,
          f"rc={rc} elapsed={elapsed:.2f}s out={out!r} err={err!r}")


def main():
    if not os.path.exists(GLON):
        print("missing binary: " + GLON)
        return 2
    test_frag()
    test_disconnect()
    test_timeout()
    test_cancel()
    test_multi()
    test_nested()
    test_denied()
    test_limit()
    test_too_large_read()
    test_gc()
    test_binary_echo()
    test_256_echo()
    test_resolver_timeout()
    failures = [name for name, ok, _ in RESULTS if not ok]
    print(f"\n{len(RESULTS) - len(failures)}/{len(RESULTS)} passed")
    if failures:
        print("FAILED: " + ", ".join(failures))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
