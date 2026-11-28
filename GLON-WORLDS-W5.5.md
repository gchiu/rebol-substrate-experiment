# Glon Worlds W5.5 — safe Markdown and code formatting

Status: **implemented and tested locally; not deployed**. No host extension was
added; the change is confined to the served browser asset plus tests and build
metadata. Message storage, the 4 KiB JSON limit, authentication, CSRF, media
access and webpage previews are unchanged.

## Scope

- Bold, italic, headings (H1–H6), unordered and numbered lists (nested up to
  three levels), blockquotes, inline code, fenced code blocks with an optional
  language label, Markdown links, paragraphs and line breaks.
- Readable code blocks: preserved indentation, horizontal scrolling, Copy
  button, and a small built-in highlighter for Glon, REBOL, C, Python,
  JavaScript and shell.
- The original Markdown source remains the stored message text; rendering is a
  browser-only presentation step. Existing plain-text messages render as before
  (paragraphs, line breaks, safe auto-links).
- No raw HTML, no script execution, no `innerHTML`.

## Architecture

### Why client-side and DOM-only

The W3 client already renders untrusted message text with text nodes and safe
anchors. W5.5 extends that path:
`messageElement()` calls `appendMarkdown(body, m.text)` instead of
`appendTextWithLinks`, and the renderer builds DOM nodes directly.

- No new host capability, no C change and no storage change. The Glon app and
  `messages.ndjson` are byte-identical in shape.
- Rendering cannot execute submitted code: the output is elements
  (`p`, `strong`, `em`, `h1`–`h6`, `ul`, `ol`, `li`, `blockquote`, `code`,
  `pre`, `a`, `br`, `span`) and text nodes only.
- Every label, code line and URL is inserted with `textContent` or
  `createTextNode`. The asset contains no `innerHTML`/`outerHTML` assignment
  and no `insertAdjacentHTML`.

### Renderer pipeline (`examples/glon-worlds-g3b/web/index.html`)

The code lives between `/* ==== W5.5 MARKDOWN RENDERER ... */` and
`/* ==== END W5.5 MARKDOWN RENDERER ==== */` so tests can extract it verbatim
and run it under Node with a small DOM shim.

1. **Block pass** (`mdRender`): line scanner for fenced code, ATX headings,
   blockquotes, list items and paragraphs; blank lines separate blocks.
2. **Inline pass** (`mdAppendInline`): backslash escapes, inline code, bold
   (`**`), italic (`*` or `_`), and `[label](url)`; remaining text is passed to
   the existing `appendTextWithLinks` auto-linker. Newlines become `<br>`, so
   chat line breaks survive.
3. **Code blocks** (`mdCodeBlock`): a header with the language label and a Copy
   button, then `<pre><code>`; optional highlighting (`mdHighlight`) emits
   `span.hl-*` tokens.
4. **Copy** (`mdCopyCode`): `navigator.clipboard.writeText` with a hidden
   textarea/`execCommand` fallback; the copied text is the plain source.

The renderer is one inline block; there is no external library or CDN.

### Complexity and output bounds

- Messages are already capped at 1,024 bytes by the app and the 4 KiB JSON
  limit is unchanged.
- Inline nesting depth ≤ 3; list nesting ≤ 3 levels.
- At most 400 logical lines and 3,000 created elements per message; the scanner
  stops adding blocks after that.
- Emphasis/links are scanned with bounded lookahead (200/400 chars), so
  pathological `*`/`[` runs cannot backtrack exponentially.
- A 200-line emphasis bomb is asserted to stay under 400 KB of output.

## Security model

- **No raw HTML:** `<`, `>` and `&` are text. `<script>`, `<img onerror=…>` and
  similar payloads render as visible text.
- **URL allowlist:** Markdown link targets must be absolute `http://` or
  `https://`, 1–2048 bytes, with no whitespace or control characters.
  `javascript:`, `data:`, `vbscript:`, `file:`, `ftp:`, protocol-relative and
  malformed URLs are dropped; only the label text remains.
- **Link hardening:** every anchor gets `target="_blank"` and
  `rel="noopener noreferrer"`; auto-links use the same path.
- **No DOM XSS:** no HTML parsing, no `innerHTML`, no `eval`, no event-handler
  attributes. The only constructed attribute values are the sanitised URL and
  fixed class names.
- **No execution:** fenced code is displayed and copied only.
- Existing authentication, CSRF, media authorisation, preview SSRF protections
  and the 4 KiB/64 KiB body limits are untouched.

## Interface

The compact W5.3 layout is preserved: tight paragraph/list/heading margins and
inline code styling keep short messages one or two lines. Code blocks are the
only elements that expand: `pre` scrolls horizontally and vertically (max
height 60vh), with a compact header. Inline images, preview cards, timestamps,
date separators, polling, pagination and the mobile layout are unchanged.

## Highlighting

Language aliases map to: Glon, REBOL, C, Python, JavaScript and shell.
Highlighting is a token scanner over comments, strings, numbers, keywords,
C preprocessor lines and shell variables. Unknown or absent languages render
plain monospaced text. Tokenisation is bounded by the message size and never
alters the text (copying returns the original source).

## Tests

`tests/glon-worlds-w5.5/markdown.py` (`make w5.5-test`):

- 33 rendering cases: every block and inline construct, each highlight
  language, nested lists, line breaks, empty input, unclosed fences, unbalanced
  emphasis, escaping, raw HTML, malicious URLs (`javascript:`, `data:`, `ftp:`,
  protocol-relative, spaces), long lines and a pathological bomb.
- Static checks: renderer markers present, `appendMarkdown` wired into
  `messageElement`, no HTML-string assignment in the asset.
- Real server on a non-production port with a temporary database: Markdown
  source stored and returned unchanged, on-disk NDJSON equality, two-client
  `after` polling, 4 KiB 413 regression, served asset contains the renderer.

Node is required for the DOM rendering half; the repository's Node (v24) runs
it with a minimal DOM shim.

### Regression status (this environment)

W5.5, W5.4B preview, W5.4A media/limit, W5.3 UI, W5.1 pilot, `make test`,
`make profile-check` (8 profiles) and frozen S1 all pass. The W5.3 UI test was
updated to assert the new renderer marker and to detect real HTML-string usage
rather than the word `innerHTML` in a comment.

## Pre-deployment review (2026-11-28)

Focused review of `4c8c9a0c` found two confirmed plain-text readability defects,
both fixed before packaging:

1. **URLs containing `_` or `*` were split.** Inline emphasis ran before
   auto-linking, so `https://example.com/a_b_c` became a shortened link plus
   `<em>b</em>`. URLs are now recognised and consumed as a single token before
   emphasis.
2. **Intraword underscores were emphasised.** `snake_case_name` rendered as
   `snake<em>case</em>name`. Underscore emphasis now follows the CommonMark
   intraword rule (opening `_` must not follow an alphanumeric; closing `_` must
   not precede one), and an opening delimiter followed by whitespace is literal.

Also verified:

- Code copying returns the exact source (blank lines, indentation and tabs
  included), and the Copy button works through a mocked clipboard.
- A quoted `onmouseover` in a link target stays inside the escaped `href`
  value and cannot create a new attribute.
- Images and previews are still appended after the rendered text.
- The browser asset is read per request (`gw/read-asset`), so replacing
  `web/index.html` takes effect without restarting the service; there is no
  database migration and no binary change.

## Performance

Rendering is per message per history render and linear in message bytes; the
1024-byte message cap bounds it. Highlighting runs only for fenced blocks.
No measurable effect on polling or the server was observed; the server payload
is unchanged (the source text is sent as before).

## Limitations

- Not full CommonMark: no tables, reference-style links, task lists, setext
  headings, images inside Markdown, HTML blocks, footnotes or autolink
  extensions. Markdown images are intentionally not supported (attachments use
  W5.4A); `![](url)` renders as text/links.
- Emphasis uses a pragmatic scanner; pathological mixed delimiters may render
  literally rather than as emphasis.
- Nested blockquotes and list-in-blockquote are flattened to inline text.
- Highlighting is lexical and approximate; it is not a parser and unknown
  languages are not coloured.
- Rendering the full history re-renders all loaded messages on each render call;
  the existing message cap and page size keep this bounded.
- The copied text is the raw code, not the highlighted markup.

## Files

- `examples/glon-worlds-g3b/web/index.html` — renderer, styles, message wiring.
- `tests/glon-worlds-w5.5/markdown.py` — rendering, security, persistence tests.
- `tests/glon-worlds-w5.3/ui.py` — updated safety/marker assertions.
- `Makefile` — `w5.5-test` target.
