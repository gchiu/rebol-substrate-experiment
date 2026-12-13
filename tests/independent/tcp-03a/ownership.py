"""Usage: ownership.py <app.glon> <glon MODULES=http,tcp,loop> <server.pem> <workdir>
Holds a connection across HTTP requests and checks what idle reclamation does."""
import http.client, os, socket, socketserver, ssl, subprocess, sys, threading, time
SRC, GLON, CERT, WORK = sys.argv[1:5]
class H(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(30)
        try:
            while True:
                d = self.request.recv(64)
                if not d: break
                self.request.sendall(d)
        except OSError: pass
class S(socketserver.ThreadingTCPServer):
    allow_reuse_address = True; daemon_threads = True
srv = S(("127.0.0.1", 0), H); port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
ctx = ssl._create_unverified_context()
def req(path):
    try:
        c = http.client.HTTPSConnection("127.0.0.1", 9443, context=ctx, timeout=10); c.request("GET", path); r = c.getresponse(); b = r.read(); c.close(); return (r.status, b.decode(errors="replace"))
    except Exception as e: return ("ERR", type(e).__name__)
def case(name, io_timeout, conn_timeout, idle):
    app = os.path.join(WORK, "own_run.glon")
    open(app, "w").write(open(SRC).read().replace("_PORT_", str(port)).replace("_TIMEOUT_", str(conn_timeout)))
    p = subprocess.Popen([GLON, "--http-cert", CERT, "--http-bridge", "--allow-tcp", "--tcp-allow-host", "127.0.0.1", "--tcp-allow-port", str(port), "--tcp-io-timeout", str(io_timeout), app], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    for _ in range(200):
        try: socket.create_connection(("127.0.0.1", 9443), 0.2).close(); break
        except OSError: time.sleep(0.05)
    a = req("/hold"); time.sleep(idle); b = req("/use"); alive = p.poll() is None
    p.terminate(); p.communicate(timeout=10)
    print(f"{name}: io-timeout={io_timeout} conn-timeout={conn_timeout} idle={idle}s hold={a} use={b} alive={alive}")
case("short idle survives", 2000, 2000, 0.5)
case("idle past timeout reclaimed", 1000, 1000, 2.5)
case("conn asks longer than io-timeout", 1000, 10000, 2.5)
