# GL-LANGUAGES-PILOT12 — final acceptance preparation

Date: 2026-12-16
Branch: `class-enrolment-01`
Build: `20261216-srs9-pilot-12`
Base milestone: `46266fe` (GL-LANGUAGES-MANDARIN-03 integrated Mandarin edition)
Status: **Pilot-12 candidate prepared for independent acceptance and
publication review. No production deployment, live DB mutation, runtime/S1
change, new S1 primitive or curriculum expansion.**

> **Correction note (2026-12-16, after independent acceptance 25f00fc):**
> see `docs/design/GL-LANGUAGES-PILOT12-ACCEPTANCE-CORRECTIONS.md` for the
> corrected rollback guard (B1), genuine tutorial-package deployment requirement
> (B2; final English + Simplified-Chinese Mandarin tutorial still pending),
> inactive-account supplementary grant rejection, password-flow assertion fix
> and refreshed evidence. Where this earlier preparation note describes the
> relabelled Pilot-11 preview tutorial or the weaker rollback overrides, the
> corrections document and current scripts/evidence supersede it. See also
> `docs/design/GL-LANGUAGES-PILOT12-FINAL-RELEASE-CORRECTIONS.md` for F1–F6
> (strict tutorial validation/media/browser evidence, Mandarin header tutorial
> link, fail-closed deploy/rollback, explicit recovery and production forward
> recovery).

## 1. Retirement report and obsolete-environment dependency removal

Read Claude's retirement report from OpenViking:
`viking://resources/glon-languages/vps-retirement-20261216.md` (direct local
OpenViking MCP endpoint `http://127.0.0.1:1934/mcp`; see §7). The report
identified four Pilot-12 dependencies on `candidate-pilot-10` and the
account-management preview. All four are removed without deleting either
obsolete environment; Claude can proceed with retirement after re-checking.

| Dependency from report | Resolution | Verification |
|---|---|---|
| Preview Caddyfile TLS cert/key loaded from `candidate-pilot-10` | Issued a new independent loopback test certificate/key at `/var/tmp/glon-class-enrolment-01-preview/candidate.crt` and `candidate.key` (CN/SAN `127.0.0.1`, valid 365 days, key mode 0600, independent inodes). Updated preview `Caddyfile` by atomic replace; reloaded the serving Caddy with `SIGUSR1` to its real MainPID (`3537367`; stale wrapper PID in `caddy.pid` corrected). | `openssl s_client` on `:9499` now serves the new certificate fingerprint `38:13:E9:...:F6:10`; old `candidate-pilot-10` path absent from Caddyfile. Preview returns 200 on `/courses/mandarin/student/curriculum.json`. |
| `tests/class-enrolment-01/isolation_check.py` compared against account-management preview and silently skipped if missing | Points by default at retained Pilot-11 rollout web tree `/var/tmp/glon-card-accounts-stage/web.pre-pilot11-20261215T212126Z` and retained synthetic Pilot-12 fixture `/var/tmp/glon-pilot12-fixtures/synthetic-pilot12-preview-accounts.db`. Missing preview/reference/fixture now fails explicitly; a negative-control run with missing reference paths proves nonzero failure. | Isolation suite passes with full preview tree; negative control explicitly fails on missing retained web reference and synthetic DB fixture. |
| `tests/account-management-01a/rollback_rehearsal.py` `SYNTH_DB` defaulted to `candidate-pilot-10` database | Defaults to retained synthetic Pilot-10 fixture `/var/tmp/glon-pilot12-fixtures/synthetic-pilot10-accounts.db` (env override supported); missing fixture stops explicitly with `STOP: retained synthetic Pilot-10 fixture missing`. | Rehearsal runs using the retained fixture; no reference to `candidate-pilot-10` remains in active tests/scripts. |
| `tests/account-management-01{,a}/browser.js` defaulted teacher file/logs to account-management preview at 9497 | Defaults now use isolated Pilot-12 class-enrolment preview `https://127.0.0.1:9499`, `/var/tmp/glon-class-enrolment-01-preview/private-teacher.txt`, and its `server.log`/`access.log` (env overrides retained). | Both browser suites run against 9499 with updated mandatory-password-change assertions. |

### Retained synthetic database fixtures

`/var/tmp/glon-pilot12-fixtures/` (mode 0700, files mode 0600) retains SQLite
backup copies of the three synthetic baselines, each integrity-checked with
5 active / 234 quarantined students:

| Fixture file | Source | Tables/schema | SHA-256 |
|---|---|---|---|
| `synthetic-pilot10-accounts.db` | `candidate-pilot-10` synthetic DB | Pilot-10 (`students`, `sessions`, `student_lessons`, `login_rate`) | `6854b0e384f9ba48aba81a64d550a08eb6c3d9c5a42abb93a6e14a22ebc7c9da` |
| `synthetic-pilot11-accounts.db` | account-management preview synthetic DB | + password state/events | `c9162f81c16a688d2d97dfb10ca64c3a58abf3361417e1d4ee5bf8e2f383b40c` |
| `synthetic-pilot12-preview-accounts.db` | clean isolated Pilot-12 preview DB | + class/course/supplementary schema | `d25156cd7fc27b1d966ebab9629e739102f7c0a2586e25789107514822236e97` |

`manifest.json` records size, source, integrity result, status counts and table
lists; retained files use rollback-journal DELETE mode with no WAL/SHM sidecars. Preview and tests use independent inodes; the obsolete environments
remain intact for Claude's retirement evidence.

### Shared asset dependency audit

- Preview web tree contains **no symlinks**. Root shared assets required by
  both editions exist (`glon.wasm`, `glon-constrained.wasm`,
  `libs/prelude.glon`, `libs/strings.glon`, `libs/strings-ext.glon`,
  `fonts/VF-Canto-Large_monochrome.ttf`,
  `characters/vendor/hanzi-writer.min.js`, `audio/manifest.json`).
- Integrated Mandarin edition contains its own hardlinks to root WASM,
  libs/fonts/characters and 80 shared Cantonese recordings; its 173 accepted
  Mandarin narration MP3s are independent copies. All 253 manifest audio
  files exist; narration/prompt-role/lexicon/bundle shell files match candidate
  byte-for-byte.
- Mandarin builder source assets are complete: 4 lesson sources, 80 shared
  audio references from target web root, 173 narration files under
  `integrations/glon-languages-card-lessons/mandarin/audio/narration/`.
- No references to `candidate-pilot-10` or the account-management preview
  remain in active tests, scripts, app/integration code, candidate overlay,
  deploy/rollback scripts, preview Caddyfile or preview web content.
- Obsolete environments were **not deleted or stopped** by this preparation;
  Claude's retirement can proceed after verifying dependency removal.

## 2. Pilot-11 maintenance issues

### 2.1 Contradictory signed-in/signed-out mandatory-password-change wording

Fixed in the English candidate app/cloud and the generated Simplified-Chinese
Mandarin edition:

- During `must_change_password`, the main panel now displays **Change
  temporary password** with copy stating the student **is signed in** but
  lessons/review/progress stay hidden until a new password is chosen, and that
  saved/unsynchronised changes are kept. It no longer says "Sign in to study"
  or implies the student is signed out.
- Review/lesson locked messages and the initial locked status distinguish
  mandatory password change from signed-out state.
- The cloud `glon-account-locked` reason says the student is signed in and must
  change the temporary password before studying; badge/panel heading and
  temporary-password form remain clear.
- Mandarin strings: `你已登录，但在选择新密码之前……` / `请先修改临时密码再学习。`
  / `修改临时密码` with no contradictory `登录后学习` during forced change.
- `integrations/glon-languages/patches/class-enrolment-app.js.patch`
  regenerated from the candidate against published Pilot-11.
- Browser regressions (`tests/account-management-01{,a}/browser.js`) now
  assert the forced-change main panel contains `Change temporary password` and
  `You are signed in` and does **not** contain `Sign in to study`; the Mandarin
  browser suite adds equivalent Chinese assertions.

### 2.2 Password section in tutorial regression requirements

`tests/tutorial.js` `REQUIRED_TEXT` now requires the Pilot-11 password section
content: `Your password`, `Changing your password`, `If you forget your
password`, `Change temporary password`, `Password change required before
studying`, and `Devices that are offline`. The isolated Pilot-12 preview
tutorial was updated from the published Pilot-11 password tutorial
(`tut-20261216a`) with Pilot-12 build references, replacing stale pre-password
assets while sharing immutable images/video and copying mutable files
independently. `tests/tutorial.js` passes 20/20 on desktop and phone against
`https://127.0.0.1:9499` (44 rendered images, 89.04 s walkthrough, 26
captions). `docs/GLON-LANGUAGES-RELEASE-POLICY.md` §13 records the password
section requirement.

## 3. Pilot-12 deployment and rollback review

### Deployment (`deploy-class-enrolment-01.sh`)

- Preflight verifies exact published Pilot-11 baseline hashes for app, cloud,
  progress, student index/style/app, version, SW **and the published password
  `tutorial.html` hash plus `Your password` content**; candidate SHA256SUMS;
  candidate build/port; Mandarin deploy metadata (4 lessons, course id/path,
  253 manifest entries, narration voice/rate); 173 narration source clips;
  free space. Dry run changes nothing.
- Build shares immutable assets via `cp -al`, copies candidate mutable files
  with independent inodes, runs isolation `ensure`, installs only shared
  immutable links + 173 narration copies for `/courses/mandarin/`, applies
  build-string bumps, runs isolation `check`, confirms live files unchanged
  during build.
- Apply backs up app and SQLite database via backup API/integrity check, drops
  rollback guards from a prior rollback, swaps app/web by rename, starts the
  service and smoke-checks build, password endpoint, class API, Mandarin
  curriculum and Mandarin audio manifest.

### Rollback (`rollback-class-enrolment-01.sh`)

- Restores published Pilot-11 app/web (removing `/courses/mandarin/`) while
  preserving DB/progress; installs `student_lessons` INSERT/UPDATE guards
  admitting only active primary or active supplementary grants; revokes
  affected sessions on forced rollback.
- **Supplementary revocation / read-side restriction strengthened:** progress
  rows that remain for a course whose supplementary grant was revoked (and
  are not re-authorised by an active primary/supplementary grant) now
  **always refuse rollback, even with `--allow-active-nonenglish` and
  `--allow-supplementary`**, because Pilot-11's unchecked
  `/api/sync?course=` would let that revoked student regain read access.
  `--allow-supplementary` is an explicit override only when supplementary
  rows/off-primary progress exist with no revoked-supplementary read
  exposure.
- Rollback rehearsal adds explicit negative checks for `--allow-supplementary`
  and both allow flags while revoked/off-primary progress exists; verifies
  normal refusal leaves candidate app/web/triggers untouched; forced rollback
  with explicit flags removes the Mandarin static path, installs write guards,
  revokes affected sessions; re-deploy drops guards and restores 403
  read/write enforcement.

## 4. Candidate contents, publication readiness and acceptance commands

Candidate overlay: `docs/design/class-enrolment-01/candidate/` with 41 files
in `SHA256SUMS` (8 base Pilot-12 overlay files + 33 integrated Mandarin shell
files; immutable audio/fonts/characters/libs/WASM are not duplicated).
Deploy/rollback scripts: `docs/design/class-enrolment-01/deploy/`. Evidence:
`docs/design/class-enrolment-01/evidence/`. Live staging remains exact
Pilot-11; deploy dry-run passes.

Acceptance/publication sequence (independent auditor + human operator):

1. Run `make class-enrolment-01-test` plus the browser suites listed in
   `docs/design/GL-LANGUAGES-MANDARIN-03.md` and the updated Pilot-11 browser
   suites against isolated preview 9499; run `tests/tutorial.js` against 9499.
2. Refresh `tests/class-enrolment-01/pre_acceptance.py` evidence; verify 0
   obsolete environment references, independent TLS, retained fixtures, clean
   preview DB and isolation check.
3. Record independent verdict (implementer does not self-accept). Publication
   remains gated by G13 tutorial regeneration against the exact deployed build
   and operator approval (G15); no production deployment performed here.

## 5. Necessary tutorial updates for class enrolment and supplementary access (G13)

Current preview tutorial: `tut-20261216a` content (updated password section)
with Pilot-12 build references and password regression passing 20/20, but it
is **stale relative to class enrolment and supplementary navigation** and was
captured against Pilot-11 screens. G13 remains **open** until regeneration,
frame review and verification against the exact deployed Pilot-12 classroom
build.

### 5.1 Required text/section updates

| Area | Required update |
|---|---|
| Which site / Quick start | Explain the teacher assigns a primary class and course edition; students do not choose a language/course selector. Quick start step 1 should name the assigned class/edition shown in the account panel and use the primary edition path. |
| Signing in | Document the class/course line in the cloud panel (`Class: … · Course edition: …`), the simple one-course experience, and the changed forced-password main panel wording. Remove any implication that every student always opens English Unit 1. |
| New section: Your class and course edition | Explain primary class assignment, `No class assigned` locked main panel when unassigned/ended, edition-mismatch locked panel (`Class edition` / `Class editions`) showing assigned path(s) with no selector, and that progress from other editions stays hidden. Mention account/password remain available when unassigned. |
| New section: Supplementary self-study courses | Explain teacher-authorised supplementary access: `Authorised courses: N`, `Primary class:` and `Supplementary self-study:` links, opening `/courses/mandarin/` without signing in again, returning to `/student/` by link, Simplified-Chinese Mandarin edition shell, and independent progress/review/SRS. |
| Saving progress | Document per-course pending/progress/history, `Synced current course` / previous-course changes kept on device, offline per-course pending queues, and independent uploads after reconnect. |
| Shared devices / privacy | State that sign-out hides progress across all editions, the same account on both editions is one session, another student on either edition gets a fresh profile, and signing out on one edition locks/clears both on next navigation. |
| Revocation/regrant | Explain teacher revoking supplementary access locks that edition page while preserving local pending/progress; server rejects read/write (403); regrant restores progress and uploads preserved pending only to that course. |
| Password | Keep the new Pilot-11 password section, but recapture its forced-change screenshots after the signed-in wording fix (`d36-forced-change`, `d38-after-forced-change`, `m06-forced-change`). |
| Preview-only profiles | Retain preview section; clarify it applies only to the curriculum preview with no accounts, not to either authenticated edition. |

### 5.2 Screenshots, video and metadata to recapture/review

- Recapture existing classroom screenshots that show the cloud/account panel
  against the exact Pilot-12 classroom build because the panel now includes
  class/course-edition/authorised-course lines (at minimum `d01`, `d02`,
  `d03`, `d27`, `d28`, `d29`, `d32`, `d33`, `m01`, `m05`, and password
  `d34`–`d38`/`m06`).
- Add new screenshots and captions for: primary class/edition info; unassigned
  `No class assigned`; edition-mismatch path lock; primary + supplementary
  authorised-course links; Mandarin supplementary edition page/navigation;
  revoked supplementary edition lock and preserved pending; regrant restored
  state; shared-device account switch across editions.
- Recapture the silent walkthrough video/captions (currently 89.04 s, 26
  captions) to include class/edition and supplementary-navigation flows; keep
  duration 60–120 s and ≥20 cues; perform timestamped full-frame review and
  record it.
- Regenerate `student/tutorial/TESTED-BUILD.json` and asset version
  (e.g. new `tut-*`), record exact build id `20261216-srs9-pilot-12`, all
  asset hashes, comparison commands/results, and verify guide/video/captions/
  screenshots return 200 from the deployed classroom host.
- Update `tests/tutorial.js` `REQUIRED_TEXT` with the new class/supp sections
  (for example `Your class and course edition`, `Supplementary self-study
  courses`, `No class assigned`, `Authorised courses`) once the tutorial is
  regenerated; keep the password section requirements and run 20/20+ checks on
  desktop and phone.
- The Mandarin `/courses/mandarin/` edition currently has no TUTORIAL link, so
  G13 covers the English student guide linked from `/student/`. If a tutorial
  link is added to the Mandarin edition, provide a localized Simplified-
  Chinese guide/video/screenshots meeting G13 before exposing it to students.

## 6. Verification evidence (final preparation)

All final checks were run after restoring the isolated preview DB from the
retained clean synthetic fixture; the preview remains clean (`5 active / 234
quarantined`, 1 class, 5 active primary enrolments, 0 supplementary grants, 0
triggers), loopback backend `9498`, Caddy `9499` serving the new independent
certificate.

| Suite | Result | Evidence |
|---|---|---|
| Final pre-acceptance dependency/fixture/TLS/shared-asset/tutorial/deploy/rollback audit | **33/33 PASS**, `CLASS_MANDARIN_PRE_ACCEPTANCE_OK` | `evidence/final-pre-acceptance.txt` |
| Mandarin edition static acceptance | **71/71 PASS**, `CLASS_MANDARIN_EDITION_OK` | `evidence/mandarin-edition.txt` |
| Isolated preview isolation (incl. negative missing-reference control) | **19/19 PASS**, `CLASS_ENROLMENT_ISOLATION_OK`; full preview `450` mutable independent, `5065` immutable (`4891` shared), `0` problems | `evidence/isolation.txt`, `evidence/isolation-preview.json` |
| Tutorial regression (`tests/tutorial.js`, password section required) | **20/20 PASS** desktop 1280×900 + phone; 44 images, 89.04 s video, 26 cues; `tut-20261216a` content with Pilot-12 build references | `evidence/tutorial.txt` |
| Integrated Mandarin browser acceptance | **201/201 PASS**, `CLASS_MANDARIN_BROWSER_OK checks=201` | `evidence/mandarin-browser.txt`, screenshots |
| Parent class-enrolment API acceptance | **124/124 PASS**, `CLASS_ENROLMENT_ACCEPT_OK` | `evidence/acceptance.txt` |
| Supplementary API acceptance | **72/72 PASS**, `CLASS_ENROLMENT_SUPPLEMENTARY_ACCEPT_OK` | `evidence/supplementary.txt` |
| Extended deploy/rollback rehearsal | **70/70 PASS**, `CLASS_ENROLMENT_ROLLBACK_REHEARSAL_OK` (incl. both allow flags still refusing revoked/off-primary read exposure) | `evidence/rollback-rehearsal.txt` |
| Parent browser acceptance | **49/49 PASS**, `CLASS_ENROLMENT_BROWSER_OK checks=49` | `evidence/browser.txt` |
| Supplementary browser acceptance | **31/31 PASS**, `CLASS_ENROLMENT_SUPPLEMENTARY_BROWSER_OK checks=31` | `evidence/supplementary-browser.txt` |
| Shared-device privacy P1–P7 | **26/26 PASS**, `CLASS_ENROLMENT_PRIVACY_OK checks=26` | `evidence/privacy.txt` |
| Pilot-11 browser regression (updated mandatory-password-change wording, default 9499) | `ACCOUNT_MANAGEMENT_UI_OK` (tests/account-management-01 and 01a both pass) | `evidence/pilot11-browser.txt` |
| Pilot-11 API regression | `ACCOUNT_MANAGEMENT_API_OK`, 36.9 MiB HWM | `evidence/pilot11-acceptance.txt` |
| Pilot-11 atomicity/CAS resilience | **89/89 PASS**, `ACCOUNT_MANAGEMENT_RESILIENCE_OK` | `evidence/pilot11-resilience.txt` |
| Pilot-11 rollback rehearsal (retained fixtures/baseline, 34 checks) | **34/34 PASS**, `PILOT11_ROLLBACK_REHEARSAL_OK` | `evidence/pilot11-rollback-rehearsal.txt` |
| Frozen S1 | OK unchanged | `evidence/frozen-s1.txt` |
| Deploy preflight dry run | preflight ok, dry run nothing changed | `evidence/deploy-preflight.txt` |

Candidate overlay SHA256SUMS verified; deploy/rollback scripts syntax checked;
retained fixture manifest at `/var/tmp/glon-pilot12-fixtures/manifest.json`
(mode 0600 files in 0700 directory). No production/live deployment, DB
mutation, runtime/S1 change, curriculum expansion or obsolete environment
deletion was performed.

## 7. OpenViking access and records

- Direct OpenViking MCP at `http://127.0.0.1:1934/mcp` is reachable; the
  retirement report was read via `tools/call` `read` on
  `viking://resources/glon-languages/vps-retirement-20261216.md`.
- The OpenCode MCP config (`~/.config/opencode/opencode.jsonc`) had invalid
  nesting (`mcp.servers` instead of a direct remote `mcp.openviking` entry).
  Backed up as `opencode.jsonc.before-openviking-fix-20261216`, repaired to a
  valid remote MCP entry, and validated with `opencode mcp list`; future
  sessions can reconnect the OpenViking tool namespace normally.
- Completed milestone records were written and read back through the local
  OpenViking MCP endpoint:
  `viking://resources/glon-languages/gl-languages-pilot12-final-acceptance-prep.md`,
  `viking://resources/glon-languages/gl-languages-mandarin-03.md`,
  updated `viking://resources/glon-languages/gl-languages-class-enrolment-01.md`,
  `viking://resources/glon-languages/gl-languages-class-enrolment-01a.md`,
  and `viking://resources/glon-languages/gl-languages-account-management-01a.md`.
  Local Git reports/evidence remain authoritative for the release.
