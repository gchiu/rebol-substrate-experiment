#!/usr/bin/env python3
"""GLON-WEB-FOUNDATION-01 WF-5: caching headers survive a real Caddy.

Starts Glon (--http-static-cache revalidate --http-static-public /pub) behind
Caddy configured like the Glon Languages deployment (reverse_proxy to the
HTTPS backend, encode gzip zstd, request_header -X-Glon-Teacher, a basic_auth
route), and checks what reaches the browser:

  - /pub/* (public static): Cache-Control exactly "no-cache", ETag and
    Last-Modified kept, with and without compression, for GET, HEAD and Range
  - other static files, the basic_auth-protected static files and their 401,
    and Glon answers: no-store kept; Caddy adds no caching header of its own
    (Expires, Age, max-age)
  - Vary from compression does not hide Cache-Control

usage: caddy_headers_test.py --glon ./glon --caddy /path/to/caddy
"""
import argparse, base64, http.client, os, shutil, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
CERT = os.path.join(ROOT, "tests", "https-g1", ".cert", "server.pem")
BACK, EDGE = 8443, 8490
passed = failed = 0
def check(c, m):
    global passed, failed
    if c: passed += 1; print("  ok: " + m)
    else: failed += 1; print("  FAIL: " + m)

APP = """[ http/listen 8443 func [r] [
    either str-eq http/path r "/stop" [ http/respond r 200 "text/plain" "bye" http/stop ]
    [ http/respond r 200 "text/plain" "api answer" ] ] ]
"""

def get(path, method="GET", headers=None):
    c = http.client.HTTPConnection("127.0.0.1", EDGE, timeout=30)
    try:
        c.request(method, path, headers=headers or {}); r = c.getresponse(); body = r.read()
        return r.status, {k.lower(): v for k, v in r.getheaders()}, body
    finally: c.close()

def raw_get(path):
    """Send the path exactly as written (no client-side normalisation)."""
    import socket
    with socket.create_connection(("127.0.0.1", EDGE), timeout=30) as so:
        so.sendall(f"GET {path} HTTP/1.1\r\nHost: localhost:{EDGE}\r\nConnection: close\r\n\r\n".encode())
        data = b""
        while True:
            x = so.recv(65536)
            if not x: break
            data += x
    head, _, body = data.partition(b"\r\n\r\n")
    lines = head.decode("latin-1").split("\r\n")
    h = {}
    for ln in lines[1:]:
        k, _, v = ln.partition(":"); h[k.strip().lower()] = v.strip()
    return int(lines[0].split()[1]), h, body

def cc(h): return h.get("cache-control", "")
def no_store(h): return "no-store" in cc(h)
def caddy_added_nothing(h): return "age" not in h and ("expires" not in h or h["expires"] == "0")

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--glon", required=True); ap.add_argument("--caddy", required=True)
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as td:
        root = os.path.join(td, "root")
        for d in ("pub", "private", "protected", "publicity"): os.makedirs(os.path.join(root, d))
        big = ("body { color: #123; }\n" * 400)
        open(os.path.join(root, "pub", "a.css"), "w").write(big)
        open(os.path.join(root, "private", "b.txt"), "w").write("private file\n" * 100)
        open(os.path.join(root, "protected", "c.txt"), "w").write("protected file\n" * 100)
        open(os.path.join(root, "publicity", "d.txt"), "w").write("neighbour\n")
        open(os.path.join(td, "app.glon"), "w").write(APP)
        print("== Glon options")
        app = os.path.join(td, "app.glon")
        for extra, want in ((["--http-static-cache", "revalidate"], "needs at least one --http-static-public"),
                            (["--http-static-public", "/pub"], "needs --http-static-cache revalidate"),
                            (["--http-static-cache", "revalidate", "--http-static-public", "pub"], "must start with /")):
            r = subprocess.run([os.path.abspath(a.glon), "--http-cert", CERT, "--http-root", root] + extra + [app],
                               capture_output=True, text=True, timeout=20)
            check(r.returncode != 0 and want in r.stderr, f"refused to start: {' '.join(extra)}")
        pw = subprocess.run([a.caddy, "hash-password", "--plaintext", "test"], capture_output=True, text=True, check=True).stdout.strip()
        caddyfile = f"""{{
    admin off
    auto_https off
    persist_config off
}}
http://localhost:{EDGE}, http://127.0.0.1:{EDGE} {{
    encode gzip zstd
    request_header -X-Glon-Teacher
    handle /protected/* {{
        basic_auth {{
            teacher {pw}
        }}
        reverse_proxy https://127.0.0.1:{BACK} {{
            transport http {{
                tls_insecure_skip_verify
            }}
        }}
    }}
    handle {{
        reverse_proxy https://127.0.0.1:{BACK} {{
            transport http {{
                tls_insecure_skip_verify
            }}
        }}
    }}
}}
"""
        open(os.path.join(td, "Caddyfile"), "w").write(caddyfile)
        g = subprocess.Popen([os.path.abspath(a.glon), "--http-cert", CERT, "--http-root", root,
                              "--http-static-cache", "revalidate", "--http-static-public", "/pub",
                              "--http-trusted-proxy", "127.0.0.1", os.path.join(td, "app.glon")],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        env = dict(os.environ, HOME=td, XDG_DATA_HOME=td, XDG_CONFIG_HOME=td)
        c = subprocess.Popen([a.caddy, "run", "--config", os.path.join(td, "Caddyfile"), "--adapter", "caddyfile"],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
        try:
            for _ in range(200):
                try: get("/api/x"); break
                except OSError: time.sleep(0.05)
            ver = subprocess.run([a.caddy, "version"], capture_output=True, text=True).stdout.split()[0]
            print(f"== Caddy {ver} in front of Glon")
            s, h, b = get("/pub/a.css")
            check(s == 200 and cc(h) == "no-cache" and "etag" in h and "last-modified" in h and caddy_added_nothing(h),
                  f"public static: Cache-Control {cc(h)!r}, ETag and Last-Modified kept, nothing added")
            s, h, b = get("/pub/a.css", headers={"Accept-Encoding": "gzip"})
            check(s == 200 and h.get("content-encoding") == "gzip" and cc(h) == "no-cache" and "accept-encoding" in h.get("vary", "").lower(),
                  f"public static, gzip: Cache-Control {cc(h)!r}, Vary {h.get('vary')!r}")
            s, h, b = get("/pub/a.css", "HEAD")
            check(s == 200 and cc(h) == "no-cache", "public static, HEAD: no-cache")
            s, h, b = get("/pub/a.css", headers={"Range": "bytes=0-9"})
            check(s == 206 and len(b) == 10 and cc(h) == "no-cache", f"public static, Range: 206, {len(b)} bytes, no-cache")
            s, h, b = get("/private/b.txt", headers={"Accept-Encoding": "gzip"})
            check(s == 200 and no_store(h) and "private" in cc(h), f"non-public static (gzip): {cc(h)!r}")
            s, h, b = get("/publicity/d.txt")
            check(s == 200 and no_store(h), "neighbouring path /publicity is not covered by /pub: no-store")
            s, h, b = get("/protected/c.txt")
            check(s == 401 and b"protected file" not in b and "max-age" not in cc(h) and "public" not in cc(h),
                  f"protected static without login: 401 (Cache-Control {cc(h)!r}), file not served")
            auth = "Basic " + base64.b64encode(b"teacher:test").decode()
            s, h, b = get("/protected/c.txt", headers={"Authorization": auth, "Accept-Encoding": "gzip"})
            check(s == 200 and no_store(h) and "private" in cc(h), f"protected static with login: 200, {cc(h)!r}")
            s, h, b = get("/api/x", headers={"Accept-Encoding": "gzip"})
            check(s == 200 and cc(h) == "no-store" and caddy_added_nothing(h), f"Glon answer (gzip requested): {cc(h)!r}")
            for trick in ("/pub/../private/b.txt", "/pub/%2e%2e/private/b.txt", "/pub/..%2fprivate/b.txt", "/pub//../private/b.txt"):
                s, h, b = raw_get(trick)
                check(s != 200 or no_store(h), f"{trick}: {s}, {cc(h)!r} (never no-cache for a non-public file)")
            for trick in ("/pub/../protected/c.txt", "/pub/%2e%2e/protected/c.txt", "/pub/..%2fprotected/c.txt",
                          "/pub//../protected/c.txt", "//protected/c.txt", "/PROTECTED/c.txt", "/protected%2fc.txt"):
                s, h, b = raw_get(trick)
                check(b"protected file" not in b, f"{trick}: {s}, protected file not served without login")
            s, h, b = get("/api/x", headers={"X-Glon-Teacher": "1"})
            check(s == 200 and cc(h) == "no-store", "forged X-Glon-Teacher on a Glon route: still no-store")
        finally:
            c.terminate()
            try: get("/stop")
            except OSError: pass
            try:
                h = http.client.HTTPSConnection("127.0.0.1", BACK, context=__import__("ssl")._create_unverified_context(), timeout=5)
                h.request("GET", "/stop"); h.getresponse().read()
            except OSError: pass
            for p in (g, c):
                try: p.wait(timeout=10)
                except subprocess.TimeoutExpired: p.kill(); p.wait()
    print(f"\nWEB_FOUNDATION_CADDY {'PASS' if not failed else 'FAIL'}: {passed} ok, {failed} failed")
    sys.exit(1 if failed else 0)

if __name__ == "__main__":
    main()
