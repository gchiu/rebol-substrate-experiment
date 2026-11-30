#!/usr/bin/env python3
"""W5.7 Phase D diagnostic: measure the NDJSON scan limit.

Generates a store of N messages, starts the Phase C/D application on a local
port, and reports startup, login, first GET and repeated GET latency.

This script intentionally does not modify the application; it records the
observed limitation.  Use a migrated users.db (Phase A) and a port that is free.

  scripts/w5.7d-probe.py --db /path/users.db --count 100 --port 8510
"""

import argparse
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
import statistics

ROOT = pathlib.Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True)
    ap.add_argument("--count", type=int, default=10)
    ap.add_argument("--port", type=int, default=8510)
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--timeout", type=float, default=5.0)
    args = ap.parse_args()

    host = "127.0.0.1"
    ctx = ssl._create_unverified_context()
    td = pathlib.Path(tempfile.mkdtemp(prefix="w57d-probe-"))
    io = td / "io"
    (io / "web").mkdir(parents=True)
    shutil.copyfile(args.db, io / "users.db")
    shutil.copyfile(ROOT / "examples/glon-worlds-g3b/web/index.html", io / "web/index.html")
    shutil.copyfile(ROOT / "examples/glon-worlds-g3b/web/app.css", io / "web/app.css")
    lines = []
    for i in range(1, args.count + 1):
        group = "general" if i % 2 else "team"
        lines.append(json.dumps({
            "id": i, "group": group, "author": "alice",
            "text": f"{group} message {i}",
            "created_at": "2026-11-30T00:00:00Z", "user_id": 1,
            "legacy": True, "preview": None, "reply": None,
            "preview_pending": False, "youtube": None, "image": None, "html": ""}))
    (io / "messages.ndjson").write_text("\n".join(lines) + "\n")
    app = td / "server.glon"
    app.write_text((ROOT / "examples/glon-worlds-g3b/server.glon").read_text()
                   .replace("gw/port: 8443", f"gw/port: {args.port}"))
    log = open(td / "log", "w+")
    proc = subprocess.Popen(
        [str(ROOT / "glon"), "--http-tasks", "--http-threads", "3",
         "--http-bind", host, "--http-cert", str(ROOT / "tests/https-g1/.cert/server.pem"),
         "--io-root", str(io), "--allow-file-read", "--allow-file-write",
         "--http-timeout-ms", "30000", "--http-max-body", "4096",
         str(ROOT / "modules/web.glon"), str(ROOT / "modules/json.glon"), str(app)],
        cwd=str(ROOT), stdout=log, stderr=subprocess.STDOUT, text=True,
        start_new_session=True)
    started = time.perf_counter()
    up = False
    for _ in range(100):
        try:
            socket.create_connection((host, args.port), timeout=0.2).close()
            up = True
            break
        except OSError:
            time.sleep(0.05)
    startup_ms = (time.perf_counter() - started) * 1000

    def request(method, path, body=None, headers=None, timeout=None):
        c = http.client.HTTPSConnection(host, args.port, context=ctx,
                                        timeout=timeout or args.timeout)
        try:
            c.request(method, path, body, headers or {})
            r = c.getresponse()
            return r.status, r.read()
        finally:
            c.close()

    result = {"count": args.count, "startup_ms": round(startup_ms, 1), "listening": up}
    try:
        if not up:
            result["error"] = "no listener before 5s startup wait"
        else:
            st, body = request("POST", "/api/auth/login",
                               json.dumps({"username": "alice", "password": "password123"}),
                               {"Content-Type": "application/json"})
            result["login"] = st
            if st == 200:
                c = http.client.HTTPSConnection(host, args.port, context=ctx, timeout=10)
                c.request("POST", "/api/auth/login",
                          json.dumps({"username": "alice", "password": "password123"}),
                          {"Content-Type": "application/json"})
                r = c.getresponse(); r.read(); ck = r.getheader("Set-Cookie") or ""
                c.close()
                tok = [x.strip()[len("gw_session="):] for x in ck.split(";")
                       if x.strip().startswith("gw_session=")][0]
                times = []
                st = 200
                for _ in range(args.repeat):
                    t = time.perf_counter()
                    try:
                        st, body = request("GET", "/api/messages?group=general&latest=9",
                                           headers={"Cookie": "gw_session=" + tok})
                    except Exception as exc:
                        result["get_error"] = type(exc).__name__
                        st = 0
                        break
                    times.append((time.perf_counter() - t) * 1000)
                    if st != 200:
                        result["get"] = st
                        break
                if times and st == 200:
                    result["get"] = 200
                    result["latency_ms"] = {
                        "first": round(times[0], 1),
                        "median": round(statistics.median(times), 1),
                        "last": round(times[-1], 1),
                        "max": round(max(times), 1),
                    }
    finally:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=5)
        except Exception:
            pass
        log.close()
        tail = (td / "log").read_text()[-200:]
        result["log_tail"] = tail
        shutil.rmtree(td, ignore_errors=True)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
