"""P1 (oversized history row) against the accounts app running locally on a given runtime, without Caddy.
The teacher header is added only on /api/teacher requests, as the staging Caddy teacher route does.

P1 against the SRS8 app on a given runtime (local, no Caddy).
usage: p1app.py RUNTIME_DIR BINARY APP_DIR WORK ROUNDS
Starts the app, creates two students (teacher header as Caddy's teacher route sets it),
grows student A's history row by 40 events per PUT, syncs after each, and has student B
save and sync between rounds.  Reports server liveness, A's sync status, B's failures."""
import os, subprocess, sys, time, json, uuid, signal
rt, binary, app, work, rounds = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5])
os.environ.update(GLA_HOST="127.0.0.1", GLA_PORT="9455", GLA_SITE_USER="x", GLA_SITE_PASS="x", GLA_TEACHER_USER="t", GLA_TEACHER_PASS="t")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import gl
_req = gl.req
def req(method, path, body=None, headers=None, auth=gl.STUDENT, timeout=60):
    h = dict(headers or {})
    if path.startswith("/api/teacher"): h["X-Glon-Teacher"] = "1"
    return _req(method, path, body, h, auth, timeout)
gl.req = req
priv = os.path.join(work, "private"); webroot = os.path.join(work, "web"); os.makedirs(priv); os.makedirs(webroot)
log = open(os.path.join(work, "server.log"), "w")
p = subprocess.Popen([os.path.join(rt, binary), "--http-bridge", "--host-bridge", "native", "--http-cert", os.path.join(rt, "tests/https-g1/.cert/server.pem"),
    "--http-bind", "127.0.0.1", "--http-max-body", "12288", "--http-root", webroot, "--io-root", priv, "--allow-file-read", "--allow-file-write",
    os.path.join(rt, "modules/web.glon"), os.path.join(app, "app9457.glon")], cwd=rt, stdout=log, stderr=subprocess.STDOUT)
for _ in range(100):
    time.sleep(0.2)
    if gl.req("GET", "/api/session")[0] > 0: break
acc = gl.new_accounts(work, ["a", "b"], "p1")
A = gl.Student("p1a", acc["p1a"]); A.login(); B = gl.Student("p1b", acc["p1b"]); B.login()
ROW = "__srs_h_0123456789abcdef_0"; KEY = gl.COURSE + ":lex:w:你"; ver = 0; bfail = 0; bok = 0
for r in range(rounds):
    hist = [{"id": "ev-" + str(uuid.uuid4()), "ts": 20797, "itemKey": KEY, "modality": "reading", "rating": 2, "interval": 1, "due": 20798} for _ in range(40)]
    st, b, _, _ = A.put(ROW, {"items": {}, "history": hist}, version=ver, started=0)
    if st == 200: ver = gl.js(b)["version"]
    sa, rows = A.sync(); mine = [x for x in rows if x["lesson"] == ROW] if sa == 200 else []
    size = len(json.dumps(mine[0]["state"], ensure_ascii=False, separators=(",", ":")).encode()) if mine else None
    sbs, _ = B.sync()
    bok += sbs == 200; bfail += sbs != 200
    alive = p.poll() is None
    print(f"round {r}: A put {st} sync {sa} stored {size}; B sync {sbs}; server {'alive' if alive else 'EXITED %s' % p.returncode}", flush=True)
    if not alive: break
# after: A again (history), A fresh restore, B, and repeated A syncs
if p.poll() is None:
    codes = [A.sync()[0] for _ in range(50)]
    print("50 more A history syncs:", {c: codes.count(c) for c in set(codes)}, "server", "alive" if p.poll() is None else "EXITED")
    st, b, _, _ = gl.req("GET", f"/api/sync?after=&course={gl.COURSE}&history=0", None, A.H()); print("A fresh restore (history=0):", st)
    print("B sync after:", B.sync()[0], "| B login again:", gl.Student("p1b", acc["p1b"]).login()[0])
    st, rows = B.sync()
print("server", "alive" if p.poll() is None else "EXITED %s" % p.returncode)
p.send_signal(signal.SIGTERM); p.wait(10)
log.close(); print("server.log:", open(os.path.join(work, "server.log")).read().replace("\n", " | ")[-600:])
