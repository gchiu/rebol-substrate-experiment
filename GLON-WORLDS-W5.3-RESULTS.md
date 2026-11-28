# Glon Worlds W5.3 — compact chat interface

Date: 2026-11-28
Branch: `integration/glon-worlds-w5.1`
Correction commit: `0a1560b29b888116a9d25f16266b62c11932b339`
Base: `b31d327` (timestamp fix present in development source)
Status: browser UI fixed locally and tested at the source/API level; not deployed
Frozen S1: `f90496c26dc45c7a387d8fc8639cd2781507d3d2`

## Interface changes

- Message cards were replaced by compact rows: local time, author and text on
  one grid line, with no per-message border/background card. Short messages
  occupy one line; multiline text keeps `pre-wrap`; long text and URLs wrap.
- Rows are about one text line high with small vertical padding, aiming for
  25–30 short rows in the visible desktop message area once history is loaded.
- Local day separators (`Today`, `Yesterday`, or a local date) are emitted when
  the calendar day changes. Message rows show local short time; the `<time>`
  element carries the full ISO value and a local-time `title`.
- `http://` and `https://` URLs become anchors created with
  `document.createElement`, `textContent`, `target="_blank"` and
  `rel="noopener noreferrer"`. No `innerHTML` is used anywhere.
- Message IDs remain internal in `row.dataset.id`; they are not displayed.
- The page is a `100dvh` flex layout: compact header, slim status strip, slim
  Load older/Refresh toolbar, scrollable conversation, composer at the bottom.
  The `general` group pill remains. Auth forms remain usable and scroll on small
  screens. A 40rem media query switches message rows to a wrapping flex layout.
- The message log is the scroll container. Polling appends new rows
  incrementally. It scrolls to the newest row only when the reader was already
  at the bottom; otherwise the viewport is left alone. `Load older` prepends and
  anchors the current reading position; `Refresh` returns to the newest rows.
- Initial latest-nine loading, older retrieval, deduplication, two-second
  polling, auth, CSRF, sessions and ordering are unchanged.

## Verification

No browser engine is installed on this host, so visual DOM layout and real
scrolling remain unverified. Source/API acceptance run:

- `make w5.3-ui-test`: **PASS** (compact layout, date separators, safe-link
  construction, internal IDs, scroll/polling markers, no `innerHTML`).
- W5.1 pilot: **PASS**, including timestamps, CSRF, latest/after pagination.
- W5, W4, W3, W2, W1, W0: **PASS**.
- G3G, G3H, JSON-J2-G3H: **PASS**.
- `make test`: **exit 0**.
- `make profile-check`: **PASS** (8 profiles).
- `./check-frozen-s1.sh`: **PASS**.

Manual browser acceptance checklist:
`tests/glon-worlds-w5.3/MANUAL-BROWSER-ACCEPTANCE.md`.

## Remaining limitations / unverified

- No real-browser execution was available. Compact row density, date separator
  appearance, wrapping, actual scroll anchoring, link clicks and mobile layout
  remain unverified until the manual checklist is run.
- Initial load still fetches only the newest nine messages by requirement; the
  dense 25–30-row view is reached by loading older pages.
- Existing URLs with unusual punctuation are trimmed conservatively at trailing
  `. , ! ? ; : ) ] }`; a URL genuinely ending in one of those characters loses
  that trailing character from the clickable span.
- The server, API payloads, database, Caddy and Glon runtime were not changed.

## Deployment — not applied

Only `web/index.html` changes; no server restart or Caddy/schema change is
required. After approval, as root:

```sh
set -euo pipefail
REPO=/home/developer/projects/glon-worlds-w3
TS=$(date +%Y%m%d%H%M%S)
cp -a /var/lib/glon-worlds/web/index.html \
  /var/lib/glon-worlds/web/index.html.pre-w53-$TS
install -m 0644 -o glon-worlds -g glon-worlds \
  "$REPO/examples/glon-worlds-g3b/web/index.html" \
  /var/lib/glon-worlds/web/index.html
sha256sum /var/lib/glon-worlds/web/index.html
```

The live browser asset still needs the deployed timestamp fix from `626f91a`;
deploying this UI file alone does not replace `server.glon`. Use the timestamp
deployment instructions to install both files when approving that fix.

Rollback: restore the `.pre-w53-$TS` file. No service restart is required for
the HTML asset, though an existing browser cache may need a refresh.
