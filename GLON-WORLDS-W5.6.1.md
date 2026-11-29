# Glon Worlds W5.6.1 — Markdown-aware reply quotations

Status: **implemented and tested locally; not deployed**. Browser-only change
(`web/index.html`); no server, binary, storage or schema change.

## Problem

W5.6 stores a raw 120-byte excerpt of the parent message and rendered it as
plain text, so a quotation of a Markdown message showed `**Bold** and *italic*`
and the raw ``` fence.

## Decision: browser-only

The stored snapshot stays exactly as W5.6 wrote it: raw Markdown text, the
`[image]` / `[link preview]` / `[message]` labels, bounded to 120 bytes. A
restricted formatter runs in the browser when the quotation is drawn.

- The 120-byte stored limit is unchanged; no snapshot regeneration is needed.
- Older replies render with the new formatter automatically.
- Deployment is one UI asset: no service restart and no migration.
- Snapshot generation would only be needed to add media *flags* for parents
  that have both text and an image/preview; that is deliberately deferred (see
  Limitations).

## Rendering rules (quote only)

| Input | Quotation |
|---|---|
| `**bold**`, `*italic*`, `_italic_` | `<strong>` / `<em>` |
| `` `code` `` | `<code>` |
| Fenced ` ```lang ` | a chip `[code: lang]`; code lines are dropped |
| Fence with no language, or truncated ` ```gl ` | `[code]` / `[code: gl]` |
| `![alt](url)` | a chip `[image]` |
| `[label](url)` | the label as text; **no anchor** |
| Raw `<script>`, `<img …>` | visible text |
| `> quote`, `>> nested` | flattened text; one level only |
| Headings `#` | marker stripped |
| Lists (`-`, `1.`) | markers stripped; at most three items, then `…` |
| `[image]`, `[link preview]`, `[message]` | small chips |
| Multiple lines | joined with ` · ` |

No link, image, pre, list, blockquote or nested quotation element is ever
created. The quote is a button; nested interactive elements would also be
invalid HTML.

## Safety

- DOM construction only, all text through `createTextNode`/`textContent`.
- No `innerHTML`, no anchors, no images, no event attributes.
- Emphasis scanning is bounded by the 120-byte excerpt; unmatched or malicious
  delimiters render literally.
- The two-line limit remains: `.reply-quote-text` keeps
  `-webkit-line-clamp: 2`, with chips and inline formatting inside it.

## Interface

The quotation keeps its compact style: author in the accent colour, then the
formatted excerpt; chips are small, nowrap pills. The mobile grid and code-block
scrolling are unchanged.

## Tests

`tests/glon-worlds-w5.6/excerpt_ui.py` extracts the quoted renderer with markers
and runs it under Node with a DOM shim:

- bold/italic/inline code; fenced code with and without a language; truncated
  fence; prose followed by a fence;
- Markdown image, safe link, `javascript:` link, raw HTML;
- nested blockquote, headings, lists (three-item cap plus ellipsis), numbered
  lists;
- `[image]` / `[link preview]` placeholders; Unicode (emoji, accented);
- unclosed emphasis and `snake_case`;
- every case asserts no `<a>`, `<img>`, `<script>`, `<blockquote>`, `<pre>`,
  `<ul>` or `<ol>` is produced.

`make w5.6-test` also runs the W5.6 server suite. W5.5, W5.3, W5.4A/B, W5.1,
`make test`, profile checks and frozen S1 are re-run for the milestone.

## Limitations

- Media placeholders are those the snapshot already contains. A parent with
  both text and an image/preview quotes the text only; adding explicit media
  flags would require a server-side snapshot change and a restart, which is not
  justified for this visual fix.
- A fence whose opening line is cut by the 120-byte limit may show a shortened
  language label (for example `[code: gl]`); the code itself is never shown.
- Links are rendered as labels without targets inside a quotation; the quote
  itself navigates to the original message.
- The excerpt is still a byte-bounded snapshot; formatting cannot restore text
  that was cut.

## Deployment

UI-only: replace `/var/lib/glon-worlds/web/index.html` (and the `/opt` source
copy) with the new asset. The app reads it per request, so no restart and no
migration are required. Rollback restores the previous `index.html`.
