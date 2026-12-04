#!/usr/bin/env python3
"""tests/https-dirredir/proxy.py -- a minimal TLS reverse proxy for
GLON-HTTPS-DIRREDIR-1, standing in for Caddy.

    proxy.py CERT LISTEN_PORT BACKEND_PORT PREFIX

A request for PREFIX + rest is forwarded to https://127.0.0.1:BACKEND_PORT/rest
(the backend's self-signed certificate is not verified: loopback only).  Like a
typical proxy it sets Host to the backend, X-Forwarded-Host and Forwarded to
the public host, and passes the backend's status, headers (Location included,
unrewritten) and body back verbatim.  A path outside PREFIX is 404.
"""
import http.client
import http.server
import socketserver
import ssl
import sys

CERT, PORT, BACKEND, PREFIX = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
PUBLIC = "public.example.test"


class Proxy(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if not self.path.startswith(PREFIX):
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        rest = "/" + self.path[len(PREFIX):].lstrip("/")
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        conn = http.client.HTTPSConnection("127.0.0.1", BACKEND, context=ctx, timeout=10)
        conn.request("GET", rest, headers={
            "Host": "127.0.0.1:%d" % BACKEND,
            "X-Forwarded-Host": PUBLIC,
            "X-Forwarded-Proto": "https",
            "Forwarded": "host=%s;proto=https" % PUBLIC,
        })
        r = conn.getresponse()
        body = r.read()
        self.send_response(r.status)
        for k, v in r.getheaders():
            if k.lower() in ("connection", "transfer-encoding", "content-length"):
                continue
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


srv = Server(("127.0.0.1", PORT), Proxy)
sctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
sctx.load_cert_chain(CERT)
srv.socket = sctx.wrap_socket(srv.socket, server_side=True)
print("ready", flush=True)
srv.serve_forever()
