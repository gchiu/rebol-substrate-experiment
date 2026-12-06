#!/usr/bin/env python3
"""ACCT-R R3: --http-root static files.

A GET or HEAD for an existing regular file under --http-root is served by
CivetWeb without entering Glon (the production L4A behaviour); everything else
reaches the Glon handler.  The app answers "glon|METHOD|PATH".

Checks (loopback, port 8443, the G1 certificate, a temporary tree):
  1 off unless --http-root is given; a missing root stops startup
  2 files: bytes and Content-Type for HTML, CSS, JavaScript (.js, .mjs),
    JSON, WebAssembly, fonts, audio, video, images; names with spaces
  3 / and dir/ serve index.html; dir redirects to dir/ (query kept); a
    directory without index.html goes to Glon (no listing)
  4 HEAD (length, no body), Range (206); static files are not cacheable
    (CivetWeb is built with NO_CACHING, as in production: no 304)
  5 traversal: "..", encoded dots and slashes, backslashes, colons and
    doubled slashes never reach a file outside the root
  6 dot files and dot directories are not served
  7 a symlink inside the root is served; one leading outside (file or
    directory) is not
  8 POST/PUT/DELETE on a file path and /api/... go to Glon
  9 the same with --http-bridge; Glon responses keep Cache-Control: no-store

usage: static_test.py --glon ./glon
"""
import argparse, hashlib, http.client, os, socket, ssl, subprocess, sys, tempfile, time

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
WIN = os.name == "nt"

passed = failed = 0
def ok(m):
    global passed; passed += 1; print("  ok: " + m)
def bad(m):
    global failed; failed += 1; print("  FAIL: " + m)
def check(c, m): (ok if c else bad)(m)

def port_free():
    s = socket.socket()
    try: s.connect(("127.0.0.1", PORT)); return False
    except OSError: return True
    finally: s.close()

def start(glon, cwd, *flags):
    for _ in range(100):
        if port_free(): break
        time.sleep(0.1)
    name, handle = create_stop_event()
    ev = ["--http-stop-event", name] if name else []
    p = subprocess.Popen([glon, "--http-cert", CERT, "--http-keep-alive", *ev, *flags, APP],
                         cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    EVENTS[p.pid] = handle
    for _ in range(200):
        if not port_free(): return p
        if p.poll() is not None: break
        time.sleep(0.05)
    raise SystemExit("server did not start: " + (p.stderr.read() if p.stderr else ""))

def finish(p):
    h = EVENTS.get(p.pid)
    if p.poll() is None:
        if h: set_stop_event(h)
        else: p.send_signal(2)
    try: p.communicate(timeout=20)
    except subprocess.TimeoutExpired: p.kill(); p.communicate(); return "hung"
    return p.returncode

def req(method, path, body=None, headers=None):
    c = http.client.HTTPSConnection("127.0.0.1", PORT, context=CTX, timeout=30)
    try:
        c.request(method, path, body=body, headers=headers or {})
        r = c.getresponse(); b = r.read()
        return r.status, b, dict((k.lower(), v) for k, v in r.getheaders())
    finally:
        c.close()

def raw(target):
    """GET with the request target exactly as given (no client normalising)."""
    s = CTX.wrap_socket(socket.create_connection(("127.0.0.1", PORT), timeout=30))
    try:
        s.sendall(("GET %s HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n" % target).encode())
        data = b""
        while True:
            d = s.recv(65536)
            if not d: break
            data += d
    finally:
        s.close()
    head, _, body = data.partition(b"\r\n\r\n")
    return int(head.split()[1]), body

FILES = {  # name: (expected Content-Type prefix, bytes)
    "index.html": ("text/html", b"<!doctype html><title>home</title>"),
    "style.css": ("text/css", b"body{}"),
    "app.js": ("application/javascript", b"console.log(1)"),
    "mod.mjs": ("text/javascript", b"export const a = 1"),
    "curriculum.json": ("application/json", b'{"course":"yue"}'),
    "engine.wasm": ("application/wasm", b"\x00asm\x01\x00\x00\x00"),
    "font.woff2": ("font/woff2", b"wOF2" + bytes(60)),
    "font.woff": ("font/woff", b"wOFF" + bytes(60)),
    "font.ttf": ("font/ttf", bytes(64)),
    "font.otf": ("font/otf", b"OTTO" + bytes(60)),
    "clip.mp3": ("audio/mpeg", b"ID3" + bytes(61)),
    "clip.ogg": ("audio/ogg", b"OggS" + bytes(60)),
    "clip.opus": ("audio/ogg", b"OggS" + bytes(60)),
    "clip.m4a": ("audio/mp4", bytes(64)),
    "clip.wav": ("audio/wav", b"RIFF" + bytes(60)),
    "clip.mp4": ("video/mp4", bytes(64)),
    "clip.webm": ("video/webm", b"\x1aE\xdf\xa3" + bytes(60)),
    "pic.svg": ("image/svg+xml", b"<svg/>"),
    "pic.webp": ("image/webp", b"RIFF" + bytes(60)),
    "pic.png": ("image/png", b"\x89PNG" + bytes(60)),
    "with space.txt": ("text/plain", b"spaced"),
}
SECRET = b"OUTSIDE-SECRET"

def build_tree(base):
    root = os.path.join(base, "web"); out = os.path.join(base, "outside")
    os.makedirs(os.path.join(root, "student")); os.makedirs(os.path.join(root, "empty-dir"))
    os.makedirs(os.path.join(root, "sub", ".git")); os.makedirs(out)
    for n, (_, b) in FILES.items():
        open(os.path.join(root, n), "wb").write(b)
    open(os.path.join(root, "student", "index.html"), "wb").write(b"<title>student</title>")
    big = os.urandom(200000); open(os.path.join(root, "big.bin"), "wb").write(big)
    open(os.path.join(root, ".hidden"), "wb").write(SECRET)
    open(os.path.join(root, "sub", ".git", "config"), "wb").write(SECRET)
    open(os.path.join(out, "secret.txt"), "wb").write(SECRET)
    links = True
    try:
        os.symlink(os.path.join(root, "app.js"), os.path.join(root, "link-in.js"))
        os.symlink(os.path.join(out, "secret.txt"), os.path.join(root, "link-out.txt"))
        os.symlink(out, os.path.join(root, "dirlink-out"), target_is_directory=True)
    except (OSError, NotImplementedError):
        links = False                      # Windows without the privilege
    return root, out, big, links

def is_glon(r, method, path):
    return r[0] == 200 and r[1] == ("glon|%s|%s" % (method, path)).encode()

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--glon", required=True)
    a = ap.parse_args()
    glon = os.path.abspath(a.glon)
    base = tempfile.mkdtemp(prefix="glon-static-")
    root, out, big, links = build_tree(base)

    print("== 1 off by default; a missing root stops startup")
    p = start(glon, root)
    try:
        check(is_glon(req("GET", "/index.html"), "GET", "/index.html"),
              "without --http-root a file in the working directory goes to Glon")
    finally:
        finish(p)
    r = subprocess.run([glon, "--http-cert", CERT, "--http-root", os.path.join(base, "nope"), APP],
                       cwd=base, capture_output=True, text=True, timeout=30)
    check(r.returncode != 0 and "--http-root" in r.stderr, "missing --http-root refused (exit %s)" % r.returncode)

    for mode in ([], ["--http-bridge"]):
        label = " (--http-bridge)" if mode else ""
        p = start(glon, base, "--http-root", root, *mode)
        try:
            print("== 2 files and types" + label)
            errs = []
            for n, (ct, b) in FILES.items():
                st, body, h = req("GET", "/" + n.replace(" ", "%20"))
                if st != 200 or body != b or not h.get("content-type", "").startswith(ct):
                    errs.append((n, st, h.get("content-type")))
            check(not errs, "%d files: bytes and Content-Type correct" % len(FILES) if not errs else "wrong: %s" % errs)
            st, body, _ = req("GET", "/big.bin")
            check(st == 200 and body == big, "200 KB binary byte-identical")

            print("== 3 index files and directories" + label)
            check(req("GET", "/")[1] == FILES["index.html"][1], "/ serves index.html")
            check(req("GET", "/student/")[1] == b"<title>student</title>", "/student/ serves its index.html")
            st, _, h = req("GET", "/student?x=1")
            check(st == 301 and h.get("location") == "/student/?x=1", "/student?x=1 -> 301 %s" % h.get("location"))
            check(is_glon(req("GET", "/empty-dir/"), "GET", "/empty-dir/") and
                  is_glon(req("GET", "/empty-dir"), "GET", "/empty-dir"),
                  "a directory without index.html goes to Glon (no listing)")

            print("== 4 HEAD, Range, caching" + label)
            st, body, h = req("HEAD", "/big.bin")
            check(st == 200 and body == b"" and h.get("content-length") == str(len(big)), "HEAD: length %s, no body" % h.get("content-length"))
            st, body, h = req("GET", "/big.bin", headers={"Range": "bytes=100-199"})
            check(st == 206 and body == big[100:200], "Range bytes=100-199 -> 206 with those bytes (%s)" % st)
            _, _, h = req("GET", "/app.js")
            st, body, _ = req("GET", "/app.js", headers={"If-None-Match": h.get("etag", "")})
            check("no-store" in h.get("cache-control", "") and st == 200 and body == FILES["app.js"][1],
                  "not cacheable, as in production (Cache-Control %r; revalidation -> %s)" % (h.get("cache-control"), st))

            print("== 5 traversal" + label)
            leaks = []
            for t in ["/../outside/secret.txt", "/%2e%2e/outside/secret.txt", "/student/%2e%2e/%2e%2e/outside/secret.txt",
                      "/..%2foutside%2fsecret.txt", "/%2e%2e%2foutside%2fsecret.txt", "/%5c..%5coutside%5csecret.txt",
                      "/student/..%5c..%5coutside%5csecret.txt", "//" + out.lstrip("/") + "/secret.txt",
                      "/" + out.replace("\\", "/").lstrip("/") + "/secret.txt", "/.%2e/outside/secret.txt",
                      "/app.js%00.txt", "/C:%5cWindows%5cwin.ini", "/app.js::$DATA"]:
                st, body = raw(t)
                if SECRET in body or (st == 200 and not body.startswith(b"glon|") and body != FILES["app.js"][1]):
                    leaks.append((t, st, body[:30]))
            check(not leaks, "13 traversal forms reach no file outside the root" if not leaks else "leaked: %s" % leaks)

            print("== 6 dot files" + label)
            check(is_glon(req("GET", "/.hidden"), "GET", "/.hidden") and
                  is_glon(req("GET", "/sub/.git/config"), "GET", "/sub/.git/config"),
                  "/.hidden and /sub/.git/config go to Glon")

            print("== 7 symlinks" + label)
            if links:
                check(req("GET", "/link-in.js")[1] == FILES["app.js"][1], "a symlink to a file inside the root is served")
                check(is_glon(req("GET", "/link-out.txt"), "GET", "/link-out.txt"), "a symlink to a file outside goes to Glon")
                check(is_glon(req("GET", "/dirlink-out/secret.txt"), "GET", "/dirlink-out/secret.txt"),
                      "a file through a directory symlink outside goes to Glon")
            else:
                print("  (skipped: symlinks not permitted here)")

            print("== 8 other methods and API routes" + label)
            check(is_glon(req("POST", "/index.html", body=b"x"), "POST", "/index.html") and
                  is_glon(req("PUT", "/app.js", body=b"x"), "PUT", "/app.js") and
                  is_glon(req("DELETE", "/app.js"), "DELETE", "/app.js"),
                  "POST/PUT/DELETE on file paths go to Glon")
            r = req("GET", "/api/session")
            check(is_glon(r, "GET", "/api/session") and r[2].get("cache-control") == "no-store",
                  "/api/session goes to Glon, Cache-Control no-store")
        finally:
            rc = finish(p)
        check(rc == 0, "server exited %s" % rc)

    print("%d passed, %d failed" % (passed, failed))
    print("HTTPS_STATIC %s" % ("PASS" if failed == 0 else "FAIL"))
    sys.exit(0 if failed == 0 else 1)

if __name__ == "__main__":
    main()
