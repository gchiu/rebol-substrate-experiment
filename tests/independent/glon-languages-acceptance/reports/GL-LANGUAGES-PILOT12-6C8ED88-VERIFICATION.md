# GL-LANGUAGES-PILOT12 — Targeted verification of 6c8ed88 (F1–F6)

Reviewer: Claude (independent of the implementer, DeepSeek). Date: 2026-12-17 (UTC).
Candidate: `class-enrolment-01` at **6c8ed880f833b6a2d3451708470bbc168fa3ab3b**, build `20261216-srs9-pilot-12`.
The tutorial packages verified here are commit **6eacb846** (6c8ed88 plus the tutorial packages only).
Previous reports: `GL-LANGUAGES-PILOT12-FINAL-REACCEPTANCE.md` (71e6b6d9, with addendum d8daa6d8).
The addendum tested **7185b9f**, not 6c8ed88.

As instructed, closed issues were not reopened unless they could be reproduced on 6c8ed88.
No production change was made. The tests used only the isolated stack at
`/home/graham/.cache/agent-tmp/p12re.tC49` on the VPS. Its database contains no real students.

## Verdict

| Item | Result on 6c8ed88 |
|---|---|
| F1: synthetic tutorials refused in production | **Fixed.** 8/8 probes pass (below). |
| F2: Pilot-11 rollback timestamp kept by forward recovery | **Fixed.** Kept in all forward-recovery runs. |
| F3: interrupted deploy and rollback | **Fixed.** `recover-class-enrolment-01.sh --apply` recovers every crash point tested: 10 deploy points and 6 rollback points. |
| F5: edition-lock text "Mandarin Edition ()" | **Partly fixed, cosmetic.** The authorised-editions list is fixed. The lock card still shows "()": `student/app.js:761` and `courses/mandarin/student/app.js:761` print an empty `courseId`. Not blocking. |
| F6: Mandarin tutorial link | **Fixed.** The Mandarin header has 教程. |
| Tutorials (both editions) | **Verified.** Recaptured on 6c8ed88; checks 12/12 and 20/20 in both editions; production `validate_tutorial.py` passes. |
| **F7 (new): production deploy smoke test** | **FAIL, release-blocking.** See below. |
| **Release G13** | **NOT READY until F7 is fixed.** Re-verification takes about 5 minutes (scenario `SMOKE`). |

## F7: the production deploy always fails its own smoke test

`deploy-class-enrolment-01.sh` runs under `set -euo pipefail`. Line 260 is:

    curl -sk … /courses/mandarin/audio/manifest.json | grep -q 'nar-zh-' || smoke_ok=0

The manifest is 241,789 bytes. `grep -q` exits at the first match, so curl gets SIGPIPE while it is still writing and exits with status 23. With `pipefail` set, the pipeline fails even though the text was found. Lines 256 and 258–263 use the same pattern, so any large enough reply can fail them.

The failure is deterministic: 3 out of 3 in `smoke-pipefail.sh`. The same checks pass without `pipefail`. The smoke test runs only when `DEPLOY_UNIT` is non-empty, so a rehearsal with an empty unit cannot see this. That would explain why DeepSeek's 265 checks did not.

**Effect on production:**
- Every deploy stops with "smoke test failed after swap; service stopped; incomplete marker left".
- The classroom stays down until the operator runs `recover-class-enrolment-01.sh --apply`. That restores Pilot-11 and leaves the service stopped.
- The failure is safe: no data is changed or exposed, and the scenario `SMOKE` recovery returns a consistent Pilot-11. But Pilot-12 cannot be deployed.

**Fix, tested only on the stack:** make grep read all its input. Either use `| grep -c PATTERN >/dev/null` or put the reply in a variable first, as line 257 already does. In a test-only copy with all 7 pipelines changed this way (scenario `SMOKEFIX`):
- the production-mode deploy completes and all checks pass;
- a kill during the smoke test, with the service started, recovers.

The result was 34/0. DeepSeek's script was not changed.

## Interruption and recovery (F3), production mode

**Method.** I added `kill -9` lines to test copies of the scripts myself, independently of DeepSeek's `DEPLOY_TEST_FAULT` hooks. The deploys ran without `DEPLOY_REHEARSAL_FIXTURES`, using the genuine tutorial packages.

**Per crash, the test:**
- records the state;
- checks that deploy and rollback refuse while a marker exists;
- simulates a reboot (starts the service in the interrupted state) and checks that an English-only student cannot read Mandarin progress;
- runs `recover --apply`, then the reboot check again;
- deploys again and checks the final state: candidate app and web, no marker, no rollback guards, student sign-in, English 200, Mandarin 403, one active primary enrolment per student, both tutorials served;
- checks that students, password hashes and progress rows are unchanged.

**Deploy crash points.** K0 is after the new tree is copied (before the marker), K1 after the marker is written, K2 after the DB backup, K3 after the app swap, K4 after the old web is moved, K5 after the web swap, K6 during the smoke test with the service started, K7 after the smoke test, K8 after the rollback-guard drop, and K9 before the marker is removed.

| Point | Interrupted state | Recovery |
|---|---|---|
| U-K0 | Pilot-11, no marker | none needed; deploy again |
| U-K1, U-K2 | Pilot-11, marker | restores the previous app/web, service stopped |
| U-K3 | P12 app + P11 web, marker | restores Pilot-11 |
| U-K4 | P12 app, **no web**, marker | restores Pilot-11 |
| U-K5 | P12 app + web, marker | restores Pilot-11 |
| U-K6 (patched smoke) | P12 running, marker | restores Pilot-11 |
| U-K7, U-K8, U-K9 | P12 app + web, marker | completes forward |
| F-K3, F-K4, F-K7 (over live P12) | as above | back to P12; Pilot-11 rollback timestamp kept (F2) |

**Rollback crash points** (inside `rollback_guard.py` unless noted). The rollback runs after teacher actions made all progress authorised, as in `p12_rollback2.py`.

| Point | Interrupted state | Recovery |
|---|---|---|
| RB-R1 before COMMIT | P12, no guards, sessions unrevoked | clears the marker; candidate unchanged |
| RB-R2 after COMMIT | P12 files, guards, all sessions revoked | completes the guarded rollback |
| RB-R3 after app swap | P11 app + P12 web, guarded | completes the guarded rollback |
| RB-R4 after old web moved | P11 app, no web, guarded | completes the guarded rollback |
| RB-R5 after web swap | P11, guarded | completes the guarded rollback |
| RB-R6 in the shell after the guard | P11 guarded, no marker | nothing to do; rollback complete |

There was never a state with Pilot-11 files over an unguarded database. After each completed rollback, a cookie issued before the rollback gets 401 from `/api/sync`. A forward deploy from each recovered state succeeded.

**Totals:**
- groups U, F and RB with `DEPLOY_UNIT=""`: 378 passed, 6 failed;
- the 6 failures were faults in my test, and the corrected RB re-run gave 142/0;
- `SMOKEFIX`: 34/0;
- `SMOKE`: 3/1, the one failure being F7.

## F1: production tutorial validator (`p12_validator_probe.py`, 8/8)

- The genuine packages pass.
- In rehearsal mode the genuine packages are refused, because they are not marked as fixtures.
- DeepSeek's own fixture (`rollback_rehearsal.py`) is refused in production and accepted only with `--rehearsal-fixture`.
- A disguised fixture is refused because it has too few distinct screenshots. It had its markers removed, passing check strings, fake browser evidence and rehashed metadata.
- A swapped screenshot is refused (asset hash).
- Browser evidence containing a FAIL line is refused.
- A 30-second English video is refused.

## Tutorials

| | English | Mandarin |
|---|---|---|
| Recapture | on 6c8ed88; 26 changed files (92ad2b60); unaffected screens byte-identical | on 6c8ed88 |
| Checks | `check_tutorial.py` 12/12; `tutorial.js` port 20/20 | 12/12; 20/20 |
| Asset version | `tut-20261217a` | `tut-20261217a-zh` |
| Video | 98.6 s, 28 captions | 225.7 s, narrated, 32 captions |

- Both `TESTED-BUILD.json` files record commit 6c8ed88, the real check results, a `browser_evidence` log and an asset hash for every file.
- `web/student/learner.js` and `scheduler.js` are not in the candidate; they come from the live base. They are recorded with their deployed hashes.
- `candidate/SHA256SUMS` was regenerated over 139 files.
- The production deploy preflight (dry run) passes: "genuine English+Mandarin tutorial packages verified".
- The one cosmetic defect visible in d42, d44, z36 and z37 is F5. Recapture those 4 shots if it is fixed.

## Records
- **`acct-r/runtime`:**
  - 92ad2b60: screenshots and videos;
  - 770cf101: tutorial metadata;
  - cf658b9b: checkpoint with probes and check logs;
  - this report and `pilot12/evidence/final6c8/`.
- **`class-enrolment-01`:** 6eacb846, the genuine tutorial packages on 6c8ed88. No application change.
- No credentials are stored. The evidence logs were scanned for the stack's teacher password and for auth headers.
- **Stack disk:** 2.8 GB. The VPS `/` has 10.3 GB free. Interrupted-run trees were moved aside under `runs/` and nothing was deleted. The stack is kept for the F7 re-check.
