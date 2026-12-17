# GL-LANGUAGES-PILOT-12 — live deployment and acceptance (2026-12-17)

**Result:** deployed, and every live check passed. **G13 is closed.**
Live build: **`20261216-srs9-pilot-12`** at https://learn.tungjung.nz/student/ (English, with Mandarin at `/courses/mandarin/student/`).
Operator approval was given for b27f4222965abb369399510642c67c4e679c6fba. Deployment and acceptance were done by Claude, independently of the implementer (DeepSeek).

| | |
|---|---|
| Deployed | 2026-12-17 06:00:02–06:00:19 UTC. `LAST-DEPLOY-class-enrolment` = `20261217T060002Z`, mode `pilot-11-upgrade` |
| Source | a GitHub shallow clone of `design/class-enrolment-01`, HEAD verified as **b27f4222**; candidate `SHA256SUMS` 139/139 |
| Procedure | `deploy-class-enrolment-01.sh docs/design/class-enrolment-01` (preflight: "live pilot-11-upgrade … genuine English+Mandarin tutorial packages verified"), then `--apply`. The deploy's own smoke test passed. No recovery was needed. |
| App | live `app9457.glon` 5f2f56bb… = candidate. The live web tree matches all 138 candidate web files byte for byte. Over HTTP, the tutorial assets and application files were checked against their recorded hashes (live checks below). |
| Runtime | unchanged. Service `glon-accounts-staging.service` restarted by the deploy; NRestarts 0; RSS 41 MB; no fatal, halt or out-of-memory line since start. |
| Backup | `backups/accounts-pre-class-enrolment-20261217T060002Z.db`: 27.4 MB, mode 600, `integrity_check` ok. Its genuine-account digests equal the pre-deploy live digests. |
| Database migration | additive only: new tables `app_meta`, `class_enrolments` (5 rows: each active student in the default English class), `classes` (1), `course_editions` (2), `supplementary_course_access` (0). No existing table or row changed apart from `sqlite_sequence`. See `migration-diff.txt`. |
| Rollback point | `app9457.glon.pre-class-enrolment-20261217T060002Z` (Pilot-11 0c2f97dd…) and `web.pre-class-enrolment-20261217T060002Z`, both kept. The B1 guard refuses a Pilot-11 rollback on production, as documented, so recovery is forward. None was used. |

## Live checks

| Check | Result |
|---|---|
| Build, editions, tutorials, auth boundaries, disposable students (`live_probe.py`, trusted TLS) | 42 passed, 3 failed. All 3 failures were wrong assertions in the probe; the live behaviour is correct (next rows). |
| — L2 tutorial metadata (2 failures) | The probe read `build` and `commit` from the top level. They live in `classroom_player`. All recorded asset hashes matched (57 English, 39 Mandarin). Re-checked by `live_followup.py`: **6/6**. Build, candidate commit 6c8ed880 and edition root are correct, browser evidence is PASS 20/20, and the served application files match `application_sha256` (11 per edition). The first follow-up run expected the student subpath instead of the edition root `/courses/mandarin/`; that log is kept as `live-followup-1.log`. |
| — L9 revoked Mandarin progress kept (1 failure) | The teacher progress view does not list it, so the assertion was wrong. The database confirms p12l2's Mandarin row was kept with its grant `revoked`, and the API refused Mandarin with 403 after the revoke. |
| Public build | `/version.js` = pilot-12; both editions 200; the Mandarin header links to 教程 (F6) |
| Auth boundaries | teacher API and dashboard 401 without login; forged `X-Glon-Teacher` 401; password route 401 without a session; dashboard 200 with teacher login |
| Classes and access | default English class; editions Cantonese Foundations and Mandarin; English progress saved, read back and restored in a fresh sign-in; Mandarin read and write 403 without a grant; grant gives access, revoke removes it, English kept; no cross-student access |
| Teacher listing | the 5 active students are listed by default and are unchanged at the end |
| Tutorials in the browser (sequential, browser closed after each) | English `check_tutorial.py` **12/12**, `tutorial.js` port **20/20**; Mandarin **12/12**, **20/20** |
| Genuine accounts | the five active accounts (247, 248, 249, 250, 254) have **identical** account rows (credentials included) and progress before deploy, after deploy and after all checks. The only change is the expected new primary enrolment (`genuine-*.txt`, digests only). 0 new password events. |
| Disposable accounts | p12l1 and p12l2 (random in-memory passwords, never stored) are **quarantined**, with 0 unrevoked sessions on inactive accounts. Status is now 5 active / 224 archived / 30 quarantined; total progress rows 17,852 → 17,854 (the two test rows). |
| Logs | 3 lines since the deploy; no password field in them |

**G13 is closed.** The tutorial was verified on the deployed application files (6c8ed88; unchanged in b27f422), is deployed with them, and passes its checks live.
F5 (the cosmetic "()" on the edition-lock card) remains deferred, as instructed.

## Retirement (standing policy)
- **Retired:** `/home/graham/.cache/agent-tmp/p12acc.53Za` (454 MB), approved by the operator.
  - Its evidence was already on GitHub in 4e425eab.
  - It had no processes, no external symlinks, no unit or configuration references, and only synthetic databases.
  - Free space on `/` went from 9,112 to 9,565 MB.
- **Kept:**
  - the test stack `p12re.tC49`, until you approve its removal now that live acceptance is complete;
  - the deployment clone `~/.cache/agent-tmp/p12dep.*` (134 MB; it holds the recovery scripts) for the rollback window;
  - the rollback pair and all of `backups/`.

## Files
| File | Contents |
|---|---|
| `genuine_digest.py`, `genuine-before.txt`, `genuine-after.txt`, `genuine-final.txt` | read-only digests (16-hex prefixes, no credentials); `-after` also has the installed-state checks |
| `preflight.log`, `deploy.log` | preflight and deploy output |
| `migration-diff.txt` | backup versus live, by schema and rows |
| `live_probe.py`, `live-probe.log`, `live_followup.py`, `live-followup.log`, `live-followup-1.log` | live checks |
| `tut/` | live tutorial check logs |
| `SHA256SUMS` | checksums of all of the above |
