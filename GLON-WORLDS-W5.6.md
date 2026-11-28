# Glon Worlds W5.6 — message replies

Status: **implemented and tested locally; not deployed**. The change is
`examples/glon-worlds-g3b/server.glon` plus `web/index.html`; the native binary,
memory profiles, frozen S1, Caddy and the database schema are unchanged.

## Scope

WhatsApp-style replies: a Reply action on every message, a compact quotation
above the composer, cancel-before-send, a normal message linked to its original,
a quoted block in history, and click-to-navigate to the original (loading it on
demand when it is outside the current page).

## Storage model

Each message remains one NDJSON line. New messages may carry:

```json
"reply": {"id": 12, "author": "alice", "text": "original excerpt"}
```

- `reply` is `null` for ordinary messages; older records have no field at all
  and render unchanged (`reply` is treated as absent).
- The snapshot is denormalised and flat: parent id, author and a bounded
  excerpt. The full original is never duplicated, and there is no nested reply
  object, so the renderer cannot build recursive chains.
- Excerpts are at most 120 bytes and cut on a UTF-8 boundary; authors are at
  most 64 bytes. Image-only parents snapshot as `[image]`, preview-only parents
  as `[link preview]`, otherwise `[message]`.
- `reply_to` is client input, `reply` is server output; both are distinct
  fields. Existing pagination, timestamps, media attachments and previews are
  untouched.

## Validation

`POST /api/messages` accepts an optional `reply_to`:

- absent or JSON `null` → ordinary message;
- must be an exact positive integer (strings, fractions and other types are
  rejected with 400);
- must be below the next id and must exist in the store, otherwise 400;
- its stored `group` must equal the current group, otherwise 400 (a cross-group
  reply is rejected before any message is written);
- the parent is read from the NDJSON store with a new single-id scan
  (`gw/scan-mode 3`), so validation sees the durable record, not client state;
- replies may target replies; the snapshot is still flat (the quoted text is the
  target's own text), which bounds display nesting to one level.

`GET /api/messages?id=N` returns one stored message (200) after the same
authentication and group check; invalid ids return 400, missing or other-group
ids return 404. This is the on-demand navigation path for originals outside the
loaded page.

## Browser UI

- Every row gains a small Reply button in a fourth grid column (`↩`), with an
  accessible label. It does not change row height.
- Selecting Reply shows a compact banner above the composer: author in the
  accent colour plus a one-line excerpt, and a Cancel button. Escape also
  cancels; the textarea receives focus.
- Sending includes `reply_to` and clears the banner. Failures keep the banner so
  the user can retry.
- A reply renders a quoted button above its text: author plus a two-line
  clamped excerpt. The quote is plain text (`textContent`), never Markdown or
  HTML.
- Clicking the quote scrolls to the original and flashes it briefly. If the
  original is not loaded, the client fetches `GET /api/messages?id=N`, inserts
  it into the ordered store (`byId` + `sorted()`), re-renders with scroll
  anchoring, then scrolls and flashes. A missing original shows a status
  message instead.

The compact layout is preserved: the grid gains a 1.5rem column (1.4rem under
40rem width), the banner is one line with ellipsis, and code blocks continue to
scroll rather than widen the row.

## Security

- Authentication and CSRF are unchanged; both send and lookup go through the
  existing auth checks.
- The 4 KiB JSON request limit is unchanged and re-tested (5000-byte POST → 413).
- Quoted text is always rendered as text; the reply object contains no HTML and
  cannot inject markup. The server also keeps the legacy escaped `html` field,
  which the client does not use.
- Cross-group ids are rejected on send and hidden on lookup.
- Reply nesting is bounded by construction (flat snapshot, single quoted block).
- The client only fetches one original per click; no unbounded page walk.

## Implementation note

Single-id lookup uses a new scan mode in the existing streaming scanner: mode 3
captures the matching raw line and stops at the match. The async scan callback
must be written inline in the request handler (as in `gw/get-one` and the send
path). A helper function that returned a closure over its own parameters caused
a machine-level fail-stop (data-stack exhaustion) because the callback outlived
the helper activation; the inline form is verified by the tests.

## UTF-8 excerpt boundary (pre-deployment fix)

The first implementation cut the excerpt by inspecting the byte *before* the
limit, which incorrectly discarded complete multi-byte characters (a 120-byte
cut of `é` repetitions produced 59 characters instead of 60, and could walk
back further). The corrected rule checks the byte *at* the limit: if it is a
continuation byte the cut is inside a sequence, so the text is returned up to
that sequence's leading byte; otherwise the cut is valid. Tests cover 2-byte
(`é`) and 4-byte (`😀`) characters.

## Async callback investigation

The earlier helper form (`gw/find-message` wrapping `gw/scan-store` and calling
the caller's callback from a closure over the helper's parameters) halted the
machine with data-stack exhaustion during development. Investigation:

- Inline callbacks in the request handler (`gw/get-one`, send path) work and are
  what W5.6 ships.
- Minimal reproductions were attempted with one-, two- and five-layer helper
  chains over async `io/open`/`io/read`/`io/close`, including callbacks that
  capture a returned helper's parameter and a parameter named `success` that
  shadows the callee's own parameter. All completed correctly and returned the
  file content.
- The failure therefore requires more than a captured activation or a shadowed
  name; it was only observed with the scanner helper around the app's global
  scan state. No standalone reproduction was obtained.

Classification: **application misuse** is the working assumption — the
supported pattern is to keep the async continuation inline in the handler that
owns the request activation, as documented by the escape law. However, the
runtime did **not** diagnose the helper shape as `SIN! 'escape`; it halted
instead, which is a **diagnostic gap** worth a runtime investigation outside
this milestone. No runtime, frozen S1 or Core C3 changes are made here.

## Tests

`make w5.6-test` (`tests/glon-worlds-w5.6/replies.py`) uses a temporary database
and port 8574:

- replies to ordinary Markdown text, a long message, an image-only message and
  a preview-only message, with snapshot checks;
- excerpt bound (≤120 bytes), UTF-8 character boundaries for 2- and 4-byte
  characters, and author snapshot;
- pre-W5.6 records without reply fields remain readable and replyable;
- cross-user replies within the group and concurrent reply sends (unique ids,
  201 or 503, ordered store);
- replying to a message pushed outside the newest nine-message page, plus
  single-message lookup;
- persistence across a real restart;
- two-client `after`-cursor polling and ascending ordering;
- invalid targets: 0, negative, nonexistent, string, fractional, cross-group,
  explicit null;
- XSS parent text stored inert; reply objects contain exactly id/author/text;
- unauthenticated, invalid and nonexistent id lookups (401/400/404);
- the 4 KiB JSON limit;
- UI markers for the reply action, banner, quote, cancel and navigation, and no
  HTML-string interpolation.

Regression status: W5.1 pilot, W5.3 UI, W5.4A media, W5.4B preview, W5.5
Markdown, `make test`, `make profile-check` (8 profiles) and frozen S1
(`f90496c…`) pass.

## Limitations

- Replying quotes a snapshot taken at send time; later edits to the original
  (not a feature) would not update the quote.
- One-level display nesting; replies to replies quote the immediate parent's
  text only.
- The author snapshot is the username, not the display name.
- Excerpts are byte-bounded; a 120-byte cut can end mid-word (UTF-8 safe).
- Clicking a quote loads at most one message; if that message is in another
  group it is reported unavailable.
- Reply targets are validated against the store on every send (one bounded scan
  per reply); the cost grows with the store size, consistent with existing page
  scans.
- No reply notifications, threads view or unread markers.

## Deployment notes

The UI asset is read per request, but `server.glon` is loaded when the process
starts, so W5.6 needs a service restart (unlike W5.5). There is no database
migration and no schema change; NDJSON stays append-only and backward
compatible. Rollback restores the previous `server.glon` and `index.html` and
restarts; messages written with `reply` remain readable (older code ignores the
extra field).

## Files

- `examples/glon-worlds-g3b/server.glon` — reply storage, validation, id lookup.
- `examples/glon-worlds-g3b/web/index.html` — reply action, banner, quote,
  navigation, styles.
- `tests/glon-worlds-w5.6/replies.py` — server, UI-marker and limit tests.
- `Makefile` — `w5.6-test`.
