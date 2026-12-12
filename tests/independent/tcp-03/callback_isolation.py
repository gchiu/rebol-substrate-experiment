import concurrent.futures, http.client, os, socket, socketserver, ssl, subprocess, sys, threading, time
SRC, GLON, CERT, WORK = sys.argv[1:5]
class H(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(5)
        try:
            d = self.request.recv(64)
            if d: self.request.sendall(d)
        except OSError: pass
class S(socketserver.ThreadingTCPServer):
    allow_reuse_address = True; daemon_threads = True
srv = S(("127.0.0.1", 0), H); port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
app = os.path.join(WORK, "iso_run.glon"); open(app, "w").write(open(SRC).read().replace("_PORT_", str(port)))
p = subprocess.Popen([GLON, "--http-cert", CERT, "--http-bridge", "--allow-tcp", "--tcp-allow-host", "127.0.0.1", "--tcp-allow-port", str(port), "--tcp-report", app], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
ctx = ssl._create_unverified_context()
def req(path):
    try:
        c = http.client.HTTPSConnection("127.0.0.1", 9443, context=ctx, timeout=10); c.request("GET", path); r = c.getresponse(); b = r.read(); c.close(); return (r.status, b.decode(errors="replace"))
    except Exception as e: return ("ERR", type(e).__name__)
for _ in range(200):
    try: socket.create_connection(("127.0.0.1", 9443), 0.2).close(); break
    except OSError: time.sleep(0.05)
print("stale:", req("/stale"))
with concurrent.futures.ThreadPoolExecutor(16) as ex:
    paths = ["/boom" if i % 4 == 0 else "/echo" for i in range(200)]
    res = list(ex.map(req, paths))
from collections import Counter
print("boom:", Counter(str(r) for pth, r in zip(paths, res) if pth == "/boom"))
print("echo:", Counter(str(r) for pth, r in zip(paths, res) if pth == "/echo"))
print("after:", req("/echo"), "alive:", p.poll() is None)
p.terminate(); err = p.communicate(timeout=10)[1]
lines = err.splitlines(); print("stderr lines:", len(lines)); print("\n".join(l for l in lines if "contained" not in l)[-800:]); print("contained msgs:", sum("contained" in l for l in lines))
