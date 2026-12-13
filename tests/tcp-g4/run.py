#!/usr/bin/env python3
"""GLON-TCP-03A T1 probes: callback ownership, unrelated connections, idle."""
import http.client
import os
import signal
import socket
import socketserver
import ssl
import subprocess
import sys
import tempfile
import threading
import time

HOST = "127.0.0.1"
PORT = 9451
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CERT = os.path.join(ROOT, "tests", "https-g1", ".cert", "server.pem")


class Echo(socketserver.BaseRequestHandler):
    def handle(self):
        try:
            self.request.settimeout(60)
            d = self.request.recv(4096)
            if d:
                self.request.sendall(d)
        except OSError:
            pass


class EchoServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def request(path, timeout=15):
    ctx = ssl._create_unverified_context()
    c = http.client.HTTPSConnection(HOST, PORT, context=ctx, timeout=timeout)
    c.request("GET", path)
    r = c.getresponse()
    body = r.read()
    c.close()
    return r.status, body


def wait_tls(timeout=15):
    ctx = ssl._create_unverified_context()
    end = time.time() + timeout
    while time.time() < end:
        try:
            s = socket.create_connection((HOST, PORT), timeout=0.3)
            s.settimeout(0.5)
            ss = ctx.wrap_socket(s, server_hostname="localhost")
            ss.close()
            return
        except OSError:
            time.sleep(0.05)
    raise SystemExit("HTTPS listener did not start")


def main():
    glon = os.path.join(ROOT, "glon")
    if not os.access(glon, os.X_OK):
        raise SystemExit("build ./glon with MODULES=file,http,tcp,loop first")
    subprocess.run(["sh", os.path.join(ROOT, "tests", "https-g1", "make-cert.sh")],
                   check=True)
    echo = EchoServer((HOST, 0), Echo)
    port = echo.server_address[1]
    threading.Thread(target=echo.serve_forever, daemon=True).start()
    work = tempfile.mkdtemp(prefix="tcp-g4-")
    app = os.path.join(work, "app.glon")
    with open(app, "w") as f:
        f.write(open(os.path.join(HERE, "app.glon")).read().replace("_PORT_", str(port)))
    argv = [glon, "--http-cert", CERT, "--http-bridge",
            "--allow-tcp", "--tcp-allow-host", HOST, "--tcp-allow-port", str(port),
            "--tcp-io-timeout", "60000", "--tcp-report", app]
    p = subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                         text=True)
    try:
        wait_tls()
        st, body = request("/ok")
        if (st, body) != (200, b"OK"):
            print("FAIL baseline /ok", st, body); return 1
        st, body = request("/hold-open")
        if (st, body) != (200, b"HELD"):
            print("FAIL hold-open", st, body); return 1
        for i in range(64):
            st, body = request("/fail")
            if st != 500:
                print("FAIL /fail", i, st, body); return 1
        st, body = request("/fail-read")
        if st != 500:
            print("FAIL read callback failure", st, body); return 1
        for i in range(64):
            st, body = request("/fail-timeout")
            if st != 500:
                print("FAIL set-timeout callback failure", i, st, body); return 1
        st, body = request("/ok")
        if (st, body) != (200, b"OK"):
            print("FAIL slots exhausted after callback failures", st, body); return 1
        st, body = request("/hold-read")
        if (st, body) != (200, b"held"):
            print("FAIL unrelated held connection lost", st, body); return 1

        st, body = request("/idle-open")
        if (st, body) != (200, b"IDLE"):
            print("FAIL idle-open", st, body); return 1
        time.sleep(0.8)
        st, body = request("/idle-use")
        if (st, body) != (200, b"IDLE-RECLAIMED"):
            print("FAIL idle connection not reclaimed", st, body); return 1
        print("PASS callback failures release slots; held connection survives")
        print("PASS idle connection reclaimed after --tcp-io-timeout")
        return 0
    finally:
        if p.poll() is None:
            p.send_signal(signal.SIGTERM)
        try:
            p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            p.kill(); p.wait()
        echo.shutdown(); echo.server_close()
        err = p.stderr.read()
        if "tcp:" in err:
            print(err.strip())


if __name__ == "__main__":
    sys.exit(main())
