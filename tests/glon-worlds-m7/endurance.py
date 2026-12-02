#!/usr/bin/env python3
"""M7: bounded endurance for the W5.7 app on K2.

Sequential (default) or bounded concurrent workload with authentication,
groups, messages, media and link previews.  Uses a disposable database and a
local preview fixture.  Reports latency, RSS, server counters, DB integrity
and orphan checks.
"""

import argparse
import base64
import concurrent.futures
import http.client
import http.server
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
import urllib.parse

HOST = "127.0.0.1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
K3 = pathlib.Path(os.environ.get("GLON_K3_ROOT",
                                 str(ROOT / "tests/support/glon-worlds-w5.7.3")))
CERT = ROOT / "tests" / "https-g1" / ".cert" / "server.pem"
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
    "+A8AAQUBAScY42YAAAAASUVORK5CYII=")
PAGE = (b"<html><head><title>M7 Fixture</title>"
        b"<meta name=\"description\" content=\"endurance\">"
        b"<meta property=\"og:image\" content=\"/img.png\"></head></html>")
FAILS = []


class Fixture(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == "/page":
            body = PAGE
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
        elif self.path == "/img.png":
            body = PNG
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
        else:
            self.send_response(404)
            self.end_headers()
            return
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except BrokenPipeError:
            pass


def fail(m):
    print("FAIL:", m); FAILS.append(m)


def expect(label, cond, detail=""):
    if cond:
        print("PASS:", label)
    else:
        fail(label + (" " + str(detail) if detail else ""))


def request(port, method, path, body=None, headers=None, timeout=20):
    c = http.client.HTTPSConnection(HOST, port,
                                    context=ssl._create_unverified_context(),
                                    timeout=timeout)
    try:
        c.request(method, path, body, headers or {})
        r = c.getresponse()
        return r.status, dict(r.getheaders()), r.read()
    finally:
        c.close()


def wait_port(port, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        try:
            socket.create_connection((HOST, port), timeout=0.3).close()
            return True
        except OSError:
            time.sleep(0.05)
    return False


class Server:
    def __init__(self, port, io, app, log, threads, preview, bridge=False):
        self.port = port
        self.log_path = log
        self.out = open(log, "a+")
        argv = [str(ROOT / "glon"), "--host-bridge", "native",
                "--http-bridge" if bridge else "--http-tasks",
                "--http-threads", str(threads), "--http-bind", HOST,
                "--http-cert", str(CERT), "--io-root", str(io),
                "--allow-file-read", "--allow-file-write",
                "--http-timeout-ms", "30000", "--http-max-body", "4096",
                "--http-keep-alive", "--http-report"]
        if preview:
            argv.append("--preview-test-allow-loopback")
        argv += [str(ROOT / "modules/web.glon"),
                 str(ROOT / "modules/json.glon"), str(app)]
        self.proc = subprocess.Popen(argv, cwd=str(ROOT), stdout=self.out,
                                     stderr=subprocess.STDOUT, text=True,
                                     start_new_session=True)
        if not wait_port(port):
            self.stop()
            raise SystemExit("server did not start:\n" + tail(log))

    def alive(self):
        return self.proc.poll() is None

    def rss_kb(self):
        try:
            with open("/proc/%d/status" % self.proc.pid) as f:
                for line in f:
                    if line.startswith("VmRSS:"):
                        return int(line.split()[1])
        except OSError:
            pass
        return None

    def peak_rss_kb(self):
        try:
            with open("/proc/%d/status" % self.proc.pid) as f:
                for line in f:
                    if line.startswith("VmHWM:"):
                        return int(line.split()[1])
        except OSError:
            pass
        return None

    def stop(self):
        if self.proc.poll() is None:
            try:
                os.killpg(self.proc.pid, signal.SIGTERM)
                self.proc.wait(timeout=15)
            except Exception:
                try:
                    os.killpg(self.proc.pid, signal.SIGKILL)
                except Exception:
                    pass
        self.out.close()

    def report(self):
        text = tail(self.log_path, 50000)
        lines = [x for x in text.splitlines() if "http: requests=" in x]
        return lines[-1] if lines else ""


def tail(path, n=8000):
    try:
        return pathlib.Path(path).read_text()[-n:]
    except OSError:
        return ""


class Client:
    def __init__(self, port, name="alice", password="password123"):
        st, h, b = request(port, "POST", "/api/auth/login",
                           json.dumps({"username": name, "password": password}),
                           {"Content-Type": "application/json"})
        if st != 200:
            raise RuntimeError("login: %s %s" % (st, b[:120]))
        self.port = port
        self.csrf = json.loads(b)["csrf"]
        cookie = h.get("Set-Cookie", "")
        tok = [x.strip()[len("gw_session="):] for x in cookie.split(";")
               if x.strip().startswith("gw_session=")]
        self.cookie = "gw_session=" + tok[0]


class Workload:
    def __init__(self, port, client, fixture_port, media, preview):
        self.port = port
        self.c = client
        self.fixture = fixture_port
        self.media = media
        self.preview = preview
        self.light = False
        self.throttled = 0
        self.conn = http.client.HTTPSConnection(
            HOST, port, context=ssl._create_unverified_context(), timeout=30)

    def close(self):
        try:
            self.conn.close()
        except Exception:
            pass

    def _req(self, method, path, body=None, headers=None):
        for attempt in range(2):
            try:
                self.conn.request(method, path, body, headers or {})
                r = self.conn.getresponse()
                return r.status, dict(r.getheaders()), r.read()
            except (http.client.HTTPException, OSError):
                try:
                    self.conn.close()
                except Exception:
                    pass
                self.conn = http.client.HTTPSConnection(
                    HOST, self.port,
                    context=ssl._create_unverified_context(), timeout=30)
        raise RuntimeError("persistent request failed: %s %s" % (method, path))

    def _get(self, path, headers=None):
        return self._req("GET", path, None,
                         headers or {"Cookie": self.c.cookie})

    def one(self, i):
        """One logical workload item; returns (label, elapsed, status)."""
        t0 = time.time()
        if self.light:
            st = self._get("/api/auth/session")[0]
            return "session", time.time() - t0, st
        slot = i % 20
        status = None
        label = "read"
        if slot <= 10:
            status = self._get("/api/messages?group=general")[0]
        elif slot <= 14:
            label = "post"
            st, _, _ = self._req(
                "POST", "/api/messages",
                json.dumps({"text": "m7 %d" % i, "group": "general"}),
                {"Cookie": self.c.cookie, "Content-Type": "application/json",
                 "X-CSRF-Token": self.c.csrf})
            status = st
        elif slot <= 16:
            label = "groups"
            status = self._get("/api/groups")[0]
        elif slot == 17:
            label = "session"
            status = self._get("/api/auth/session")[0]
        elif slot == 18:
            label = "home"
            status = self._get("/")[0]
        else:
            label = "media" if (i // 20) % 2 == 0 and self.media else "preview"
            if label == "media" and self.media:
                status, _ = self._media(i)
            elif self.preview:
                status = self._preview()
            else:
                label = "read"
                status = self._get("/api/messages?group=general")[0]
        # The app's single-flight security guard is a controlled 503.
        if status == 503:
            self.throttled += 1
        return label, time.time() - t0, status

    def _media(self, i):
        st, _, body = self._req(
            "POST", "/api/images/prepare",
            json.dumps({"csrf": self.c.csrf}),
            {"Cookie": self.c.cookie, "Content-Type": "application/json",
             "X-CSRF-Token": self.c.csrf})
        if st != 200:
            return st, None
        meta = json.loads(body)
        st, _, body = self._req(
            "PUT", meta["upload"], PNG,
            {"Cookie": self.c.cookie, "Content-Type": "image/png",
             "X-CSRF-Token": self.c.csrf, "Accept": "application/json"})
        if st not in (200, 201):
            return st, None
        try:
            mid = json.loads(body).get("id")
        except ValueError:
            mid = None
        if mid:
            # The app scopes media through a message/group claim; an
            # unclaimed image is intentionally not downloadable.
            st3, _, _ = self._req(
                "POST", "/api/messages",
                json.dumps({"text": "", "group": "general", "image": mid}),
                {"Cookie": self.c.cookie, "Content-Type": "application/json",
                 "X-CSRF-Token": self.c.csrf})
            if st3 != 201:
                return st3, None
            st2, _, _ = self._get("/media/" + mid)
            if st2 != 200:
                return st2, None
        return st, None

    def _preview(self):
        url = "http://127.0.0.1:%d/page" % self.fixture
        st, _, body = self._req(
            "POST", "/api/preview?url="
            + urllib.parse.quote(url, safe=""),
            None, {"Cookie": self.c.cookie, "Accept": "application/json"})
        return st


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--glon", default=str(ROOT / "glon"))
    ap.add_argument("--requests", type=int, default=10000)
    ap.add_argument("--concurrency", type=int, default=1)
    ap.add_argument("--port", type=int, default=8596)
    ap.add_argument("--fixture-port", type=int, default=8597)
    ap.add_argument("--media", action="store_true", default=True)
    ap.add_argument("--no-media", dest="media", action="store_false")
    ap.add_argument("--preview", action="store_true", default=True)
    ap.add_argument("--no-preview", dest="preview", action="store_false")
    ap.add_argument("--bridge", action="store_true")
    ap.add_argument("--light", action="store_true",
                    help="100k plan: authenticated session reads only")
    args = ap.parse_args()

    if not (ROOT / "examples/glon-worlds-g3b/server.glon").exists():
        fail("missing K2 app")
        return 1
    subprocess.run([str(ROOT / "tests/https-g1/make-cert.sh")],
                   check=True, stdout=subprocess.DEVNULL)

    fixture = None
    if args.preview:
        fixture = http.server.ThreadingHTTPServer((HOST, args.fixture_port),
                                                  Fixture)
        threading.Thread(target=fixture.serve_forever, daemon=True).start()
    td = pathlib.Path(tempfile.mkdtemp(prefix="k2-m7-"))
    io = td / "io"
    (io / "web").mkdir(parents=True)
    shutil.copyfile(ROOT / "examples/glon-worlds-g3b/web/index.html",
                    io / "web/index.html")
    app = td / "server.glon"
    app.write_text((ROOT / "examples/glon-worlds-g3b/server.glon").read_text()
                   .replace("gw/port: 8443", "gw/port: %d" % args.port))
    log = td / "server.log"
    srv = None
    try:
        srv = Server(args.port, io, app, log, 1, args.preview, args.bridge)
        st, _, body = request(args.port, "POST", "/api/auth/register",
                              json.dumps({"username": "alice",
                                          "password": "password123",
                                          "display_name": "Alice"}),
                              {"Content-Type": "application/json"})
        expect("first registration", st == 201, (st, body[:80]))
        srv.stop()
        for script in ("w5.7-migrate.py", "w5.7e-messages.py"):
            r = subprocess.run([sys.executable, str(K3 / "scripts" / script),
                                "--io-root", str(io)],
                               capture_output=True, text=True)
            expect(script, r.returncode == 0, r.stderr[-200:])
        srv = Server(args.port, io, app, log,
                     max(4, args.concurrency + 2), args.preview, args.bridge)
        client = Client(args.port)
        work = Workload(args.port, client, args.fixture_port,
                        args.media, args.preview)
        work.light = args.light
        lat = []
        by_label = {}
        rss = []
        sample_every = max(1, args.requests // 100)
        t0 = time.time()
        if args.concurrency <= 1:
            for i in range(args.requests):
                label, dt, status = work.one(i)
                lat.append(dt)
                by_label.setdefault(label, []).append(dt)
                if status not in (200, 201, 204, 503):
                    fail("request %d %s status %r" % (i, label, status))
                    break
                if i % sample_every == 0:
                    r = srv.rss_kb()
                    if r:
                        rss.append(r)
                if i and i % 1000 == 0:
                    st, _, _ = request(args.port, "GET", "/", None,
                                       {"Cookie": client.cookie}, timeout=8)
                    if st != 200:
                        fail("liveness at %d: %r" % (i, st)); break
                    print("progress %d/%d rss=%sKiB last=%.1fms" %
                          (i, args.requests, rss[-1] if rss else "?", lat[-1] * 1000))
        else:
            tls = threading.local()

            def run_one(i):
                w = getattr(tls, "work", None)
                if w is None:
                    w = Workload(args.port, client, args.fixture_port,
                                 args.media, args.preview)
                    tls.work = w
                return w.one(i)
            with concurrent.futures.ThreadPoolExecutor(
                    max_workers=args.concurrency) as ex:
                for i, (label, dt, status) in enumerate(
                        ex.map(run_one, range(args.requests))):
                    lat.append(dt)
                    by_label.setdefault(label, []).append(dt)
                    if status not in (200, 201, 204, 503, 429):
                        fail("concurrent %d %s status %r" % (i, label, status))
                        break
                    if i % sample_every == 0:
                        r = srv.rss_kb()
                        if r:
                            rss.append(r)
                    if i and i % 1000 == 0:
                        print("progress %d/%d rss=%sKiB" %
                              (i, args.requests, rss[-1] if rss else "?"))
        elapsed = time.time() - t0
        work.close()
        peak = srv.peak_rss_kb()
        srv.stop()
        report = srv.report()
    finally:
        if srv is not None and srv.alive():
            srv.stop()
        if fixture is not None:
            fixture.shutdown(); fixture.server_close()
        if FAILS:
            print("--- server log tail ---")
            print(tail(log, 8000))

    lat.sort()
    def pct(p):
        return lat[min(len(lat) - 1, int(len(lat) * p))] * 1000 if lat else 0
    print("MEASURE: requests=%d concurrency=%d elapsed=%.1fs throughput=%.1f/s" %
          (args.requests, args.concurrency, elapsed,
           args.requests / elapsed if elapsed else 0))
    if lat:
        print("MEASURE: latency ms min=%.2f p50=%.2f p95=%.2f p99=%.2f max=%.2f" %
              (lat[0] * 1000, pct(0.50), pct(0.95), pct(0.99), lat[-1] * 1000))
    for label in sorted(by_label):
        vals = sorted(by_label[label])
        if not vals:
            continue
        print("MEASURE: %-8s n=%d p50=%.2fms p95=%.2fms max=%.2fms" %
              (label, len(vals), vals[len(vals)//2]*1000,
               vals[min(len(vals)-1, int(len(vals)*0.95))]*1000,
               vals[-1]*1000))
    if rss:
        print("MEASURE: RSS KiB first=%d last=%d max=%d samples=%d" %
              (rss[0], rss[-1], max(rss), len(rss)))
    else:
        print("MEASURE: RSS samples unavailable")
    if peak:
        print("MEASURE: peak RSS (VmHWM) = %d KiB" % peak)
    if report:
        print("MEASURE:", report)
        if " errors=0 " not in report:
            fail("server reported errors: " + report)
    if work.throttled:
        print("MEASURE: controlled 503/429 responses = %d" % work.throttled)

    import sqlite3
    try:
        conn = sqlite3.connect(str(io / "users.db"))
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        messages = conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
        conn.close()
        expect("database integrity", integrity == "ok", integrity)
        if not args.light:
            expect("messages persisted", messages > 0, messages)
    except Exception as e:
        fail("database check: %s" % e)
    media_files = len(list((io / "media").glob("*"))) if (io / "media").exists() else 0
    print("MEASURE: media files=%d" % media_files)

    # Orphan check: the server process must be gone and the port free.
    time.sleep(0.2)
    orphan = False
    try:
        socket.create_connection((HOST, args.port), timeout=0.3).close()
        orphan = True
    except OSError:
        pass
    expect("no orphaned listener", not orphan)

    if FAILS:
        print("kept fixture:", td)
    else:
        shutil.rmtree(td, ignore_errors=True)
    print("M7_ENDURANCE PASS" if not FAILS else "M7_ENDURANCE FAIL")
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
