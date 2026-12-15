# SRS7 regression tests

Task: GL-SRS7-SYNC-INTEGRITY-01.

These are **new** tests written for SRS7. Claude's original SRS6 tests could not
be recovered from the path in the acceptance report; provenance and the search
record are in `../independent/srs6-claude/README.md`. The acceptance report
itself is preserved there.

No credential is stored in this directory. Accounts are created per run with
generated names and passwords, except the browser tests, which read an existing
disposable account from environment variables.

## Tests

| File | What it proves |
|---|---|
| `browser_race.js` | A change made during a 1.5 s upload stays pending and triggers a second upload; status is `Syncing…` while pending; pending survives page close; two contexts (desktop + mobile) merge review events; a lesson completion is not lost; every retry is idempotent. |
| `lesson_conflict.js` | Two devices write the same lesson row: one completes at slide 20, the other is at slide 5. The accepted row has `completed=1`, `last_slide=20`. |
| `restart_recovery.js` | A failed save stays in `localStorage`, the page closes, the server restarts, and reopening the page uploads the event exactly once. |
| `server_regression.py` | 1,000 error-path requests (500 duplicate-username 409s and 500 oversized-username 401s) followed by a normal login and save; auth bodies over 1,024 bytes and saves over 8,192 bytes are refused; a 1 KB malformed login is timed. |
| `account_switch.js` | Pending rows and the local profile are keyed per student. A's unsynced event is not uploaded to B and is restored when A logs back in. |
| `concurrency.py` | Worst-case 1 KB login request processing time and the latency seen by a concurrent legitimate session probe. |

## Running

Browser tests need Playwright and a Chromium build:

```sh
export NODE_PATH=/var/tmp/pw/node_modules
export PLAYWRIGHT_BROWSERS_PATH="$HOME/.cache/ms-playwright"
export LD_LIBRARY_PATH=/var/tmp/acct-r4-browser-libs/root/usr/lib/x86_64-linux-gnu
```

Against the staging candidate:

```sh
S7_BASE=https://160.30.240.168:9456 \
S7_BASIC_USER=canto S7_BASIC_PASS=test \
S7_USER=<disposable-student> S7_PASS=<its-password> \
node browser_race.js

S7_BASE=https://160.30.240.168:9456 \
S7_BASIC_USER=canto S7_BASIC_PASS=test \
S7_USER=<disposable-student> S7_PASS=<its-password> \
node lesson_conflict.js

S7_HOST=160.30.240.168 S7_PORT=9456 \
python3 server_regression.py
```

`server_regression.py` uses `S7_BASIC_USER/PASS` for the student site and
`S7_TEACHER_USER/PASS` for the teacher API; defaults are the documented staging
`canto`/`teacher` Basic Auth accounts. It creates disposable `s7err-*` and
`s7ok-*` accounts with generated passwords.

`restart_recovery.js` expects:

- `S7_RESTART_DIR` (default `/tmp/srs7-restart`) containing `app.glon` (port
  9459) and a copy of `accounts.db`;
- `S7_BIN`, `S7_MOD`, `S7_WEB` for the runtime, module and web root.

It spawns, stops and restarts the runtime itself.

## Measured results (2026-12-09, staging 9456, -O2 runtime)

| Result | Value |
|---|---|
| Upload race | pending 2 during 1.5 s upload, `Syncing…`; then pending 0, `Synced.` |
| Review events after race + retry + two devices | 27 total / 27 unique over three runs, 6 Again events preserved |
| Duplicate review ids | 0 |
| Retained SRS6 JSDOM tests | `LEARNER_TESTS_PASS`, `CLOUD_RESTORE_TESTS_PASS` |
| Lesson completion during its own upload | `completed=1`, `last_slide=20` |
| Lesson completion conflict | `completed=1`, `last_slide=20` (server UPSERT is monotonic) |
| Account switch A → B → A | B saw 0 A events; A's pending 2 restored and uploaded 1 event, 1 unique |
| Page close + server restart | pending 2 → 0; 1 event, 1 unique |
| 1,000 error requests | 500 × 409, 500 × 401; seconds 48.0; login after 200 |
| 2 KB auth body | 413 application JSON |
| 20 KB auth body | 413 edge/runtime |
| 9 KB save | 413 application JSON |
| 900-byte username | 401, no SQL |
| 1 KB malformed login | 0.407–0.456 s |
| Concurrent session probe during 1 KB request | p50 0.39 s, max 0.411 s |
| Old SRS6 app, 40 duplicate creates | 32 × 409 then 500 × 8; login 500 — reproduced, no restart |

The last row is the reproduction of the acceptance failure against the
preserved SRS6 application, not the SRS7 candidate.
