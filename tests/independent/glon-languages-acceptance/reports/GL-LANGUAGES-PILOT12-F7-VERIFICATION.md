# GL-LANGUAGES-PILOT12 — Independent F7 verification and final pre-deployment verdict

Reviewer: Claude (independent of the implementer, DeepSeek). Date: 2026-12-17 (UTC).
Candidate: `class-enrolment-01` at **b27f4222965abb369399510642c67c4e679c6fba**, build `20261216-srs9-pilot-12`.

**History:** 6c8ed880 → f847cff7 (tutorial packages) → b27f4222 (F7).
- The commit was imported from a VPS bundle (sha256 9291bc3a…). The bundle verifies and contains only these two commits on top of 6c8ed880.
- The previous report is `GL-LANGUAGES-PILOT12-6C8ED88-VERIFICATION.md` (487a97e0).
- As instructed, this is targeted verification only. The full suite was not repeated, the tutorials were not regenerated, and F5 is deferred.

## Verdict

| Item | Result |
|---|---|
| Application and tutorial hashes equal 6eacb846 | **Yes.** `candidate/` tree c1d322a3 is identical in 6eacb846, f847cff and b27f422. So are `app9457.glon` (a0b7a236), the English tutorial tree (8280bd78) and the Mandarin tutorial tree (e2d186f1). f847cff's whole tree equals 6eacb846's. |
| What b27f422 changes | Only the deploy and rollback scripts, documentation, DeepSeek's evidence and `tests/class-enrolment-01/f7_check.py`. No application, web or tutorial file changes. |
| F7: service-managed deploy | **Fixed.** The unmodified b27f422 script, in production mode with a non-empty `DEPLOY_UNIT` and genuine packages, deploys from Pilot-11 and leaves the service running. Every post-deploy check passes. |
| F7: HTTP error detection | **Effective.** With the 241 KB Mandarin manifest or `TESTED-BUILD.json` missing after the swap (404), the deploy stops with "smoke test failed", leaves the marker and stops the service. `recover --apply` restores Pilot-11, and a fresh deploy succeeds. |
| F7: interrupted smoke test | **Recovers.** K6 (killed during the smoke test, service started) is recovered back to Pilot-11. K7 (killed after the smoke test) is completed forward. A redeploy succeeds after each. |
| Service-managed rollback smoke (rewritten) | **Works.** It prints "backend serving pilot-11" and "pilot-11 password endpoint active". Guarded Pilot-11 runs, and the forward deploy afterwards succeeds. |
| No early-exit pipelines left | Confirmed by searching the deploy, rollback and recover scripts. |
| DeepSeek's `f7_check.py` | 11/11 on my own copy of b27f422 (`CLASS_ENROLMENT_F7_OK`). |
| Records | Students, password hashes and progress were unchanged in every scenario. |
| F5 (cosmetic) | Deferred, as instructed. |
| **Pre-deployment G13** | **Complete.** |
| **Release verdict** | **PASS: b27f422 may be deployed to production with operator approval.** |

`p12_recover.py F7`: **115 passed, 0 failed**. An earlier run stopped on a fault in my test, not in DeepSeek's code: a `/` in a scenario label. That log is published as `pilot12/evidence/retired-p12re/runs/p12_recover-f7-labelcrash.log`. It had passed 15/0 before stopping.

## Method
- **Stack and test copies:**
  - Stack `p12re.tC49`, with its repository replaced by the exact b27f422 tree. The previous tree was moved to `runs/repo-6eacb846`, not deleted.
  - Candidate `SHA256SUMS` verified.
  - `systemctl` is a test stand-in on PATH that starts and stops the stack. The deploy's own smoke tests therefore hit the real backend on the deploy port.
- **HTTP errors:** the stand-in moves one file of the newly swapped web tree aside before starting the service, so that file returns 404.
- **Crashes:** `kill -9` is inserted into test copies of the scripts, independently of DeepSeek's hooks.
- **Per scenario:**
  - markers refuse further deploys and rollbacks;
  - a reboot check confirms an English-only student cannot read Mandarin;
  - `recover --apply` runs, then `deploy --apply`;
  - the final checks confirm the candidate app and web, no marker, no guards, student sign-in, English 200, Mandarin 403, a single primary enrolment and both tutorials served.

## G13 pre-deployment checklist
- Genuine tutorials for both editions, verified on the deployed application files:
  - recaptured and checked on 6c8ed88 (12/12 and 20/20 in each edition);
  - unchanged since (hashes above), so no browser re-run was needed.
- `TESTED-BUILD.json` with real check results and browser evidence; the production validator passes.
- Fake tutorial packages are refused (F1).
- Deploy preflight, service-managed deploy, smoke tests, interruption recovery and the forward-recovery path are all verified.
- Remaining after deployment: the live post-deployment verification, then closing G13.

## Deployment (operator approval required; not performed)
On the VPS, from a clean export of the exact commit:

    SRC=$(mktemp -d /var/tmp/pilot12-src.XXXX)
    git -C ~/repos/glon-acct-r archive b27f4222965abb369399510642c67c4e679c6fba | tar -x -C "$SRC"
    cd "$SRC"
    (cd docs/design/class-enrolment-01/candidate && sha256sum -c --quiet SHA256SUMS)
    bash docs/design/class-enrolment-01/deploy/deploy-class-enrolment-01.sh docs/design/class-enrolment-01          # preflight only
    bash docs/design/class-enrolment-01/deploy/deploy-class-enrolment-01.sh docs/design/class-enrolment-01 --apply

The script's defaults are the live stage `/var/tmp/glon-card-accounts-stage`, `glon-accounts-staging.service` and port 9455.

**If the deploy stops:**
1. `bash docs/design/class-enrolment-01/deploy/recover-class-enrolment-01.sh` shows the plan.
2. `… --apply` applies it.
3. Rerun the deploy with `--apply`. That is the production recovery path.

Pilot-11 rollback is always refused on production by the B1 guard: archived and quarantined accounts own progress.

## Evidence
`pilot12/evidence/f7-b27f422/` holds `p12_recover-f7.log` and `shim-f7.log`. The test is `pilot12/p12_recover.py` (group `F7`). No credentials are stored.
