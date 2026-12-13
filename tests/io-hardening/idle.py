#!/usr/bin/env python3
"""GLON-IO-HARDENING-01 (F1): a pooled TCP connection's idle reclamation is
separate from --tcp-io-timeout.

A connection held across HTTP requests (the database-pool shape) survives an
idle gap longer than the I/O timeout only when the application asks for a
longer 'idle and the operator ceiling --tcp-idle-timeout allows it; past its
idle limit it is reclaimed and later use is a stale handle.  Without either,
behaviour is the TCP-03A one (idle limited by the I/O timeout).

Usage: idle.py <glon>   (MODULES=http,tcp,loop or wider)   ~25 s, port 9443
"""
import http.client, os, socket, socketserver, ssl, subprocess, sys, tempfile, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CERT = os.path.join(ROOT, "tests", "https-g1", ".cert", "server.pem")
GLON = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "glon"))
FAILS = []


class Echo(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(60)
        try:
            while True:
                d = self.request.recv(64)
                if not d:
                    break
                self.request.sendall(d)
        except OSError:
            pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def req(path):
    ctx = ssl._create_unverified_context()
    try:
        c = http.client.HTTPSConnection("127.0.0.1", 9443, context=ctx, timeout=10)
        c.request("GET", path)
        r = c.getresponse()
        b = r.read().decode(errors="replace")
        c.close()
        return r.status, b
    except Exception as e:
        return "ERR", type(e).__name__


def case(name, port, work, idle, gap, expect, extra=(), start_ok=True):
    app = os.path.join(work, "idle_run.glon")
    with open(os.path.join(HERE, "idle_app.glon")) as f:
        src = f.read().replace("_PORT_", str(port)).replace("_IDLE_", str(idle))
    with open(app, "w") as f:
        f.write(src)
    argv = [GLON, "--http-cert", CERT, "--http-bridge", "--allow-tcp",
            "--tcp-allow-host", "127.0.0.1", "--tcp-allow-port", str(port),
            "--tcp-io-timeout", "1000", *extra, app]
    p = subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    up = False
    for _ in range(200):
        if p.poll() is not None:
            break
        try:
            socket.create_connection(("127.0.0.1", 9443), 0.2).close()
            up = True
            break
        except OSError:
            time.sleep(0.05)
    if not start_ok:
        p.kill() if p.poll() is None else None
        err = p.communicate(timeout=10)[1]
        ok = not up and p.returncode not in (0, None)
        print(("PASS " if ok else "FAIL ") + name + ("" if ok else " started=%s rc=%s" % (up, p.returncode)))
        if not ok:
            FAILS.append(name)
        return
    a = req("/hold")
    time.sleep(gap)
    b = req("/use")
    alive = p.poll() is None
    p.terminate()
    p.communicate(timeout=10)
    ok = a == (200, "held") and b == (200, expect) and alive
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " hold=%s use=%s alive=%s" % (a, b, alive)))
    if not ok:
        FAILS.append(name)


def main():
    subprocess.run(["sh", os.path.join(ROOT, "tests", "https-g1", "make-cert.sh")],
                   check=True, stdout=subprocess.DEVNULL)
    work = tempfile.mkdtemp(prefix="glon-idle-")
    srv = Server(("127.0.0.1", 0), Echo)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    # TCP-03A behaviour is unchanged without the new settings
    case("default: idle limited by --tcp-io-timeout (reclaimed after 2.5 s)", port, work, 0, 2.5, "stale")
    case("default: short gap survives", port, work, 0, 0.4, "used")
    # the application alone cannot extend idle past the operator ceiling
    case("'idle 5000 without --tcp-idle-timeout is capped (reclaimed)", port, work, 5000, 2.5, "stale")
    # operator ceiling plus application 'idle: pooled connection survives
    case("'idle 5000 with --tcp-idle-timeout 10000 survives 2.5 s", port, work, 5000, 2.5, "used",
         ("--tcp-idle-timeout", "10000"))
    case("'idle 2000 with ceiling 10000 is reclaimed after 3.5 s", port, work, 2000, 3.5, "stale",
         ("--tcp-idle-timeout", "10000"))
    # the ceiling caps a longer 'idle
    case("'idle 60000 capped by ceiling 2000 (reclaimed after 3.5 s)", port, work, 60000, 3.5, "stale",
         ("--tcp-idle-timeout", "2000"))
    # out of range values are refused
    case("--tcp-idle-timeout above 3600000 is refused", port, work, 0, 0, "", ("--tcp-idle-timeout", "3600001"),
         start_ok=False)
    srv.shutdown()
    print("tcp-idle: %s (%d failed)" % ("all checks passed" if not FAILS else "FAILED", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
