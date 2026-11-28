# W5.1 initial message-load latency — cause and correction

Date: 2026-11-28
Base: `4aa2518ae6418039ebe936521cccccbb7120ba83`
Status: correction implemented and tested with temporary data; not deployed
Frozen S1: `f90496c26dc45c7a387d8fc8639cd2781507d3d2`

## Observation

Live real-browser login worked, but the first message-history display was
reported as taking 29 seconds. Subsequent message sending worked.

## Measurement setup

All reproduction and regression runs used temporary I/O roots and an alternate
Glon HTTPS listener on `127.0.0.1:8543`; the live service owns `8443`. The
production database and Caddy configuration were not accessed or modified.

Timings were measured directly over HTTPS against the temporary service with
18 seeded messages (two nine-message pages), plus an empty-store and a
90-message check. The VPS was under OpenCode memory/CPU load during the runs
(load average about 1.9 on 2 vCPUs; MemAvailable about 143 MiB; OpenCode RSS
about 606 MiB).

## Verified bottleneck

Baseline at `4aa2518`, 18 messages:

| Operation | Time |
|---|---:|
| `GET /api/groups` | 0.16 s |
| `GET /api/session` | 0.09 s |
| Registration (scrypt) | 0.8–1.4 s |
| Login (scrypt) | 2.1–2.4 s |
| `GET /api/messages?after=0&limit=1` | 1.6–1.7 s |
| `GET /api/messages?after=0&limit=9` (page 1) | 8.4–9.8 s |
| `GET /api/messages?after=9&limit=9` (page 2) | 11.4–12.7 s |
| `GET /api/messages?after=17&limit=1` | 5.1 s |

The browser's `initial()` called `fetchAll(0)`, which fetched **every** page
from the oldest message forward before rendering. With 18 messages that was
about 20 seconds; with more pages it matches the observed 29 seconds.
Rescanning the NDJSON store from the start for each page made the total
quadratic in history size.

The dominant cost was the authenticated history path, not password
verification, session lookup, SQLite or HTTPS scheduling. Each 400-byte store
chunk was a separate asynchronous file round trip, and every scanned record was
JSON-decoded and then re-encoded for the response even though the NDJSON line
was already the desired message object.

## Correction

- Initial load now requests `/api/messages?group=general&latest=1&limit=9`.
  The server computes the newest page cursor from the last id and performs one
  store scan, returning the newest page in ascending order.
- History pages are assembled from the stored NDJSON lines directly. The raw
  line is already the JSON object written by `POST /api/messages`, so the page
  path no longer decodes and re-encodes every message.
- The scan chunk was raised from 400 to 1,024 bytes to reduce asynchronous file
  round trips. A 4,096-byte chunk was tested but caused a startup halt on a
  90-message store through deep per-chunk line recursion; 1,024 is retained.
- The browser renders the newest nine immediately. "Load older" fetches only
  the preceding page on demand using the existing `after` cursor:
  `max(0, oldest_id - 1 - PAGE)`, and prepends it.
- Automatic polling is unchanged: it still uses `after=newest_id` and appends
  new messages. Ordering remains ascending; `next_after`, `has_more` and the
  new `has_older` field preserve pagination semantics.

## Results after correction

18 messages:

| Operation | Time |
|---|---:|
| Login (scrypt) | 2.1–2.2 s |
| Initial newest page (`latest=1`, 9 messages) | 1.3–1.7 s |
| Older page (`after=0`, 9 messages) | 1.2–1.5 s |
| Empty-store latest page | 0.4 s |

The full 20–29 second history wait is gone; message display now takes about
1.4 seconds after login instead of waiting for every page. Login itself remains
about 2 seconds on this loaded VPS because of scrypt. The history component is
within the two-second pilot target; total login plus display was about 3.6
seconds under this load.

A 90-message store returned its newest page in about 4.9 seconds under the same
loaded conditions. The latest page still scans from the start of the
append-only store, so time grows with history up to the 16 KiB store cap. This
is a limitation, not the original multi-page/quadratic behavior.

## Tests

Run on temporary data at `127.0.0.1:8543`:

- W5.1 pilot, including new newest-page and after-cursor pagination checks:
  **PASS**
- W5, W4, W3, W2, W1, W0: **PASS**
- G3G, G3H, JSON-J2-G3H: **PASS**
- `make test`: **exit 0**
- `make profile-check`: **PASS** (8 profiles)
- `./check-frozen-s1.sh`: **PASS**

## Deployment changes — not applied

Only the Glon application source and browser asset change; no C runtime, S1,
memory profile, schema or Caddy change is required. After approval, in the root
terminal:

```sh
set -euo pipefail
TS=$(date +%Y%m%d%H%M%S)
cp -a /opt/glon-worlds/examples/glon-worlds-g3b/server.glon \
  /opt/glon-worlds/examples/glon-worlds-g3b/server.glon.pre-latency-$TS
cp -a /var/lib/glon-worlds/web/index.html \
  /var/lib/glon-worlds/web/index.html.pre-latency-$TS
install -m 0644 examples/glon-worlds-g3b/server.glon \
  /opt/glon-worlds/examples/glon-worlds-g3b/server.glon
install -m 0644 -o glon-worlds -g glon-worlds \
  examples/glon-worlds-g3b/web/index.html \
  /var/lib/glon-worlds/web/index.html
systemctl restart glon-worlds
systemctl status glon-worlds --no-pager
```

Rollback: restore the two `.pre-latency-$TS` files and restart the service.
Caddy and the database are untouched.

## Caveats

- The raw-line response path trusts the application-written NDJSON. The store is
  only written by `POST /api/messages` with `json/encode`, and the server still
  validates the line's id prefix.
- Newest-page selection uses the append-only, contiguous message ids.
- The live service, Caddy configuration and production data were not modified.
