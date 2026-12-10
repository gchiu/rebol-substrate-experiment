# GL-SRS9-INDEPENDENT-ACCEPTANCE-01

This is the independent acceptance test of the SRS9 pilot candidate on accounts staging. It ran on 2026-12-10 between 13:38 and 16:36 UTC. The tester (Claude) is independent of the implementation (DeepSeek).

| | |
|---|---|
| Build | `20261210-srs9-pilot-01`, served by accounts staging |
| Runtime basis | `integration/runtime-sqlite-reply-containment` df12b5f7 (on 66ebe33e), independently accepted for the server profile in `GL-RUNTIME-HTTP-CONTAINMENT-ACCEPTANCE-02-INTEGRATION.md` |
| Gate | `srs7/run_all.sh` (4d752d41) and `srs8/run_srs8.sh` (66ebe33e). Neither script was modified; the run needed a navigation shim, described below |
| DeepSeek's records | `viking://resources/glon-languages/gl-srs9-pilot-integration-01.md`, `gl-srs9-failure-containment-01.md` |

## Decision

**Five-student pilot: PASS, conditional on four deployment items.** These are operational, not application defects:

1. **A publicly trusted HTTPS certificate** for the address students will use. Today the staging hostname serves a certificate from Caddy's own local CA (12-hour lifetime, renewed automatically), which browsers reject. As instructed, this is tracked as a deployment requirement, separate from application acceptance.
2. **Rebuild the runtime at `-O2`.** The deployed binary has the right source (df12b5f7: the candidate worktree is clean at that commit, and the binary is its build output, SHA-256 `a0fd4e9c…`). Its debug information records `-g -O0`, however, and its `.glon-config` says `cflags=… -O0 -g`. Every earlier acceptance (SRS6–SRS8) required `-O2`, and DeepSeek's SRS7 deployment used it. Rebuild df12b5f7 with `CFLAGS='-std=c17 -fwrapv -Wall -Wextra -O2'` and redeploy. That change needs only a smoke test, not a rerun of this suite: `-O2` was the configuration accepted for SRS7 and SRS8.
3. **Run the service as a persistent unit.** `glon-accounts-staging.service` is still a transient `systemd-run` unit (`Transient=yes`, under `/run/user/…/transient/`), so it would not come back after a VPS reboot. SRS8 already listed this as a pilot condition.
4. **Back up the database** before enrolling students, and keep the rollback script for this build.

Two content and scope decisions also belong to the owner, not to this acceptance:

- **Starting unit.** New students land on Main Unit 2 (Upper-Intermediate), in the narration-pilot chapter (`defaultMainUnitId: main-2`, `defaultUnitId: unit-narration-pilot`). If the pilot is meant for the beginner course (Unit 1, which passed the educational review), change the default. Unit 2's FSI 25–27 lessons had critical educational findings in GL-CANTONESE-INTERMEDIATE-EDUCATIONAL-REVIEW-01, which this acceptance did not re-review.
- **Imported histories.** Do not import pre-SRS7 progress that contains id-less review events into the pilot (finding R1 below). A pilot of new accounts is unaffected.

**Public production: not ready.** The limitations are listed below, and they need work beyond the pilot.

| Area | Result |
|---|---|
| Runtime and application identity | Verified. The runtime is built at `-O0`, not `-O2` (condition 2) |
| Runtime stability | PASS. One process (PID 1434417) and 0 restarts for the whole 3-hour run; no halt on the SRS9 runtime; 0 responses of 500 or above in 34,708 requests since the deploy |
| Lost or duplicated review events | PASS for every account with event ids. **R1:** id-less legacy events are stored twice on the server (regression against SRS8) |
| 2,000- and 5,000-review legacy accounts | PASS. 2,000/2,000 and 5,004/5,004 events; P2 (cross-device duplication of pre-SRS8 ids) is fixed |
| 10,000-review accounts with SRS8/9 ids | PASS. 5,021/5,021 and 10,031/10,031, including two-device study after restore |
| Bounded history segmentation | PASS. Largest stored row 7,019 bytes (bound 14,336); no staging row over 14,336 |
| Oversized historical records | PASS on an isolated copy. Contained (sync 200 without the row, save 409, service up); repaired 400/400 events, delivered once each |
| Service after oversized responses | PASS on an isolated copy. P1 no longer reproduces: the union stops at 12,904 bytes, sync answers 200, no halt |
| Multi-device synchronisation | PASS. Stale device, three devices, clock skew, lost acknowledgements, offline study, slide position |
| Synchronisation indicator | PASS. 0 false "Synced." in 31,456 phase-1 checks plus every scenario check |
| Genuine student data | PASS. The 10 original students' 126 rows are byte-identical to the pre-SRS7 backup (`a552fa72…`) |
| Teacher account creation and login | PASS. Isolation 38/38 on the rerun (37/38 in the gate run, with one network hang) |
| 70-lesson curriculum | PASS. 70 lessons in 12 chapters and 2 main units; all 70 circles and bundles present; the first and last lesson of each unit open |
| Narration preferences | PASS on the device. They survive a reload and a sign-out and sign-in; they do not follow the student to a new browser (stored on the device) |
| Malformed requests, error paths and login bursts | PASS. 1,000 error-path requests with 20/20 canaries on the rerun; bursts of up to 24 attackers left 0 legitimate failures |
| Host resources | glon peak RSS 44.3 MB (45.3 MB at the end); available memory ≥ 675 MB; swap ≥ 3,494 MB free; root disk ≥ 8.2 GB free; `oom_kill` unchanged at 1 |

## The gate runs, and why a shim was needed

**First run, `srs7/run_all.sh` exactly as committed (prefix `n9a`): invalid.** The SRS9 home page shows one main unit at a time and opens on Unit 2. The baseline driver looks for each Unit 1 lesson circle on the page as loaded, so every browser student logged `no lesson circle fsi-01-day-0N` and studied nothing (0 lessons, 0 grades). The later steps and the growth runs depend on those students, so the run was stopped after 7 minutes. Its output is kept with the results.

This is a navigation change, not a data fault. A learner reaches Unit 1 by choosing it.

**Gate runs (prefixes `n9b` and `n9c`):** `PYTHONPATH=srs9/compat`. The shim (`srs9/compat/sitecustomize.py`) wraps only the driver's `complete_lesson()`: when the circle is missing, it clicks each main unit in turn until the circle appears, then calls the original function. No suite file, check, ledger or reconciliation rule was changed.

| Run | Verdict | Failing checks |
|---|---|---|
| `srs7/run_all.sh` (n9b), 13:47–15:26 | **FAIL** | `legacy/identical repeats kept`, `legacy/reconcile` (R1); `isolation 37/38` and `canaries ok 1/2` (N1) |
| `srs8/run_srs8.sh` (n9c), 15:26–16:19 | **PASS** | none |
| Rerun of the gate's error-path and isolation steps, unchanged (n9e), 16:27–16:35 | **PASS** | none. 1,000 requests; 20/20 canaries; 0 timeouts; 0 responses of 500 or above; p95 0.63 s; isolation 38/38 |

An attempt at that rerun straight after `run_srs8.sh` (prefix `n9d`) got 429 on its logins: `login_rate.py` deliberately locks the client address for up to 5 minutes, so that attempt is discarded. `srs9/README.md` now records the wait.

The P1 crash reproducer (`GLA_ALLOW_SERVER_CRASH=1`) was **not** run against staging. It ran on an isolated copy (below).

## Findings

### R1. Id-less legacy events are stored twice on the server (regression against SRS8)

`srs7/sync.py legacy` writes three id-less events (two identical) into a pre-SRS9 history row (`__srs_h_<key>_0`), and then studies on a browser device. Afterwards the server holds:

```
__srs_h_1b79738c63b2d996_0                         3 id-less events (the original row, unchanged)
__srs_h_1b79738c63b2d996_legacy_153aab4c55679566_1 1 id-less event   (copy)
__srs_h_1b79738c63b2d996_legacy_153aab4c55679566_2 1 id-less event   (copy)
__srs_h_1b79738c63b2d996_legacy_98430adeb99e59a4_1 1 id-less event   (copy)
```

That is 6 events where there should be 3, and 4 Again grades where there should be 3. The device migrated the events into SRS9's content-addressed legacy rows, but the original row still holds them. A fresh restore shows the correct 3, so scheduling on the device is right. The server copy, and anything that counts it, is not. SRS8 passed this check.

- **Pilot impact:** none for new accounts. Id-less events exist only in progress made by app versions before SRS7.
- **Fix:** when a device migrates a pre-SRS9 row, retire it: empty or delete the original row in the same save. Alternatively, have the server ignore the original once its legacy rows exist.

### N1. Requests that never reach Caddy (unchanged from SRS8)

During the 1h40m gate run, 7 requests from the test client got no response within 60 s: 3 from the victim and hostile load, 3 on the error path, and 1 in isolation. For the 3 error-path requests whose client times are recorded (14:17:02, 14:18:12 and 14:19:39 UTC), the access log has no matching entry. Since the deploy, Caddy has logged no request over 20 s apart from the large sync pages below. The host shows no listen-queue overflows; there were 5 listen drops, but over 12 days of uptime.

So the requests were lost on the network path before Caddy's HTTP layer, not in glon or the app. The failed canary ended the gate's error-path step after 100 of its 1,000 requests, which is why the step was rerun. The rerun had 0 timeouts in 1,000 requests.

- **Pilot impact:** a student's request may occasionally hang for 60 s. The app queues and retries, and every account reconciled with nothing lost.
- **Not resolved:** finding the cause needs packet capture with root on the host.

### Other observations

- **Long restores.** A new device restoring a 2,000–10,000-review account (on a 1.5 s-latency link) took 53–77 s: 2,000 events 56 s, 5,000 63 s, 10,000 77 s. The 8 slowest requests since the deploy (10–15 s at Caddy) are all full 60 KB `/api/sync` pages for those accounts. The `-O0` build contributes; condition 2 should help. Pilot students start with empty histories.
- **Row count after legacy migration.** The 5,000-review legacy account (`n9bp5k`) is stored as 4,222 rows (largest 848 bytes). Correct, but each sync of that account needs 26 pages.
- **Shared-address lockout (unchanged from SRS8).** 30 failed logins from one address lock that address out for up to 5 minutes. In a classroom behind one NAT address, one student's mistakes can lock out the others.
- **409 wording.** A save refused because a history row is at its bound returns `{"error":"stale lesson version"}`. The status is right, but the message misdescribes the cause.
- **`crash_timeline.py` attribution.** Four SRS9 start-up failures at 13:00:50–57 (exit status 2: `glon-lib/prelude.glon: cannot open`, fixed by DeepSeek within 22 s) printed no "listening" line. The script therefore attributed the SRS8 P1 halt of 09:07:42 to SRS9 runs. The service journal shows the a4133ff6 runtime ran from 09:07:44 until DeepSeek stopped it cleanly at 13:00:26, and that no SRS9 run has halted. The historical total is still 23 halts, all from before SRS9.

## Isolated copy: P1 and oversized-record recovery

A second instance ran on the staging host:
- the same binary (`a0fd4e9c…`) and `web.glon`;
- `app9457.glon` with only its listen port changed (to a separate loopback port);
- an empty database;
- a copy of the staging Caddyfile with only its site address, upstream port and log path changed, and its own Caddy data directory, so it had its own local CA;
- reached through an SSH tunnel.

Staging was never touched, and both units were stopped afterwards.

- **P1** (`srs8/oversized_history.py`, `GLA_ALLOW_SERVER_CRASH=1`):
  - round 0 stored 6,464 bytes and round 1 stored 12,904;
  - round 2 was refused with 409 (union bound);
  - fresh restore 200, history sync 200, next request 200;
  - 0 halts and 0 restarts.

  The result was `RESULT history sync answered`, where SRS8 had P1 REPRODUCED.
- **Recovery:**
  1. `srs9/vps/inject_row.py` planted the preserved `s8pgrow` evidence row (64,424 bytes, 400 events, 400 distinct ids) in the disposable account `i9arec`.
  2. `srs9/oversized_recovery.py before` passed: restore 200, history sync 200 without the row, save into it 409, later login 200, and the service up.
  3. DeepSeek's `tests/srs9/repair_history.py` (`714ce347…`), run with `--apply --backup` on the stopped instance's database, split the row into 190 rows (400/400 events, largest 1,137 bytes).
  4. `oversized_recovery.py after 400` passed: 400 distinct events delivered once each, largest row 1,151 bytes as served.

## Identity

| Item | Value | Verified |
|---|---|---|
| Runtime | `/var/tmp/glon-srs9-runtime/glon` `a0fd4e9c1ab87245…` (529,688 bytes) | Equal to the build output in `/var/tmp/glon-runtime-integration-candidate`, which is clean at df12b5f7. Its embedded paths name that directory. DWARF producer `-g -O0`; `.glon-config` `profile=server`, `modules=http,sec,sqlite,loop`, `cflags=-std=c17 -fwrapv -Wall -Wextra -O0 -g` |
| `web.glon` | `d9437ad3…f54b` | Matches the a4133ff6 module |
| `glon-lib/` | 8 files | Byte-identical to the candidate worktree's |
| App | `app9457.glon` `66bfd3d4…aa40` | Matches DeepSeek's record |
| `cloud.js` | `1fbb8a91…3554` | Matches DeepSeek's record |
| Served build | `v=20261210-srs9-pilot-01` on every script | |
| Command line | `--http-bridge --host-bridge native --http-max-body 12288 --http-root … --io-root … --allow-file-read --allow-file-write`, binding the loopback upstream port | Running process |
| Caddy | `request_body max_size 12KB`; access log with Cookie, Authorization, X-CSRF-Token and Set-Cookie removed; client `X-Glon-Teacher` stripped site-wide | 57,375 access-log lines scanned, 0 sensitive values |

## Load summary

- **Phase 1 (gate):** 10 browser sessions, 6 of them on a 1.5 s link, 4 on a phone layout. One account was used from three devices and one from two. They completed 42 lessons, graded 396 cards and made 1,741 saves, with 0 page errors and nothing left pending. The scripted victims made 1,460 requests: median 0.43–0.5 s, p95 1.3–1.9 s, no responses of 500 or above, 3 network hangs (N1). The hostile client's 724 malformed requests were all answered 4xx, apart from 2 network hangs.
- **Login bursts** (8–24 attackers for 60 s each; 1 KiB plain, 1 KiB percent-encoded, 12 KB, rotating usernames): 0 legitimate failures; legitimate p95 0.50–0.68 s, maximum 3.0 s. Bodies over the cap were refused with 413.
- **Growth:** 2,000 + 5,004 legacy-format events (gate) and 2,000 + 5,021 + 10,031 SRS8/9-format events (probes), all reconciled exactly.

## Accounts created (disposable)

- **Staging:**
  - `n9a*`: 12 accounts, the invalid first run;
  - `n9b*`: 24, the gate;
  - `n9c*`: 14, the probes (`n9cpg` was created but not used: P1 did not run on staging);
  - `n9d*` and `n9e*`: 4 each, the error-path and isolation reruns;
  - `n9pcp`, `n9pcq`, `n9pcr`: curriculum and preferences.
- **Isolated copy only (stopped):** `i9apg`, `i9arec`.

Each password is random and kept only in its run's results directory.

## Test location

- `tests/independent/glon-languages-acceptance/srs9/`: the shim, the recovery probe, the row-planting helper, the curriculum and preferences probe, and a README.
- The baseline suites `srs7/`, `srs8/` and `lib/` are unchanged.
