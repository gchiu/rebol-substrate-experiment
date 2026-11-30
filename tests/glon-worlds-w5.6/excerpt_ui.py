#!/usr/bin/env python3
"""GLON-WORLDS-W5.6.1: compact Markdown-aware reply excerpts (DOM only)."""

import json
import pathlib
import re
import shutil
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
HTML = ROOT / "examples" / "glon-worlds-g3b" / "web" / "index.html"
START = "/* ==== W5.6.1 REPLY EXCERPT RENDERER"
END = "/* ==== END W5.6.1 REPLY EXCERPT RENDERER ==== */"

SHIM = r"""
"use strict";
class TextNode { constructor(t) { this.kind = "text"; this.text = String(t); } }
class El {
  constructor(tag) {
    this.kind = "el"; this.tag = tag; this.children = []; this.attrs = {};
    this.className = ""; this._text = "";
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
  append() { for (let i = 0; i < arguments.length; i++) this.children.push(arguments[i]); }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  addEventListener() {}
}
const document = {
  createElement: t => new El(t),
  createTextNode: t => new TextNode(t)
};
const navigator = {};
function esc(s) {
  return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;")
    .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}
function ser(n) {
  if (n.kind === "text") return esc(n.text);
  const attrs = Object.assign({}, n.attrs);
  if (n.className) attrs.class = n.className;
  const keys = Object.keys(attrs).sort();
  const a = keys.map(k => " " + k + '="' + esc(attrs[k]) + '"').join("");
  return "<" + n.tag + a + ">" + esc(n._text) +
    n.children.map(ser).join("") + "</" + n.tag + ">";
}
module.exports = { ser };
"""


def fail(msg):
    print("FAIL:", msg)
    raise SystemExit(1)


def ok(msg):
    print("PASS:", msg)


def render_cases(cases):
    text = HTML.read_text()
    start = text.find(START)
    end = text.find(END)
    if start < 0 or end <= start:
        fail("W5.6.1 reply-excerpt markers not found")
    node = shutil.which("node")
    if not node:
        fail("node is required for DOM excerpt tests")
    td = pathlib.Path(tempfile.mkdtemp(prefix="w561-"))
    try:
        (td / "excerpt.js").write_text(text[start:end + len(END)])
        (td / "harness.js").write_text(
            SHIM + r"""
const fs = require("fs");
const code = fs.readFileSync(process.argv[2], "utf8");
const api = new Function("document", "navigator", "setTimeout",
  code + "\nreturn { appendReplyExcerpt: appendReplyExcerpt };")(
  document, navigator, function () {});
const cases = JSON.parse(fs.readFileSync(0, "utf8"));
const out = cases.map(c => {
  const el = document.createElement("div");
  api.appendReplyExcerpt(el, c.text);
  return { name: c.name, html: ser(el) };
});
process.stdout.write(JSON.stringify(out));
""")
        proc = subprocess.run(
            [node, str(td / "harness.js"), str(td / "excerpt.js")],
            input=json.dumps(cases), text=True, capture_output=True, timeout=60)
        if proc.returncode != 0:
            fail("node excerpt renderer failed: " + proc.stderr[:600])
        return {r["name"]: r["html"] for r in json.loads(proc.stdout)}
    finally:
        shutil.rmtree(td, ignore_errors=True)


def main():
    cases = [
        ("plain", "hello world"),
        ("bold-italic", "**Bold** and *italic*"),
        ("inline-code", "use `x < y` now"),
        ("fence-glon", "```glon\nrepeat i 3 [\n    print i\n]\n```"),
        ("fence-none", "```\nplain <tag>\n```"),
        ("text-fence", "see this\n```python\nprint(1)\n```"),
        ("truncated-fence", "```gl"),
        ("image-md", "![alt text](https://example.com/i.png)"),
        ("link", "[docs](https://example.com/x)"),
        ("js-link", "[click](javascript:alert(1))"),
        ("html", "<script>alert(1)</script>"),
        ("nested-quote", "> > nested quote"),
        ("list", "- a\n- b\n- c\n- d\n- e"),
        ("numbered", "1. one\n2. two"),
        ("placeholders", "[image]"),
        ("preview", "[link preview]"),
        ("unicode", "**\U0001F600 caf\u00e9**"),
        ("unclosed", "**bold and more"),
        ("ident", "snake_case_name"),
        ("heading", "## Heading text"),
    ]
    r = render_cases([{"name": n, "text": t} for n, t in cases])

    def has(name, needle):
        if needle not in r[name]:
            fail(f"{name}: expected {needle!r} in {r[name][:300]!r}")

    def hasnt(name, needle):
        if needle in r[name]:
            fail(f"{name}: unexpected {needle!r} in {r[name][:300]!r}")

    has("plain", "hello world")
    has("bold-italic", "<strong>Bold</strong>")
    has("bold-italic", "<em>italic</em>")
    has("inline-code", "<code>x &lt; y</code>")
    has("fence-glon", '<span class="quote-chip">[code: glon]</span>')
    hasnt("fence-glon", "repeat")
    hasnt("fence-glon", "print")
    has("fence-none", '<span class="quote-chip">[code]</span>')
    has("text-fence", "see this")
    has("text-fence", "[code: python]")
    hasnt("text-fence", "print")
    has("truncated-fence", "[code: gl]")
    has("image-md", '<span class="quote-chip">[image]</span>')
    hasnt("image-md", "<img")
    has("link", "docs")
    hasnt("link", "<a ")
    has("js-link", "click")
    hasnt("js-link", "javascript")
    hasnt("js-link", "href")
    has("html", "&lt;script&gt;alert(1)&lt;/script&gt;")
    hasnt("html", "<script")
    has("nested-quote", "nested quote")
    hasnt("nested-quote", "<blockquote")
    has("list", "a")
    has("list", "c")
    has("list", "\u2026")
    hasnt("list", "e")
    has("numbered", "one")
    has("numbered", "two")
    has("placeholders", '<span class="quote-chip">[image]</span>')
    has("preview", '<span class="quote-chip">[link preview]</span>')
    has("unicode", "<strong>\U0001F600 caf\u00e9</strong>")
    has("unclosed", "**bold and more")
    hasnt("unclosed", "<strong>")
    has("ident", "snake_case_name")
    hasnt("ident", "<em>")
    has("heading", "Heading text")
    hasnt("heading", "#")

    for name, html in r.items():
        for bad in ("<a ", "<img", "<script", "<blockquote", "<pre", "<ul", "<ol"):
            if bad in html:
                fail(f"{name}: forbidden element {bad!r} in {html[:200]!r}")

    text = HTML.read_text()
    css = (HTML.parent / "app.css").read_text()
    for marker in ("appendReplyExcerpt(text", "function appendQuoteChip"):
        if marker not in text:
            fail(f"UI marker missing: {marker!r}")
    for marker in ("-webkit-line-clamp: 2", ".quote-chip"):
        if marker not in css:
            fail(f"UI CSS marker missing: {marker!r}")
    if "textContent = String(reply.text" in text:
        fail("reply excerpt still uses raw textContent")
    if re.search(r"\.(?:innerHTML|outerHTML)\s*=|insertAdjacentHTML\s*\(", text):
        fail("reply excerpt code uses HTML string interpolation")
    ok("reply excerpts render bold, italic, inline code and chips safely")
    ok("fenced code, images, links, quotes and lists are summarised")
    ok("malicious Markdown cannot create elements or links")
    ok("two-line clamp and DOM-only construction are preserved")
    print("W5.6.1_EXCERPT PASS")


if __name__ == "__main__":
    main()
