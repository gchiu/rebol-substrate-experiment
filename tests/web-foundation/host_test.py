#!/usr/bin/env python3
"""GLON-WEB-FOUNDATION-01 WF-2: host request policy (independent security
regression tests for the cross-origin gate, default headers, peer/client
addresses and trusted proxies).

Checks (loopback, port 8443, the G1 certificate, tests/web-foundation/app.glon):
  1 cross-origin gate with the Host-derived origin: non-browser POST passes;
    foreign, null, malformed, scheme- or port-mismatched Origin refused;
    Sec-Fetch-Site cross-site/same-site refused (also with a forged own
    Origin); same-origin and none pass; unknown values and duplicate headers
    refused; GET/HEAD/OPTIONS never gated; PUT/PATCH/DELETE gated; a forged
    Host from a non-browser client passes the gate (documented: the gate is
    not authentication)
  2 configured --http-origin: exact scheme/host/port; --http-trusted-origin
    exception for a same-site sibling; --http-cross-origin-path prefix
    boundary; invalid configuration stops startup
  3 default headers on Glon, 403, static and redirect responses; an app may
    tighten X-Frame-Options/Referrer-Policy but not weaken any default;
    exactly one Cache-Control: no-store; Set-Cookie gains Secure and
    SameSite=Lax; HSTS only with --http-hsts; weakened values counted
  4 peer/client: forwarded and X-Glon-* headers from an untrusted peer never
    reach Glon and do not change the client address; from a
    --http-trusted-proxy the right-most X-Forwarded-For entry is the client,
    a malformed entry falls back to the peer, IPv6 entries are accepted
  5 sections 1 and 4 again with --http-bridge and with --host-bridge native

usage: host_test.py --glon ./glon
"""
import argparse, http.client, os, re, socket, ssl, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CERT = os.path.join(ROOT, "tests", "https-g1", ".cert", "server.pem")
APP = os.path.join(HERE, "app.glon")
PORT = 8443
OWN = "https://127.0.0.1:%d" % PORT
CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE

passed = failed = 0
def ok(m):
    global passed; passed += 1; print("  ok: " + m)
def bad(m):
    global failed; failed += 1; print("  FAIL: " + m)
def check(c, m): (ok if c else bad)(m)

def port_free():
    s = socket.socket()
    try: s.connect(("127.0.0.1", PORT)); return False
    except OSError: return True
    finally: s.close()

def start(glon, *flags, cwd=None, expect_fail=False):
    for _ in range(100):
        if port_free(): break
        time.sleep(0.1)
    p = subprocess.Popen([glon, "--http-cert", CERT, "--http-report", *flags, APP], cwd=cwd,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    for _ in range(200):
        if p.poll() is not None:
            if expect_fail: return p
            raise SystemExit("server exited: " + p.stderr.read())
        if not port_free(): return p
        time.sleep(0.05)
    if expect_fail: return p
    raise SystemExit("server did not start")

def finish(p):
    if p.poll() is None:
        try: req("GET", "/stop")
        except Exception: p.send_signal(2)
    try: out, err = p.communicate(timeout=20)
    except subprocess.TimeoutExpired: p.kill(); out, err = p.communicate()
    return p.returncode, err

def req(method, path, headers=None, body=None):
    c = http.client.HTTPSConnection("127.0.0.1", PORT, context=CTX, timeout=30)
    try:
        h = dict(headers or {})
        if body is None and method in ("POST", "PUT", "PATCH", "DELETE"):
            body = b"x=1"
        c.request(method, path, body=body, headers=h)
        r = c.getresponse(); b = r.read()
        return r.status, b.decode("utf-8", "replace"), r.getheaders()
    finally:
        c.close()

def raw(lines):
    """Send a request with exactly these header lines (duplicates allowed)."""
    s = CTX.wrap_socket(socket.create_connection(("127.0.0.1", PORT), timeout=30))
    try:
        s.sendall(("\r\n".join(lines) + "\r\n\r\n").encode())
        data = b""
        while True:
            d = s.recv(65536)
            if not d: break
            data += d
    finally:
        s.close()
    head = data.split(b"\r\n", 1)[0]
    return int(head.split()[1])

def hdrs(h, name):
    return [v for k, v in h if k.lower() == name.lower()]

# ------------------------------------------------------------------ 1 gate
def gate_matrix(tag):
    P = lambda **h: req("POST", "/echo", h)[0]
    check(P() == 200, f"{tag}: POST without Origin/Sec-Fetch-Site (non-browser) passes")
    check(P(Origin="https://evil.example") == 403, f"{tag}: foreign Origin refused")
    check(P(Origin="null") == 403, f"{tag}: Origin null refused")
    check(P(Origin=OWN + "/path") == 403, f"{tag}: malformed Origin (path) refused")
    check(P(Origin="http://127.0.0.1:%d" % PORT) == 403, f"{tag}: scheme mismatch refused")
    check(P(Origin="https://127.0.0.1:9443") == 403, f"{tag}: port mismatch refused")
    check(P(Origin="https://127.0.0.2:%d" % PORT) == 403, f"{tag}: host mismatch refused")
    check(P(Origin="HTTPS://127.0.0.1:%d" % PORT) == 200, f"{tag}: own Origin passes (case-normalised)")
    check(P(**{"Sec-Fetch-Site": "cross-site"}) == 403, f"{tag}: Sec-Fetch-Site cross-site refused")
    check(P(**{"Sec-Fetch-Site": "cross-site", "Origin": OWN}) == 403, f"{tag}: cross-site with forged own Origin refused")
    check(P(**{"Sec-Fetch-Site": "same-site", "Origin": "https://sub.127.0.0.1"}) == 403, f"{tag}: same-site refused by default")
    check(P(**{"Sec-Fetch-Site": "same-origin", "Origin": OWN}) == 200, f"{tag}: same-origin passes")
    check(P(**{"Sec-Fetch-Site": "none"}) == 200, f"{tag}: Sec-Fetch-Site none (user navigation) passes")
    check(P(**{"Sec-Fetch-Site": "bogus"}) == 403, f"{tag}: unknown Sec-Fetch-Site refused")
    dup = raw(["POST /echo HTTP/1.1", "Host: 127.0.0.1:%d" % PORT, "Origin: " + OWN,
               "Origin: https://evil.example", "Content-Length: 0", "Connection: close"])
    check(dup == 403, f"{tag}: duplicate Origin headers refused")
    for m in ("PUT", "PATCH", "DELETE"):
        check(req(m, "/echo", {"Origin": "https://evil.example"})[0] == 403, f"{tag}: {m} cross-origin refused")
    for m in ("GET", "HEAD", "OPTIONS"):
        st = req(m, "/echo", {"Origin": "https://evil.example", "Sec-Fetch-Site": "cross-site"})[0]
        check(st == 200, f"{tag}: {m} is never gated ({st})")
    st = req("POST", "/echo", {"Host": "evil.example", "Origin": "https://evil.example"})[0]
    check(st == 200, f"{tag}: forged Host + matching Origin from a non-browser passes the gate (not authentication)")
    st, body, h = req("POST", "/echo", {"Origin": "https://evil.example"})
    check(st == 403 and hdrs(h, "Cache-Control") == ["no-store"] and hdrs(h, "X-Content-Type-Options") == ["nosniff"],
          f"{tag}: the 403 carries the default headers")
    check("echo" not in body and "POST|" not in body, f"{tag}: refused request never reached Glon")

# ------------------------------------------------------------------ 4 peer
def peer_checks(tag, trusted):
    fwd = {"X-Forwarded-For": "9.9.9.9, 203.0.113.7", "X-Real-IP": "198.51.100.1",
           "Forwarded": "for=192.0.2.60", "X-Glon-Teacher": "1"}
    st, body, _ = req("GET", "/echo", fwd)
    f = body.split("|")
    if not trusted:
        check(st == 200 and f[1] == "127.0.0.1" and f[2] == "127.0.0.1", f"{tag}: untrusted peer: client is the peer ({body})")
        check(f[3:] == ["-", "-", "-", "-"], f"{tag}: forwarded and X-Glon-* headers removed from an untrusted peer")
    else:
        check(st == 200 and f[1] == "127.0.0.1" and f[2] == "203.0.113.7", f"{tag}: trusted proxy: right-most X-Forwarded-For is the client ({body})")
        check(f[3] == "9.9.9.9, 203.0.113.7" and f[6] == "1", f"{tag}: trusted proxy headers reach Glon")
        st, body, _ = req("GET", "/echo", {"X-Forwarded-For": "1.2.3.4, <script>"})
        check(body.split("|")[2] == "127.0.0.1", f"{tag}: malformed X-Forwarded-For falls back to the peer")
        st, body, _ = req("GET", "/echo", {"X-Forwarded-For": "2001:DB8::1"})
        check(body.split("|")[2] == "2001:db8::1", f"{tag}: IPv6 client address accepted and normalised")
        st, body, _ = req("GET", "/echo")
        check(body.split("|")[2] == "127.0.0.1", f"{tag}: no X-Forwarded-For: client is the peer")

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--glon", required=True); a = ap.parse_args()
    g = os.path.abspath(a.glon)

    print("== 1 cross-origin gate (Host-derived origin)")
    p = start(g); gate_matrix("default"); rc, err = finish(p)
    m = re.search(r"cross_origin_refused=(\d+)", err)
    check(m and int(m.group(1)) >= 15, f"refusals counted in the report ({m.group(1) if m else 'none'})")

    print("== 2 configured origin and narrow exceptions")
    p = start(g, "--http-origin", "https://learn.example", "--http-trusted-origin", "https://admin.learn.example",
              "--http-cross-origin-path", "/hook")
    P = lambda path="/echo", **h: req("POST", path, h)[0]
    check(P(Origin="https://learn.example") == 200, "configured origin passes")
    check(P(Origin="https://learn.example:443") == 200, "explicit default port normalised")
    check(P(Origin="https://learn.example:8443") == 403, "configured origin: other port refused")
    check(P(Origin="http://learn.example") == 403, "configured origin: http scheme refused")
    check(P(Origin=OWN) == 403, "with --http-origin the Host-derived origin is not accepted")
    check(P(**{"Origin": "https://admin.learn.example", "Sec-Fetch-Site": "same-site"}) == 200, "trusted sibling origin passes")
    check(P(**{"Origin": "https://other.learn.example", "Sec-Fetch-Site": "same-site"}) == 403, "untrusted sibling refused")
    check(P("/hook", Origin="https://evil.example") == 200, "cross-origin path /hook accepts any origin")
    check(P("/hook/sub", Origin="https://evil.example") == 200, "exception covers /hook/sub")
    check(P("/hooks", Origin="https://evil.example") == 403, "exception does not cover /hooks")
    rc, err = finish(p)
    check("cross-origin exception: origin https://admin.learn.example" in err and
          "cross-origin exception: path /hook" in err, "exceptions are logged at startup")
    for flags, what in ((["--http-origin", "https://learn.example/app"], "origin with a path"),
                        (["--http-origin", "learn.example"], "origin without scheme"),
                        (["--http-trusted-origin", "ftp://x"], "trusted origin with another scheme"),
                        (["--http-cross-origin-path", "hook"], "relative exception path")):
        p = start(g, *flags, expect_fail=True)
        try: p.communicate(timeout=20)
        except subprocess.TimeoutExpired: p.kill(); p.communicate()
        check(p.returncode != 0, f"invalid configuration stops startup: {what}")

    print("== 3 default headers")
    with tempfile.TemporaryDirectory() as base:
        web = os.path.join(base, "web"); os.makedirs(os.path.join(web, "dir"))
        open(os.path.join(web, "a.txt"), "w").write("static")
        open(os.path.join(web, "dir", "index.html"), "w").write("<p>i</p>")
        p = start(g, "--http-root", web)
        st, body, h = req("GET", "/echo")
        check(hdrs(h, "X-Content-Type-Options") == ["nosniff"] and hdrs(h, "X-Frame-Options") == ["DENY"] and
              hdrs(h, "Referrer-Policy") == ["same-origin"] and hdrs(h, "Cache-Control") == ["no-store"],
              "Glon response: nosniff, DENY, same-origin, one no-store")
        check(not hdrs(h, "Strict-Transport-Security"), "no HSTS without --http-hsts")
        st, body, h = req("GET", "/weak")
        check(hdrs(h, "X-Frame-Options") == ["DENY"] and hdrs(h, "Referrer-Policy") == ["same-origin"] and
              hdrs(h, "Cache-Control") == ["no-store"] and hdrs(h, "X-Content-Type-Options") == ["nosniff"] and
              not hdrs(h, "Strict-Transport-Security"), "weakening app headers replaced by the defaults")
        st, body, h = req("GET", "/strict")
        check(hdrs(h, "X-Frame-Options") == ["SAMEORIGIN"] and hdrs(h, "Referrer-Policy") == ["no-referrer"],
              "tightening app headers kept")
        st, body, h = req("GET", "/cookie")
        ck = hdrs(h, "Set-Cookie")
        check(ck == ["a=1; Path=/; HttpOnly; Secure; SameSite=Lax", "b=2; Path=/; secure; SameSite=Strict"],
              f"Set-Cookie gains Secure and SameSite=Lax only when missing ({ck})")
        st, body, h = req("GET", "/a.txt")
        check(st == 200 and body == "static" and hdrs(h, "X-Content-Type-Options") == ["nosniff"] and
              hdrs(h, "X-Frame-Options") == ["DENY"] and hdrs(h, "Referrer-Policy") == ["same-origin"],
              "static file carries the default headers")
        st, body, h = req("GET", "/dir")
        check(st == 301 and hdrs(h, "X-Content-Type-Options") == ["nosniff"], "static redirect carries the default headers")
        rc, err = finish(p)
        m = re.search(r"weakened=(\d+)", err)
        check(m and int(m.group(1)) == 5, f"weakened app values counted ({m.group(1) if m else 'none'})")
        p = start(g, "--http-root", web, "--http-hsts", "31536000")
        h1 = req("GET", "/echo")[2]; h2 = req("GET", "/a.txt")[2]
        check(hdrs(h1, "Strict-Transport-Security") == ["max-age=31536000"] and
              hdrs(h2, "Strict-Transport-Security") == ["max-age=31536000"], "--http-hsts on Glon and static responses")
        finish(p)

    print("== 4 peer and client addresses")
    p = start(g); peer_checks("default", False); finish(p)
    p = start(g, "--http-trusted-proxy", "::ffff:127.0.0.1"); peer_checks("trusted", True); finish(p)

    print("== 5 the same with --http-bridge and --host-bridge native")
    for flags in (["--http-bridge"], ["--host-bridge", "native"], ["--http-bridge", "--host-bridge", "native"]):
        tag = " ".join(flags)
        p = start(g, *flags); gate_matrix(tag); peer_checks(tag, False); finish(p)
        p = start(g, *flags, "--http-trusted-proxy", "127.0.0.1"); peer_checks(tag + " trusted", True); finish(p)

    print(f"\nWEB_FOUNDATION_HOST {'PASS' if not failed else 'FAIL'}: {passed} ok, {failed} failed")
    sys.exit(1 if failed else 0)

if __name__ == "__main__":
    main()
