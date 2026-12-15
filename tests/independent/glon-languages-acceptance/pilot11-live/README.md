# GL-LANGUAGES-PILOT-11 — live deployment and acceptance (2026-12-16)

**Result:** deployed. Every essential live check passed. **G13 closed.**
Live build: **`20261215-srs9-pilot-11`** at https://learn.tungjung.nz/student/.

| | |
|---|---|
| Deployed | 2026-12-15 21:21:26 UTC (2026-12-16 NZDT); `LAST-DEPLOY-pilot11` = `20261215T212126Z` |
| Sources | from GitHub: `design/account-management-01a` **87c8b523** (app, candidate overlay, scripts) and `design/gpk-2-acct-r` **7ad2d282** (tutorial `tut-20261216a`), via shallow clones verified by commit ID |
| Procedure | `deploy-pilot11.sh SRC` (preflight), then `--apply`, as rehearsed (36/36) |
| Runtime | unchanged: `glon-o2` 196288e4…, `web.glon` d9437ad3…; SQLite unchanged; frozen S1 untouched |
| Database | not replaced; additive tables `student_password_state` and `password_events` created by the app at start; backup `backups/accounts-pre-pilot11-20261215T212126Z.db` (`integrity_check` ok, 5/224/17) |
| Rollback | `rollback-pilot11.sh 20261215T212126Z`; restores `app9457.glon.pre-pilot11-…` and `web.pre-pilot11-…` (both retained) and installs the must-change guard. Not needed. |

## Live checks

| Check | Result |
|---|---|
| Build | `version.js` = `20261215-srs9-pilot-11`; deploy smoke test passed (build string, password route) |
| Service | `glon-accounts-staging.service` active; NRestarts 0; RSS 41 MB; no halt, drain failure, out-of-memory or fatal line since start |
| Auth boundaries (public) | teacher page and API 401 without login; forged `X-Glon-Teacher` 401; password route 401 without a session |
| Browser acceptance (`am01_browser.py`, disposable `p11l*` accounts, trusted TLS) | **62/0**, 2 findings (L1, known): <ul><li>account settings validation;</li><li>self-service change;</li><li>teacher UI reset, then forced change, then progress restored;</li><li>second student isolated;</li><li>stale tab locked;</li><li>X1 other device offline;</li><li>X2 queued progress across a reset;</li><li>X3 phone</li></ul> |
| Shared-device privacy P1–P7 (`pilot09/privacy_probe.py`) | **58/58** |
| Tutorial | live `tutorial.html` and `TESTED-BUILD.json` = `tut-20261216a` / pilot-11; `check_tutorial.py` **12/12**; `tests/tutorial.js` port **20/20** |
| Genuine accounts | the five active accounts (IDs 247, 248, 249, 250, 254) have **identical** credentials and progress before deploy, after deploy and after all checks (`genuine-*.txt`: digests only); 0 password events on them |
| Disposable accounts | all quarantined; 0 unrevoked sessions; 0 outstanding must-change flags; student status now 5 active / 224 archived / 28 quarantined |
| Plaintext | no test password in the backend log |

**G13** (the tutorial is part of the learner release) **is closed**. The
tutorial was regenerated against this exact build, deployed with it, and
passes its checks live.

## Retirement (standing policy)

- **Retired:** the two shallow clones in `~/.cache/agent-tmp/p11dep.d2CU`
  (175 MB). They can be recreated from GitHub, their commits are published,
  and no process used them. Free space on `/` went from 13,362 to
  13,533 MB.
- **Retained:**
  - the pilot-11 rollback pair, and `p11dep.d2CU/src` (4 MB, the rollback
    scripts), for the rollback window;
  - the three web backups (`web.pre-pilot11`, `web.pre-pilot10`,
    `web.pre-srs9`), within the "three newest" rule;
  - `backups/`.
- **Needs operator approval** (they hold database copies, and two are still
  running):
  - `candidate-pilot-06` to `candidate-pilot-09` (about 180 MB);
  - `candidate-pilot-10` (services 9470/9476);
  - DeepSeek's `/var/tmp/glon-account-management-01-preview` (9496/9497;
    its database is a copy of live, with password hashes).

## Files

- `deploy.log`: the deploy output, without the per-file tutorial list.
- `genuine-before.txt`, `genuine-after.txt`, `genuine-final.txt`: account
  and progress digests (16-hex prefixes; no credentials).
- `live-br.log`, `live-priv.log`, `live-tut1.log`, `live-tut2.log`: the
  live check outputs (disposable accounts only).
- `SHA256SUMS`: checksums of the above.
