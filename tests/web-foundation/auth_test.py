#!/usr/bin/env python3
"""GLON-WEB-FOUNDATION-01 WF-4: session/, csrf/, account/, rate/, web-auth/.

Runs tests/web-foundation/auth_app.glon over real HTTPS with --http-bridge,
--host-bridge native and --http-trusted-proxy 127.0.0.1 (so X-Forwarded-For
stands for distinct client addresses).

  0 auth_unit.glon without HTTP (source and native bridges): five sec
    operations started at once with auth/sec-max 2 (two wait and finish in
    order, two are refused 'auth 'busy at once); 40 nested rounds of every
    library call
  1 login: cookie attributes (HttpOnly, Secure, SameSite=Lax, Path, Max-Age),
    64-hex token, 32-hex CSRF token; the token is stored only hashed
  2 CSRF on every state-changing method (POST, PUT, DELETE): missing, wrong,
    malformed, another session's token and a header-less (non-browser) client
    are refused; GET needs none; a forged Origin is refused by the host gate
    before the app; nothing is written by a refused request
  3 rotation: logging in with a session cookie revokes that session
  4 logout needs CSRF, revokes the session and clears the cookie
  5 expiry: a session dies at its TTL
  6 password change ends every session of the user; old password refused
  7 disable ends every session; login refused; re-enabling does not revive
    old sessions; revoke-all
  8 the per-user session cap
  9 input validation: usernames, duplicates without regard to case, short and
    over-long passwords, odd usernames at login
 10 dummy hashing: unknown and disabled users cost the same as a wrong
    password (median times within a factor of 1.5)
 11 rate limits: one student of a 30-student classroom (one address) locked
    alone; the other 29 unaffected; the lock holds from every address; a
    client spraying 50 usernames is limited, other clients are not
 12 concurrency: 32 simultaneous logins all succeed (the host completes each
    request's sec and SQLite chain before dispatching the next, so requests
    do not contend for sec); 32 clients x 20 CSRF-protected writes, all
    stored under their own users
 13 bounded account listing
 14 statements: none left open at exit; clean stop
 15 (--glon-gc, a build with the file module) auth_unit.glon with
    --gc-report: collections run during the checks, no statement left open
 16 (--glon-gc and --glon-plain) no overhead for programs that do not use
    web-auth: equal heap high-water mark with and without the option

usage: auth_test.py --glon ./glon [--glon-gc G] [--glon-plain P]
"""
import argparse, hashlib, http.client, os, re, socket, sqlite3, ssl, statistics, subprocess, sys, tempfile, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CERT = os.path.join(ROOT, "tests", "https-g1", ".cert", "server.pem")
PORT = 8443
ORIGIN = f"https://127.0.0.1:{PORT}"
CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE
passed = failed = 0
def check(c, m):
    global passed, failed
    if c: passed += 1; print("  ok: " + m)
    else: failed += 1; print("  FAIL: " + m)

def port_free():
    s = socket.socket()
    try: s.connect(("127.0.0.1", PORT)); return False
    except OSError: return True
    finally: s.close()

class R:
    def __init__(self, status, body, headers):
        self.status, self.body, self.headers = status, body, headers
    def header(self, k):
        return [v for (n, v) in self.headers if n.lower() == k.lower()]

def req(method, path, body=None, token=None, csrf=None, xff=None, headers=None):
    h = dict(headers or {})
    if token: h["Cookie"] = f"glon_session={token}"
    if csrf is not None: h["X-CSRF-Token"] = csrf
    if xff: h["X-Forwarded-For"] = xff
    data = body.encode() if isinstance(body, str) else body
    if data is None and method in ("POST", "PUT", "DELETE"): data = b""
    c = http.client.HTTPSConnection("127.0.0.1", PORT, context=CTX, timeout=120)
    try:
        c.request(method, path, body=data, headers=h)
        r = c.getresponse(); return R(r.status, r.read().decode(errors="replace"), r.getheaders())
    finally: c.close()

def login(user, pw, token=None, xff=None):
    r = req("POST", "/api/login", f"{user}\n{pw}", token=token, xff=xff)
    if r.status != 200: return r, None, None
    m = re.match(r"glon_session=([0-9a-f]+);", (r.header("Set-Cookie") or [""])[0])
    return r, (m.group(1) if m else None), r.body

def create(user, pw, display=None):
    return req("POST", "/test/create", f"{user}\n{display or user}\n{pw}")

def setv(k, v): return req("POST", f"/test/set?{k}={v}").status == 200
def me(token): return req("GET", "/api/me", token=token)
def notes(): return int(req("GET", "/api/notes").body)

PROCS = []
def start(glon, td, extra=()):
    for _ in range(100):
        if port_free(): break
        time.sleep(0.1)
    p = subprocess.Popen([glon, "--http-bridge", "--host-bridge", "native", "--http-cert", CERT, "--sqlite-report",
                          "--http-trusted-proxy", "127.0.0.1", *extra,
                          "--io-root", td, "--allow-file-read", "--allow-file-write",
                          os.path.join(HERE, "auth_app.glon")], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    PROCS.append(p)
    for _ in range(300):
        if not port_free() or p.poll() is not None: break
        time.sleep(0.05)
    return p

def stop(p):
    req("GET", "/stop")
    try: out, err = p.communicate(timeout=60)
    except subprocess.TimeoutExpired: p.kill(); out, err = p.communicate()
    return p.returncode, out, err

PW = "correct horse"

def main_suite(glon):
    with tempfile.TemporaryDirectory() as td:
        p = start(glon, td, ["--http-max-body", "8192"])
        setv("scrypt-n", 1024)

        print("== 1 login and cookie")
        check(create("alice", PW, "Alice").status == 200, "create alice")
        r, tok, cs = login("alice", PW)
        ck = (r.header("Set-Cookie") or [""])[0]
        check(r.status == 200 and tok and re.fullmatch(r"[0-9a-f]{64}", tok) and re.fullmatch(r"[0-9a-f]{32}", cs or ""),
              f"login 200 with a 64-hex token and 32-hex CSRF token")
        for a in ("HttpOnly", "Secure", "SameSite=Lax", "Path=/", "Max-Age=3600"):
            check(a in ck.split("; "), f"cookie has {a}")
        db = sqlite3.connect(os.path.join(td, "auth.db"))
        stored = [x[0] for x in db.execute("SELECT token_hash FROM web_sessions")]
        check(tok.encode() not in stored and hashlib.sha256(tok.encode()).digest() in stored, "only the token's SHA-256 is stored (raw digest)")
        check(me(tok).body == "alice|Alice|user", "the session identifies the user")
        check(me(None).status == 401 and me("0" * 64).status == 401 and me("zz").status == 401,
              "no, unknown or malformed cookie: 401")

        print("== 2 CSRF on every state-changing method")
        r2, tok2, cs2 = create("bob", PW) and login("bob", PW)
        before = notes()
        for m in ("POST", "PUT", "DELETE"):
            check(req(m, "/api/note", "x", token=tok).status == 403, f"{m} without CSRF token (header-less client): 403")
            check(req(m, "/api/note", "x", token=tok, csrf="0" * 32).status == 403, f"{m} wrong token: 403")
            check(req(m, "/api/note", "x", token=tok, csrf=cs[:31]).status == 403, f"{m} malformed token: 403")
            check(req(m, "/api/note", "x", token=tok, csrf=cs2).status == 403, f"{m} another session's token: 403")
            check(req(m, "/api/note", "x", token=tok, csrf=cs, headers={"Origin": "https://evil.example"}).status == 403,
                  f"{m} forged Origin with a valid token: refused by the host gate")
        check(notes() == before, "no refused request wrote anything")
        for m in ("POST", "PUT", "DELETE"):
            check(req(m, "/api/note", m, token=tok, csrf=cs).status == 200, f"{m} with the session's token: 200")
        check(req(m, "/api/note", "x", token=tok, csrf=cs, headers={"Origin": ORIGIN, "Sec-Fetch-Site": "same-origin"}).status == 200,
              "same-origin browser request with the token: 200")
        check(notes() == before + 4, "the four accepted writes stored")
        check(req("POST", "/api/note", "x", csrf=cs).status == 401, "a CSRF token without a session: 401")
        check(me(tok).status == 200, "GET needs no CSRF token")

        print("== 3 rotation")
        r, tok3, cs3 = login("alice", PW, token=tok)
        check(r.status == 200 and tok3 != tok, "login with a session cookie issues a new token")
        check(me(tok).status == 401 and me(tok3).status == 200, "the presented session is revoked, the new one works")

        print("== 4 logout")
        check(req("POST", "/api/logout", "", token=tok3).status == 403, "logout without CSRF: 403")
        check(me(tok3).status == 200, "the session survives a refused logout")
        r = req("POST", "/api/logout", "", token=tok3, csrf=cs3)
        cl = (r.header("Set-Cookie") or [""])[0]
        check(r.status == 200 and cl.startswith("glon_session=;") and "Max-Age=0" in cl, "logout clears the cookie")
        check(me(tok3).status == 401, "the session is revoked")

        print("== 5 expiry")
        setv("ttl", 2)
        r, t5, _ = login("alice", PW)
        check(me(t5).status == 200 and "Max-Age=2" in (r.header("Set-Cookie") or [""])[0], "a 2 s session works at once")
        time.sleep(3.2)
        check(me(t5).status == 401, "and is refused after its TTL")
        setv("ttl", 3600)

        print("== 6 password change")
        _, a1, c1 = login("alice", PW); _, a2, _ = login("alice", PW)
        check(req("POST", "/api/password", "short", token=a1, csrf=c1).status == 400, "a 5-byte password is refused")
        check(me(a1).status == 200, "a refused change ends nothing")
        check(req("POST", "/api/password", "new password!", token=a1, csrf=c1).status == 200, "password changed")
        check(me(a1).status == 401 and me(a2).status == 401, "every session of the user ends")
        check(login("alice", PW)[0].status == 401 and login("alice", "new password!")[0].status == 200,
              "old password refused, new one accepted")
        check(me(tok2).status == 200, "another user's session is unaffected")

        print("== 7 disable, enable, revoke-all")
        _, b1, _ = login("bob", PW)
        check(req("POST", "/test/status?bob", "disabled").status == 200, "bob disabled")
        check(me(b1).status == 401 and me(tok2).status == 401, "bob's sessions end")
        check(login("bob", PW)[0].status == 401, "a disabled account cannot log in")
        req("POST", "/test/status?bob", "active")
        check(me(b1).status == 401, "re-enabling does not revive old sessions")
        _, b2, _ = login("bob", PW)
        check(me(b2).status == 200, "bob logs in again")
        req("POST", "/test/revoke-all?bob")
        check(me(b2).status == 401, "revoke-all ends the session")

        print("== 8 per-user session cap")
        setv("max-per-user", 3)
        create("carol", PW)
        toks = [login("carol", PW)[1] for _ in range(5)]
        live = [me(t).status for t in toks]
        check(live == [401, 401, 200, 200, 200], f"5 logins with a cap of 3: oldest two revoked ({live})")
        setv("max-per-user", 10)

        print("== 9 input validation")
        for u in ("ab", "a" * 33, "a b", "a/b", "ä" + "bc", "x'--", ""):
            check(create(u, PW).status == 400, f"username {u!r} refused")
        check(create("ALICE", PW).body == "exists", "duplicate without regard to case refused")
        check(create("dave", "1234567").status == 400 and create("erin", "x" * 1025).status == 400,
              "7-byte and 1025-byte passwords refused")
        check(login("alice", "x" * 5000)[0].status == 401, "a 5000-byte password at login: 401")
        check(login("a/b", PW)[0].status == 401 and login("x' OR 1=1 --", PW)[0].status == 401, "odd usernames at login: 401")
        check(req("POST", "/api/login", "no newline").status == 401, "a body without a password: 401")
        check(login("y" * 3000, PW)[0].status == 401, "a 3000-byte username at login: 401")
        keys = [k for (k,) in db.execute("SELECT username FROM web_rate_user")]
        check(all(k == "?invalid" or re.fullmatch(r"[A-Za-z0-9._-]{3,32}", k) for k in keys) and "?invalid" in keys,
              f"invalid usernames reach the rate table only as one shared key ({len(keys)} keys)")

        print("== 10 dummy hashing")
        setv("scrypt-n", 16384); setv("user-limit", 1000); setv("client-limit", 1000)
        create("frank", PW); create("gina", PW); req("POST", "/test/status?gina", "disabled")
        def t(u):
            ts = []
            for _ in range(9):
                t0 = time.perf_counter(); r = login(u, "wrong password"); ts.append(time.perf_counter() - t0)
                assert r[0].status == 401
            return statistics.median(ts)
        wrong, unknown, disabled = t("frank"), t("nobody-here"), t("gina")
        check(max(wrong, unknown, disabled) / min(wrong, unknown, disabled) < 1.5,
              f"wrong password {wrong*1000:.0f} ms, unknown user {unknown*1000:.0f} ms, disabled {disabled*1000:.0f} ms")
        check(wrong > 0.02, "scrypt N=16384 actually runs for unknown users (>20 ms)")
        setv("scrypt-n", 1024); setv("user-limit", 5); setv("client-limit", 50)

        print("== 11 rate limits")
        room = "203.0.113.7"
        for i in range(30): create(f"s{i:02d}", PW)
        st = [login("s00", "bad guess", xff=room)[0].status for _ in range(6)]
        check(st == [401] * 5 + [429], f"one student's 6 wrong passwords: 5 x 401 then 429 ({st})")
        check(login("s00", PW, xff=room)[0].status == 429, "that student is locked even with the right password")
        check(login("s00", PW, xff="192.0.2.1")[0].status == 429, "the username lock holds from every address")
        ok = 0
        for i in range(1, 30):
            a = login(f"s{i:02d}", "typo", xff=room)[0].status
            b = login(f"s{i:02d}", PW, xff=room)[0].status
            ok += (a, b) == (401, 200)
        check(ok == 29, f"the other 29 students on the same address: one typo then success ({ok}/29)")
        spray = "198.51.100.9"
        st = [login(f"victim{i:02d}", "Winter2026", xff=spray)[0].status for i in range(50)]
        check(st == [401] * 50, "50 distinct usernames sprayed from one client: 401 each")
        check(login("s05", PW, xff=spray)[0].status == 429, "the sprayer is then limited even with valid credentials")
        check(login("s05", PW, xff="192.0.2.50")[0].status == 200, "other clients are not")

        print("== 12 concurrency")
        for i in range(32): create(f"c{i:02d}", PW)
        res = [None] * 32
        def lg(i): res[i] = login(f"c{i:02d}", PW, xff=f"10.0.{i}.1")
        ts = [threading.Thread(target=lg, args=(i,)) for i in range(32)]
        t0 = time.time(); [x.start() for x in ts]; [x.join() for x in ts]
        check(all(r[0].status == 200 for r in res), f"32 simultaneous logins all succeed ({time.time()-t0:.1f} s; statuses {sorted(set(r[0].status for r in res))})")
        check(req("GET", "/test/sec").body == "0|0", "the sec queue is empty afterwards")
        sess = [(r[1], r[2]) for r in res]
        before = notes(); errs = []; lk = threading.Lock()
        def writer(i):
            t, c = sess[i]
            for j in range(20):
                r = req("POST", "/api/note", f"{i}-{j}", token=t, csrf=c)
                if r.status != 200:
                    with lk: errs.append(r.status)
                if j % 5 == 0 and me(t).body != f"c{i:02d}|c{i:02d}|user":
                    with lk: errs.append("me")
        ts = [threading.Thread(target=writer, args=(i,)) for i in range(32)]
        t0 = time.time(); [x.start() for x in ts]; [x.join() for x in ts]
        check(not errs and notes() == before + 640, f"32 clients x 20 protected writes: {notes() - before} stored, errors {errs[:5]} ({time.time()-t0:.1f} s)")
        rows = db.execute("SELECT count(*) FROM notes n JOIN web_accounts a ON a.id = n.user_id WHERE a.username LIKE 'c%' AND n.body LIKE (substr(a.username, 2) + 0) || '-%'").fetchone()[0]
        check(rows == 640, f"each write recorded under its own user ({rows})")

        print("== 13 bounded listing")
        total = db.execute("SELECT count(*) FROM web_accounts").fetchone()[0]
        check(req("GET", "/test/list?0,5").body == "5|1", "first page of 5 reports more")
        check(req("GET", f"/test/list?{total - 2},5").body == "2|0", "last page reports no more")
        check(req("GET", "/test/list?0,0").status == 400 and req("GET", "/test/list?0,101").status == 400, "limits 0 and 101 refused")
        db.close()

        print("== 14 shutdown")
        rc, out, err = stop(p)
        check(rc == 0, f"server stopped cleanly (rc {rc})")
        check("finalized_stmts=0" in err, "no statement left open")
        if rc != 0 or "finalized_stmts=0" not in err: print(err[-1500:])

def unit(glon, bridge, gc=False):
    with tempfile.TemporaryDirectory() as td:
        r = subprocess.run([glon, "--host-bridge", bridge, "--sqlite-report", *(["--gc-report"] if gc else []),
                            "--io-root", td, "--allow-file-read", "--allow-file-write", os.path.join(HERE, "auth_unit.glon")],
                           capture_output=True, text=True, timeout=600)
    for line in r.stdout.splitlines():
        if line.startswith("FAIL"): check(False, f"{bridge}: {line}")
    m = re.search(r"WF4_GLON_DONE ok=(\d+) bad=(\d+)", r.stdout)
    what = "under garbage collection" if gc else "sec queue and 40 nested rounds"
    check(r.returncode == 0 and m and m.group(2) == "0" and int(m.group(1)) >= 120,
          f"{bridge}: {what} ({m.group(0) if m else r.stderr[-300:]})")
    check("finalized_stmts=0" in r.stderr, f"{bridge}: no statement left open")
    if gc:
        c = re.findall(r"collect=(\d+)", r.stderr)
        check(c and int(c[-1]) > 0, f"{bridge}: collections ran during the checks ({c[-1] if c else 0})")

def overhead(glon_gc, glon_plain):
    print("== 16 no overhead without use")
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, "p.glon")
        open(f, "w").write('[ s/print "hello" x: reduce [ 1 2 3 ] ]\n')
        def high(g):
            r = subprocess.run([g, "--gc-report", f], capture_output=True, text=True, timeout=60)
            m = re.search(r"heap_high=(\d+)", r.stderr); return int(m.group(1)) if m else None
        a, b = high(glon_plain), high(glon_gc)
        check(a is not None and a == b, f"heap high-water mark without web-auth {a}, with web-auth selected {b}")
        open(f, "w").write('[ s/print "a comment naming session/create is not a use" ]\n;; session/create rate/fail\n')
        check(high(glon_gc) == a, "words named only in comments load nothing")

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--glon", required=True)
    ap.add_argument("--glon-gc"); ap.add_argument("--glon-plain")
    a = ap.parse_args()
    try:
        print("== 0 without HTTP: the sec queue bound, nested rounds")
        for b in ("source", "native"): unit(os.path.abspath(a.glon), b)
        main_suite(os.path.abspath(a.glon))
        if a.glon_gc:
            print("== 15 under garbage collection")
            unit(os.path.abspath(a.glon_gc), "native", gc=True)
    finally:
        for p in PROCS:
            if p.poll() is None: p.kill(); p.wait()
    if a.glon_gc and a.glon_plain: overhead(os.path.abspath(a.glon_gc), os.path.abspath(a.glon_plain))
    print(f"\nWEB_FOUNDATION_AUTH {'PASS' if not failed else 'FAIL'}: {passed} ok, {failed} failed")
    sys.exit(1 if failed else 0)

if __name__ == "__main__":
    main()
