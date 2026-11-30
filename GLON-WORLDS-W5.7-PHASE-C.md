# W5.7 Phase C — group interface

Status: implemented on branch `w5.7/phase-c` (implementation commit
`4e02ecea`; from `w5.7/phase-b` @ `99bb44e3`), not merged, pushed or
deployed.

## Baseline

`99bb44e3` is `86406aa0` plus two documentation commits:

- `1915cba9` records the Phase B implementation commit in the Phase B note;
- `99bb44e3` records the Phase A/B milestone in `MEMORY.md`.

No executable code differs between `86406aa0` and `99bb44e3`. Phase B left
**777 / 1,024 sites** used. The 1,024-site `ci/glon-site-cap` change remains a
separate experiment and is applied only as an uncommitted development patch.

## UI

`examples/glon-worlds-g3b/web/index.html` (plus `web/app.css`) extends the
W5.6.1 PWA shell:

- a group list shows every group returned by `GET /api/groups`, marks the
  selected group (`aria-current`) and archived groups, and switches in place;
- each group keeps its own message map, pagination cursor, scroll/render state
  and reply target; switching clears the composer and restores the target
  group's view;
- `general` is the default; if it is unavailable the first visible group is
  selected;
- archived groups render a badge, disable posting and hide reply actions;
- the header shows the selected group name and an `archived` badge;
- administrators get **New** and **Manage current group** controls. The manage
  dialog creates groups, lists members, adds/removes members and archives with
  confirmation. Ordinary users cannot open it and the server rejects their
  writes;
- 404/403 responses for the current group show an explanatory message. A
  revoked member is returned to `general`; an administrator viewing a group
  they are not a member of keeps the group selected for management but cannot
  read or post;
- all rendering is DOM-only (`textContent`/`createElement`); no HTML string
  interpolation is used.

The UI never treats local state as authorisation: every message, reply and
media request still goes through the Phase B server checks.

## Server changes

Small application changes support the UI:

- new registrations join `general` automatically after migration
  (`gw/auth-tx-general`); `general` membership is now automatic and cannot be
  added/removed or the group archived;
- `/app.css` is served by the Glon fallback with `gw/serve-css`; production
  Caddy serves it from the PWA directory;
- `gw/read-asset` reads 4 KiB chunks instead of 400 bytes, avoiding deep
  recursive reads for the 65 KiB shell;
- `gw/max-asset` is 131,072 bytes (application asset limit; the host response
  cap remains 64 KiB per response);
- message JSON writes `group` immediately after `id`, and `gw/line-group` uses
  a bounded header parse for new lines with a JSON fallback for old lines.

## Capacity (measured)

On `MEM_PROFILE=server-https` with the 1,024-site development patch:

| Resource | Phase B | Phase C | Cap | Free |
|---|---:|---:|---:|---:|
| Func sites | 777 | **790** | 1,024 | **234** |
| Global bindings | 432 | **437** | 512 | 75 |
| Symbols | 796 | **802** | 1,024 | 222 |

Browser payload: `index.html` grew from 59,922 to **65,243** bytes (+5,321)
and the new `app.css` is **15,873** bytes; total UI payload **81,116** bytes
(+21,194, +35%). The shell stays under the 64 KiB response cap; CSS is a
separate response.

Message-list timing with two groups and two messages each (local HTTPS,
single server): first `general` request ~1.1 s and first `team` request
~2.0 s; 20 sequential requests rose from ~1.0 s to ~2.6 s. This is slow for a
4-message store and is recorded as a performance limitation below.

## Tests

`make w5.7c-ui-test`:

- `tests/glon-worlds-w5.7/ui.py` — static UI/PWA markers, a Node DOM harness
  for group switching, independent per-group messages and reply context,
  archived read-only, admin non-member view, revocation fallback, API access
  control, post-migration registration into `general`, and CSRF;
- `tests/glon-worlds-w5.6-pwa/pwa.py` — W5.6.1 PWA regression.

Also run on this branch:

- `W5.7A_SCHEMA PASS`
- `W5.7B_GROUPS PASS`
- `W5.6.1_EXCERPT PASS`
- `W5.6_REPLIES PASS`
- `W5.6_PWA PASS`
- `W5.1_PILOT PASS`
- frozen S1 check OK

## Limitations / deployment

- **Message scan depth:** the NDJSON scan recurses one frame per line. Group
  filtering made the practical limit small (observed: a store with ~10 total
  lines can exhaust the return stack; a 4-line store works). This is a
  pre-existing Phase B architecture limit; Phase C does not change the storage
  engine. Production history needs a per-group store or an indexed scan before
  this can be deployed. The UI itself is complete.
- Message listing is slow (hundreds of ms to seconds for a few messages) and
  degrades over repeated polls. This should be addressed with the same storage
  work.
- Group administration is global-admin only; group-level roles are stored but
  not yet used.
- No group invitations (W5.8); `auth_invites.group_id` remains unused.
- No public group archive page exists. Archived groups are visible only to
  authenticated members, so private group messages are never exposed publicly.
- Deployment requires the Phase A migration, the 1,024-site core change and a
  Caddy/PWA asset update (`app.css` + worker cache version `w5.7-c-1`). None of
  that was performed.
