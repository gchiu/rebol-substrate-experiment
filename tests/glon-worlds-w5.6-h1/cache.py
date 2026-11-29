#!/usr/bin/env python3
"""GLON-WORLDS-W5.6-H1: bounded recent-message cache and history fallback.

Seeds messages.ndjson directly (bypassing the demo's 16 KiB store cap) to
measure startup and request cost against a large authoritative store.  The
cache is observable through latency and through id/ordering correctness; a
full scan and a cache hit must return the same pages.
"""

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
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
GLON = ROOT / "glon"
CERT = ROOT / "tests" / "https-g1" / ".cert" / "server.pem"
APP = ROOT / "examples" / "glon-worlds-g3b" / "server.glon"
HTML = ROOT / "examples" / "glon-worlds-g3b" / "web" / "index.html"
LIBS = [str(ROOT / "modules" / "web.glon"), str(ROOT / "modules" / "json.glon")]
HOST, PORT = "127.0.0.1", 8576
CTX = ssl._create_unverified_context()

failures = []


def fail(msg):
    failures.append(msg)
    print("FAIL:", msg)


def ok(msg):
    print("PASS:", msg)


def message(i, text=None):
    return json.dumps({
        "id": i, "author": "seed", "text": text or ("message %d" % i),
        "created_at": "2026-11-29T00:00:00Z", "group": "general",
        "user_id": 1, "legacy": True, "preview": None, "reply": None,
        "preview_pending": False, "youtube": None, "image": None,
        "html": "<p>%s</p>" % (text or ("message %d" % i)),
    }, separators=(",", ":"))


def seed(io_root, n, tail=None):
    with open(io_root / "messages.ndjson", "w") as f:
        for i in range(1, n + 1):
            f.write(message(i) + "\n")
        if tail is not None:
            f.write(tail)


def request(method, path, body=None, headers=None, timeout=90):
    c = http.client.HTTPSConnection(HOST, PORT, context=CTX, timeout=timeout)
    try:
        c.request(method, path, body=body, headers=dict(headers or {}))
        r = c.getresponse()
        return r.status, dict(r.getheaders()), r.read()
    finally:
        c.close()


def wait_ready(timeout):
    """The listener is bound only after gw/start; any HTTP answer proves the
    owner loop is serving (an anonymous session gets 200, not 401)."""
    end = time.time() + timeout
    while time.time() < end:
        try:
            st, _, _ = request("GET", "/api/auth/session", timeout=2)
            if st in (200, 401):
                return True
        except OSError:
            pass
        time.sleep(0.05)
    return False


class Server:
    def __init__(self, io_root, log_path, app_path, timeout=300):
        self.out = open(log_path, "a+")
        self.started = time.time()
        self.proc = subprocess.Popen(
            [str(GLON), "--http-tasks", "--http-threads", "6",
             "--http-bind", HOST, "--http-cert", str(CERT),
             "--io-root", str(io_root), "--allow-file-read",
             "--allow-file-write", "--http-timeout-ms", "30000",
             "--http-max-body", "4096"] + LIBS + [str(app_path)],
            cwd=str(ROOT), stdout=self.out, stderr=subprocess.STDOUT, text=True,
            start_new_session=True)
        self.ready_ms = None
        if not wait_ready(timeout):
            trace = pathlib.Path(self.out.name).read_text()
            self.stop()
            fail("server did not become ready: " + trace[-400:])
            return
        self.ready_ms = round((time.time() - self.started) * 1000)

    def rss_kb(self):
        try:
            for line in pathlib.Path("/proc/%d/status" % self.proc.pid).read_text().splitlines():
                if line.startswith("VmHWM:"):
                    return int(line.split()[1])
        except OSError:
            pass
        return None

    def stop(self):
        if self.proc.poll() is None:
            try:
                os.killpg(self.proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pass
        self.out.close()


def account(name):
    st, _, body = request(
        "POST", "/api/auth/register",
        json.dumps({"username": name, "password": "password123",
                    "display_name": name.title()}),
        {"Content-Type": "application/json"})
    if st not in (201, 409):
        fail("registration failed: %s %r" % (st, body[:160]))
        return None
    st, h, body = request(
        "POST", "/api/auth/login",
        json.dumps({"username": name, "password": "password123"}),
        {"Content-Type": "application/json"})
    if st != 200:
        fail("login failed: %s %r" % (st, body[:160]))
        return None
    return h.get("Set-Cookie", "").split(";", 1)[0], json.loads(body)["csrf"]


def send(cookie, csrf, text="", **extra):
    payload = {"text": text, "group": "general", "csrf": csrf}
    payload.update(extra)
    st, _, body = request(
        "POST", "/api/messages", json.dumps(payload),
        {"Content-Type": "application/json", "X-CSRF-Token": csrf,
         "Cookie": cookie})
    try:
        return st, json.loads(body)
    except ValueError:
        return st, None


def history(cookie, query):
    st, _, body = request("GET", "/api/messages?" + query,
                          headers={"Cookie": cookie})
    try:
        return st, json.loads(body)
    except ValueError:
        return st, None


def ids(data):
    return [m["id"] for m in (data or {}).get("messages", [])]


def expect(label, cond, detail=""):
    if cond:
        ok(label)
    else:
        fail(label + (" " + detail if detail else ""))


def new_root(prefix):
    td = pathlib.Path(tempfile.mkdtemp(prefix=prefix))
    io_root = td / "io"
    (io_root / "web").mkdir(parents=True)
    shutil.copyfile(HTML, io_root / "web" / "index.html")
    app = APP.read_text().replace("gw/port: 8443", "gw/port: %d" % PORT)
    app_path = td / "server.glon"
    app_path.write_text(app)
    return td, io_root, app_path


def functional_case():
    print("\n-- functional: cache, new messages, replies, groups, auth, tail --")
    td, io_root, app_path = new_root("h1-func-")
    seed(io_root, 20, '{"id":21,"text":"trunc')
    srv = Server(io_root, td / "server.log", app_path)
    if srv.ready_ms is None:
        return
    try:
        creds = account("alice")
        if not creds:
            return
        cookie, csrf = creds

        st, d = history(cookie, "latest=9")
        expect("latest=9 uses the cache and returns the newest 9",
               st == 200 and ids(d) == list(range(12, 21)), repr((st, ids(d))))
        expect("latest=9 reports older history",
               st == 200 and d is not None and d.get("has_older") is True)

        st, d = history(cookie, "after=11&limit=9")
        expect("recent after poll is cached and ordered",
               st == 200 and d is not None and ids(d) == list(range(12, 21)) and
               d.get("has_more") is False,
               repr((st, ids(d), (d or {}).get("has_more"))))

        st, d = history(cookie, "after=10&limit=9")
        expect("ten new messages correctly fall back to the store scan",
               st == 200 and d is not None and ids(d) == list(range(11, 20)) and
               d.get("has_more") is True,
               repr((st, ids(d), (d or {}).get("has_more"))))

        st, m = send(cookie, csrf, "after the truncated tail")
        expect("a write after a truncated final record is accepted", st == 201, repr((st, m)))
        new_id = m["id"] if m else None
        expect("the truncated record is not counted as a message", new_id == 21, repr(new_id))

        store = (io_root / "messages.ndjson").read_text().splitlines()
        expect("the truncated record stays on its own line",
               len(store) == 22 and store[20].startswith('{"id":21') and
               json.loads(store[21])["id"] == 21, repr(store[20:]))

        st, d = history(cookie, "latest=9")
        expect("a new message is added to the cache immediately",
               st == 200 and ids(d) == list(range(13, 22)), repr((st, ids(d))))

        st, r = send(cookie, csrf, "a reply", reply_to=20)
        reply_id = r["id"] if r else None
        expect("reply accepted and snapshot recorded",
               st == 201 and r and r["reply"] and r["reply"]["id"] == 20, repr((st, r)))

        st, d = history(cookie, "latest=9")
        got = (d or {}).get("messages", [])
        expect("the reply is served from the cache with its snapshot",
               st == 200 and d is not None and got and got[-1]["id"] == reply_id and
               got[-1]["reply"]["id"] == 20, repr((st, ids(d))))

        st, d = history(cookie, "after=%d&limit=9" % new_id)
        expect("polling after the new message is cached",
               st == 200 and ids(d) == [reply_id], repr((st, ids(d))))

        st, d = history(cookie, "group=other")
        expect("a non-store group still returns an empty page",
               st == 200 and ids(d) == [], repr((st, d)))

        st, _, _ = request("GET", "/api/messages?latest=9")
        expect("history still requires authentication", st == 401, repr(st))
    finally:
        srv.stop()

    # Restart: the cache is rebuilt from the repaired store; the malformed
    # record is skipped and the good records after it remain visible.
    srv = Server(io_root, td / "server.log", app_path)
    if srv.ready_ms is None:
        return
    try:
        creds = account("alice")
        if not creds:
            return
        cookie, _ = creds
        st, d = history(cookie, "latest=9")
        expect("restart skips the malformed record and keeps the new ones",
               st == 200 and ids(d) == list(range(14, 23)),
               repr((st, ids(d))))
        st, d = history(cookie, "after=%d&limit=9" % reply_id)
        expect("polls past the newest cached id return an empty page",
               st == 200 and ids(d) == [], repr((st, ids(d))))
    finally:
        srv.stop()
        shutil.rmtree(td, ignore_errors=True)


def garbage_tail_case():
    print("\n-- functional: non-message garbage tail --")
    td, io_root, app_path = new_root("h1-garbage-")
    seed(io_root, 5, "garbage")
    srv = Server(io_root, td / "server.log", app_path)
    if srv.ready_ms is None:
        return
    try:
        creds = account("bob")
        if not creds:
            return
        cookie, csrf = creds
        st, d = history(cookie, "latest=9")
        expect("startup tolerates a garbage final record",
               st == 200 and ids(d) == [1, 2, 3, 4, 5], repr((st, ids(d))))
        st, m = send(cookie, csrf, "after garbage")
        expect("a write after garbage gets the next id", st == 201 and m["id"] == 6,
               repr((st, m)))
        st, d = history(cookie, "latest=9")
        expect("the new message is served after the garbage record",
               st == 200 and ids(d) == [1, 2, 3, 4, 5, 6], repr((st, ids(d))))
    finally:
        srv.stop()
        shutil.rmtree(td, ignore_errors=True)


def bench_case(n, fallback):
    td, io_root, app_path = new_root("h1-bench-")
    seed(io_root, n)
    srv = Server(io_root, td / "server.log", app_path, timeout=300)
    if srv.ready_ms is None:
        return None
    result = {"n": n, "bytes": (io_root / "messages.ndjson").stat().st_size,
              "listen_ms": srv.ready_ms}
    try:
        creds = account("bench%d" % n)
        if not creds:
            return None
        cookie, _ = creds

        def timed(path, reps=3):
            times = []
            last = None
            for _ in range(reps):
                t = time.time()
                st, d = history(cookie, path)
                times.append(round((time.time() - t) * 1000))
                last = (st, d)
            return times, last

        t, (st, d) = timed("latest=9")
        result["latest_ms"] = t
        expect("n=%d latest=9 returns the newest 9 from the cache" % n,
               st == 200 and ids(d) == list(range(n - 8, n + 1)), repr(ids(d)))
        t, (st, d) = timed("after=%d&limit=9" % (n - 9))
        result["poll_ms"] = t
        expect("n=%d recent after poll is cached and correct" % n,
               st == 200 and ids(d) == list(range(n - 8, n + 1)), repr(ids(d)))
        if fallback:
            t, (st, d) = timed("after=%d&limit=9" % (n - 100), reps=1)
            result["fallback_ms"] = t
            expect("n=%d older history falls back to the store and is correct" % n,
                   st == 200 and ids(d) == list(range(n - 99, n - 90)), repr(ids(d)))
        result["rss_kb"] = srv.rss_kb()
        return result
    finally:
        srv.stop()
        shutil.rmtree(td, ignore_errors=True)


def main():
    if not all(p.exists() for p in (GLON, CERT, APP, HTML)):
        print("FAIL: missing binary, certificate, app or browser asset")
        return 1
    subprocess.run([str(ROOT / "tests" / "https-g1" / "make-cert.sh")],
                   check=True, stdout=subprocess.DEVNULL)

    functional_case()
    garbage_tail_case()

    print("\n-- scale: 200 / 500 / 2000 / 10000 seeded messages --")
    rows = []
    for n, fallback in ((200, True), (500, True), (2000, True), (10000, False)):
        print("running n=%d ..." % n, flush=True)
        row = bench_case(n, fallback)
        if row:
            rows.append(row)
            print(json.dumps(row), flush=True)

    print("\n| messages | store | startup | latest=9 | recent poll | old page | RSS |")
    print("|---|---|---|---|---|---|---|")
    for r in rows:
        print("| %d | %.1f KiB | %d ms | %d ms | %d ms | %s | %s KiB |" % (
            r["n"], r["bytes"] / 1024, r["listen_ms"],
            max(r["latest_ms"]), max(r["poll_ms"]),
            ("%d ms" % r["fallback_ms"][0]) if "fallback_ms" in r else "not measured",
            r.get("rss_kb") or "?"))

    if failures:
        print("\nW5.6-H1 FAIL (%d)" % len(failures))
        for f in failures:
            print("  -", f)
        return 1
    print("\nW5.6-H1 PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
