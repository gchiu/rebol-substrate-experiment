#!/usr/bin/env python3
"""GPK-1 R3.3: end-to-end differential test of the native host bridge.

Every case runs the real `glon` binary twice, with --host-bridge source (the
default) and --host-bridge native, through the unchanged io/reply and
http/dispatch vocabularies, and compares the results.

  file  a Glon job copies a file through io/open, io/read, io/write and
        io/close; the copied bytes and the printed output must be identical
        on both bridges and equal to the input (empty, chunk boundaries,
        all 256 byte values, 1 MiB, 1-byte reads, a missing file);
  http  an echo application answers method, path, query, one header and the
        body; with every field <= 511 bytes the responses must be identical
        and exact on both bridges.  The source form cannot carry a field of
        more than 511 bytes (the parser refuses the literal: too_large; the
        dispatch fails with 500 and the server stops), so each such request
        runs on its own server and the test asserts that source fails and
        native delivers the exact bytes ("native strictly more capable").

Usage: bridge_cli.py GLON [--cert PEM]
       (GLON built with MODULES=file,http MEM_PROFILE=server-https)
Prints the elapsed time of each bridge for the 1 MiB copy and the HTTP run.
"""
import argparse
import http.client
import pathlib
import socket
import ssl
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
failures = 0


def fail(msg):
    global failures
    failures += 1
    print("FAIL:", msg, flush=True)


def ok(msg):
    print("PASS:", msg, flush=True)


COPY_JOB = """[
fail: func [e] [ s/print "FAIL" ]
copy-loop: func [in out n] [
    io/read in CHUNK
        func [chunk] [
            either = 0 s/length chunk [
                io/close in func [x] [
                    io/close out func [y] [ s/print s/+ "COPIED " s/from-int n ] :fail
                ] :fail
            ] [
                io/write out chunk
                    func [k] [ copy-loop in out + n s/length chunk ]
                    :fail
            ]
        ]
        :fail
]
io/open "SRC" 'read
    func [in] [
        io/open "out.bin" 'write
            func [out] [ copy-loop in out 0 ]
            :fail
    ]
    func [e] [ s/print "OPEN-FAILED" ]
]
"""


def run_glon(glon, args, td, timeout=1200):
    t0 = time.time()
    r = subprocess.run([glon] + args, capture_output=True, timeout=timeout, cwd=td)
    lines = [l for l in (r.stdout + r.stderr).decode("latin-1").splitlines() if not l.startswith("#[")]
    return r.returncode, lines, time.time() - t0


def file_case(glon, label, data, chunk, missing=False, timed=False):
    res = {}
    for bridge in ("source", "native"):
        td = pathlib.Path(tempfile.mkdtemp(prefix=f"r3-{label}-{bridge}-"))
        if not missing:
            (td / "in.bin").write_bytes(data)
        (td / "job.glon").write_text(COPY_JOB.replace("CHUNK", str(chunk)).replace("SRC", "in.bin"))
        rc, lines, dt = run_glon(glon, ["--host-bridge", bridge, "--io-root", str(td),
                                        "--allow-file-read", "--allow-file-write", str(td / "job.glon")], td)
        got = (td / "out.bin").read_bytes() if (td / "out.bin").exists() else None
        res[bridge] = (rc, lines, got, dt)
    s, n = res["source"], res["native"]
    if (s[0], s[1]) != (n[0], n[1]):
        fail(f"file {label}: source {s[:2]} vs native {n[:2]}")
    elif not missing and (s[2] != data or n[2] != data):
        fail(f"file {label}: copied bytes differ from the input")
    else:
        ok(f"file {label}: identical on both bridges ({n[1][-1] if n[1] else 'no output'})")
    if timed:
        print(f"TIME file {label}: source {s[3]:.2f} s, native {n[3]:.2f} s", flush=True)


ECHO_APP = """[
echo: func [request] [
    h: http/header request "X-Probe"
    t: s/+ http/method request " "
    t: s/+ t http/path request
    t: s/+ t " ?"
    t: s/+ t http/query request
    t: s/+ t " H:"
    t: s/+ t either = h none [ "-" ] [ h ]
    t: s/+ t " B:"
    t: s/+ t http/body request
    http/respond request 200 "application/octet-stream" t
]
http/listen PORT :echo
]
"""


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def http_run(glon, cert, bridge, requests):
    """Start one bounded server, send the requests in order, return results."""
    port = free_port()
    td = pathlib.Path(tempfile.mkdtemp(prefix=f"r3-http-{bridge}-"))
    (td / "echo.glon").write_text(ECHO_APP.replace("PORT", str(port)))
    argv = [glon, "--host-bridge", bridge, "--http-cert", cert, "--http-max-body", "4096",
            "--http-max-requests", str(len(requests)), str(td / "echo.glon")]
    proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=td)
    ctx = ssl._create_unverified_context()
    end = time.time() + 20
    while time.time() < end:
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.3).close()
            break
        except OSError:
            if proc.poll() is not None:
                break
            time.sleep(0.05)
    results = []
    t0 = time.time()
    for method, path, headers, body in requests:
        try:
            c = http.client.HTTPSConnection("127.0.0.1", port, context=ctx, timeout=20)
            c.request(method, path, body=body, headers=headers)
            r = c.getresponse()
            results.append((r.status, r.read()))
            c.close()
        except Exception as e:  # a refused request may close the connection
            results.append(("error", type(e).__name__.encode()))
    dt = time.time() - t0
    try:
        proc.wait(timeout=20)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
    return results, dt


def expected(method, path, headers, body):
    p, _, q = path.partition("?")
    h = headers.get("X-Probe", "-").encode("latin-1")
    return method.encode() + b" " + p.encode("latin-1") + b" ?" + q.encode("latin-1") + b" H:" + h + b" B:" + body


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("glon")
    ap.add_argument("--cert", default=str(ROOT / "tests/https-g1/.cert/server.pem"))
    a = ap.parse_args()
    glon = str(pathlib.Path(a.glon).resolve())

    print("== file replies (io/reply)", flush=True)
    all256 = bytes(range(256))
    file_case(glon, "empty", b"", 4096)
    file_case(glon, "1 byte", b"x", 4096)
    for n in (399, 400, 401, 4095, 4096, 4097):
        file_case(glon, f"{n} bytes", bytes((i * 31 + 7) % 256 for i in range(n)), 4096)
    file_case(glon, "all 256 byte values x 40", all256 * 40, 1000)
    file_case(glon, "300 bytes, 1-byte reads", bytes(range(1, 256)) + b"\0" * 45, 1)
    file_case(glon, "1 MiB", bytes((i * 131 + 17) % 256 for i in range(1 << 20)), 4096, timed=True)
    file_case(glon, "missing file", b"", 4096, missing=True)

    print("== HTTP requests (http/dispatch)", flush=True)
    bodies = [b"", b"a", bytes(range(256)), b"q" * 511, b"s" * 300 + bytes(range(256))[:211]]
    reqs = [("GET", "/", {}, None), ("GET", "/a/b?x=1&y=two", {"X-Probe": "probe value"}, None)]
    reqs += [("POST", "/post", {"X-Probe": f"len{len(b)}"}, b) for b in bodies]
    reqs += [("GET", "/" + "p" * 510, {}, None), ("GET", "/h", {"X-Probe": "v" * 511}, None)]
    for i in range(200):     # a run of small requests
        reqs.append(("POST", f"/n{i}", {"X-Probe": str(i)}, bytes((i + k) % 256 for k in range(400))))
    src, src_t = http_run(glon, a.cert, "source", reqs)
    nat, nat_t = http_run(glon, a.cert, "native", reqs)
    bad = 0
    for i, ((method, path, headers, body), s, n) in enumerate(zip(reqs, src, nat)):
        want = (200, expected(method, path, headers, body or b""))
        if s != want or n != want:
            bad += 1
            fail(f"http {i} {method} {path[:24]} body {len(body or b'')}: source {s[0]}, native {n[0]}")
    if not bad:
        ok(f"http: {len(reqs)} requests with every field <= 511 bytes: identical, exact responses on both bridges")
    print(f"TIME http {len(reqs)} requests: source {src_t:.2f} s, native {nat_t:.2f} s", flush=True)
    # A field over 511 bytes: the source form cannot express it (the parser
    # refuses the literal: parse error too_large), the dispatch fails with 500
    # and the server stops.  Each case runs on its own fresh server.
    long_reqs = [("POST", "/post", {"X-Probe": "len512"}, bytes(range(256)) * 2),
                 ("POST", "/post", {"X-Probe": "len2048"}, bytes((i * 7) % 256 for i in range(2048))),
                 ("POST", "/post", {"X-Probe": "len4096"}, b"z" * 4096),
                 ("GET", "/" + "p" * 600, {}, None),
                 ("GET", "/h", {"X-Probe": "v" * 600}, None)]
    for method, path, headers, body in long_reqs:
        want = (200, expected(method, path, headers, body or b""))
        s = http_run(glon, a.cert, "source", [(method, path, headers, body)])[0][0]
        n = http_run(glon, a.cert, "native", [(method, path, headers, body)])[0][0]
        label = f"{method} path {len(path)} header {max([len(v) for v in headers.values()] or [0])} body {len(body or b'')}"
        if n != want:
            fail(f"http long field ({label}): native {n[0]}, {len(n[1])} bytes")
        elif s[0] == 200:
            fail(f"http long field ({label}): the source form delivered it (status 200)")
        else:
            ok(f"http long field ({label}): native exact; source {s[0]} {s[1][:24]!r} (expected: the source form cannot carry it)")
    print(f"HOST_BRIDGE_CLI {'FAIL' if failures else 'PASS'} ({failures} failures)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
