# W5.1 message timestamps — cause and correction

Date: 2026-11-28
Base: `349d804919398cd5b554bb45a8c228b471e6fa0e`
Correction: `626f91aebe5a76ed35247ace8ca6e7e9d8c78c09`
Status: fixed locally and tested with temporary data; not deployed
Frozen S1: `f90496c26dc45c7a387d8fc8639cd2781507d3d2`

## Cause

Every message displayed `1/1/2026, 1:00:00 PM` because the timestamp was a
hardcoded string:

```glon
gw/created: "2026-01-01T00:00:00+00:00"
```

`gw/message-json` wrote that value into every new `created_at` field, the NDJSON
store kept it, the API returned it unchanged, and the browser converted the
fixed `2026-01-01T00:00:00+00:00` to local time. It was not Glon's time
vocabulary, the host clock, or JSON serialization producing the wrong value.

Existing rows with that timestamp were historical records whose actual creation
times are unknown. They are preserved as-is and were not rewritten.

## Correction

- `POST /api/messages` now obtains the current Unix epoch seconds from the
  existing `sec/time` host-clock primitive before building the message.
- A new `gw/iso-time` formatter converts epoch seconds to UTC ISO 8601
  (`YYYY-MM-DDTHH:MM:SSZ`) in Glon, without adding a C primitive.
- `gw/message-json` takes the generated `created_at` value instead of the
  hardcoded constant.
- New messages are stored and returned with real UTC timestamps.
- The browser parses the ISO/offset value with `Date`, displays a short local
  time for today's messages, and a local date for older messages. The `<time>`
  element also carries the full ISO value and a local-time `title`.
- CSRF, latest-page loading, older-history paging and automatic polling are
  unchanged.

## Tests

Run on temporary data at `127.0.0.1:8543`; no production DB, live service or
Caddy changes:

- Posted two messages 1.1 seconds apart: both returned ISO `...Z` timestamps
  within 15 seconds of the server clock and the second was later than the first.
- Latest-page retrieval returned the same generated timestamps; the NDJSON
  record matched.
- A seeded legacy message kept `2026-01-01T00:00:00+00:00` unchanged.
- The actual formatter was extracted from `server.glon` and checked against
  known epochs:
  - `0` → `1970-01-01T00:00:00Z`
  - leap day → `2024-02-29T12:34:56Z`
  - `2026-11-28T23:59:59Z` and `2026-11-29T00:00:00Z` across midnight
- UTC midnight maps to different local dates for `Pacific/Auckland`, `UTC` and
  `America/Los_Angeles`; the browser uses local `toLocaleTimeString` /
  `toLocaleDateString` and has no fixed timezone.
- W5.1 pilot including timestamp, CSRF and pagination checks: **PASS**
- W5, W4, W3, W2, W1, W0: **PASS**
- G3G, G3H, JSON-J2-G3H: **PASS**
- `make test`: **exit 0**
- `make profile-check`: **PASS** (8 profiles)
- `./check-frozen-s1.sh`: **PASS**

## Deployment changes — not applied

Only the Glon application source and browser asset change; no C runtime, S1,
memory profile, schema or Caddy change is required. The live installed
`server.glon` hash and public browser asset hash match `349d804` (verified
2026-11-28T05:37Z), so the initial-load correction is already live. The current
branch files add the timestamp correction on top of `349d804`. After approval,
as root:

```sh
set -euo pipefail
REPO=/home/developer/projects/glon-worlds-w3
TS=$(date +%Y%m%d%H%M%S)
cp -a /opt/glon-worlds/examples/glon-worlds-g3b/server.glon \
  /opt/glon-worlds/examples/glon-worlds-g3b/server.glon.pre-time-$TS
cp -a /var/lib/glon-worlds/web/index.html \
  /var/lib/glon-worlds/web/index.html.pre-time-$TS
install -m 0644 "$REPO/examples/glon-worlds-g3b/server.glon" \
  /opt/glon-worlds/examples/glon-worlds-g3b/server.glon
install -m 0644 -o glon-worlds -g glon-worlds \
  "$REPO/examples/glon-worlds-g3b/web/index.html" \
  /var/lib/glon-worlds/web/index.html
systemctl restart glon-worlds
systemctl status glon-worlds --no-pager
```

Verify with a newly posted message; do not rewrite existing NDJSON timestamps.

Rollback: restore the two `.pre-time-$TS` files and restart the service. Caddy
and the database are untouched.

## Caveats

- Historical messages keep their recorded timestamps, including the old fixed
  date, because their real creation times are unknown.
- The user and group metadata paths still contain legacy fixed dates; this
  correction is limited to message timestamps.
- The live service, Caddy configuration and production messages were not
  modified.
