#!/usr/bin/env python3
"""M8: reproducible component profile for the K2 HTTP/Glon host.

Runs minimal handlers on the same transport (task mode, keep-alive,
tcp_nodelay) so the HTTP/task floor can be separated from sec, JSON and file
I/O.  The W5.7 application-level before/after numbers come from
tests/glon-worlds-m7/endurance.py.
"""

import http.client
import pathlib
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import os
import signal

ROOT = pathlib.Path(__file__).resolve().parents[2]
CERT = ROOT / "tests" / "https-g1" / ".cert" / "server.pem"
HOST = "127.0.0.1"
BASE_PORT = 8610


def wait_port(port, timeout=20):
    end = time.time() + timeout
    while time.time() < end:
        try:
            socket.create_connection((HOST, port), timeout=0.3).close()
            return True
        except OSError:
            time.sleep(0.05)
    return False


def bench(label, app, libs=(), n=100, io_root=None, port=None):
    port = port or BASE_PORT + len(label)
    argv = [str(ROOT / "glon"), "--host-bridge", "native", "--http-tasks",
            "--http-threads", "4", "--http-keep-alive",
            "--http-cert", str(CERT), "--http-bind", HOST]
    if io_root:
        argv += ["--io-root", str(io_root), "--allow-file-read",
                 "--allow-file-write"]
    argv += [str(x) for x in libs] + [str(app)]
    p = subprocess.Popen(argv, cwd=str(ROOT), stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    if not wait_port(port):
        raise SystemExit("server did not start for " + label)
    c = http.client.HTTPSConnection(HOST, port,
                                    context=ssl._create_unverified_context(),
                                    timeout=20)
    lat = []
    for _ in range(n):
        t = time.time()
        c.request("GET", "/")
        r = c.getresponse()
        r.read()
        if r.status != 200:
            raise SystemExit("%s status %s" % (label, r.status))
        lat.append((time.time() - t) * 1000)
    c.close()
    os.killpg(p.pid, signal.SIGTERM)
    p.wait(timeout=10)
    lat.sort()
    print("%-22s p50=%7.2f ms  p95=%7.2f ms" %
          (label, lat[len(lat) // 2], lat[int(len(lat) * 0.95)]))


TINY = '[\nh: func [r] [ http/respond r 200 "text/plain" "ok" ]\nhttp/listen %d :h\n]\n'
SEC_RAW = ('[\nreq: none\nerr: func [e] [ http/respond req 500 "text/plain" "err" ]\n'
           'h: func [r] [ req: r sec/sha256 "0123456789abcdef" '
           'func [d] [ http/respond r 200 "text/plain" "ok" ] :err ]\n'
           'http/listen %d :h\n]\n')
SEC_HEX = ('[\nreq: none\nerr: func [e] [ http/respond req 500 "text/plain" "err" ]\n'
           'h: func [r] [ req: r sec/sha256 "0123456789abcdef" '
           'func [d] [ http/respond r 200 "text/plain" sec/hex d ] :err ]\n'
           'http/listen %d :h\n]\n')
JSON = ('[\nreq: none\nerr: func [e] [ http/respond req 500 "text/plain" "err" ]\n'
        'J: mk-string reduce [ 123 34 97 34 58 49 44 34 98 34 58 34 104 101 108 108 111 34 44 34 99 34 58 91 49 44 50 44 51 93 125 ]\n'
        'h: func [r] [ req: r o: json/decode J http/respond r 200 "application/json" json/encode o ]\n'
        'http/listen %d :h\n]\n')
JSON_DEC = ('[\nreq: none\nerr: func [e] [ http/respond req 500 "text/plain" "err" ]\n'
           'J: mk-string reduce [ 123 34 97 34 58 49 44 34 98 34 58 34 104 101 108 108 111 34 44 34 99 34 58 91 49 44 50 44 51 93 125 ]\n'
           'h: func [r] [ req: r o: json/decode J http/respond r 200 "text/plain" "ok" ]\n'
           'http/listen %d :h\n]\n')
JSON_ENC = ('[\nreq: none\nerr: func [e] [ http/respond req 500 "text/plain" "err" ]\n'
           'h: func [r] [ req: r P: reduce [ reduce [ "a" "hello" ] none ] '
           'O: json/object P b: json/encode O http/respond r 200 "application/json" b ]\n'
           'http/listen %d :h\n]\n')
SQL = ('[\nreq: none\ndb: none\nerr: func [e] [ http/respond req 500 "text/plain" "err" ]\n'
       'h: func [r] [ req: r sqlite/prepare db "SELECT 1" '
       'func [st] [ sqlite/step st func [row] [ sqlite/finalize st '
       'func [x] [ http/respond r 200 "text/plain" "ok" ] :err ] :err ] :err ]\n'
       'sqlite/open "p.db" func [d] [ db: d http/listen %d :h ] :err\n]\n')
FILE = ('[\nreq: none\nerr: func [e] [ http/respond req 500 "text/plain" "err" ]\n'
        'read-loop: func [h acc success failure] [\n'
        '  io/read h 4096 func [chunk] [\n'
        '    either = 0 s/length chunk [ io/close h func [x] [ success acc ] :failure ]\n'
        '    [ read-loop h s/+ acc chunk :success :failure ] ]\n'
        '  func [e] [ io/close h func [x] [ failure e ] :failure ] ]\n'
        'h: func [r] [ req: r io/open "%s" \'read '
        'func [fh] [ read-loop fh "" func [t] [ http/respond r 200 "text/plain" s/from-int s/length t ] :err ] :err ]\n'
        'http/listen %d :h\n]\n')


def write(path, text, port):
    pathlib.Path(path).write_text(text % port)


def main():
    subprocess.run([str(ROOT / "tests/https-g1/make-cert.sh")],
                   check=True, stdout=subprocess.DEVNULL)
    td = pathlib.Path(tempfile.mkdtemp(prefix="m8-profile-"))
    tiny = td / "tiny.glon"
    secraw = td / "secraw.glon"
    sechex = td / "sechex.glon"
    jsonapp = td / "json.glon"
    filesmall = td / "filesmall.glon"
    filebig = td / "filebig.glon"
    jsondec = td / "jsondec.glon"
    jsonenc = td / "jsonenc.glon"
    sqlapp = td / "sql.glon"
    write(tiny, TINY, BASE_PORT + 1)
    write(secraw, SEC_RAW, BASE_PORT + 2)
    write(sechex, SEC_HEX, BASE_PORT + 3)
    write(jsonapp, JSON, BASE_PORT + 4)
    write(jsondec, JSON_DEC, BASE_PORT + 5)
    write(jsonenc, JSON_ENC, BASE_PORT + 6)
    write(sqlapp, SQL, BASE_PORT + 9)
    filesmall.write_text(FILE % ("small.txt", BASE_PORT + 7))
    filebig.write_text(FILE % ("big.txt", BASE_PORT + 8))
    io = td / "io"
    io.mkdir()
    (io / "small.txt").write_bytes(b"x")
    (io / "big.txt").write_bytes(b"x" * (64 * 1024))

    print("M8 component profile (task mode, keep-alive, tcp_nodelay)")
    bench("http tiny", tiny, n=200, port=BASE_PORT + 1)
    bench("sec SHA-256", secraw, libs=[ROOT / "modules/sec.glon"], n=100,
          port=BASE_PORT + 2)
    bench("sec SHA-256 + hex", sechex, libs=[ROOT / "modules/sec.glon"],
          n=100, port=BASE_PORT + 3)
    bench("json decode", jsondec,
          libs=[ROOT / "modules/web.glon", ROOT / "modules/json.glon"],
          n=100, port=BASE_PORT + 5)
    bench("json encode (1 pair)", jsonenc,
          libs=[ROOT / "modules/web.glon", ROOT / "modules/json.glon"],
          n=100, port=BASE_PORT + 6)
    bench("json decode+encode", jsonapp,
          libs=[ROOT / "modules/web.glon", ROOT / "modules/json.glon"],
          n=100, port=BASE_PORT + 4)
    bench("sqlite SELECT 1", sqlapp, n=100, io_root=io, port=BASE_PORT + 9)
    bench("file 1 B", filesmall, n=100, io_root=io, port=BASE_PORT + 7)
    bench("file 64 KiB (4 KiB s/+ fold)", filebig, n=50, io_root=io,
          port=BASE_PORT + 8)
    return 0


if __name__ == "__main__":
    sys.exit(main())
