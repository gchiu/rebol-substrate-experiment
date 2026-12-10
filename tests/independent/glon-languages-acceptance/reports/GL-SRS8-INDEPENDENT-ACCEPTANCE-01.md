# GL-SRS8-INDEPENDENT-ACCEPTANCE-01

This is the independent acceptance test of the SRS8 candidate on Glon Languages accounts staging (build `20261210-srs8-06`). It ran on 2026-12-10, 08:11–09:31 UTC. The tester (Claude) is independent of the implementation.

The suite under test is the immutable baseline at commit 4d752d41 (`tests/independent/glon-languages-acceptance/`, tree `88ce9359`). It was run unmodified through `srs7/run_all.sh`. SRS8-specific probes were kept separately, and none of them changes the baseline. DeepSeek's SRS8 results (`gl-srs8-persistence-architecture-01.md`) were not relied on.

## Decision

The SRS8 fixes for the three SRS7 blockers work. Data that SRS8 creates itself was never lost or duplicated, across concurrent devices, a crash, restarts and histories of up to 10,000 reviews. The baseline suite still **fails**, and a single student's data can crash the server for everyone.

| Area | Decision |
|---|---|
| Runtime stability | **FAIL** (P1) |
| Student data integrity | **PASS** for SRS8 data; **FAIL** for history created before SRS8 (P2) |
| Concurrent-device correctness | **PASS** |
| Long-term student account viability | **PASS** (10,000 reviews) |
| Authentication and isolation | **PASS** |
| Resource management | **PASS** |
| Operational readiness | **FAIL** for production; for the pilot, see "Before a pilot" |
| Limited five-student pilot | **FAIL** until P1 is fixed. With P1 fixed, the oversized rows repaired, and the pilot starting from a clean database and fresh browser profiles (or with P2 fixed), the remaining items are non-blocking for five students |
| Public production | **FAIL** |

Baseline verdict: `SRS7 ACCEPTANCE: FAIL` (the runner's own label). 35 checks passed. Two reconciliations failed, both from P2 (the 2,000- and 5,000-review growth accounts).

## Pilot release blockers

**P1. One student's oversized history row crashes the server, again on every later sync.**

- **Why rows can grow.** SRS8 merges history on the server: `__srs_h_*` UPSERTs union the stored events with the incoming ones. The merged result is never checked against the 8,192-byte state limit. Each PUT is under the limit, but the stored row grows.
- **How it fails.** Reading back a row of about 64 KB (one account, ten 40-event PUTs to one row id) halts the runtime: `sqlite/reply: ** halted (no SIN!…)`, `service drain failed`, `http: stopped`. The service exits, and systemd restarts it (08:15:17 UTC). A row of 57,984 bytes was still read correctly.
- **It repeats.** Every later history sync of that account crashes the server again: reproduced at 09:07:42 UTC (journal time; restart counter 1). A fresh-device restore (`history=0`) skips the row and does not crash.
- **On runtime a4133ff6 it happened only in this test.** Both of the crashes on the current runtime were caused by my probes. An earlier version of this report said the server log showed the same halt during DeepSeek's SRS8 work. **That was wrong:** see "Server crash history" below. DeepSeek's SRS8 report had none to mention. The two crash dumps show the evaluator heap at its ceiling (`HP≈1081344`).
- **Who can trigger it.** Any authenticated student, by sending different events to the same row id. Migrated history also triggers it (P2): DeepSeek's `s8state` already holds four rows of 27–34 KB, and `s7stage` holds 9.3 KB.
- **Fix.** The server must refuse a union whose result exceeds the limit. The runtime must make an oversized SQLite reply fail only its own request, which completes the request isolation of 0c7f0efe. The poisoned rows must also be repaired. The probe account `s8pgrow`, which crashes the server on each history sync, was quarantined after its evidence was preserved (see "Quarantine of s8pgrow"). No genuine student data was modified.

**P2. History created before SRS8 is duplicated once per device.**

- **The cause.** `srsRows` uploads an event as this device's own when its id does not start with `ev-learner-`, or when it starts with this profile's own prefix. Every pre-SRS8 event (`ev-<uuid>`) therefore counts as "own" on every device.
- **Measured.** Each returning device re-uploaded that history into its own rows:
  - 2,000-review account: 3,799 events on the server, 1,773 duplicate ids, Again 489 instead of 263;
  - 5,000-review account: 9,861 events, 4,857 duplicate ids, Again 1,261 instead of 639.
- **Further effects.**
  - Chunk positions shift as merges reorder history, so the server unions grow rows, which feeds P1.
  - Local schedules are unaffected, because the client deduplicates by id. The server copy, and anything counted from it, is wrong.
- **Not affected.** With SRS8-format ids, the same 5,000- and 10,000-review runs reconcile exactly.
- **Effect on the pilot.** This blocks the pilot only if it imports existing histories: earlier staging or production learners, or browsers holding local progress from the earlier app. A pilot that starts from a clean database and new browser profiles avoids it.
- **Fix.** Give legacy events a single owner. Either stamp them once at migration, or put them in one shared legacy row, or deduplicate by id across rows on the server.

## SRS7 blockers: resolved

| SRS7 blocker | SRS8 result |
|---|---|
| **B1: a second device's stale save deleted events** | Two-device and three-device accounts in the concurrent phase reconcile exactly (120/120, 165/165). The scenarios pass: `stale` 20/20, `three` 75/75, `clocks` 30/30. Nothing was lost across the crash and the controlled restart |
| **B2: the scheduler died after 4,083 calls** | 12,000 calls in one page with no failure. Intervals are capped at 3,650 days. Invalid states throw, and the scheduler then recovers. Scheduler version 2. No grade was lost in any growth run |
| **B3: an oversized row blocked all later saves** | `oversize_row.py`: 55/55 events, nothing pending, largest row 6,814 B |
| **L1: "Synced." while changes were pending** | 0 of 37,431 probe samples (SRS7: 9%) |

## Non-blocking limitations (production)

- **L-a. Unexplained 60 s hangs.**
  - During the 15-minute concurrent phase, five scripted requests hung until the client's 60 s timeout, at 08:14:28, 08:17:05, 08:19:41, 08:22:19 and 08:24:55 UTC.
  - None of the five appears in Caddy's access log. The VPS `ListenDrops` counter did not change (5 before and after). So they did not reach Caddy and are not application or runtime stalls.
  - The likely cause is the network path or the TLS handshake. Clients retry, and no data was lost. This needs a server-side packet trace before production.
- **L-b. Login lockouts.**
  - After 30 wrong passwords on real accounts from one IP within 5 minutes, every login from that IP gets 429 for up to 5 minutes, including correct ones. A classroom behind one NAT can be locked out by one student. The 5-wrong-passwords lockout per username (also blocking the right password) lets anyone lock out a known student.
  - Spoofed `X-Forwarded-For` headers do not bypass the limit: Caddy replaces them. Unknown usernames do not count, and response timing does not reveal whether a username exists.
  - Acceptable for five supervised students. Production needs an edge limiter and a self-service unlock.
- **L-c. Restore and catch-up times grow with history** (measured on a 1.5 s link):

  | Reviews | Fresh restore, end to end | Returning-device sync | First upload |
  |---|---|---|---|
  | 2,000 | 47 s | – | 65 s |
  | 5,000 | 55 s | 1.2 s | 198 s |
  | 10,000 | 63 s | 32 s | 402 s |

  Fresh restore includes page assets and the post-login reload. The first upload is a full offline backlog.
- **L-d. Client IP addresses are logged.** The access log records `X-Forwarded-For`, so student IP addresses are kept for up to 5 × 10 MiB of logs. No secrets appear in any of the 54,790 lines scanned, across all rotations.
- **L-e. Test certificate on the internal hop.** The internal hop still uses the test certificate, and the unit is a `systemd-run` transient unit. Production also needs a real TLS name and ACME.
- **L-f. Cosmetic.** A stray `#[func]` line is still printed after each "listening" line.

## What passed

- **Identity.**
  - Runtime: `7010e32e…0fa0e`, the same a4133ff6 `-O2` binary as SRS7, verified byte-identical earlier. Same binary after the crash and both restarts.
  - Modules: `web.glon` `d9437ad3…`, `app9457.glon` `2d522476…`, `cloud.js` `5b7ca514…`, `learner.js` `b768e023…`, `app.js` `d186ccf9…`, `scheduler.js` `c13fb286…`, `scheduler.glon` `81e9a623…`, `version.js` `f6ccdb1d…`.
  - Caddyfile `e40da85e…`, unchanged from SRS7. These match the SRS8 report, which lists them under build `srs8-02`.
  - Auth body limit 640 bytes. Runtime `--http-max-body 12288`. Caddy body limit 12 KB.
- **Scale.**
  - 1,055 browser review grades and 50 lesson completions across 18 accounts.
  - 2,151 browser saves from the student drivers.
  - 22,041 seeded history events.
  - 1,661 scripted-student requests and 817 hostile requests in the concurrent phase.
  - 1,000 error-path requests and 12,000+ login-burst requests.
- **Single-device and multi-device integrity.** Every SRS8-format account reconciles exactly: s8aa 117, s8ab 121, s8ac 66, s8ad 141, s8ax 165 (three devices), s8ay 120 (two devices), plus the scenarios and the 5,000/10,000 runs (5,021 and 10,051). All Again counts and lesson completions match. There are no duplicates.
- **Restart and crash.**
  - A controlled restart at 08:22:33 and the P1 crash at 08:15:17 cost only 502s for the 3 seconds each took. Every account reconciled afterwards.
  - Fresh restores derive identical item states.
- **Lost save responses** (6, after the server committed) converge with no duplicates. Offline study plus retry: 55/55. Legacy id-less events are kept.
- **Malformed requests.**
  - 26 kinds, every one answered 400, 401, 403, 413 or 414, apart from the moment of the crash.
  - The 1 KiB, 12 KB and 20 KB logins are now refused before decoding.
- **SQLite error paths.** 1,000 requests with 20/20 login canaries, no 5xx, p95 0.61 s.
- **Isolation.** 38/38.
- **Login bursts.**
  - All maximum-size attack bodies are refused with 413.
  - With 24 attackers, a legitimate student's median response was 0.35 s and the slowest 0.53 s (SRS7: 9.1 s).
  - No legitimate request failed.
- **Resources** (VPS monitor, 469 samples at 10 s):
  - glon peak RSS 46.9 MB;
  - lowest available host memory 482 MB of 1.9 GB;
  - lowest free swap 3,438 MB of 4 GB;
  - root disk at least 11.4 GB free, `/tmp` 799 MB free;
  - **no OOM kills** (`oom_kill` stayed at 1, from before the test).
  - The only restarts were the P1 crashes and the controlled one. Local browsers were all closed afterwards.
- **Existing data.** The 10 original students who have lesson rows still hold the same 126 rows, with an identical hash (`a552fa72…`), before SRS7 and after this test.

## Before a pilot

1. **P1:**
   - bound the server-side union to the state limit;
   - fix the runtime so an oversized SQLite reply fails only its own request;
   - repair or remove `s8state` and `s7stage` (below the crash size today, but over the state limit), and remove the quarantined `s8pgrow`.
2. **P2:** fix legacy-event ownership, or start the pilot from a clean database, with students told to use fresh browser profiles.
3. Back up the database before the pilot. Run the service as a persistent unit.
4. Rerun the unmodified baseline (`srs7/run_all.sh`), then `srs8/run_srs8.sh` with `GLA_ALLOW_SERVER_CRASH=1` (about 3½ hours).

## Accounts created (disposable)

From the baseline run (prefix `s8a`):

`s8aa s8ab s8ac s8ad s8ae1 s8ah s8aiso1 s8aiso2 s8ak s8aovr s8ap2k s8ap5k s8aq10k s8aq5k s8ar1 s8av1 s8av2 s8ax s8ay s8azclocks s8azlegacy s8azlostack s8azoffline s8azslide s8azstale s8azthree s8aval-ok_92478`

From the probes: `s8ripa`–`s8riph` and `s8pgrow` (now quarantined).

## Quarantine of s8pgrow

`s8pgrow` was the disposable account used by the P1 reproducer. It holds one history row (`__srs_h_0123456789abcdef_0`) of 64,424 bytes with 400 events, SHA-256 `6fafd1b57874299d…`. Any history sync of the account stops the server.

At 09:40 UTC, using `srs8/vps/quarantine.py`:
1. **Evidence preserved** on the staging host under `~/scratch/claude-srs8-evidence-20261210T094006Z/`:
   - `accounts-before-quarantine.db`: a full online backup of the database, 19.4 MB;
   - `s8pgrow-rows.json`: the row's content, size and hash.
2. **Account disabled:** its status was set to `quarantined` and its 2 sessions were revoked. The row itself was left in place.

**Verified afterwards:**
- logging in with the correct password returns 401;
- the teacher dashboard no longer lists the account, but still lists the other accounts;
- the 10 original students' 126 rows are unchanged (hash `a552fa72…`);
- the service was not restarted.

To reproduce P1 from the evidence, restore the backup into a scratch copy of the app and sync that account. Alternatively, run `srs8/oversized_history.py` against a disposable staging account.

## Server crash history (staging, 8–10 December)

`srs8/vps/crash_timeline.py` matches each run in `server.log` to its systemd start and exit. The journal covers 61 starts from 2026-12-08 05:22 UTC.

| When (UTC) | Runtime | Unplanned exits | Of which `** halted` | Cause and test |
|---|---|---|---|---|
| 8 Dec 05:54–06:06 | build of 7 Dec (before 0c7f0efe) | 6 | 0 | "sqlite field too large" made the whole service drain fail. Triggered by my srs4 acceptance test. Fixed by 0c7f0efe |
| 8 Dec 08:18–08:21 | 0c7f0efe (srs5) | 27 | 21 | My srs5 hostile test. The runtime first correctly refused fields of 9,039 and 30,039 bytes, then halted in `sqlite/reply`; 6 further exits were in login dispatch. Recorded at the time as srs5 blocker 4 (recursive form and URL decoding in `web.glon`), which a4133ff6 fixed. The 21 halts are in `sqlite/reply`, like P1, so a large reply may also have contributed; this was not separated at the time |
| 9 Dec 21:33 – 10 Dec 08:15 | a4133ff6 (SRS6, SRS7 and SRS8 deployments) | 0 | 0 | No crash during the SRS6 and SRS7 acceptance tests or DeepSeek's SRS8 work |
| 10 Dec 08:15:17 | a4133ff6 `-O2` (SRS8) | 1 | 1 | P1, by `srs8/oversized_history.py grow` (this test) |
| 10 Dec 09:07:42 | a4133ff6 `-O2` (SRS8) | 1 | 1 | P1 recurring, by `oversized_history.py resync` (this test) |

**Totals:**
- 35 unplanned exits;
- **23 `** halted` crashes:** 21 on 8 December during the srs5 test and 2 today from the P1 probes;
- 29 runs with a failed drain.

Not one crash came from DeepSeek's own SRS8 work. The crash class itself, a machine halt in `sqlite/reply` that stops every student, is the same as in P1.

## Probe scripts

The probes are kept in `srs8/`, beside the unchanged baseline; see `srs8/README.md`. `srs8/run_srs8.sh` runs them all and ends with `SRS8 PROBES: PASS/FAIL`.
- `oversized_history.py`: the P1 reproducer. It is opt-in with `GLA_ALLOW_SERVER_CRASH=1`, because it stops the server.
- `legacy_duplicates.py`: the P2 reproducer. It counts duplicates after the unchanged baseline `growth.py` has seeded pre-SRS8 ids.
- `growth_s8ids.py`: the 5,000- and 10,000-review runs with SRS8-format ids.
- `scheduler_probe.py`.
- `login_rate.py`.
- `vps/`: host-side scripts. `monitor.sh` records memory, swap, disk and OOM kills; `crash_timeline.py` builds the crash history; `hangs.py` and `logscan.py` check the access log; `quarantine.py` preserves evidence and quarantines an account.

When these runs were made, the growth runs used a 712-key file, now `srs8/data/item-keys-712.json`. The P1 run used the earlier draft of `oversized_history.py grow` with the same row shape.
