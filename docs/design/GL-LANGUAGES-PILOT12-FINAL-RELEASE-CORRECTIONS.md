# GL-LANGUAGES-PILOT12 — final release corrections (F1–F6)

Date: 2026-12-16/17
Branch: `class-enrolment-01` (base `7185b9f`, build `20261216-srs9-pilot-12`)
Input: Claude final re-acceptance (`viking://resources/glon-languages/pilot12-final-reacceptance.md`, acct-r/runtime `71e6b6d9`). Application ACCEPT; release/G13 blockers F1/F6 and deployment/recovery corrections F2–F5.
No production/live deployment, staging DB mutation, runtime/S1 change, curriculum expansion or new functionality.

## F1 — Tutorial validation

- `deploy/validate_tutorial.py` production mode now requires verified asset
  hashes; real PNG dimensions/file sizes; valid MP4 boxes, duration (60–120 s
  English, 60–240 s Mandarin), video codec/samples and Mandarin narration audio
  stream; WEBVTT >=20 ordered non-overlapping cues covering the video; passing
  full `tests/tutorial.js` (>=20) and `tools/check_tutorial.py` (>=12)
  results; and an actual `browser_evidence` object (PASS, browser, matching
  tutorial URL/build, timestamp, full check counts >=20, log path + SHA-256 and
  hashed PASS log). Rejects synthetic/rehearsal fixture markers, fixture asset
  names, 1x1 PNGs and fake/short MP4s.
- Rehearsal-only fixtures are explicitly marked `"rehearsal_fixture": true` and
  accepted only via `--rehearsal-fixture`; production deploy preflight never
  passes that mode and rejects synthetic fixtures before any change.
  `DEPLOY_REHEARSAL_FIXTURES=1` is allowed only with empty `DEPLOY_UNIT` and a
  non-live root for deployment-mechanics rehearsal.
- Evidence: `evidence/deploy-preflight.txt`, `evidence/rollback-rehearsal.txt`
  (production path rejects synthetic fixture; 1x1 PNG and fake MP4 variants
  rejected even with matching hashes; rehearsal-only dry run is labeled
  REHEARSAL-ONLY / NOT production evidence).

## F6 — Mandarin tutorial and genuine package integration

- Both genuine Claude packages from `acct-r/runtime` `71e6b6d9` were copied
  into `candidate/web/student/` (`tut-20261217a`, English) and
  `candidate/web/courses/mandarin/student/` (`tut-20261217a-zh`, Simplified
  Chinese, accepted Mandarin narration `zh-CN-XiaoxiaoNeural` rate `-5%`);
  candidate `SHA256SUMS` includes them.
- Added a visible working Simplified-Chinese `教程` header tab linking to
  `tutorial.html` in `candidate/web/courses/mandarin/student/index.html`
  (`class="tab tutorial-access"`).
- `mandarin_edition.py` (73/73) and `mandarin_browser.js` (203 checks) verify
  the visible header link opens the Simplified-Chinese tutorial page.
- **Pending Claude refresh (not fabricated/relabelled):** the F6 index change
  and F5 cloud.js change alter application hashes and Mandarin header
  screenshots. Claude must recapture affected screenshots (Mandarin header pages
  in both packages, including English `d41`/`d44` as applicable), refresh
  `classroom_player.application_sha256`, regenerate passing Mandarin check
  results, add hashed `browser_evidence` logs for both packages, regenerate both
  `TESTED-BUILD.json` and candidate `SHA256SUMS`, then re-run
  `validate_tutorial.py` and deploy preflight. Until then production preflight
  correctly refuses the repository candidate (`evidence/tutorial.txt`).
- DeepSeek ran `tests/tutorial.js` against the updated preview English tutorial
  (actual browser): 20/20 passed (50 images, 98.56 s video, 28 cues); this is
  regression evidence only, not written into `TESTED-BUILD.json`.

## F2 — Forward-recovery rollback timestamp

- Deploy records `LAST-DEPLOY-MODE` (`pilot-11-upgrade` or `forward-recovery`).
  Only a Pilot-11 upgrade writes `LAST-PILOT11-ROLLBACK-TIMESTAMP`; forward
  recovery preserves the previous timestamp and prints "no new Pilot-11
  rollback point created" instead of recommending its Pilot-12 backup.
- Rollback script validates the named backup app/web is actually published
  Pilot-11 before stopping the candidate; a forward-recovery timestamp is
  refused with the candidate left running.

## F3 — Interrupted rollback cannot leave unguarded Pilot-11 (release-blocking)

- `rollback_guard.py` now writes `ROLLBACK-INCOMPLETE.json`, opens SQLite with
  `PRAGMA locking_mode=EXCLUSIVE` + `BEGIN EXCLUSIVE`, rechecks B1 eligibility,
  revokes all sessions, installs INSERT/UPDATE/DELETE write guards and COMMITs
  **while still holding the SQLite lock**. Only after guards/session revocation
  are durable does it switch app/web files, still holding the lock.
- Interruption before COMMIT leaves candidate files untouched and no triggers
  (candidate remains safe); interruption after COMMIT always leaves Pilot-11
  guarded and sessions revoked — Pilot-11 can never serve unguarded.
- `recover-class-enrolment-01.sh --apply` completes a committed rollback
  (verifying/reasserting guards and session revocation) or clears an
  uncommitted journal with candidate files intact.

## F4 — Fail-closed incomplete deployments and explicit recovery

- Deploy writes atomic `DEPLOY-INCOMPLETE.json` before stopping, backs up app/DB
  first, installs candidate app atomically before web swap (candidate enforces
  auth if interrupted), swaps web with a fail-closed missing-tree gap, starts
  and smoke-tests new app/web, updates marker to allow forward completion, then
  drops rollback guards **last**. Incomplete state fails closed and deploy/
  rollback refuse while a marker exists.
- Recovery procedure: `recover-class-enrolment-01.sh` (dry-run plan) /
  `--apply`. Before smoke completion it restores previous app/web from backups
  (keeping any rollback guards intact) and leaves service stopped for redeploy;
  after smoke completion it finishes forward deployment. Never changes
  student/credential/enrolment/progress rows.
- Rehearsal interrupts deploy at marker, DB backup, app swap, web old move, web
  swap, after smoke, before/after guard drop; and rollback at before commit,
  after commit, app swap, web old move, web swap. Each verifies fail-closed
  invariants, explicit recovery, rerun/forward recovery, and exact preservation
  of accounts/passwords/enrolments/supplementary history/progress.
- Production recovery strategy: read-only production inspection found 224
  archived and 28 quarantined accounts with historical progress, so B1
  unconditionally prohibits Pilot-11 rollback on production; **forward
  redeploy** of the corrected candidate over the existing DB is the production
  recovery path, independently rehearsed including over refused rollback and
  interrupted rollback recovery.

## F5 — Edition-lock empty brackets

- English and Mandarin `cloud.js` edition-lock reasons now append
  `" (" + editionPath + ")"` only when `editionPath` is non-empty; no empty
  `()` appears. Static regression checks in `mandarin_edition.py` (73/73).

## Evidence (after corrections; preview synthetic fixture clean)

| Suite | Result | Evidence |
|---|---|---|
| Parent class-enrolment API | 124/124 PASS | `evidence/acceptance.txt` |
| Supplementary API | 76/76 PASS | `evidence/supplementary.txt` |
| Mandarin edition static (incl. tutorial link, F5) | 73/73 PASS | `evidence/mandarin-edition.txt` |
| Final pre-acceptance audit | 44/44 PASS | `evidence/final-pre-acceptance.txt` |
| Deploy/rollback interruption + recovery + F1/F2/F3/F4 rehearsal | 265/265 PASS | `evidence/rollback-rehearsal.txt` |
| Preview isolation checks | 19/19 PASS | `evidence/isolation.txt`, `evidence/isolation-preview.json` |
| Parent browser acceptance | 49/49 PASS | `evidence/browser.txt` |
| Supplementary browser acceptance | 31/31 PASS | `evidence/supplementary-browser.txt` |
| Mandarin browser acceptance (incl. 教程 link opens tutorial) | 203 checks PASS | `evidence/mandarin-browser.txt` |
| Shared-device privacy P1–P7 | 26/26 PASS | `evidence/privacy.txt` |
| English tutorial actual browser (`tests/tutorial.js`) | 20/20 PASS on preview | `/var/tmp/tutorial-browser.out`, noted in `evidence/tutorial.txt` |
| Account-management browser 01 / 01a | both ACCOUNT_MANAGEMENT_UI_OK | run logs |
| Deploy preflight production vs synthetic fixture | production rejects fixture; rehearsal-only passes dry run labeled | `evidence/deploy-preflight.txt` |
| Final genuine tutorial refresh by Claude | **PENDING** (no fabricated evidence) | `evidence/tutorial.txt` |

Policy updated in the same change: `docs/GLON-LANGUAGES-RELEASE-POLICY.md`
§8.4 (fail-closed/recovery/forward production recovery/F2 timestamp) and §13
(real media, actual hashed browser evidence, fixture separation, Mandarin header
link). Rollback/deploy procedure updated in
`docs/design/class-enrolment-01/deploy/DEPLOY-ROLLBACK.md`.
