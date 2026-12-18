# GL-LANGUAGES-MANDARIN-RELEASE-01 — content-only complete Mandarin edition release candidate

Date: 2026-12-18/19
Branch: `mandarin-release-01` (replayed onto accepted `teacher-ui-01` at
`b211937`; current content/implementation corrections are on this branch)
Candidate build: `20261218-mandarin-release-01` (Mandarin edition only)
Course: `yue-for-mandarin-01` → `/courses/mandarin/`
Status: **48-lesson content and browser upgrade path accepted by Claude's
independent acceptance (2026-12-19). Targeted corrections for interrupted
deployment/rollback recovery (all 10 kill points), P1 `script-map.json` 404,
shared-audio immutability and the pre-existing cross-course quarantine defect
are complete and re-tested on isolated copies. NOT deployed, merged or
activated in production. Claude's targeted re-acceptance and explicit
operator approval are required before deployment.**

## 1. Finding and scope

Production's Mandarin edition at
`/var/tmp/glon-card-accounts-stage/web/courses/mandarin/` was confirmed to be
the accepted **four-lesson beginner edition only**: four lesson IDs
`mandarin-01-day-01` … `mandarin-04-day-01`, four bundles/narration
sidecars/prompt-role files, one main unit/one chapter, 160 cards, 46 target
expressions, 253 audio manifest entries (80 shared Cantonese + 173 Mandarin
narration). Its shell is byte-identical to
`docs/design/class-enrolment-01/candidate/web/courses/mandarin/` and already
contains production account/cloud integration, the visible `教程` link,
`mainUnits`/chapter rendering and the narration/build-card player.

The completed isolated preview `/var/tmp/glon-fsi-mandarin-01-preview` holds
all **48 lessons** (4 beginner + 44 intermediate FSI 25–30), 2 main units,
7 chapters, 1,862 cards, 404 target expressions, 2,531 manifest entries
(1,196 shared Cantonese + 1,335 Mandarin narration), and 0 missing audio
files.

This release candidate brings the complete content to the deployed Pilot-12
Mandarin edition without changing its account shell, runtime, SQLite schema,
account management, teacher interface, English course, root shared audio
manifest or database.

**Release candidate artifacts:**

| Artifact | Path |
|---|---|
| Content-only candidate tree + `SHA256SUMS` | `docs/design/mandarin-release-01/candidate/` |
| Candidate build report | `docs/design/mandarin-release-01/build-report.json` |
| Production Pilot-12 Mandarin baseline (1,102 file hashes) | `docs/design/mandarin-release-01/baseline/production-baseline.json` |
| Release/deploy tool | `docs/design/mandarin-release-01/deploy/mandarin_content_release.py` |
| Preflight/apply wrapper | `docs/design/mandarin-release-01/deploy/deploy-mandarin-content-01.sh` |
| Rollback wrapper | `docs/design/mandarin-release-01/deploy/rollback-mandarin-content-01.sh` |
| Recovery wrapper | `docs/design/mandarin-release-01/deploy/recover-mandarin-content-01.sh` |
| Deployment/rollback procedure | `docs/design/mandarin-release-01/DEPLOY-ROLLBACK.md` |
| Committed verified shared clip + additions manifest | `integrations/glon-languages-card-lessons/mandarin/audio/shared/` |
| Pre-existing cross-course quarantine defect record | `docs/design/GL-LANGUAGES-CROSS-COURSE-QUARANTINE-01.md` |
| Static/rehearsal test (47 checks) | `tests/mandarin-release-01/release_test.py` |
| Isolated browser acceptance harness | `tests/mandarin-release-01/browser_acceptance.py` |
| Browser/audio/offline test (48 checks) | `tests/mandarin-release-01/browser_test.js` |
| Test/browser/recovery evidence | `docs/design/mandarin-release-01/evidence/` |

## 2. Content-only candidate changes

The candidate commits only mutable content/metadata files, no shell code:

- **48 lesson bundles** (`bundles/*.glon`), **48 narration sidecars**
  (`narration/*.json`), **48 prompt-role files** (`prompt-roles/*.json`) —
  the 4 existing beginner files are byte-identical to production; 44
  intermediate lessons are added with stable IDs
  `mandarin-intermediate-25-day-01` … `mandarin-intermediate-30-day-07`.
- **`student/curriculum.json`**: 2 main units (“初级粤语（普通话讲解）”
  with the preserved 4 beginner lessons and “中级粤语（FSI 第25–30课）”
  with 44 lessons in six FSI chapter blocks), 7 chapters, 48 lessons,
  404 target expressions.
- **`lexicon.json`**: 920 verified entries (beginner + intermediate).
- **`audio/manifest.json`**: 2,531 entries = 1,196 shared Cantonese +
  1,335 Mandarin narration; narration metadata
  `zh-CN-XiaoxiaoNeural` / `-5%` /
  `audio-24khz-48kbitrate-mono-mp3`, 3,977 ordered segments
  (2,995 Mandarin `zh` + 982 reused Cantonese `yue`), 54,719,568 narration
  bytes. All 1,196 shared Cantonese entries retain `approved: false`.
- **`deploy-meta.json`**: release `GL-LANGUAGES-MANDARIN-RELEASE-01`,
  build `20261218-mandarin-release-01`, 48 lessons, 1,862 cards, 404 target
  expressions, 920 lexicon entries.
- **`script-map.json`**: the 1,673-byte Simplified/traditional character map
  copied byte-identically from the root `web/script-map.json` (SHA-256
  `23746a0a4f50a84478005161e38f3c5387d964794300a87923dfd1bf4685b1a5`,
  30 map entries), fixing the pre-existing P1 404 on lesson opening. The root
  script-map is unchanged; the edition now serves the map without an
  unexpected 404.
- **Four edition-local cache/build metadata files only**:
  `version.js`, `sw.js`, `preview.html`, `student/index.html`. They are the
  exact production shell files with only the edition build id changed from
  `20261216-srs9-pilot-12` to `20261218-mandarin-release-01` (and thus the
  `?v=` asset queries in the two HTML files). This is required so the
  edition's path-scoped service worker (`glon-path-courses_mandarin-…`)
  discards cached `lexicon.json`/manifest/sidecars from the four-lesson
  edition and never serves stale content. All other shell files (`app.js`,
  `cloud.js`, `host.js`, `learner.js`, `scheduler.*`, `style.css`,
  `register-sw.js`, `bundles/cards/*`, `index.html`, `student/tutorial.*`)
  are not in the candidate and are verified untouched.

The root `version.js`, root `sw.js`, root English course files, root audio
manifest, app9457.glon, SQLite DB, teacher pages/files and service
configuration are **not modified** by the candidate or deploy script.

### Existing lesson/progress/supplementary contract preserved

- Course ID remains `yue-for-mandarin-01`; edition path remains
  `/courses/mandarin/`; lesson IDs `mandarin-01-day-01` …
  `mandarin-04-day-01` and all four existing bundle/narration/prompt-role
  files remain byte-identical; all 253 existing manifest entries remain
  unchanged objects. Existing progress/SRS keys under
  `yue-for-mandarin-01` and supplementary access grants are unchanged.
- The production shell (not the experimental preview shell) is preserved:
  account badge/cloud slot, Chinese account/cloud UI, visible `教程` link,
  no experimental evaluation link, no track picker shell changes. The
  completed intermediate content works in this shell (`mainUnits`/chapters,
  narration sidecars, build cards), verified by browser acceptance.

### Shared audio handling and disk use

- **Immutable shared Cantonese audio policy (N2):** existing root
  `web/audio/*` recordings are immutable content addressed by name/inode.
  Release tooling never rewrites or replaces them in place: it snapshots
  inode/device/size/mtime/SHA-256 of every shared root recording before and
  after apply/rollback and fails if anything changes; candidate validation
  rejects changing an existing shared manifest entry or reusing an existing
  root file under a new id. Any future recording replacement must install a
  new file name/**new inode** (so existing hard links keep old bytes and
  editions never mutate each other) and atomically update the root manifest
  metadata; the edition then hard-links the new inode. `release_test.py`
  verifies the same inode/mtime/bytes before apply, after apply and after
  rollback and rejects a candidate that changes an existing shared entry.
- Shared Cantonese recordings are **not duplicated**. Of the 1,196 shared
  entries, 1,195 are hard links to the target root `web/audio/` files
  (including the pre-existing 80); the 1,195 links add directory entries
  but **zero new data blocks**.
- One verified existing shared clip required by intermediate lesson
  `mandarin-intermediate-25-day-01`, `fsi25c-s-7eb64cceb6.wav`
  (217,396 bytes, SHA-256
  `ee42b548956f0bac80e7ca34823eb9e745ebd213893b1f60a444f1a5c2e86330`,
  provenance `fsi25-vocab-01b`, `zh-HK-WanLungNeural`), was absent from the
  Pilot-12 root audio manifest. It is committed unchanged from the verified
  vocabulary preview under
  `integrations/glon-languages-card-lessons/mandarin/audio/shared/` with
  its manifest entry, and is copied into the **Mandarin edition audio
  directory only**. The English root `web/audio/` and root manifest are
  left unchanged. No new Cantonese audio was generated, substituted or
  approved.
- Existing 173 accepted beginner Mandarin narration files are reused from
  the current edition tree (cp -al staging link); 1,162 new intermediate
  Mandarin narration clips (45,035,136 bytes) are copied from the committed
  repository source. All 1,335 narration files end as independent files in
  the installed edition (`st_nlink == 1`).
- Expected incremental disk on the deployed root:
  `candidate content 6,023,135 B` + `new narration 45,035,136 B` +
  `edition-only clip 217,396 B` + `backup of overwritten old files
  570,865 B` = **51,846,532 B (~49.4 MiB)**, plus negligible directory
  blocks. The 1,195 shared Cantonese hard links add 0 audio bytes.
- The candidate itself is 153 files / 6.2 MB in Git (no audio binaries,
  no duplicated fonts/characters/libs/WASM).

## 3. Tooling changes

- `integrations/glon-languages-card-lessons/tools/build_mandarin_edition.py`
  - added optional `--build-id`, `--shared-audio-additions` and
    `--content-candidate-out` modes; content-candidate mode writes only the
    content/metadata plus four cache-build metadata files and
    `SHA256SUMS`, leaving shell code and live root untouched;
  - added shared-audio addition overlay/verification and edition-only clip
    install support;
  - corrected the stale F5 localized edition-lock replacement pair and the
    Mandarin index template's missing `教程` link so future full builds
    remain consistent with the deployed shell.
- `integrations/glon-languages-card-lessons/tools/build_mandarin_preview.py`
  - added backward-compatible `audio_overrides` support so verified shared
    additions can be resolved without modifying a baseline root.
- `integrations/glon-languages-card-lessons/mandarin/audio/shared/`:
  committed verified clip plus additions metadata (`schema
  glon-shared-audio-additions`).
- `docs/design/mandarin-release-01/deploy/mandarin_content_release.py`:
  `script-map.json` candidate validation/copy, immutable shared audio
  validation and runtime fingerprinting, `swapping` marker before the first
  directory rename, rollback marker `swapping`/`swapped`/`verified` ordering,
  direction-aware recovery for deploy vs rollback, matching-reference
  validation before marker removal, removal of leftover `.mandarin-pre-*` in
  the verified state, and recovery output fields `live` (`beginner` /
  `release`) and `verified: true`. Recovery never removes a marker or reports
  success when `/courses/mandarin/` is missing.
- `deploy-mandarin-content-01.sh`: `DEPLOY_PORT` is required when
  `DEPLOY_ROOT` is not the production root (N4; use `0` for offline
  rehearsal). Smoke now also checks `/courses/mandarin/script-map.json`.

Candidate was generated read-only against production's web tree:

```sh
python3 integrations/glon-languages-card-lessons/tools/build_mandarin_edition.py \
  --web-root /var/tmp/glon-card-accounts-stage/web \
  --course integrations/glon-languages-card-lessons/mandarin/course-intermediate-preview.json \
  --build-id 20261218-mandarin-release-01 \
  --shared-audio-additions integrations/glon-languages-card-lessons/mandarin/audio/shared/shared-audio-additions.json \
  --content-candidate-out docs/design/mandarin-release-01/candidate \
  --report docs/design/mandarin-release-01/build-report.json
```

## 4. Verification results (2026-12-18/19, isolated)

All tests ran without modifying production. Production baseline/root manifests
and Mandarin edition file hashes were verified unchanged before and after.

| Check | Result | Evidence |
|---|---|---|
| `tests/mandarin-release-01/release_test.py` | **47/47 PASS**, `MANDARIN_RELEASE_TEST_OK` (incl. script-map, immutable root shared audio inode/mtime/bytes, rejection of rewritten shared manifest entry) | `evidence/release-test.json`, `evidence/release-test.txt` |
| `tests/mandarin-release-01/browser_acceptance.py` (`browser_test.js`) | **48/48 PASS**, `MANDARIN_RELEASE_BROWSER_ACCEPTANCE_OK`; zero unexpected HTTP errors incl. script-map/lessons | `evidence/browser-result.json`, `evidence/browser-acceptance.txt`, screenshots |
| Interrupted deployment/rollback `mr_interrupt.py` (Claude's kept stack/tool, 10 kill points) | **10/10 PASS**, `MR_INTERRUPT PASS` — D1–D6 + R1–R4 all recover to verified beginner/release with no marker or stray `.mandarin-*` | `evidence/mr-interrupt.txt` |
| Production read-only preflight dry run | `MANDARIN_CONTENT_PREFLIGHT_OK`, no changes | `evidence/production-preflight.txt` |
| Rollback rehearsal | restores all 1,102 baseline files byte-exact and removes script-map | `release_test.py` |
| Interrupted-staging recovery | removes stage tree/marker, baseline intact | `release_test.py` |
| Candidate rebuild reproducibility | identical except `deploy-meta` `builtAt`/`sourceCommit` and `SHA256SUMS` | `release_test.py` |
| Builder combined validation | `MANDARIN_EDITION_VALIDATION_OK: lessons=48 cards=1862 manifest=2531` | `evidence/builder-validation.txt` |
| Builder four-lesson validation | `MANDARIN_EDITION_VALIDATION_OK: lessons=4 cards=160 manifest=253` | `evidence/builder-validation.txt` |
| `validate_mandarin_lesson.py --course …` | `MANDARIN_VALIDATION_OK` | run output |
| Frozen S1 | `OK: S1 substrate frozen … all frozen files unchanged` | `evidence/frozen-s1.txt` |

Highlights of isolated browser acceptance (real deployed Pilot-12 shell +
production account app `9253d0c3…` on loopback, fresh synthetic DB):

- 48 lessons / 2 main units / 6 FSI chapter blocks rendered; beginner unit
  shows exactly the four original lessons; intermediate unit lists all 44;
  new lesson `mandarin-intermediate-26-day-01` opens at `卡片 1 / 44`,
  renders `介紹信`, Chinese goals and narration bar; requests Mandarin
  narration MP3s and shared Cantonese target audio; beginner lesson
  `mandarin-01-day-01` still starts at `卡片 1 / 40`.
- English primary login/progress works; Mandarin intermediate progress syncs
  under `yue-for-mandarin-01` while the English course row is preserved;
  tutorial link preserved; no experimental eval link; mobile home has no
  horizontal overflow.
- Service worker registers only at `/courses/mandarin/`, uses new cache
  `glon-path-courses_mandarin-20261218-mandarin-release-01`, removes a
  simulated old Mandarin cache `glon-path-courses_mandarin-20261216-srs9-pilot-12`,
  leaves a foreign/root cache namespace untouched, and replays cached
  lexicon (2,284,634 B), manifest (2,230,019 B), new narration MP3, shared
  Cantonese WAV and the edition-only clip offline HTTP 200. Zero page/console
  errors and no failed requests.
- Static HTTP checks confirm root `/version.js` remains Pilot-12, root
  `/audio/manifest.json` still has 3,201 entries without the clip, the clip
  is served at `/courses/mandarin/audio/fsi25c-s-7eb64cceb6.wav` with
  217,396 bytes, and `/audio/fsi25c-s-7eb64cceb6.wav` is not present.
- Edition `script-map.json` is served byte-identically to root (schema
  `glon-script-map`, 30 entries) and lesson opening produced **no unexpected
  HTTP 404**; the browser test's old 404 filter was removed and
  `script-map.json` is requested/checked normally.

### Targeted corrections after Claude's independent acceptance (2026-12-19)

Claude's independent acceptance accepted the 48-lesson content and browser
upgrade path, but found interrupted recovery passed only 4/10 cases. The
corrections are confined to `recover()`/marker order and content metadata:

- **R-M1:** deploy writes marker state `swapping` before
  `rename(edition → .mandarin-pre-TS)`; recovery decides from what exists and
  restores `oldTemp` when the live edition is absent (D3), instead of
  deleting the stage and reporting success with a missing course directory.
- **R-M2:** rollback recovery is direction-aware: rollback `oldTemp` is the
  release and `stage` is the beginner tree. Not-started rollback drops the
  stage and keeps the validated release; absent edition completes the
  rollback from the stage or restores release; completed rollback removes
  `oldTemp` rather than reinstating release (R2, R3, R4). Validation uses the
  matching reference (baseline or candidate) and removes the marker only
  after validation succeeds.
- **R-M3:** the deploy `verified` state removes a leftover `.mandarin-pre-*`
  tree after verifying the installed release (D6).
- **R-M4:** recovery output explicitly states what is live and whether it is
  verified, e.g. `MANDARIN_CONTENT_RECOVER_LIVE: beginner verified=true`
  (and JSON fields `"live": "beginner"|"release", "verified": true`).
- **P1:** `script-map.json` included in the edition candidate (content-only)
  and validated/smoke-tested; no 404 on lesson opening.
- **N4:** `DEPLOY_PORT` required when `DEPLOY_ROOT` is not production root.
- **N2:** shared Cantonese audio explicitly treated as immutable; guard
  checks described in §2.
- **P2 / cross-course quarantine:** investigated separately without changing
  accepted shared sync code; see `GL-LANGUAGES-CROSS-COURSE-QUARANTINE-01.md`
  (all four reported quarantined saves are duplicate entries for the same
  phantom cross-course row `cantonese-foundations\u0000mandarin-01-day-01`
  generated by `snapshot()` parsing foreign/legacy item keys; server refuses
  with 400 and stores nothing wrongly). English/Mandarin `cloud.js`/`app.js`
  were not modified in this release.

Pre-existing tests left untouched: `docs/design/class-enrolment-01/candidate`
and its `SHA256SUMS` are unchanged. The accepted class-enrolment preview has
pre-existing tutorial evidence drift relative to the candidate overlay
(`student/tutorial/browser-evidence.txt` missing), as recorded in
`GL-LANGUAGES-MANDARIN-INTERMEDIATE-02.md`; it is not caused by this release
and was not modified.

## 5. Outstanding gates before student pilot

1. **Claude's targeted re-acceptance** of the recovery/script-map/shared
   audio corrections (content/browser upgrade already accepted); then
   **explicit operator approval**. Nothing was deployed or merged by this
   preparation. The cross-course quarantine defect remains a separate
   pre-existing client/sync defect to fix outside this content release.
2. **Teacher review / audio approval** remains required as recorded in
   `docs/design/GL-LANGUAGES-MANDARIN-INTERMEDIATE-02.md` §7: native-speaker
   review of Mandarin explanations/narration and Cantonese recordings,
   including all 1,196 shared Cantonese recordings still marked
   `approved: false`, prototype missing/relinked items, and new TTS
   narration not yet native-reviewed. No approval is claimed here.
3. **Student evaluation feedback** (questionnaire remains on the isolated
   preview; production shell does not add it) before wider student use.
4. After any operator-approved deployment, grant/maintain supplementary
   `/courses/mandarin/` access through the existing teacher dashboard and
   perform the pilot operational checks per release policy.

## 6. Reproduce

```sh
# Candidate preflight (read-only) against the live root
bash docs/design/mandarin-release-01/deploy/deploy-mandarin-content-01.sh \
  docs/design/mandarin-release-01/candidate

# Isolated static + deploy/rollback/recovery rehearsal (production read-only)
python3 tests/mandarin-release-01/release_test.py

# Isolated fake-production copy + production account app + browser test
python3 tests/mandarin-release-01/browser_acceptance.py

# Apply only after independent acceptance and explicit operator approval
DEPLOY_ROOT=/var/tmp/glon-card-accounts-stage \
  bash docs/design/mandarin-release-01/deploy/deploy-mandarin-content-01.sh \
  docs/design/mandarin-release-01/candidate --apply
```

See `docs/design/mandarin-release-01/DEPLOY-ROLLBACK.md` for full preflight,
parameters, smoke, rollback and interrupted-operation recovery details.
