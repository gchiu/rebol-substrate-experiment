#!/usr/bin/env python3
"""M9: decode benchmark by document shape.

Runs one disposable HTTPS server per case with a single JSON document and a
persistent client, so the numbers isolate json/decode from routing.  Use
--module to compare the reference and optimised decoder paths.
"""

import argparse
import http.client
import os
import pathlib
import signal
import socket
import ssl
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
CERT = ROOT / "tests" / "https-g1" / ".cert" / "server.pem"
HOST = "127.0.0.1"
BASE_PORT = 8670

CASES = {
    "object1": '{"a":1}',
    "object2": '{"a":1,"b":2}',
    "object3": '{"a":1,"b":2,"c":3}',
    "exact": '{"a":1,"b":"hello","c":[1,2,3]}',
    "login": '{"username":"alice","password":"password123","display_name":"Alice"}',
    "post": '{"text":"hello world","group":"general"}',
    "nested": '{"a":{"b":{"c":[1,2,3]}}}',
    "unicode": '{"a":"\\u00e9"}',
    "escaped": '{"a":"a\\"b"}',
    "array3": '[1,2,3]',
    "array10": '[1,2,3,4,5,6,7,8,9,10]',
    "malformed": '{"a":}',
}


def block(text):
    return "mk-string reduce [ " + " ".join(str(b) for b in text.encode()) + " ]"


def wait_port(port, timeout=20):
    end = time.time() + timeout
    while time.time() < end:
        try:
            socket.create_connection((HOST, port), timeout=0.3).close()
            return True
        except OSError:
            time.sleep(0.05)
    return False


def bench(name, text, module, port, n):
    td = pathlib.Path(tempfile.mkdtemp(prefix="m9-bench-"))
    app = td / "app.glon"
    app.write_text(
        "[\nJ: %s\nreq: none\nerr: func [e] [ http/respond req 500 "
        '"text/plain" "err" ]\nh: func [r] [ req: r res: judge [ '
        'o: json/decode J "ok" ] http/respond r 200 "text/plain" '
        'either sin? res [ "err" ] [ "ok" ] ]\nhttp/listen %d :h\n]\n'
        % (block(text), port))
    p = subprocess.Popen(
        [str(ROOT / "glon"), "--host-bridge", "native", "--http-tasks",
         "--http-threads", "1", "--http-keep-alive",
         "--http-cert", str(CERT), str(module), str(app)],
        cwd=str(ROOT), stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL, start_new_session=True)
    try:
        if not wait_port(port):
            raise SystemExit("server did not start for " + name)
        c = http.client.HTTPSConnection(
            HOST, port, context=ssl._create_unverified_context(), timeout=20)
        lat = []
        for _ in range(n):
            t = time.time()
            c.request("GET", "/")
            r = c.getresponse()
            r.read()
            if r.status != 200:
                raise SystemExit("%s status %s" % (name, r.status))
            lat.append((time.time() - t) * 1000)
        c.close()
    finally:
        if p.poll() is None:
            os.killpg(p.pid, signal.SIGTERM)
            p.wait(timeout=10)
        import shutil
        shutil.rmtree(td, ignore_errors=True)
    lat.sort()
    print("%-9s p50=%7.2f  p95=%7.2f" %
          (name, lat[len(lat) // 2], lat[int(len(lat) * 0.95)]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--module", default=str(ROOT / "modules/json.glon"))
    ap.add_argument("--n", type=int, default=100)
    args = ap.parse_args()
    subprocess.run([str(ROOT / "tests/https-g1/make-cert.sh")],
                   check=True, stdout=subprocess.DEVNULL)
    print("M9 JSON decode benchmark: %s" % args.module)
    for i, (name, text) in enumerate(CASES.items()):
        bench(name, text, args.module, BASE_PORT + i, args.n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
