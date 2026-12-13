"""Usage: file_callback.py <app.glon> <glon with file,http[,tcp]> <server.pem> <workdir> [extra glon args]
Does a raising file/read callback stop the HTTPS server?"""
import http.client, os, socket, ssl, subprocess, sys, time
SRC, GLON, CERT, WORK = sys.argv[1:5]; EXTRA = sys.argv[5:]
open(os.path.join(WORK, "f.txt"), "w").write("hello")
p = subprocess.Popen([GLON, "--http-cert", CERT, "--http-bridge", "--allow-file-read", "--io-root", WORK] + EXTRA + [SRC], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
ctx = ssl._create_unverified_context()
def req(path):
    try:
        c = http.client.HTTPSConnection("127.0.0.1", 9443, context=ctx, timeout=10); c.request("GET", path); r = c.getresponse(); b = r.read(); c.close(); return (r.status, b.decode(errors="replace"))
    except Exception as e: return ("ERR", type(e).__name__)
for _ in range(200):
    try: socket.create_connection(("127.0.0.1", 9443), 0.2).close(); break
    except OSError: time.sleep(0.05)
print("ok before:", req("/ok")); print("boom:", req("/boom")); time.sleep(0.5)
print("ok after:", req("/ok"), "server alive:", p.poll() is None)
if p.poll() is None: p.terminate()
err = p.communicate(timeout=10)[1]; print("rc:", p.returncode); print("\n".join(l for l in err.splitlines() if "dump" not in l)[-400:])
