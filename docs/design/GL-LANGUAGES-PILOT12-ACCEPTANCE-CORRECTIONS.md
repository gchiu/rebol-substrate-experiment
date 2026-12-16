# GL-LANGUAGES-PILOT12 — independent acceptance corrections (B1/B2 + minors)

Date: 2026-12-16
Branch: `class-enrolment-01`
Corrected candidate base: `25f00fc` (Pilot-12 build `20261216-srs9-pilot-12`)
No production/live deployment, staging DB mutation, runtime/S1 change or
curriculum expansion was performed.

Independent acceptance (`viking://resources/glon-languages/pilot12-independent-acceptance.md`)
found the application acceptable but release/G13 NOT READY with two blockers:
B1 rollback read exposure via Pilot-11 `/api/sync?course=` and B2 tutorial
`sed` relabelling. This record describes the corrections; the final genuine
Pilot-12 tutorial content remains with Claude/operator for production and
independent re-acceptance.

## 1. B1 — rollback authorisation safety (corrected)

`docs/design/class-enrolment-01/deploy/rollback_guard.py` +
`rollback-class-enrolment-01.sh` now:

- read-only preflight refuses **while the candidate is still running and
  untouched** when any preserved `student_lessons` row belongs to:
  - an inactive/quarantined or missing account (future teacher reactivation
    would expose it); or
  - an active student outside every currently authorised course (active
    primary enrolment in an active class with active course edition, or active
    supplementary grant with active course edition).
  This covers ended primary enrolments, transferred-back/previous-course
  history, revoked supplementary progress, archived classes and unassigned
  students. No override flag can bypass this exposure refusal. Student status
  is never temporarily changed; all records, passwords, enrolments,
  supplementary history and progress/SRS are preserved.
- `--allow-active-nonenglish` and `--allow-supplementary` remain only as
  acknowledgements for otherwise-safe configurations whose progress is fully
  authorised; they never override exposure.
- After stopping the service, `rollback_guard.py apply` takes SQLite
  `BEGIN EXCLUSIVE`, repeats the eligibility check inside the transaction,
  revokes **all** active sessions, installs `student_lessons` BEFORE INSERT /
  UPDATE / DELETE guards (active student + active primary or active
  supplementary authorisation required) and swaps app/web by rename while the
  lock is held; only then commits. A locked refusal or failure restores files
  and leaves the DB/candidate intact (and the shell restarts the service).
- **Forward recovery**: the corrected candidate can be deployed forward over
  the existing candidate (refused rollback) or over the rolled-back Pilot-11
  tree (allowed rollback). `deploy-class-enrolment-01.sh` supports both
  `pilot-11-upgrade` and `forward-recovery` modes, backs up the DB, drops all
  rollback guards (including the DELETE guard), preserves all records/progress
  and restores HTTP 403 read/write enforcement.

Rehearsal evidence (`tests/class-enrolment-01/rollback_rehearsal.py`, 122/122
PASS) reproduces both Claude B1 cases and verifies all combinations: ended
primary history, transferred-back Mandarin/previous-course history, active and
revoked supplementary access, archived classes, unassigned accounts, inactive/
quarantined progress, teacher disable→enable reactivation, existing sessions,
fresh logins, all flag combinations refusing without touching candidate files/
triggers/DB/sessions, locked eligibility race refused under `BEGIN EXCLUSIVE`,
safe allowed rollback preserving records/passwords/enrolments/history, session
revocation, fresh logins, INSERT/UPDATE/DELETE write guards, status unchanged,
forward recovery over existing candidate, and forward re-deploy over
rolled-back Pilot-11.

## 2. B2 — genuine versioned tutorial deployment (corrected)

- `deploy-class-enrolment-01.sh` no longer `sed`-relabels
  `student/tutorial.html` (or any tutorial material).
- New `deploy/validate_tutorial.py` **requires** genuine versioned Pilot-12
  packages in the candidate overlay before preflight passes:
  - English: `candidate/web/student/tutorial.html` +
    `candidate/web/student/tutorial/{TESTED-BUILD.json,tutorial.css,img/,video/}`
  - separate Simplified-Chinese Mandarin:
    `candidate/web/courses/mandarin/student/tutorial.html` +
    `candidate/web/courses/mandarin/student/tutorial/{TESTED-BUILD.json,tutorial.css,img/,video/}`
  - both require build `20261216-srs9-pilot-12`, a new asset version (not
    `tut-20261216a`), verified SHA-256 `assets`, >=30 screenshots, walkthrough
    video, poster, captions `.vtt`, `tests/tutorial.js` and
    `tools/check_tutorial.py` passing evidence.
  - English requires the password section plus `Your class` and
    `Supplementary course`; Mandarin requires `lang="zh-Hans"`, Simplified-
    Chinese class/supplementary/password content, and accepted narration
    metadata `voice: zh-CN-XiaoxiaoNeural`, `rate: -5%`, `lang: zh`.
- Deploy copies the verified packages into the new web tree, re-validates
  installed copies, and smoke-tests both served tutorials. Repository candidate
  preflight now explicitly refuses until final tutorial packages are supplied
  (`evidence/deploy-preflight.txt`).
- `tests/tutorial.js` requires `Your class` and `Supplementary course` in
  addition to the password terms. The old relabelled Pilot-11 preview tutorial
  is **not** accepted as Pilot-12 evidence (`evidence/tutorial.txt` records
  PENDING final tutorial).
- Tutorial paths/requirements were coordinated for Claude via OpenViking
  (`viking://resources/glon-languages/pilot12-tutorial-requirements.md`).

## 3. Minor corrections

- Supplementary grant SQL now requires `s.status='active'`; new grants to
  inactive/quarantined accounts return 400 and write no row (re-enable later
  works through normal status). Tested in `supplementary.py` (76/76).
- Updated password-flow browser regressions
  (`tests/account-management-01{,a}/browser.js`) wait for the signed-out main
  panel wording instead of racing it; corrected mandatory-password-change
  wording (`Change temporary password` / `You are signed in`, not `Sign in to
  study`) is preserved in English and Simplified-Chinese UIs. Both browser
  suites pass.

## 4. Verification evidence (after corrections)

Preview `/var/tmp/glon-class-enrolment-01-preview` was refreshed with the
corrected candidate app (loopback 9498), its clean synthetic fixture DB
restored from `/var/tmp/glon-pilot12-fixtures/synthetic-pilot12-preview-accounts.db`,
and left running; live staging `/var/tmp/glon-card-accounts-stage` was not
modified.

| Suite | Result | Evidence |
|---|---|---|
| Parent class-enrolment API acceptance | 124/124 PASS | `evidence/acceptance.txt` |
| Supplementary API acceptance (incl. inactive/quarantined grant rejection) | 76/76 PASS | `evidence/supplementary.txt` |
| Mandarin edition static acceptance | 71/71 PASS | `evidence/mandarin-edition.txt` |
| Final pre-acceptance audit (tutorial validator/deploy guard/rehearsal assertions) | 37/37 PASS | `evidence/final-pre-acceptance.txt` |
| Extended deploy/rollback rehearsal (B1 cases, flags, lock, guards, forward recovery, tutorial controls) | 122/122 PASS | `evidence/rollback-rehearsal.txt` |
| Preview isolation checks | 19/19 PASS | `evidence/isolation.txt` |
| Parent browser acceptance | 49/49 PASS | `evidence/browser.txt` |
| Supplementary browser acceptance | 31/31 PASS | `evidence/supplementary-browser.txt` |
| Mandarin browser acceptance | 201/201 PASS | `evidence/mandarin-browser.txt` |
| Shared-device privacy P1–P7 | 26/26 PASS | `evidence/privacy.txt` |
| Account-management browser regressions (01 and 01a) | both `ACCOUNT_MANAGEMENT_UI_OK` | run logs `/var/tmp/account-management-01*.out` |
| Account-management API / Pilot-11 resilience | API OK / 89/89 PASS | run logs |
| Deploy preflight without final tutorial | explicit STOP missing tutorial (repository candidate) | `evidence/deploy-preflight.txt` |
| Deploy preflight with synthetic contract-valid English+Mandarin tutorial fixture | dry run passes, nothing changed | `evidence/deploy-preflight.txt` |
| Final Pilot-12 tutorial | **PENDING** Claude genuine English + Simplified-Chinese Mandarin packages; old relabelled material not accepted | `evidence/tutorial.txt` |

## 5. OpenViking records

- Independent acceptance report read:
  `viking://resources/glon-languages/pilot12-independent-acceptance.md`
- This correction record:
  `viking://resources/glon-languages/pilot12-acceptance-corrections.md`
- Tutorial handoff requirements:
  `viking://resources/glon-languages/pilot12-tutorial-requirements.md`
