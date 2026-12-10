# SRS8 persistence architecture tests

Task: GL-SRS8-PERSISTENCE-ARCHITECTURE-01.

These are new SRS8 tests. Claude's independent suite is not present in this
working tree: the report points to
`/mnt/d/repos/diagnostics/gpk-2/acct-r/tests/independent/glon-languages-acceptance/`
and to a worktree that is not mounted here. The SRS7 report was read from
OpenViking; the independent suite was **not** modified. Provenance is recorded
in the implementation report.

## Tests

| File | Purpose |
|---|---|
| `scheduler_limit.js` | Minimal raw-runtime reproduction: `glon_run` stops at call 4,083. |
| `scheduler_100k.js` | 100,000 scheduler calls through the production wrapper. |
| `scheduler_version.js` | Policy version 2 and the 3,650-day interval cap. |
| `state_refresh.js` | B1: accepted remote item is visible in app's active state; long-key event chunking; server event union. |
| `three_devices.js` | Three concurrent contexts on one account: no lost or duplicate events. |
| `server_merge.py` | Server-side history union and base-item `json_patch` under a stale save. |
| `seed_events.py` | Seed a mature account with 1k–50k events for the restore benchmark. |
| `restore_bench.js` | Restoration latency, sync requests, bytes and JS heap under 1.5 s latency. |
| `login_limits.py` | 256-byte login-cap evaluation and real longest valid login. |

Use `S8_WEB` for the local web root, `S8_BASE`/`S8_USER`/`S8_PASS` for browser
tests, and `S8_HOST`/`S8_PORT` plus Basic Auth variables for HTTP tests.
Playwright is at `/var/tmp/pw` in this environment.

## Results (2026-12-10)

### Scheduler

| Test | Result |
|---|---|
| Raw `glon_run`, 5,000 attempts | **fails at 4,083** with `** halted (no SIN!: a machine-level fail-stop)`; WASM memory 19,464,192 B |
| Production wrapper, 100,000 calls | PASS; 34 re-instances; 117.9 s; RSS 74,883,072 B; heap 4,953,256 B |
| Version/cap | version 2; 100 Good and 100 Hard end at interval 3,650 |

### Bounded incremental rows

| Test | Result |
|---|---|
| 72+ byte item key, 102 events | 9 rows, largest 6,894 bytes, 0 × 413, pending 0; chunk ids are per-device so rows stay bounded |
| Stale history save after e1+e2 | server keeps both `e1,e2` once each |
| Stale base item save | server keeps both item A and item B |
| Invalid/oversized row | quarantined in `glon-cloud-quarantine-v1`, later rows continue |

### Restore, 1.5 s artificial network latency, 100 items

| Events | Time | `/api/sync` requests | Bytes | JS heap |
|---:|---:|---:|---:|---:|
| 1,000 | 4.225 s | 1 | 44,051 | ~10 MB |
| 5,000 | 4.548 s | 1 | 44,051 | ~10 MB |
| 10,000 | 4.362 s | 1 | 44,051 | ~10 MB |
| 50,000 | 4.232 s | 1 | 44,051 | ~10 MB |

Restoration fetches materialised item rows and deliberately skips history
chunks unless the device already has local history. This removes the
history-length term from first restore.

### State and concurrency

| Test | Result |
|---|---|
| B1 stale app | second device's `current.items` contains the first device's item; history is intentionally empty on a fresh restore |
| Two-device race/retry | 27 total / 27 unique events; 0 duplicates; 6 Again |
| Three devices | 3 shared-row events + 9 distinct events = 12 total / 12 unique; all `Synced.` |
| SRS7 regressions | `browser_race`, `lesson_conflict`, `account_switch`, 1,000-error sweep all pass |
| SRS6 JSDOM | `LEARNER_TESTS_PASS`, `CLOUD_RESTORE_TESTS_PASS` |

### Authentication

| Test | Result |
|---|---|
| Longest valid login (64-byte username, 128-byte password, all %XX) | 595 bytes; accepted (200) |
| 256-byte cap | rejected: 595 > 256; candidate uses 640 bytes |
| Per-IP failed login, local | 30 × 401 then 429; another IP 200 |
| 1 KB malformed login, staging | 413 before decoding; attack p50 ~0.15 s |
| 1,000 error requests | 500 × 409 + 500 × 401; login after 200 |
