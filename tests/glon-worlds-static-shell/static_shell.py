#!/usr/bin/env python3
"""GLON-WORLDS-STATIC-SHELL: Caddy serves the UI shell; Glon serves APIs.

The test uses the exact deploy/glon-worlds/Caddyfile.worlds route blocks.  The
only test adaptations are the site address (http://127.0.0.1:PORT instead of
the public domain) and the PWA root/backend port in the temporary copy.
"""

import hashlib
import http.client
import json
import os
import pathlib
import shutil
import signal
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
GLON = pathlib.Path(os.environ.get("GLON_BIN", ROOT / "glon"))
CERT = ROOT / "tests" / "https-g1" / ".cert" / "server.pem"
APP = ROOT / "examples" / "glon-worlds-g3b" / "server.glon"
WEB = ROOT / "examples" / "glon-worlds-g3b" / "web"
PWA = ROOT / "deploy" / "glon-worlds" / "pwa"
CADDYFILE = ROOT / "deploy" / "glon-worlds" / "Caddyfile.worlds"
LIBS = [str(ROOT / "modules" / "web.glon"), str(ROOT / "modules" / "json.glon")]
HOST = "127.0.0.1"
CPORT = 0
BPORT = 0
HZ = os.sysconf("SC_CLK_TCK")
CTX = ssl._create_unverified_context()
FAILS = []


def fail(msg):
    print("FAIL:", msg)
    FAILS.append(msg)


def ok(msg):
    print("PASS:", msg)


def expect(label, cond, detail=""):
    if cond:
        ok(label)
    else:
        fail(label + (" " + detail if detail else ""))


def request(method, path, body=None, timeout=90, port=None, tls=False):
    port = port or CPORT
    if tls:
        c = http.client.HTTPSConnection(HOST, port, context=CTX, timeout=timeout)
    else:
        c = http.client.HTTPConnection(HOST, port, timeout=timeout)
    try:
        t = time.time()
        c.request(method, path, body=body)
        r = c.getresponse()
        data = r.read()
        return r.status, time.time() - t, data, dict(r.getheaders())
    finally:
        c.close()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def wait_http(path, want, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        try:
            st, _, _, _ = request("GET", path, timeout=2)
            if st == want:
                return True
        except OSError:
            pass
        time.sleep(0.05)
    return False


def free_port():
    s = socket.socket()
    try:
        s.bind((HOST, 0))
        return s.getsockname()[1]
    finally:
        s.close()


def ticks(pid):
    v = pathlib.Path("/proc/%d/task/%d/stat" % (pid, pid)).read_text().split()
    return int(v[13]) + int(v[14])


def owner_cpu(pid, seconds):
    a = ticks(pid)
    time.sleep(seconds)
    return (ticks(pid) - a) / HZ


def start_backend(io_root, app_path):
    log = open(app_path.parent / "backend.log", "a+")
    p = subprocess.Popen(
        [str(GLON), "--http-tasks", "--http-threads", "6", "--http-bind", HOST,
         "--http-cert", str(CERT), "--io-root", str(io_root),
         "--allow-file-read", "--allow-file-write", "--http-timeout-ms", "30000",
         "--http-max-body", "4096", "--media-quota", "1073741824"] + LIBS + [str(app_path)],
        cwd=str(ROOT), stdout=log, stderr=subprocess.STDOUT, text=True,
        start_new_session=True)
    return p, log


def start_caddy(config, workdir):
    env = os.environ.copy()
    env["XDG_DATA_HOME"] = str(workdir / "caddy-data")
    env["XDG_CONFIG_HOME"] = str(workdir / "caddy-config")
    log = open(workdir / "caddy.log", "a+")
    p = subprocess.Popen([CADDY, "run", "--config", str(config), "--adapter", "caddyfile"],
                         cwd=str(workdir), stdout=log, stderr=subprocess.STDOUT,
                         env=env, start_new_session=True)
    return p, log


def stop(p):
    if p and p.poll() is None:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass


def main():
    global CADDY, CPORT, BPORT
    CADDY = os.environ.get("CADDY") or shutil.which("caddy")
    CPORT = free_port()
    BPORT = free_port()
    if not CADDY:
        print("FAIL: caddy not found; set CADDY or put caddy on PATH")
        return 1
    for p in (GLON, CERT, APP, WEB / "index.html", PWA / "index.html",
              PWA / "sw.js", PWA / "manifest.webmanifest", CADDYFILE):
        if not pathlib.Path(p).exists():
            print("FAIL: missing", p)
            return 1
    if (WEB / "index.html").read_bytes() != (PWA / "index.html").read_bytes():
        print("FAIL: deploy/glon-worlds/pwa/index.html differs from the app UI")
        return 1
    subprocess.run([str(ROOT / "tests" / "https-g1" / "make-cert.sh")],
                   check=True, stdout=subprocess.DEVNULL)

    td = pathlib.Path(tempfile.mkdtemp(prefix="static-shell-"))
    io_root = td / "io"
    (io_root / "web").mkdir(parents=True)
    shutil.copyfile(WEB / "index.html", io_root / "web" / "index.html")
    pwa = td / "pwa"
    shutil.copytree(PWA, pwa)
    for i in range(1, 28):
        with open(io_root / "messages.ndjson", "a") as f:
            f.write(json.dumps({"id": i, "author": "seed", "text": "message %d" % i,
                                "created_at": "2026-11-29T00:00:00Z",
                                "group": "general", "user_id": 1, "legacy": True,
                                "preview": None, "reply": None,
                                "preview_pending": False, "youtube": None,
                                "image": None, "html": "<p>message</p>"},
                               separators=(",", ":")) + "\n")
    app_path = td / "server.glon"
    app_path.write_text(APP.read_text().replace("gw/port: 8443", "gw/port: %d" % BPORT))

    # Validate the exact production Caddyfile before rendering the test copy.
    v = subprocess.run([CADDY, "validate", "--config", str(CADDYFILE), "--adapter", "caddyfile"],
                       capture_output=True, text=True, timeout=60)
    expect("exact production Caddyfile validates", v.returncode == 0,
           (v.stdout + v.stderr)[-400:])
    text = CADDYFILE.read_text()
    text = text.replace("worlds.tungjung.nz {", "http://%s:%d {" % (HOST, CPORT))
    text = text.replace("/var/www/glon-worlds/pwa", str(pwa))
    text = text.replace("https://127.0.0.1:8443", "https://%s:%d" % (HOST, BPORT))
    config = td / "Caddyfile.test"
    config.write_text(text)

    backend, blog = start_backend(io_root, app_path)
    caddy = None
    try:
        caddy, clog = start_caddy(config, td)
        if not wait_http("/", 200, timeout=30):
            print((td / "caddy.log").read_text()[-800:])
            print("FAIL: caddy did not serve /")
            return 1
        if not wait_http("/api/auth/session", 200, timeout=40):
            print((td / "backend.log").read_text()[-800:])
            print((td / "caddy.log").read_text()[-800:])
            print("FAIL: backend did not answer through Caddy")
            return 1

        shell = (pwa / "index.html").read_bytes()
        shell_sha = sha(shell)
        st, _, body, h = request("GET", "/")
        expect("GET / is the static shell", st == 200 and body == shell, "%s %d" % (st, len(body)))
        expect("GET / cache/security headers",
               h.get("Cache-Control") == "no-store" and
               h.get("X-Content-Type-Options") == "nosniff" and
               h.get("Content-Type", "").startswith("text/html"), repr(h))
        st2, _, body2, h2 = request("GET", "/index.html")
        expect("GET /index.html is the same shell", st2 == 200 and body2 == shell)
        st3, _, _, _ = request("HEAD", "/")
        expect("HEAD / is allowed", st3 == 200, repr(st3))
        st4, _, body4, _ = request("POST", "/", body="x")
        expect("POST / falls through to the app's 405", st4 == 405, repr(st4))
        sync = all(sha(x) == shell_sha for x in (body, body2,
                 (io_root / "web" / "index.html").read_bytes()))
        expect("shell hashes agree (/, /index.html, app fallback)", sync)

        for path, ctype, cache in (
                ("/manifest.webmanifest", "application/manifest+json", "no-cache"),
                ("/app.css", "text/css", "no-cache"),
                ("/sw.js", "text/javascript", "no-store"),
                ("/icons/icon-192.png", "image/png", "public, max-age=3600")):
            st, _, b, h = request("GET", path)
            expect("%s headers/bytes" % path,
                   st == 200 and h.get("Content-Type", "").startswith(ctype) and
                   h.get("Cache-Control") == cache and b == (pwa / path.lstrip("/")).read_bytes(),
                   repr((st, h.get("Content-Type"), h.get("Cache-Control"))))
        sw = (pwa / "sw.js").read_text()
        expect("service worker is w5.7-c-1 and precaches /, /index.html and /app.css",
               'CACHE_VERSION = "w5.7-c-1"' in sw and '"/"' in sw and
               '"/index.html"' in sw and '"/app.css"' in sw)
        expect("shell contains the W5.6.1 renderer",
               "W5.6.1 REPLY EXCERPT RENDERER" in shell.decode() and
               "appendReplyExcerpt(text," in shell.decode())

        codes = {}
        for spec in (("GET", "/api/auth/session", None, 200),
                     ("GET", "/api/messages", None, 401),
                     ("GET", "/media/" + "a" * 32, None, 401),
                     ("GET", "/api/users", None, 404),
                     ("POST", "/api/users/disable", "x", 404),
                     ("GET", "/no-such-route", None, 404)):
            m, path, body, want = spec
            st, _, _, _ = request(m, path, body=body)
            codes[path] = st
            expect("%s %s -> %d" % (m, path, want), st == want, repr(st))
        st, _, _, _ = request("POST", "/api/messages", body="a" * 5000)
        expect("POST /api/messages 5000 bytes -> 413", st == 413, repr(st))

        # Before: the app-served shell is the blocking baseline.
        st, before, body, _ = request("GET", "/", timeout=90, port=BPORT, tls=True)
        expect("backend fallback / still serves the shell", st == 200 and body == shell,
               "%s %d" % (st, len(body)))
        print("BEFORE backend / time: %.2fs" % before)
        time.sleep(1.0)
        print("owner idle CPU: %.3fs/1s" % owner_cpu(backend.pid, 1.0))

        def concurrent(paths):
            out = []
            lock = threading.Lock()
            def worker(path, n):
                for _ in range(n):
                    try:
                        st, dt, b, h = request("GET", path, timeout=30)
                        with lock:
                            out.append((path, st, dt, len(b)))
                    except Exception as e:
                        with lock:
                            out.append((path, 0, 0.0, repr(e)))
            ts = [threading.Thread(target=worker, args=(p, 5)) for p in paths for _ in range(2)]
            for t in ts: t.start()
            for t in ts: t.join()
            return out

        c0 = ticks(backend.pid); t0 = time.time()
        # 5 paths x 2 threads x 5 requests = 50 concurrent HTML requests.
        res = concurrent(["/"] * 5)
        wall = time.time() - t0; cpu = (ticks(backend.pid) - c0) / HZ
        pages = [r for r in res if r[0] == "/"]
        expect("50 concurrent GET / all 200", len(pages) == 50 and all(r[1] == 200 for r in pages),
               repr(sorted(set(r[1] for r in pages))))
        expect("50 concurrent GET / fast", max(r[2] for r in pages) < 1.0,
               "max=%.3fs" % max(r[2] for r in pages))
        print("50 concurrent /: wall=%.3fs owner_cpu=%.3fs max=%.1fms" %
              (wall, cpu, max(r[2] for r in pages) * 1000))
        expect("owner CPU stays low during 50 static pages", cpu < 0.25, "cpu=%.3fs" % cpu)

        mixed = concurrent(["/", "/index.html", "/api/auth/session"])
        status = {(p, s) for p, s, _, _ in mixed if s}
        pages = [r for r in mixed if r[0] in ("/", "/index.html")]
        sessions = [r for r in mixed if r[0] == "/api/auth/session"]
        expect("simultaneous /, /index.html and session statuses",
               all(r[1] == 200 for r in pages + sessions) and not any(r[1] >= 500 for r in mixed),
               repr(sorted((r[0], r[1]) for r in mixed))[:400])
        print("mixed: pages max=%.1fms session max=%.1fms" %
              (max(r[2] for r in pages) * 1000, max(r[2] for r in sessions) * 1000))

        # PWA precache sequence (worker install): sw + both shells + manifest + icon.
        swres = []
        for path in ("/sw.js", "/", "/index.html", "/manifest.webmanifest", "/icons/icon-192.png"):
            st, dt, b, h = request("GET", path)
            swres.append((path, st, dt))
        expect("PWA precache sequence all 200", all(s == 200 for _, s, _ in swres),
               repr(swres))
        print("PWA precache: max=%.1fms" % (max(dt for _, _, dt in swres) * 1000))
    finally:
        stop(caddy)
        stop(backend)
        blog.close()
        try:
            clog.close()
        except Exception:
            pass
        if FAILS:
            print("backend log:", (td / "backend.log").read_text()[-1500:])
            print("caddy log:", (td / "caddy.log").read_text()[-1500:])
        if os.environ.get("KEEP") == "1":
            print("kept temp dir:", td)
        else:
            shutil.rmtree(td, ignore_errors=True)

    if FAILS:
        print("\nW5.6.1_STATIC_SHELL FAIL (%d)" % len(FAILS))
        for f in FAILS:
            print("  -", f)
        return 1
    print("\nW5.6.1_STATIC_SHELL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
