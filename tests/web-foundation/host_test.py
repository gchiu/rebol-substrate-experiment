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
  6 direct backend access: with --http-trusted-proxy 127.0.0.1 and the
    listener on every address, a client connecting from another address
    (127.0.0.2, and the host's own non-loopback address when it has one)
    cannot inject forwarded or X-Glon-* headers or choose its client address
  7 forwarded-header conflicts and proxy chains: repeated X-Forwarded-For
    lines are joined in order; Forwarded and X-Real-IP never set the client;
    with two trusted proxies the right-most untrusted entry is the client and
    entries left of it (client-supplied) are ignored; a malformed entry
    falls back to the nearest trusted hop; very long chains are bounded
  8 cross-origin path exceptions do not reach neighbouring routes: prefix
    boundary, trailing slash, case, doubled slashes, dot segments and
    percent-encoded separators; the gate and Glon see the same path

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

def req(method, path, headers=None, body=None, host="127.0.0.1", source=None):
    c = http.client.HTTPSConnection(host, PORT, context=CTX, timeout=30,
                                    source_address=(source, 0) if source else None)
    try:
        h = dict(headers or {})
        if body is None and method in ("POST", "PUT", "PATCH", "DELETE"):
            body = b"x=1"
        c.request(method, path, body=body, headers=h)
        r = c.getresponse(); b = r.read()
        return r.status, b.decode("utf-8", "replace"), r.getheaders()
    finally:
        c.close()

def raw(lines, body=False):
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
    if body:
        return int(head.split()[1]), data.partition(b"\r\n\r\n")[2].decode("utf-8", "replace")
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
        check(f[3:7] == ["-", "-", "-", "-"], f"{tag}: forwarded and X-Glon-* headers removed from an untrusted peer")
    else:
        check(st == 200 and f[1] == "127.0.0.1" and f[2] == "203.0.113.7", f"{tag}: trusted proxy: right-most X-Forwarded-For is the client ({body})")
        check(f[3] == "9.9.9.9, 203.0.113.7" and f[6] == "1", f"{tag}: trusted proxy headers reach Glon")
        st, body, _ = req("GET", "/echo", {"X-Forwarded-For": "1.2.3.4, <script>"})
        check(body.split("|")[2] == "127.0.0.1", f"{tag}: malformed X-Forwarded-For falls back to the peer")
        st, body, _ = req("GET", "/echo", {"X-Forwarded-For": "2001:DB8::1"})
        check(body.split("|")[2] == "2001:db8::1", f"{tag}: IPv6 client address accepted and normalised")
        st, body, _ = req("GET", "/echo")
        check(body.split("|")[2] == "127.0.0.1", f"{tag}: no X-Forwarded-For: client is the peer")

def local_addr():
    """A non-loopback IPv4 address of this host, or None."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("192.0.2.1", 9)); a = s.getsockname()[0]; s.close()
        return None if a.startswith("127.") else a
    except OSError:
        return None

FWD = {"X-Forwarded-For": "203.0.113.7", "X-Real-IP": "198.51.100.1",
       "Forwarded": "for=192.0.2.60", "X-Glon-Teacher": "1", "X-Forwarded-Host": "learn.example"}

def direct_access(g):
    p = start(g, "--http-bind", "0.0.0.0", "--http-trusted-proxy", "127.0.0.1")
    st, body, _ = req("GET", "/echo", FWD)
    check(body.split("|")[2] == "203.0.113.7" and body.split("|")[6] == "1",
          "control: the trusted proxy (127.0.0.1) passes forwarded headers")
    paths = [("127.0.0.1", "127.0.0.2", "loopback alias 127.0.0.2")]
    la = local_addr()
    if la: paths.append((la, la, "host address " + la))
    else: print("  (no non-loopback address: host-address case skipped)")
    for host, src, what in paths:
        for m in ("GET", "POST"):
            st, body, _ = req(m, "/echo", FWD, host=host, source=src)
            f = body.split("|")
            check(st == 200 and f[1] == src and f[2] == src and f[3:7] == ["-", "-", "-", "-"],
                  f"direct {m} from {what}: headers removed, client is the peer ({body})")
        s = CTX.wrap_socket(socket.create_connection((host, PORT), timeout=30, source_address=(src, 0)))
        s.sendall(b"GET /echo HTTP/1.1\r\nHost: x\r\nx-glon-teacher: 1\r\nX-GLON-TEACHER: 1\r\n"
                  b"x-forwarded-for: 203.0.113.7\r\nX-Forwarded-Proto: http\r\nConnection: close\r\n\r\n")
        data = b""
        while True:
            d = s.recv(65536)
            if not d: break
            data += d
        s.close()
        f = data.partition(b"\r\n\r\n")[2].decode().split("|")
        check(f[2] == src and f[3:7] == ["-", "-", "-", "-"],
              f"direct request from {what} with mixed-case and repeated headers: all removed")
    finish(p)

def chains(g):
    p = start(g, "--http-trusted-proxy", "127.0.0.1", "--http-trusted-proxy", "10.0.0.5")
    C = lambda **h: req("GET", "/echo", h)[1].split("|")[2]
    check(C(**{"X-Forwarded-For": "198.51.100.9, 10.0.0.5"}) == "198.51.100.9",
          "two trusted proxies: the client is left of the inner proxy")
    check(C(**{"X-Forwarded-For": "1.1.1.1, 198.51.100.9, 10.0.0.5"}) == "198.51.100.9",
          "a client-supplied entry left of the real client is ignored")
    check(C(**{"X-Forwarded-For": "10.0.0.5, 127.0.0.1"}) == "10.0.0.5",
          "every entry trusted: the left-most trusted hop is used")
    check(C(**{"X-Forwarded-For": "evil, 10.0.0.5"}) == "10.0.0.5",
          "malformed entry behind a trusted hop: the hop is used")
    check(C(**{"X-Forwarded-For": "198.51.100.9, junk"}) == "127.0.0.1",
          "malformed right-most entry: the peer is used")
    check(C(**{"X-Forwarded-For": ""}) == "127.0.0.1", "empty X-Forwarded-For: the peer is used")
    check(C(**{"X-Forwarded-For": "1234"}) == "127.0.0.1", "entry without separators rejected")
    check(C(**{"Forwarded": "for=198.51.100.1", "X-Real-IP": "198.51.100.2"}) == "127.0.0.1",
          "Forwarded and X-Real-IP never set the client")
    check(C(**{"X-Forwarded-For": "203.0.113.7", "Forwarded": "for=198.51.100.1"}) == "203.0.113.7",
          "conflicting Forwarded is ignored; X-Forwarded-For wins")
    st, body = raw(["GET /echo HTTP/1.1", "Host: x", "X-Forwarded-For: 198.51.100.9",
                    "X-Forwarded-For: 203.0.113.7, 10.0.0.5", "Connection: close"], body=True)
    check(st == 200 and body.split("|")[2] == "203.0.113.7",
          f"repeated X-Forwarded-For lines joined in order ({body})")
    st, body = raw(["GET /echo HTTP/1.1", "Host: x", "X-Forwarded-For: 203.0.113.7, 10.0.0.5",
                    "X-Forwarded-For: 198.51.100.9", "Connection: close"], body=True)
    check(st == 200 and body.split("|")[2] == "198.51.100.9",
          f"later X-Forwarded-For line is nearer the server ({body})")
    long = ", ".join("10.9.%d.%d" % (i // 250, i % 250) for i in range(200)) + ", 198.51.100.9"
    st = req("GET", "/echo", {"X-Forwarded-For": long})[0]
    check(st == 431, f"2.3 KB chain refused by the source bridge's 511-byte limit ({st})")
    check(C(**{"X-Forwarded-For": "::ffff:198.51.100.9"}) == "198.51.100.9", "IPv4-mapped IPv6 entry normalised")
    finish(p)
    p = start(g, "--host-bridge", "native", "--http-trusted-proxy", "127.0.0.1", "--http-trusted-proxy", "10.0.0.5")
    check(C(**{"X-Forwarded-For": long}) == "198.51.100.9", "native bridge: 201-entry chain bounded, right-most entry used")
    spoof = ", ".join(["10.0.0.5"] * 40) + ", 198.51.100.9, 10.0.0.5"
    check(C(**{"X-Forwarded-For": spoof}) == "198.51.100.9", "native bridge: long run of trusted entries cannot shift the client")
    finish(p)

def exceptions(g):
    p = start(g, "--http-cross-origin-path", "/hook", "--http-cross-origin-path", "/in/")
    def P(path):
        st, body = raw(["POST %s HTTP/1.1" % path, "Host: 127.0.0.1:%d" % PORT,
                        "Origin: https://evil.example", "Sec-Fetch-Site: cross-site",
                        "Content-Length: 0", "Connection: close"], body=True)
        return st, body
    for path, want in (("/hook", 200), ("/hook/a", 200), ("/hook?x=/api", 200),
                       ("/hooks", 403), ("/hook-admin", 403), ("/hook.json", 403), ("/HOOK", 403),
                       ("/api/hook", 403), ("/x/hook", 403),
                       ("/hook/../api/teacher", 403), ("/hook/%2e%2e/api/teacher", 403),
                       ("/hook%2f..%2fapi%2fteacher", 403), ("/hook/..%2fapi", 403),
                       ("/in/", 200), ("/in/x", 200), ("/in", 403), ("/inbox", 403), ("/inx/", 403)):
        st, body = P(path)
        check(st == want, f"exception check {path!r} -> {st} (want {want})")
        if st == 200:
            f = body.split("|")
            check(f[0] == "POST" and (f[-1] == path.split("?")[0]), f"  {path!r} reached Glon as {f[-1]!r}")
    # CivetWeb normalises before the gate: "//hook" and "/a/../hook" are the
    # /hook route itself (excepted), and the gate and Glon see the same path.
    for path, want in (("/hook/../api/teacher", "/api/teacher"), ("/hook%2f..%2fapi", "/api"),
                       ("/a/../hook", "/hook"), ("//hook", "/hook"), ("//api//teacher", "/api/teacher")):
        st, body = raw(["GET %s HTTP/1.1" % path, "Host: x", "Connection: close"], body=True)
        check(body.split("|")[-1] == want, f"Glon sees {path!r} as {want!r} (the gate's path) ({body.split('|')[-1]})")
    finish(p)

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

    print("== 6 direct backend access cannot cross the trusted-proxy boundary")
    direct_access(g)
    print("== 7 forwarded-header conflicts and proxy chains")
    chains(g)
    print("== 8 cross-origin path exceptions and neighbouring routes")
    exceptions(g)

    print(f"\nWEB_FOUNDATION_HOST {'PASS' if not failed else 'FAIL'}: {passed} ok, {failed} failed")
    sys.exit(1 if failed else 0)

if __name__ == "__main__":
    main()
