#!/usr/bin/env python3
"""Test-only stand-in for the reverse proxy (Caddy) in front of a Glon server.

Browsers talk plain HTTP to http://localhost:PORT, which every engine treats
as a secure context, so service workers run without any certificate trust;
the proxy forwards each request to the Glon HTTPS server and streams the
answer back unchanged (status, headers incl. Set-Cookie, Range/206 bodies).
It adds X-Forwarded-For like Caddy.  `offline = True` makes it drop every
connection unanswered, which browsers see as a network error.  Not for
production use.

usage (library): EdgeProxy(listen_port, backend_port).start() / .stop()
"""
import http.client, http.server, ssl, threading

HOP = {"connection", "keep-alive", "proxy-connection", "transfer-encoding", "te", "trailer", "upgrade"}

class EdgeProxy:
    def __init__(self, port, backend_port):
        self.port, self.backend_port = port, backend_port
        ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
        proxy = self

        class H(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            def log_message(self, *a): pass
            def _go(self):
                n = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(n) if n else None
                hdrs = {k: v for k, v in self.headers.items() if k.lower() not in HOP}
                hdrs["X-Forwarded-For"] = self.client_address[0]
                if proxy.offline:            # like a lost network: no answer at all
                    self.close_connection = True; return
                c = http.client.HTTPSConnection("127.0.0.1", proxy.backend_port, context=ctx, timeout=60)
                try:
                    c.request(self.command, self.path, body=body, headers=hdrs)
                    r = c.getresponse(); data = r.read()
                    self.send_response_only(r.status, r.reason)
                    for k, v in r.getheaders():
                        if k.lower() not in HOP and k.lower() != "content-length": self.send_header(k, v)
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    if self.command != "HEAD": self.wfile.write(data)
                finally: c.close()
            do_GET = do_POST = do_PUT = do_DELETE = do_HEAD = do_OPTIONS = _go

        self.offline = False
        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), H)
        self.httpd.daemon_threads = True

    def start(self):
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start(); return self
    def stop(self):
        self.httpd.shutdown(); self.httpd.server_close()
