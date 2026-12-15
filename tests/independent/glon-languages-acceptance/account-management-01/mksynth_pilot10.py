#!/usr/bin/env python3
"""Build a synthetic pilot-10 accounts database with the pilot-10 app (no real data).

usage: mksynth_pilot10.py TREE OUT_IO_DIR   (TREE/p10/app.glon is the pilot-10 app, listening on 9455)

Five active and three quarantined disposable accounts, three lessons each, one
session each. Used instead of a copy of the live database for migration tests."""
import sys, pathlib, subprocess, time, json, ssl, socket, http.client, urllib.parse, os, signal, sqlite3
W = pathlib.Path(sys.argv[1]); out = pathlib.Path(sys.argv[2])
GLON = "/var/tmp/glon-srs9-runtime/glon-o2"; WEBGLON = "/var/tmp/glon-srs9-runtime/web.glon"
io = out; io.mkdir(parents=True, exist_ok=True)
def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p
port = free_port()
src = (W / "p10/app.glon").read_text()
assert src.count("http/listen 9455") == 1
app = io.parent / ("p10-app-%d.glon" % port); app.write_text(src.replace("http/listen 9455", "http/listen %d" % port))
log = open(io.parent / "synth-server.log", "a")
p = subprocess.Popen([GLON, "--http-bridge", "--host-bridge", "native", "--http-cert", str(W / "tests/https-g1/.cert/server.pem"),
    "--http-bind", "127.0.0.1", "--http-max-body", "12288", "--http-threads", "8", "--http-max-requests", "100000",
    "--http-root", str(W / "integrations/glon-languages"), "--io-root", str(io), "--allow-file-read", "--allow-file-write", WEBGLON, str(app)],
    cwd=str(io), stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
ctx = ssl._create_unverified_context()
def req(m, path, body=None, h=None):
    for _ in range(200):
        try:
            c = http.client.HTTPSConnection("127.0.0.1", port, context=ctx, timeout=30)
            c.request(m, path, body=body, headers=h or {}); r = c.getresponse(); d = r.read()
            ck = [v.split(";")[0] for k, v in r.getheaders() if k.lower() == "set-cookie"]
            return r.status, d, ck
        except OSError:
            time.sleep(0.1)
    raise SystemExit("no server")
T = {"X-Glon-Teacher": "1", "Origin": "https://127.0.0.1:%d" % port, "Sec-Fetch-Site": "same-origin"}
try:
    users = [("synthreal%d" % i, "Synth Real %d" % i, "synthpass%d" % i) for i in range(1, 6)]
    users += [("synthold%d" % i, "Synth Old %d" % i, "oldpass%d" % i) for i in range(1, 4)]
    for u, dn, pw in users:
        s, d, _ = req("POST", "/api/teacher/hash", urllib.parse.urlencode({"password": pw}),
                      dict(T, **{"Content-Type": "application/x-www-form-urlencoded"}))
        j = json.loads(d); assert s == 200, (s, d)
        s, d, _ = req("POST", "/api/teacher/students?" + urllib.parse.urlencode({"username": u, "display_name": dn}),
                      urllib.parse.urlencode({"salt": j["salt"], "hash": j["hash"]}),
                      dict(T, **{"Content-Type": "application/x-www-form-urlencoded"}))
        assert s in (200, 201), (u, s, d)
        s, d, ck = req("POST", "/api/login", urllib.parse.urlencode({"username": u, "password": pw}),
                       {"Content-Type": "application/x-www-form-urlencoded", "Origin": "https://127.0.0.1:%d" % port})
        assert s == 200, (u, s, d)
        csrf = json.loads(d)["csrf"]
        for k in range(3):
            lk = "synth-day-%d" % k
            body = json.dumps({"items": {lk + ":c1": {"reading": {"interval": 1 + k, "ease100": 250, "reps": 1, "due": 1000 + k, "lapses": 0}}},
                               "history": [{"id": "%s-h%d" % (u, k), "ts": 1700000000 + k, "itemKey": lk + ":c1", "modality": "reading", "rating": 3}]})
            q = urllib.parse.urlencode({"lesson": "synth-day-%d" % k, "started": 1, "completed": 1, "slide": 5 + k, "version": 0})
            s, d, _ = req("PUT", "/api/lesson?" + q, body, {"Cookie": ck[0], "X-CSRF-Token": csrf, "Content-Type": "application/json",
                                                       "Origin": "https://127.0.0.1:%d" % port})
            assert s == 200, (u, s, d)
    for u, _, _ in users[5:]:
        s, d, _ = req("POST", "/api/teacher/manage?" + urllib.parse.urlencode({"username": u, "action": "disable"}), "", T)
        assert s == 200, (u, s, d)
finally:
    os.killpg(p.pid, signal.SIGTERM); p.wait(10)
c = sqlite3.connect(str(io / "accounts.db"))
print("tables", sorted(r[0] for r in c.execute("select name from sqlite_master where type='table'")))
print("students", c.execute("select status,count(*) from students group by status").fetchall())
print("lessons", c.execute("select count(*) from student_lessons").fetchone(), "sessions", c.execute("select count(*) from sessions").fetchone())
