#!/usr/bin/env python3
"""GLON-WORLDS-W5.5: safe Markdown rendering, code blocks and persistence."""

import http.client
import json
import os
import pathlib
import re
import shutil
import signal
import socket
import ssl
import subprocess
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
GLON = ROOT / "glon"
CERT = ROOT / "tests" / "https-g1" / ".cert" / "server.pem"
APP = ROOT / "examples" / "glon-worlds-g3b" / "server.glon"
HTML = ROOT / "examples" / "glon-worlds-g3b" / "web" / "index.html"
LIBS = [str(ROOT / "modules" / "web.glon"), str(ROOT / "modules" / "json.glon")]
HOST, PORT = "127.0.0.1", 8573
START = "/* ==== W5.5 MARKDOWN RENDERER"
END = "/* ==== END W5.5 MARKDOWN RENDERER ==== */"

SHIM = r"""
"use strict";
class TextNode {
  constructor(t) { this.kind = "text"; this.text = String(t); }
}
class El {
  constructor(tag) {
    this.kind = "el"; this.tag = tag; this.children = []; this.attrs = {};
    this.className = ""; this._text = ""; this.listeners = {};
    const self = this;
    this.classList = { add(c) {
      self.className = self.className ? self.className + " " + c : c;
    } };
  }
  set textContent(v) { this.children = []; this._text = String(v); }
  get textContent() {
    return this._text + this.children.filter(c => c.kind === "text")
      .map(c => c.text).join("");
  }
  append() {
    for (let i = 0; i < arguments.length; i++) this.children.push(arguments[i]);
  }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  addEventListener(type, fn) { this.listeners[type] = fn; }
  remove() {}
  select() {}
}
const document = {
  createElement: t => new El(t),
  createTextNode: t => new TextNode(t),
  body: new El("body"),
  execCommand: () => false
};
const navigator = { clipboard: { writeText(t) {
  globalThis.__copied = String(t);
  return Promise.resolve();
} } };
function esc(s) {
  return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;")
    .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}
const PROPS = ["href", "target", "rel", "type", "value", "src", "alt", "title"];
function ser(n) {
  if (n.kind === "text") return esc(n.text);
  const attrs = Object.assign({}, n.attrs);
  if (n.className) attrs.class = n.className;
  for (const p of PROPS) {
    if (n[p] !== undefined && n[p] !== null && n[p] !== "") attrs[p] = String(n[p]);
  }
  const keys = Object.keys(attrs).sort();
  const a = keys.map(k => " " + k + '="' + esc(attrs[k]) + '"').join("");
  if (n.tag === "br") return "<br>";
  return "<" + n.tag + a + ">" + esc(n._text) +
    n.children.map(ser).join("") + "</" + n.tag + ">";
}
module.exports = { document, esc, ser };
"""


def fail(msg):
    print("FAIL:", msg)
    raise SystemExit(1)


def ok(msg):
    print("PASS:", msg)


def renderer_source():
    text = HTML.read_text()
    start = text.find(START)
    end = text.find(END)
    if start < 0 or end < 0 or end <= start:
        fail("W5.5 renderer markers not found in index.html")
    return text[start:end + len(END)]


def render_cases(cases):
    node = shutil.which("node")
    if not node:
        fail("node is required for DOM rendering tests")
    td = pathlib.Path(tempfile.mkdtemp(prefix="w55-md-"))
    try:
        (td / "renderer.js").write_text(renderer_source())
        (td / "harness.js").write_text(
            SHIM + r"""
const fs = require("fs");
const code = fs.readFileSync(process.argv[2], "utf8");
const api = new Function("document", "navigator", "setTimeout",
  code + "\nreturn { mdRender: mdRender };")(
  document, navigator, function () {});
const cases = JSON.parse(fs.readFileSync(0, "utf8"));
function find(node, cls) {
  if (node.kind !== "el") return null;
  if ((node.className || "").split(" ").indexOf(cls) >= 0) return node;
  for (const c of node.children) {
    const hit = find(c, cls);
    if (hit) return hit;
  }
  return null;
}
const out = cases.map(c => {
  globalThis.__copied = null;
  const el = document.createElement("div");
  api.mdRender(el, c.text);
  const btn = find(el, "code-copy");
  if (btn && btn.listeners.click) btn.listeners.click();
  return { name: c.name, html: ser(el), copied: globalThis.__copied };
});
process.stdout.write(JSON.stringify(out));
""")
        proc = subprocess.run(
            [node, str(td / "harness.js"), str(td / "renderer.js")],
            input=json.dumps(cases), text=True, capture_output=True,
            timeout=60)
        if proc.returncode != 0:
            fail("node renderer failed: " + proc.stderr[:800])
        return json.loads(proc.stdout)
    finally:
        shutil.rmtree(td, ignore_errors=True)


def test_rendering():
    cases = [
        ("plain", "hello world"),
        ("lines", "one\ntwo"),
        ("bold", "a **bold** move"),
        ("italic", "an *italic* and _another_ word"),
        ("heading", "# Title\n## Sub\n### Deep"),
        ("ul", "- one\n- two\n- three"),
        ("ol", "1. one\n2. two\n10. ten"),
        ("nested", "- a\n  - b\n    - c\n- d"),
        ("quote", "> quoted **text**\n> second line"),
        ("inline-code", "run `x < y && z` now"),
        ("fence", "```python\ndef f(x):\n    return x + 1\n```"),
        ("fence-glon", "```glon\nrepeat i 3 [ print i ]\n```"),
        ("fence-rebol", "```rebol\nprint \"hi\"\n```"),
        ("fence-c", "```c\n#include <stdio.h>\nint main(void) { return 0; }\n```"),
        ("fence-js", "```javascript\nconst x = `a`;\nfunction f() { return 1; }\n```"),
        ("fence-shell", "```sh\nfor f in *.txt; do echo \"$f\"; done\n```"),
        ("fence-no-lang", "```\nplain <tag> & text\n```"),
        ("fence-blank", "```\nline1\n\n    indented\n\ttabbed\n```"),
        ("link", "see [docs](https://example.com/a?b=1&c=2) now"),
        ("autolink", "see https://example.com/path?q=1 ok"),
        ("url-underscore", "see https://example.com/a_b_c?x=1 now"),
        ("url-star", "https://example.com/a*b*c"),
        ("ident", "call snake_case_name here"),
        ("space-em", "a * b * c"),
        ("bold-ident", "**snake_case_name**"),
        ("quote-url", '[x](https://e.com/"onmouseover="alert(1))'),
        ("escape", r"\*not italic\* and \`not code\`"),
        ("raw-html", "<img src=x onerror=alert(1)> <script>alert(1)</script>"),
        ("js-url", "[click](javascript:alert(1))"),
        ("data-url", "[click](data:text/html,<b>x</b>)"),
        ("ftp-url", "[click](ftp://example.com/x)"),
        ("proto-rel", "[click](//example.com/x)"),
        ("space-url", "[click](https://e.com/a b)"),
        ("unclosed-fence", "```python\nprint(1)"),
        ("unbalanced", "**bold and more"),
        ("deep-em", "*" * 40 + "x" + "*" * 40),
        ("empty", ""),
        ("long-line", "```c\n" + "int x = 1; " * 40 + "\n```"),
        ("html-fence", "```\n<script>alert(1)</script>\n```"),
    ]
    rendered = {r["name"]: r for r in render_cases(
        [{"name": n, "text": t} for n, t in cases])}
    results = {name: r["html"] for name, r in rendered.items()}

    def has(name, needle):
        if needle not in results[name]:
            fail(f"{name}: expected {needle!r} in {results[name][:300]!r}")

    def hasnt(name, needle):
        if needle in results[name]:
            fail(f"{name}: unexpected {needle!r} in {results[name][:300]!r}")

    has("plain", "<p>hello world</p>")
    has("lines", "one<br>two")
    has("bold", "<strong>bold</strong>")
    has("italic", "<em>italic</em>")
    has("italic", "<em>another</em>")
    has("heading", "<h1>Title</h1><h2>Sub</h2><h3>Deep</h3>")
    has("ul", '<ul class="md-list"><li>one</li><li>two</li><li>three</li></ul>')
    has("ol", '<ol class="md-list"><li>one</li><li>two</li><li>ten</li></ol>')
    has("nested", '<li>a<ul class="md-list"><li>b<ul class="md-list">'
                  '<li>c</li></ul></li></ul></li>')
    has("quote", "<blockquote>quoted <strong>text</strong><br>second line</blockquote>")
    has("inline-code", "<code>x &lt; y &amp;&amp; z</code>")
    has("fence", '<span class="code-lang">python</span>')
    has("fence", '<button aria-label="Copy code" class="code-copy" type="button">Copy</button>')
    has("fence", '<code class="lang-python"><span class="hl-keyword">def</span>')
    has("fence", "    <span class=\"hl-keyword\">return</span>")
    has("fence-glon", '<span class="code-lang">glon</span>')
    has("fence-glon", 'class="hl-keyword">repeat</span>')
    has("fence-rebol", '<span class="code-lang">rebol</span>')
    has("fence-c", '<span class="code-lang">c</span>')
    has("fence-c", 'class="hl-meta">#include</span>')
    has("fence-js", '<span class="code-lang">javascript</span>')
    has("fence-shell", '<span class="code-lang">sh</span>')
    has("fence-shell", 'class="hl-keyword">for</span>')
    has("fence-no-lang", '<span class="code-lang">text</span>')
    has("fence-no-lang", "plain &lt;tag&gt; &amp; text")
    has("link", 'href="https://example.com/a?b=1&amp;c=2"')
    has("link", 'rel="noopener noreferrer" target="_blank">docs</a>')
    has("autolink", 'href="https://example.com/path?q=1"')
    has("url-underscore", 'href="https://example.com/a_b_c?x=1"')
    hasnt("url-underscore", "<em>")
    has("url-star", 'href="https://example.com/a*b*c"')
    hasnt("url-star", "<em>")
    has("ident", "snake_case_name")
    hasnt("ident", "<em>")
    has("space-em", "a * b * c")
    hasnt("space-em", "<em>")
    has("bold-ident", "<strong>snake_case_name</strong>")
    has("escape", "*not italic*")
    has("escape", "`not code`")
    hasnt("escape", "<em>")
    hasnt("raw-html", "<img")
    hasnt("raw-html", "<script")
    has("raw-html", "&lt;script&gt;alert(1)&lt;/script&gt;")
    hasnt("js-url", "javascript:")
    hasnt("data-url", "data:")
    hasnt("ftp-url", "ftp:")
    hasnt("proto-rel", "href=")
    hasnt("space-url", 'href="https://e.com/a b"')
    has("space-url", "b)")
    has("unclosed-fence", '<span class="code-lang">python</span>')
    has("unclosed-fence", "print(")
    has("unbalanced", "**bold and more")
    hasnt("unbalanced", "<strong>")
    has("deep-em", "x")
    has("empty", "")
    has("long-line", '<pre><code class="lang-c">')
    has("html-fence", "&lt;script&gt;alert(1)&lt;/script&gt;")
    hasnt("html-fence", "<script")
    has("fence-blank", "line1\n\n    indented\n\ttabbed")
    has("quote-url", "&quot;onmouseover=&quot;")
    if results["quote-url"].count("<a ") != 1:
        fail("quoted URL created more than one anchor")
    if rendered["fence"]["copied"] != "def f(x):\n    return x + 1":
        fail("copy button did not return the exact fenced source: "
             + repr(rendered["fence"]["copied"]))
    if rendered["fence-no-lang"]["copied"] != "plain <tag> & text":
        fail("copy button altered plain code text")
    if rendered["fence-blank"]["copied"] != "line1\n\n    indented\n\ttabbed":
        fail("copy button lost blank lines, indentation or tabs")

    # Bounded complexity: 400 lines of nested emphasis must not explode.
    bomb = [{"name": "bomb", "text": "\n".join("*a* " * 20 for _ in range(200))}]
    out = render_cases(bomb)[0]["html"]
    if len(out) > 400000:
        fail(f"renderer output is not bounded: {len(out)} bytes")
    ok("Markdown blocks, inline spans, code highlighting and links render")
    ok("malicious URLs and raw HTML never become active markup")
    ok("malformed and pathological input is contained")


def test_static_security():
    text = HTML.read_text()
    if re.search(r"\.(?:innerHTML|outerHTML)\s*=|insertAdjacentHTML\s*\(", text):
        fail("index.html uses HTML string interpolation")
    if "appendMarkdown(body" not in text:
        fail("messageElement does not use the Markdown renderer")
    if "mdSafeUrl" not in text:
        fail("link sanitiser missing")
    for marker in ("overflow-x: auto", ".code-block pre", "max-height: 60vh",
                   "tab-size: 4",
                   ".message .text.md { white-space: normal; }"):
        if marker not in text:
            fail(f"layout marker missing: {marker!r}")
    i_md = text.find("appendMarkdown(body")
    i_img = text.find("appendImage(body")
    i_prev = text.find("appendPreview(body")
    if not (0 <= i_md < i_img < i_prev):
        fail("images/previews are no longer appended after message text")
    ok("UI uses DOM construction only and routes message text through appendMarkdown")
    ok("compact layout CSS and image/preview ordering are preserved")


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


def account(name):
    st, _, body = request(
        "POST", "/api/auth/register",
        json.dumps({"username": name, "password": "password123",
                    "display_name": name.title()}),
        {"Content-Type": "application/json"})
    if st not in (201, 409):
        fail(f"registration failed: {st} {body[:160]!r}")
    st, h, body = request(
        "POST", "/api/auth/login",
        json.dumps({"username": name, "password": "password123"}),
        {"Content-Type": "application/json"})
    if st != 200:
        fail(f"login failed: {st} {body[:160]!r}")
    return h.get("Set-Cookie", "").split(";", 1)[0], json.loads(body)["csrf"]


def test_server():
    subprocess.run([str(ROOT / "tests" / "https-g1" / "make-cert.sh")],
                   check=True, stdout=subprocess.DEVNULL)
    td = pathlib.Path(tempfile.mkdtemp(prefix="w55-srv-"))
    io_root = td / "io"
    (io_root / "web").mkdir(parents=True)
    shutil.copyfile(HTML, io_root / "web" / "index.html")
    app = APP.read_text().replace("gw/port: 8443", "gw/port: %d" % PORT)
    app_path = td / "server.glon"
    app_path.write_text(app)
    out = open(td / "server.log", "a+")
    proc = subprocess.Popen(
        [str(GLON), "--http-tasks", "--http-threads", "3",
         "--http-bind", HOST, "--http-cert", str(CERT),
         "--io-root", str(io_root), "--allow-file-read", "--allow-file-write",
         "--http-timeout-ms", "30000", "--http-max-body", "4096"] + LIBS +
        [str(app_path)],
        cwd=str(ROOT), stdout=out, stderr=subprocess.STDOUT, text=True,
        start_new_session=True)
    try:
        if not wait_port():
            fail("server did not start: " + pathlib.Path(out.name).read_text()[-500:])

        source = ("# Release notes\n\n**bold** and *italic* with `code`.\n\n"
                  "1. first\n2. second\n\n- bullet\n\n> quote\n\n"
                  "```glon\nrepeat i 3 [\n    print i\n]\n```\n\n"
                  "[docs](https://example.com/docs) and https://example.com/auto")
        a_cookie, a_csrf = account("mduser_a")
        b_cookie, b_csrf = account("mduser_b")
        st, _, body = request(
            "POST", "/api/messages",
            json.dumps({"text": source, "group": "general", "csrf": a_csrf}),
            {"Content-Type": "application/json", "X-CSRF-Token": a_csrf,
             "Cookie": a_cookie})
        if st != 201:
            fail(f"markdown message send failed: {st} {body[:200]!r}")
        sent = json.loads(body)
        if sent.get("text") != source:
            fail("stored message text differs from the Markdown source")
        ok("Markdown source is stored unchanged on send")

        st, _, body = request("GET", "/api/messages?latest=5",
                              headers={"Cookie": a_cookie})
        data = json.loads(body)
        msgs = data.get("messages") or []
        if not msgs or msgs[-1].get("text") != source:
            fail("history did not return the original Markdown source")
        last_id = msgs[-1]["id"]

        st, _, body = request("GET", "/api/messages?latest=5",
                              headers={"Cookie": b_cookie})
        data = json.loads(body)
        seen = data.get("messages") or []
        if not seen or seen[-1].get("text") != source:
            fail("second client did not see the same stored source")
        cursor = seen[-1]["id"]

        st, _, body = request(
            "POST", "/api/messages",
            json.dumps({"text": "second **client** poll", "group": "general",
                        "csrf": a_csrf}),
            {"Content-Type": "application/json", "X-CSRF-Token": a_csrf,
             "Cookie": a_cookie})
        if st != 201:
            fail(f"second message failed: {st}")
        st, _, body = request("GET", "/api/messages?after=%s" % cursor,
                              headers={"Cookie": b_cookie})
        data = json.loads(body)
        polled = data.get("messages") or []
        if not polled or polled[-1].get("text") != "second **client** poll":
            fail("second client did not receive the new message by after-cursor")
        ok("history and two-client polling preserve the Markdown source")

        ndjson = io_root / "messages.ndjson"
        found = any(json.loads(line).get("text") == source
                    for line in ndjson.read_text().splitlines() if line.strip())
        if not found:
            fail("on-disk NDJSON does not contain the original Markdown source")
        ok("persistence keeps the Markdown source on disk")

        st, _, body = request(
            "POST", "/api/messages",
            json.dumps({"text": "x" * 5000, "group": "general",
                        "csrf": a_csrf}),
            {"Content-Type": "application/json", "X-CSRF-Token": a_csrf,
             "Cookie": a_cookie})
        if st != 413:
            fail(f"4 KiB JSON limit no longer enforced: {st}")
        ok("ordinary 4 KiB JSON request limit remains in force")

        st, _, body = request("GET", "/", headers={})
        if st != 200 or b"W5.5 MARKDOWN RENDERER" not in body:
            fail("served UI does not contain the W5.5 renderer")
        if re.search(rb"\.(?:innerHTML|outerHTML)\s*=|insertAdjacentHTML\s*\(",
                     body):
            fail("served UI uses innerHTML")
        ok("served browser asset carries the safe renderer")

        # UI replacement must be visible without restarting the service.
        (io_root / "web/index.html").write_text(
            HTML.read_text() + "\n<!-- w55-hot-reload -->")
        st, _, body = request("GET", "/", headers={})
        if st != 200 or b"w55-hot-reload" not in body:
            fail("browser asset is cached; replacing it would need a restart")
        ok("browser asset is read per request; no restart is required")
    finally:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=8)
        except Exception:
            pass
        out.close()
        shutil.rmtree(td, ignore_errors=True)


def main():
    if not all(p.exists() for p in (GLON, CERT.parent, APP, HTML)):
        fail("missing binary, certificate, app or browser asset")
    test_rendering()
    test_static_security()
    test_server()
    print("W5.5_MARKDOWN PASS")


if __name__ == "__main__":
    main()
