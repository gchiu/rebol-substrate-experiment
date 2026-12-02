#!/usr/bin/env python3
"""GLON-WORLDS-W5.6-PWA: Caddy-served PWA assets, worker and app regressions.

The manifest, worker and icons are served by Caddy from deploy/glon-worlds/pwa.
This test checks those files and the unchanged Glon app; the Caddy routing
itself is verified on the target with tests/glon-worlds-w5.6-pwa/caddy_routes.sh.
"""

import http.client
import json
import os
import pathlib
import shutil
import signal
import socket
import ssl
import struct
import subprocess
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
K3 = pathlib.Path(os.environ.get("GLON_K3_ROOT", str(ROOT / "tests/support/glon-worlds-w5.7.3")))
GLON = ROOT / "glon"
CERT = ROOT / "tests" / "https-g1" / ".cert" / "server.pem"
APP = ROOT / "examples" / "glon-worlds-g3b" / "server.glon"
WEB = ROOT / "examples" / "glon-worlds-g3b" / "web"
PWA = K3 / "deploy" / "glon-worlds" / "pwa"
CADDYFILE = K3 / "deploy" / "glon-worlds" / "Caddyfile.worlds"
LIBS = [str(ROOT / "modules" / "web.glon"), str(ROOT / "modules" / "json.glon")]
HOST, PORT = "127.0.0.1", 8576


def fail(msg):
    print("FAIL:", msg)
    raise SystemExit(1)


def ok(msg):
    print("PASS:", msg)


def png_size(path):
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        fail(f"{path.name} is not a PNG")
    return struct.unpack(">II", data[16:24])


def test_static():
    manifest = json.loads((PWA / "manifest.webmanifest").read_text())
    if manifest.get("name") != "Glon Worlds" or manifest.get("short_name") != "Glon":
        fail("manifest names")
    if manifest.get("display") != "standalone":
        fail("manifest display")
    if manifest.get("start_url") != "/" or manifest.get("scope") != "/":
        fail("manifest start_url/scope")
    if manifest.get("theme_color") != "#10161d" or manifest.get("background_color") != "#10161d":
        fail("manifest colours")
    icons = {(i.get("sizes"), i.get("purpose")) for i in manifest.get("icons", [])}
    for size, purpose in (("192x192", "any"), ("512x512", "any"), ("512x512", "maskable")):
        if (size, purpose) not in icons:
            fail(f"manifest icon missing {size} {purpose}")
    if png_size(PWA / "icons" / "icon-192.png") != (192, 192):
        fail("192 icon size")
    if png_size(PWA / "icons" / "icon-512.png") != (512, 512):
        fail("512 icon size")
    if png_size(PWA / "icons" / "maskable-512.png") != (512, 512):
        fail("maskable icon size")
    ok("manifest fields, colours and 192/512/maskable PNG icons")

    html = (WEB / "index.html").read_text()
    for marker in ('rel="manifest" href="/manifest.webmanifest"',
                   'name="theme-color" content="#10161d"',
                   'rel="apple-touch-icon"',
                   'name="apple-mobile-web-app-capable"',
                   'navigator.serviceWorker.register("/sw.js")',
                   'postMessage({ type: "private-clear" })'):
        if marker not in html:
            fail(f"index marker missing: {marker!r}")
    ok("index references the manifest, theme colour and worker registration")
    for marker in ("/* ==== W5.6.1 REPLY EXCERPT RENDERER",
                   "function appendReplyExcerpt(",
                   "appendReplyExcerpt(text,"):
        if marker not in html:
            fail(f"W5.6.1 quotation renderer marker missing: {marker!r}")
    shell = PWA / "index.html"
    if not shell.is_file() or shell.read_bytes() != (WEB / "index.html").read_bytes():
        fail("deploy/glon-worlds/pwa/index.html is missing or differs from the app UI")
    ok("PWA shell retains its markers, matches the static shell and includes W5.6.1")

    server = (ROOT / "examples" / "glon-worlds-g3b" / "server.glon").read_text()
    for forbidden in ("gw/pwa-asset", "gw/serve-asset", "/manifest.webmanifest"):
        if forbidden in server:
            fail(f"server.glon still contains PWA serving code: {forbidden}")
    ok("server.glon is unchanged W5.6 (no PWA routes, no app restart)")

    caddy = CADDYFILE.read_text()
    for marker in ("handle @admin", "handle /manifest.webmanifest",
                   "handle /sw.js", "handle /icons/*", "@shell",
                   "method GET HEAD", "path / /index.html", "handle @shell",
                   'Cache-Control "no-store"', 'X-Content-Type-Options "nosniff"',
                   "/var/www/glon-worlds/pwa", "reverse_proxy https://127.0.0.1:8443"):
        if marker not in caddy:
            fail(f"Caddyfile marker missing: {marker!r}")
    ok("Caddyfile serves the static shell and PWA assets before the loopback proxy")


def wait_port(timeout=25.0):
    ctx = ssl._create_unverified_context()
    end = time.time() + timeout
    while time.time() < end:
        try:
            raw = socket.create_connection((HOST, PORT), timeout=0.3)
            raw.settimeout(0.5)
            ctx.wrap_socket(raw, server_hostname="localhost").close()
            return True
        except OSError:
            time.sleep(0.05)
    return False


def request(method, path, body=None, headers=None):
    ctx = ssl._create_unverified_context()
    c = http.client.HTTPSConnection(HOST, PORT, context=ctx, timeout=30)
    try:
        c.request(method, path, body=body, headers=dict(headers or {}))
        r = c.getresponse()
        return r.status, dict(r.getheaders()), r.read()
    finally:
        c.close()


def test_app():
    subprocess.run([str(ROOT / "tests" / "https-g1" / "make-cert.sh")],
                   check=True, stdout=subprocess.DEVNULL)
    td = pathlib.Path(tempfile.mkdtemp(prefix="w56pwa-"))
    io_root = td / "io"
    (io_root / "web").mkdir(parents=True)
    shutil.copyfile(WEB / "index.html", io_root / "web" / "index.html")
    shutil.copyfile(WEB / "app-admin.js", io_root / "web" / "app-admin.js")
    app = APP.read_text().replace("gw/port: 8443", "gw/port: %d" % PORT)
    app_path = td / "server.glon"
    app_path.write_text(app)
    out = open(td / "server.log", "a+")
    proc = subprocess.Popen(
        [str(GLON), "--host-bridge", "native", "--http-tasks", "--http-threads", "3",
         "--http-bind", HOST, "--http-cert", str(CERT),
         "--io-root", str(io_root), "--allow-file-read", "--allow-file-write",
         "--http-timeout-ms", "30000", "--http-max-body", "4096"] + LIBS +
        [str(app_path)],
        cwd=str(ROOT), stdout=out, stderr=subprocess.STDOUT, text=True,
        start_new_session=True)
    try:
        if not wait_port():
            fail("server did not start: " + pathlib.Path(out.name).read_text()[-400:])
        st, _, body = request("GET", "/")
        if st != 200 or b"manifest.webmanifest" not in body:
            fail("index not served with the manifest link")
        st, _, body = request("GET", "/app-admin.js")
        if st != 200 or b"loadAdminUsers" not in body:
            fail(f"external admin script not served: {st}")
        ok("app serves the external admin script")
        for path in ("/manifest.webmanifest", "/sw.js", "/icons/icon-192.png"):
            st, _, _ = request("GET", path)
            if st != 404:
                fail(f"{path} unexpectedly served by the app: {st}")
        st, _, _ = request("GET", "/api/messages")
        if st != 401:
            fail(f"API auth changed: {st}")
        st, _, _ = request("POST", "/api/messages", "x" * 5000,
                           {"Content-Type": "application/json"})
        if st != 413:
            fail(f"4 KiB limit changed: {st}")
        st, _, _ = request("GET", "/media/" + "a" * 32)
        if st != 401:
            fail(f"media auth changed: {st}")
        ok("app still serves the UI; PWA paths 404; API/media 401; 4 KiB 413")
    finally:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=8)
        except Exception:
            pass
        out.close()
        shutil.rmtree(td, ignore_errors=True)


SW_HARNESS = r"""
const fs = require("fs");
const vm = require("vm");
const code = fs.readFileSync(process.argv[2], "utf8");
const handlers = {};
let offline = false;
const store = new Map();
const cacheObj = (name) => ({
  addAll(urls) { for (const u of urls) store.set(name + "|" + (u.url || u), new ResponseStub(u.url || u)); },
  put(req, res) { store.set(name + "|" + req.url, res); },
  match(req) { return Promise.resolve(store.get(name + "|" + (req && req.url ? req.url : req)) || null); }
});
function ResponseStub(url, tag) {
  this.url = url; this.tag = tag || "current"; this.ok = true; this.type = "basic";
}
ResponseStub.prototype.clone = function () { return new ResponseStub(this.url); };
const caches = {
  open(name) { return Promise.resolve(cacheObj(name)); },
  match(url) { for (const [k, v] of store) { if (k.endsWith("|" + url)) return Promise.resolve(v); } return Promise.resolve(null); },
  keys() { return Promise.resolve([...new Set([...store.keys()].map(k => k.split("|")[0]))]); },
  delete(name) { for (const k of [...store.keys()]) if (k.startsWith(name + "|")) store.delete(k); return Promise.resolve(true); }
};
const self = {
  addEventListener(type, fn) { handlers[type] = fn; },
  skipWaiting() { return Promise.resolve(); },
  clients: { claim() { return Promise.resolve(); } },
  location: { origin: "https://worlds.example" }
};
const sandbox = {
  self, caches, console, Promise, URL, Set, ResponseStub,
  Request: function (url, opts) { this.url = url; this.opts = opts; },
  fetch: (req) => offline ? Promise.reject(new Error("offline"))
                        : Promise.resolve(new ResponseStub(req.url))
};
sandbox.globalThis = sandbox;
vm.createContext(sandbox);
vm.runInContext(code, sandbox);
function run(type, event) {
  const e = Object.assign({ waitUntil(p) { this._p = p; }, respondWith(p) { this.responded = p; } }, event);
  handlers[type](e);
  return e;
}
(async () => {
  const inst = run("install", {});
  await inst._p;
  const keys = [...store.keys()];
  const cacheName = keys.find(k => k.endsWith("|/manifest.webmanifest")).split("|")[0];
  if (!/^glon-worlds-static-w5\.7-c-4$/.test(cacheName)) throw new Error("cache name " + cacheName);
  for (const p of ["/", "/index.html", "/app.css", "/manifest.webmanifest", "/icons/icon-192.png", "/icons/icon-512.png", "/icons/maskable-512.png"])
    if (!keys.some(k => k.endsWith("|" + p))) throw new Error("precache missing " + p);
  for (const u of ["https://worlds.example/api/messages", "https://worlds.example/media/abc"]) {
    const e = run("fetch", { request: { method: "GET", url: u, mode: "cors" } });
    if (e.responded) throw new Error("intercepted " + u);
  }
  const post = run("fetch", { request: { method: "POST", url: "https://worlds.example/api/messages", mode: "cors" } });
  if (post.responded) throw new Error("intercepted POST");
  const nav = run("fetch", { request: { method: "GET", url: "https://worlds.example/", mode: "navigate" } });
  if (!nav.responded) throw new Error("navigation not handled");
  const navRes = await nav.responded;
  if (!navRes || navRes.url !== "https://worlds.example/") throw new Error("navigation failed");
  const st = run("fetch", { request: { method: "GET", url: "https://worlds.example/icons/icon-192.png", mode: "cors" } });
  if (!st.responded) throw new Error("static asset not handled");
  await st.responded;
  /* An installed W5.6-PWA client still has its old cache and stale shell. */
  store.set("glon-worlds-static-w5.6-pwa-1|/index.html",
            new ResponseStub("/index.html", "stale"));
  const act = run("activate", {}); await act._p;
  const live = [...new Set([...store.keys()].map(k => k.split("|")[0]))];
  if (live.includes("glon-worlds-static-w5.6-pwa-1"))
    throw new Error("old cache survived activation: " + live.join(","));
  const shell = await caches.match("/index.html");
  if (!shell || shell.tag !== "current")
    throw new Error("stale shell still served after activation");
  offline = true;
  const off = run("fetch", { request: { method: "GET", url: "https://worlds.example/", mode: "navigate" } });
  const offRes = await off.responded;
  if (!offRes || offRes.tag !== "current")
    throw new Error("offline navigation served a stale shell");
  offline = false;
  const msg = run("message", { data: { type: "private-clear" }, source: { postMessage() {} } }); await msg._p;
  console.log("SW_OK");
})().catch((e) => { console.error("SW_FAIL", e && e.stack || e); process.exit(1); });
"""


def test_worker():
    node = shutil.which("node")
    if not node:
        fail("node is required for the service-worker test")
    td = pathlib.Path(tempfile.mkdtemp(prefix="w56pwa-sw-"))
    try:
        harness = td / "harness.js"
        harness.write_text(SW_HARNESS)
        proc = subprocess.run([node, str(harness), str(PWA / "sw.js")],
                              capture_output=True, text=True, timeout=60)
        if proc.returncode != 0 or "SW_OK" not in proc.stdout:
            fail("service worker test: " + (proc.stderr or proc.stdout)[:600])
    finally:
        shutil.rmtree(td, ignore_errors=True)
    ok("service worker: versioned precache, navigation, static, API/media bypass")


def main():
    if not all(p.exists() for p in (GLON, CERT, APP, WEB / "index.html",
                                    PWA / "manifest.webmanifest", PWA / "sw.js",
                                    CADDYFILE)):
        fail("missing binary, certificate, app or PWA asset")
    test_static()
    test_app()
    test_worker()
    print("W5.6_PWA PASS")


if __name__ == "__main__":
    main()
