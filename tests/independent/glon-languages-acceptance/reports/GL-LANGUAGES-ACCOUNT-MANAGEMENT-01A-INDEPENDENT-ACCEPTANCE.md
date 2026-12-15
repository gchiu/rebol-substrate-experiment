# GL-LANGUAGES-ACCOUNT-MANAGEMENT-01A — independent acceptance (pilot-11)

**Verdict: ACCEPT the pilot-11 application and its deploy/rollback
procedure.** All three corrections I asked for in AM01 are verified
independently: atomic changes and resets, fail-safe failures, and
compare-and-swap. The rollback guard works as described.

**Two deployment blockers remain, both outside the application code:**
1. **Publication.** `account-management-01a` isn't on GitHub.
2. **Tutorial gate (G13).**
   - The deploy script rewrites the tutorial's build references to pilot-11,
     although its screenshots and `TESTED-BUILD.json` are from pilot-10.
   - The tutorial doesn't yet explain changing a password, temporary
     passwords or the forced change.

| | |
|---|---|
| Reviewer | Claude (Opus 5.5), independently of the implementer (DeepSeek) |
| Date | 2026-12-16 |
| Candidate | `account-management-01a` **53aa9be3c199062438a6fb838b7ff99a0a9c497b**. Its parents: merge 43298719 (of `origin/design/glon-languages-policy` 8b199a86 into AM01 e9b5ee47). In DeepSeek's `~/repos/glon-acct-r`, `vps-cleanup-02` (85a1f0e) is a separate later branch. |
| Publication | **Not on GitHub.** `ls-remote`: `design/glon-languages-policy` = 8b199a86; there is no `account-management*` ref. Imported here from a bundle (sha256 3a09923e…), verified. |
| Build | `20261215-srs9-pilot-11` |
| Runtime | unchanged: `/var/tmp/glon-srs9-runtime/glon-o2` and `web.glon`. SQLite unchanged, frozen S1 untouched. |
| Live classroom | not touched. I only read the live `app9457.glon` and `web/`, and copied them (no database) for the rehearsal. |

## 1. Provenance and reconciliation

- **Published pilot-10 baseline:** the branch now merges
  `design/glon-languages-policy` 8b199a86, which brings in 5840a4e8,
  a04831ad and 8b199a86. AM01 e9b5ee47 stays in the history.
- **Candidate overlay** (`docs/design/account-management-01a/candidate/`):
  - `SHA256SUMS` verifies;
  - `app9457.glon` equals the repository's `apps/.../app.glon` apart from the
    port (9455 against 8443);
  - `cloud.js` (69690f95) and `progress.html` (c5875f49) are unchanged from
    AM01, so AM01's browser results carry over and were re-run anyway.
- **DeepSeek's preview** (`/var/tmp/glon-account-management-01-preview`): the
  app equals 01A apart from the port, and all five changed web files are
  byte-identical to the overlay.
- **Live baseline:** my copy of the live app is `bd91527c…` and the live
  build is `20261214-srs9-pilot-10`. Both match the deploy preflight.

## 2. Reproduced candidate tests (on the VPS, isolated)

| Test | Result |
|---|---|
| `tests/account-management-01/acceptance.py` (API) | **72/72**, `ACCOUNT_MANAGEMENT_API_OK`, RSS/HWM 36.8 MiB. Its `LIVE_DB` was pointed at my synthetic pilot-10 database. **It still copies the live database by default**; that recommendation from AM01 is still open. |
| `tests/account-management-01a/resilience.py` | `ACCOUNT_MANAGEMENT_RESILIENCE_OK`, 90 PASS lines (failure injection at every write of both transactions, plus the stale-verifier compare-and-swap race) |
| `tests/account-management-01a/rollback_rehearsal.py` | **35 PASS**, `PILOT11_ROLLBACK_REHEARSAL_OK`. I ran it with `STAGE` pointed at my own full copy (`cp -a`, not hard links) of the live app and web, and `SYNTH_DB` at my synthetic database. By default it hard-links the live web tree and reads `candidate-pilot-10`'s database. |
| `tests/account-management-01a/browser.js` | not run (no Node). My Python port of the AM01 `browser.js` covers the same flows, because `cloud.js` and `progress.html` are unchanged. |

## 3. Independent results

| Area | Result |
|---|---|
| **Atomicity: D2a (teacher reset), revocation fails** | **Fixed.** 500 "session revoke failed"; nothing changed: no temporary password, `must_change=0`, no event, and the student's existing session is still valid. Fails safe. (`am01_probe.py` §3) |
| **Atomicity: D2b (self-service), audit insert fails** | **Fixed.** 500 "password event record failed"; the old password still works, the new one doesn't, the other device stays signed in, and no partial event. |
| **Compare-and-swap (D1)** | The update is now `WHERE … salt=? AND hash=? AND n/r/p=? RETURNING id`, returning 409 "password changed concurrently" (code read; DeepSeek's deterministic race passes). My timed race trials (10 offsets) and dual-device trials: no reset overridden, and exactly one device wins. |
| **Transaction isolation under `--http-bridge`** | Verified in the runtime source: `http_serve` (`glon_http.c` ~931–960) dispatches one request, then `http_drain_services()` drains every sec and SQLite callback before the response is taken and the next request is admitted. A `BEGIN IMMEDIATE … COMMIT` on the shared connection therefore can't interleave with another request. scrypt runs before `BEGIN`, so the write lock isn't held during hashing. |
| **Unsynchronised progress** | X2: a queue held during a teacher reset, a revoked session and the forced change is uploaded afterwards. X1: progress studied offline on another device after a change uploads after signing in with the new password. Backend transactions never write `student_lessons`. |
| **Rollback guard** (`am01a_guard_probe.py`: the rollback script's database step, then pilot-10) | A flagged account's temporary password gets **no session** (500 "session store failed", 3 of 3 attempts); a wrong password gets 401. An unflagged student can be created, sign in and save (201/200/200). The server never halts; existing progress is unchanged. |
| **Re-deploy after rollback** | The guard is dropped by `deploy-pilot11.sh` (rehearsal); the forced change resumes (`must_change=1`, sync 403). |
| **P1–P7 shared-device privacy** (unchanged `pilot09/privacy_probe.py`) | **58/58 PASS** on pilot-11 behind Caddy |
| **Browser** (`am01_browser.py`: port of AM01 `browser.js`, plus X1–X3) | **62 PASS, 0 FAIL**, 2 findings (L1 below, unchanged) |
| **API probes** (`am01_probe.py`) | **33 PASS, 0 FAIL**, 4 findings. In AM01 there were 6; the D2a and D2b partial states are gone. |
| **Auth, CSRF, headers through Caddy** | Teacher API 401 with or without a forged `X-Glon-Teacher`; password endpoint 401 without a session, also with a foreign `Origin` and `X-Forwarded-Host`; the AM01 checks (CSRF 403, foreign origin 403, rate limit 429) pass again in the probe. |
| **Plaintext** | No test password in the Caddy access log, server log or database. |
| **Memory** | HWM 36.8 MiB, unchanged from AM01 |

## 4. Deployment blockers

**B1 — publish the branch.** Push `account-management-01a` (53aa9be3) to
GitHub. The deploy procedure starts from `git archive account-management-01a`,
so the deployed source must be on the remote first.

**B2 — the tutorial gate (G13).**
- **False relabelling.** `deploy-pilot11.sh` runs `sed s/pilot-10/pilot-11/`
  over `student/tutorial.html` (lines 21 and 307 on live). The tutorial
  would then claim its screenshots and video come from `20261215-srs9-pilot-11`.
  But they were captured on pilot-10, and `TESTED-BUILD.json` (excluded from
  the sed) still records pilot-10 hashes, including `cloud.js` `6b33ca56…`.
  The deploy must leave `tutorial.html` alone, or the tutorial must be
  recaptured on pilot-11 first.
- **Missing content.** The tutorial says to ask the teacher if you forget your
  password. It doesn't cover Account settings → Change password, the
  temporary password, or the forced-change screen that hides progress until
  the change. It also doesn't say that an offline device keeps working with
  the old password until it reconnects (L1).
- **Effect.** Students meeting the forced change for the first time would
  have no guidance. DeepSeek's own report leaves this gate open.

## 5. Non-blocking findings

- **N1 — rollback user experience.** Under the guard, a flagged student who
  types the correct temporary password sees 500 "session store failed". A
  wrong password gives 401, so the two are distinguishable.
  - A pilot-10 teacher reset doesn't unblock a flagged account (reset 200,
    then login still 500). Only re-deploying pilot-11 does.
  - Add both to `DEPLOY-ROLLBACK.md`, so the teacher knows to say "wait for
    the fix" rather than reset again.
  - This is acceptable for a short rollback window.
- **N2 — future runtime dependency.** The atomicity relies on the bridge
  contract that a request's callbacks either all run or the process stops
  (on today's runtime a callback error is fatal, the service restarts and
  SQLite discards the open transaction).
  - If the callback-error containment from `io-hardening/01` (F2, not merged)
    is later adopted, an error between `BEGIN` and `COMMIT` would leave the
    shared connection inside an open transaction: later autocommit writes
    from other students would join it and never commit.
  - Before adopting F2 for this app, add a `ROLLBACK` on contained request
    errors, or have the runtime roll back an open transaction when a request
    fails.
- **N3 — the API test still defaults to a live-database copy** (AM01
  recommendation). The rehearsal defaults to hard links into the live web and
  to `candidate-pilot-10`'s database. Parameterise both.
- **N4 — deploy failure after stop.** If the backup or swap fails after
  `systemctl stop`, `set -e` leaves the classroom down until an operator
  acts. The script prints the rollback command only for smoke-test
  failures. Run deploys attended, as planned.

**Unchanged architectural limitations from AM01:**
- **L1:** offline verifier on other devices;
- **L3:** serial scrypt, about 2 s for 16 simultaneous logins;
- **L5:** no Unicode normalisation;
- **L6:** `origin-ok?` trusts `X-Forwarded-Host`, safe behind Caddy.

**Resolved:**
- **L2:** rollback now guards flagged accounts.
- **L4:** transactions now exist, under the bridge contract (N2).

## 6. Test environment and retirement

Everything ran under `/home/graham/.cache/agent-tmp/am01t.0oii` (owner-only,
634 MB): the 01A tree (`t01a/`), logs (`a-api.log`, `a-res.log`,
`a-rb.log`, `a-probe.log`) and synthetic or disposable databases only. It
reuses the AM01 environment.

The isolated stack (01A backend on 42693 and a Caddy copy on 35047) was
stopped by exact PID, and the tunnel closed. The 11 disposable accounts on it
are all quarantined.

Under the artefact-retirement policy:
- **Class 1, after this report is published:**
  - `stagecopy.*` (310 MB: a copy of the live app and web tree, with a
    synthetic database, no student data);
  - `t01a/`, `probe01a*`, `guard-*`;
  - `stack/web` and `web01a` (hard links into the preview);
  - `am01a.bundle`.
- **Class 2:** the logs. They're summarised here, so keep them only until
  the branch is published.

Nothing was deleted; removal needs approval.

## 7. Evidence

- **Tests:** `tests/independent/glon-languages-acceptance/account-management-01/`,
  adding `am01a_guard_probe.py`.
- **Commands:**
  - `am01_probe.py t01a p10/app.glon OUT`;
  - `am01_browser.py WORK` (GLA_*);
  - `pilot10/run_status_all.py pilot09/privacy_probe.py WORK`;
  - `am01a_guard_probe.py WORK`;
  - DeepSeek's three tests, with only the path constants changed as stated in §2.
