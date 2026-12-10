# GL-SRS7-INDEPENDENT-ACCEPTANCE-01

Independent acceptance of the SRS7 candidate, Glon Languages accounts staging
(accounts staging, Caddy port 9456, build `20261210-srs7`), 2026-12-10, 13:29–15:15 NZDT
(00:29–02:15 UTC). Tester: Claude (independent of the implementation). DeepSeek's
regression results were not relied on; every figure below was measured here.

Tests: `tests/independent/glon-languages-acceptance/` (see its README).
OpenViking: `viking://resources/glon-languages/gl-srs7-independent-acceptance-01.md`.

## Decision

| Area | Decision |
|---|---|
| Runtime stability | **PASS** |
| Student data integrity | **FAIL** (blockers B1, B2) |
| Concurrent-device correctness | **FAIL** (B1) |
| Long-term student account viability | **FAIL** (B2; B3 for longer-sentence curricula) |
| Authentication and isolation | **PASS** |
| Resource management | **PASS**, with one limitation (L5) |
| Operational readiness | **FAIL** for production; adequate for staging |
| Limited five-student pilot | **FAIL** as deployed. Single-device study is sound, but B1 loses reviews silently whenever a student has the app open on two devices, which a pilot cannot prevent. Fixing B1 and B2 and re-running these tests (about 2 hours) is the path to a pilot. |
| Public production | **FAIL** |

## Release blockers

**B1. A second open device silently deletes the first device's reviews.**
`app.js` keeps its own in-memory `profiles` (loaded once at page start; `save()`
writes it back). When `cloud.js` merges another device's events into
localStorage (at sign-in, on every 409, on Sync now), the app's copy is not
refreshed. The app's next save writes the stale copy back over the merge;
`queueChanges` sees every merged row as changed and uploads it with the newly
fetched version, so the compare-and-swap accepts it and the other device's events
are removed from the server. Both devices then show "Synced.", and the loss is
permanent: a fresh browser restores exactly the server's reduced history.

| Run | Ledger | Server | Lost |
|---|---|---|---|
| `stale` (two open devices, deterministic) | 20 | 17 | 3 |
| s7gy, lessons and reviews on desktop + phone | 120 | 116 | 4 |
| s7gx, three devices | 198 | 187 | 11 |
| `three` (three devices at once) | 75 | 67 | 8 |
| `clocks` (clocks +3 and −2 days) | 30 | 17 | 13 |
| 2,000-review account, two devices | 2,050 | 2,040 | 10 |

No lesson completion was lost in any run (completion is OR-merged on the server).

**B2. The review scheduler stops permanently after 4,083 calls per page load, and
later grades are lost silently.** `scheduler.js` runs the SM-2 step in a Glon WASM
instance; after exactly 4,083 calls (reproduced with identical inputs) it
halts with `bad scheduler result: ** halted (no SIN!…)`, and every later call fails
until the page is reloaded. `rebuildItemStates` replays the account's whole
history through it on every merge (sign-in, each 409, Sync now), and each grade
adds one call. Consequences measured:

* 1,015-review account: after four merges in one session the scheduler was dead;
  the student then graded 10 cards, all 10 lost, panel still "Synced.", no message
  to the student (only console errors).
* 5,000-review account: dead immediately after a fresh-browser restore; 50 grades
  (one device, then two) lost, status "Cloud progress loaded.".
* First growth run: the injection replay itself hit the limit; items after the halt
  were dropped from the profile and their history was never uploaded (10,000 →
  6,535 events on the server) while the app reported "Synced.".
* A due-driven simulation of daily study on the current 12-lesson course reaches
  4,083 reviews in about one year, so a single-device daily learner hits this in
  roughly a year; conflicts and manual syncs bring it much sooner.

**B3. One oversized history row stops all further saves (longer-sentence curricula).**
History is stored per item in chunks of 40 events. For an item key of 72 bytes or
more (about 22 CJK characters) a full chunk exceeds the 8,192-byte state limit and
is refused with 413. `flush()` stops at the first failing row and retries it first
every time, so every later change stays pending: after injecting such a chunk, the
learner's 15 new grades and a lesson's rows never reached the server (status
correctly "Cloud save pending — 9 changes will retry"). The current course's
longest key is 54 bytes, so this cannot occur in the 12-lesson pilot; 11 of the
712 lexicon items (longer sentences) would trigger it.

## Non-blocking limitations

* **L1 "Synced." during the debounce.** After a change, the label stays "Synced."
  until the 600 ms debounce starts the upload: 4,087 of 44,683 samples (100 ms
  probe) across all browser runs, longest stretch 0.9 s. A label lag, not data loss,
  but it does break "never shows Synced. with unacknowledged changes". The
  serious "Synced." cases are B1 and B2.
* **L2 Restore time grows with history.** `/api/sync` returns 8 rows per page and a
  fresh sign-in fetches all pages twice (before and after the post-login reload).
  On a 1.5 s link: 1,000 reviews 100 s, 2,000 reviews 105 s, 5,000 reviews 238 s;
  10,000 reviews needs 94 pages (59 s via the API with no added latency) and did not
  finish within the browser wait. Larger pages would cut this directly.
* **L3 Scheduler arithmetic.** No maximum interval; 15 consecutive "remembered"
  grades overflow to negative intervals, and out-of-range states halt the instance.
  Reachable only by practising cards before they are due.
* **L4 Scheduler policy is not versioned.** Item states are always rebuilt from
  events with the current scheduler; the `interval`/`due` stored in events are
  ignored. Any change to the scheduling rules silently rewrites every learner's
  schedule on their next sync. A scheduler version on events is needed before any
  policy change.
* **L5 Bounded logins still cost the server.** A 1 KiB login body of `%XX` escapes
  costs about 0.34 s of serialized server time. Legitimate latency (login, sync,
  save each second) under concurrent maximum-size escape bodies: 1 attacker
  p50 0.51 s; 8 attackers p50 3.2 s (max 5.1 s); 24 attackers p50 9.1 s (max 11.3 s);
  no legitimate failures. Plain 1 KiB bodies (8 attackers) p50 0.47 s; 12 KB bodies
  are refused before decoding (24 attackers, p50 0.37 s); rotating usernames and a
  locked-out username add nothing (p50 0.34 s). Recommendation: cap login bodies
  at 256 bytes (64-byte username and 128-byte password fit) and add a per-client
  rate limit in Caddy.
* **L6 Device clocks.** Events carry the device's day; a device 3 days fast records
  future-dated events, which the server accepts. Same-day ties replay
  deterministically (by event id): two fresh restores derived identical states.
* **L7 Offline reopening.** Study continues in an open tab while offline, and 40
  offline grades synced on reconnection without loss; the app cannot be reopened
  while offline.
* **L8 Resume position.** Lesson resume is the furthest slide reached (server MAX
  and client max): saving slide 9 then 2 keeps 9, and a new device resumes at 9.
  Revisiting earlier slides never moves the resume point back; completed lessons
  reopen at the start. This is consistent and loses nothing.
* **L9 Cosmetic.** `server.log` prints a stray `#[func]` line after each
  "listening" line.

## Deployment identity (verified)

* Runtime: `~/scratch/glon-runtime-a4133ff6-o2/glon` on the staging host, sha256
  `7010e32e60ada6583e264c54f7135156e4816890e08d842957fb31663099fa0e` (350,128 bytes),
  byte-identical to an independent clean `-O2` build of a4133ff6
  (`-std=c17 -fwrapv -Wall -Wextra -O2`, no debug sections); `.glon-config`
  records `-O2`; `glon-lib/` identical. Same binary after both restarts.
* `modules/web.glon` `d9437ad362e2f82a…` (as expected). App `app9457.glon`
  `d616d02a47278eba…`; `cloud.js` `b6634fad821d2430…`; `learner.js`
  `04789591504ef800…`; `app.js` `7cdc839e143b02d9…` (unchanged since SRS6);
  `version.js` `c8495d1c…`; Caddyfile `e40da85e2d44c297…`. Reversing the srs7
  patches reproduces the SRS6 files exactly.
* Command line: `--http-bridge --host-bridge native --http-bind 127.0.0.1
  --http-max-body 12288 --http-root …/web --io-root …/private-card-accounts
  --allow-file-read --allow-file-write`, TLS on the internal hop with the test
  certificate from `tests/https-g1/.cert`.
* Limits measured: Caddy `request_body max_size 12KB` (bodies over 12,000 bytes
  refused with an empty 413); runtime 12,288; app state 8,192 (8,193 → 413
  "lesson state too large"); auth bodies (login, teacher hash, account creation)
  1,024 bytes (1,025 → 413 before decoding); login usernames outside 3–64 rejected
  as invalid credentials.
* Existing student data: the 14 non-test students' 126 rows hash identically
  (`f8ac8c73473a1fde`) in the pre-a4133ff6 backup, the pre-srs7 backup, and live
  after all testing.

## What passed

* **Scale.** 1,238 browser review grades from 17 browser-driven accounts, 58 lesson
  completions, 2,896 browser saves (39 conflicts, all resolved), plus 17,001
  accumulated-history events uploaded through the app, 5,657 scripted student
  requests and 2,956 hostile requests over 45 minutes; most browser students on a
  1.5 s link; desktop and iPhone 13.
* **Single-device integrity.** Every account used from one device at a time
  reconciled exactly: s7ga 136, s7gb 143, s7gc 156, s7gd 141 events, all completions,
  Again counts equal, no duplicates; again after a controlled restart.
* **Restart.** Two controlled restarts (one with two students studying, one on a
  1.5 s link): nothing lost (s7gr1 44/44, s7gr2 60/60); sessions survived; the only
  5xx in the whole run were three 502s during the restarts.
* **Lost acknowledgements.** Six responses dropped after the server committed
  (four 200, two 409): converged with 17/17 events and no duplicates.
* **Failed saves and retry.** Offline, closed and reopened, plus 15 grades from a
  second device meanwhile: 55/55 events after reconnection.
* **Legacy id-less events.** Identical repeats kept (multiset), through further
  study and a fresh restore.
* **Malformed requests.** 26 kinds (bad and overlong UTF-8, bad JSON, wrong types,
  unknown and foreign keys, 8,193-byte, 11 KB and 60 KB saves, bad course and lesson
  ids, long and `%XX` lesson ids, negative slide, missing CSRF, 3,000-byte `after`,
  forged teacher header, bad, truncated, binary and long logins, 1,025-byte and 12–20 KB
  logins, 2 KB teacher hash): every one answered 400, 401, 403, 413 or 414; none
  affected other students (scripted students p50 0.31 s, p95 0.8 s, max 3.1 s).
* **SQLite error paths.** 1,250 error-path requests (250 each: duplicate account
  creation, 900-byte login username, unknown username, sync without a session,
  invalid state) with a login+sync canary after every 50: 25/25 canaries passed, no
  5xx, p95 0.43 s; account creation and login worked afterwards. (SRS6 failed after
  32 duplicate creations.)
* **Authentication and isolation.** 38/38: per-student isolation, CSRF binding,
  logout invalidation, lockout after 5 wrong passwords (429, also for the right
  password while locked), case-insensitive usernames, account validation (length,
  spaces, non-ASCII, `../`, duplicates, bad salt or hash, control characters),
  password length limits, and forged `X-Glon-Teacher` on six path variants (401).
* **Server.** Peak RSS 47.7 MB; no unplanned restart (`NRestarts=0`); 34 threads.
* **Logs.** 18,000+ access-log entries scanned: no Cookie, Authorization,
  X-CSRF-Token or Set-Cookie header, no session token, CSRF token, password, salt,
  hash or request body. The access log rolls at 10 MiB and keeps 5 compressed
  files. The slowest logged request was 9.7 s, during the deliberate 24-attacker
  login burst; nothing else exceeded 10 s. The two unexplained 60 s hangs of
  SRS6 were not reproduced.

## Save representation and the 8,192-byte limit (section 5)

Saves send whole rows, not incremental events: one row per item holding its
per-modality state (no history) and per-item history rows of 40 events each
(`__srs_h_<hash>_<n>`), plus one row per lesson. A grade re-uploads the item's state
row and its latest history chunk. Measured on realistic, due-driven histories
generated with the app's own scheduler:

| Reviews | Rows | Largest row | Upload | Server after upload |
|---|---|---|---|---|
| 1,000 (current course) | 135 | 6,553 B | 45 s | 1,000/1,000 |
| 2,000 (current course) | 149 | 7,267 B | 68 s | 2,000/2,000 |
| 5,000 (712-item vocabulary) | 445 | 6,636 B | 177 s | 5,000/5,000 |
| 10,000 (712-item vocabulary) | 745 | 6,676 B | 343 s | 10,001/10,001 |

Growth itself does not hit the 8,192-byte limit, because history is split per
item, except for long item keys (B3). What fails mature accounts is B2, and
restore time (L2).

## Accounts created (disposable; remove after review)

s7ga s7gab1 s7gb s7gc s7gchunk s7gd s7gdbg10k s7gdbg2 s7ge1 s7gh s7gk s7gm10k
s7gm1k s7gm5k s7gn10k s7gn1k s7gn5k s7govr s7gp10k s7gp2k s7gp5k s7gpost s7gr1
s7gr2 s7gsmoke s7gv1 s7gv2 s7gx s7gy s7iso1 s7iso2 s7val-ok_65753 s7zclocks
s7zlegacy s7zlostack s7zoffline s7zslide s7zstale s7zthree; from the pre-commit check of the
environment-driven scripts: c1a c1iso1 c1iso2 c1zslide c1val-ok_70251. s7govr holds an
oversized history row; s7gm*/s7gdbg10k hold histories truncated by B2. VPS
scratch: `~/scratch/claude-*`.

## Next

1. DeepSeek: fix B1 (re-read profiles in the app after any cloud merge, or have one
   owner of the profile), B2 (free per-call memory in the scheduler, or rebuild
   only items that changed), and B3 (size history chunks by bytes, and do not let
   one refused row block the queue). Show the status only from acknowledged state.
2. Operator: real certificate, login body cap 256 bytes, Caddy rate limit.
3. Re-run: `student.py` × 4 + `sync.py stale three clocks lostack offline legacy`
   + `growth.py` 2k/5k + `reconcile.py` (about 2 hours).
