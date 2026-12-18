# GL-LANGUAGES-MANDARIN-RELEASE-01 — content-only deployment, rollback and recovery

Prepared: 2026-12-18; targeted recovery corrections 2026-12-19
Candidate: `docs/design/mandarin-release-01/candidate`
Build: `20261218-mandarin-release-01` (Mandarin edition only; root Pilot-12
build remains `20261216-srs9-pilot-12`)
Status: **content/browser upgrade accepted; recovery/script-map/shared-audio
corrections isolated-rehearsed (10/10 interruption kill points) and awaiting
Claude's targeted re-acceptance and explicit operator approval. DO NOT RUN
`--apply` until then. No production deployment has been performed.**

## 1. What this changes and what it never changes

The deploy tool installs only `/courses/mandarin/` content and its four
edition-local build/cache metadata files plus `script-map.json`:

- replaces `/courses/mandarin/{deploy-meta.json,lexicon.json,audio/manifest.json,student/curriculum.json}`
  and the four graded build/cache metadata files
  `{version.js,sw.js,preview.html,student/index.html}`; adds
  `script-map.json` copied byte-identically from root (fixes P1 404);
- replaces/creates the 48 `bundles/mandarin-*.glon`, 48 `narration/*.json`
  and 48 `prompt-roles/*.json`; the four beginner files are byte-identical
  to the accepted baseline;
- installs 1,162 new Mandarin narration MP3s (copies), reuses the existing
  173 beginner narration files, hard-links 1,195 shared Cantonese recordings
  to the existing root `web/audio/` files, and copies the one verified clip
  absent from root (`fsi25c-s-7eb64cceb6.wav`, 217,396 B) into the **Mandarin
  edition audio directory only**. Shared Cantonese root files are treated as
  **immutable**: apply/rollback fingerprint inode/device/size/mtime/SHA-256
  before and after and abort if any changed; a future replacement must use a
  new file name or new inode with atomically updated root manifest metadata,
  never rewrite an existing shared file in place or change an existing shared
  manifest entry.

It does **not** touch:

- `app9457.glon`, runtime binaries/libraries, Glon runtime, SQLite module or
  the database (`private-card-accounts/accounts.db`);
- account management, student sessions, progress/SRS rows, supplementary
  access grants, teacher pages/APIs or the teacher interface;
- root `version.js`, root `sw.js`, root English bundles/lessons/student files,
  root `web/audio/manifest.json`, or root `web/audio/fsi25c-s-7eb64cceb6.wav`
  (still absent);
- Mandarin tutorial files or any existing immutable shared asset hard links;
- Caddy/root configuration or the running service process. No restart is
  required: static files are served with `Cache-Control: no-store`, and the
  Mandarin path-scoped service worker observes the bumped edition build id on
  its next update check, deletes only old
  `glon-path-courses_mandarin-*` caches and keeps root/other caches untouched.

The operator must still confirm the target root is the live Pilot-12 root and
that enough disk is free before `--apply` (expected incremental data ≈ 49.4
MiB; see `../GL-LANGUAGES-MANDARIN-RELEASE-01.md` §2). The prepared rehearsal
and production dry-run consume no live data blocks.

## 2. Inputs and environment

Default target paths (override only if the operator record says otherwise):

```sh
REPO=/home/graham/repos/glon-acct-r
ROOT=/var/tmp/glon-card-accounts-stage        # DEPLOY_ROOT
CAND="$REPO/docs/design/mandarin-release-01/candidate"
BASE="$REPO/docs/design/mandarin-release-01/baseline/production-baseline.json"
PORT=9455                                     # DEPLOY_PORT loopback smoke port
UNIT=glon-accounts-staging.service            # user unit; smoke only if active
```

`DEPLOY_PORT` is **required** when `DEPLOY_ROOT` is not the production root
(N4); use `DEPLOY_PORT=0` for an offline rehearsal or a real test port with
`DEPLOY_UNIT=""`. The production default root keeps the 9455 default.

Run from a committed checkout `git archive`/clean tree on branch
`mandarin-release-01`; do not use an uncommitted mutable working tree for a
production deploy. The candidate `SHA256SUMS` covers all 153 candidate files;
the baseline JSON contains SHA-256/size for all 1,102 files of the accepted
production Mandarin edition. Preflight refuses any mismatch.

## 3. Preflight (read-only; changes nothing)

```sh
bash "$REPO/docs/design/mandarin-release-01/deploy/deploy-mandarin-content-01.sh" \
  "$CAND"
```

Preflight verifies:

- no `DEPLOY-MANDARIN-INCOMPLETE.json` or `ROLLBACK-MANDARIN-INCOMPLETE.json`
  marker exists;
- root `web/version.js` is Pilot-12 (`20261216-srs9-pilot-12`);
- every one of the 1,102 baseline Mandarin edition files matches its recorded
  size/SHA-256 (including the four beginner bundles/sidecars/prompt roles,
  shell/tutorial, 253 audio files and shared hard links);
- candidate `SHA256SUMS` verifies all files and the candidate tree contains
  only content plus the four build-metadata shell files and `script-map.json`;
  candidate `script-map.json` equals root/baseline `script-map.json`;
- candidate metadata: release/build/course/path, 48 IDs, 44 intermediate IDs,
  1,862 cards, 404 targets, 920 lexicon words, 2,531 manifest entries
  (1,196 shared + 1,335 Mandarin), narration provenance/counts, all 1,335
  narration source MP3s in the repository match manifest byte sizes, all
  1,196 shared entries match root files or the committed addition metadata;
  changing an existing shared entry or reusing an existing root file under a
  new id is rejected as immutable shared audio;
- the four candidate shell metadata files equal the live files with only the
  edition build id bumped;
- the root shared audio clip remains absent (not added to English root).

Expected line:

```text
MANDARIN_CONTENT_PREFLIGHT_OK: {... "lessons": 48, "manifestEntries": 2531, ...}
```

Dry run prints `dry run: nothing changed` and exits 0. Any mismatch exits
non-zero before any file changes.

## 4. Apply (only after approval)

```sh
DEPLOY_ROOT="$ROOT" \
  bash "$REPO/docs/design/mandarin-release-01/deploy/deploy-mandarin-content-01.sh" \
  "$CAND" --apply
```

Apply ordering (fail-closed marker `$ROOT/DEPLOY-MANDARIN-INCOMPLETE.json`):

1. Re-runs full preflight and snapshots protected root/English file hashes
   and root shared-audio inode/mtime/SHA-256 fingerprints.
2. Creates mode-0700 backup
   `$ROOT/backups/mandarin-release-01-pre-<TS>/` containing independent copies
   of the 20 overwritten files (including the old four-lesson metadata,
   `version.js`, `sw.js`, `preview.html`, `student/index.html` and the four
   beginner bundle/sidecar/prompt files), `SHA256SUMS`, `baseline.json` and
   `record.json` (lists replaced files, added content/audio files and
   candidate hashes for rollback verification).
3. Hard-link copies the live edition to `web/courses/.mandarin-stage-<TS>`,
   runs `scripts/glon_mutable_isolation.py ensure` to give every mutable file
   an independent inode, and assembles candidate content in the staging tree.
4. Installs/reuses audio: existing 173 beginner Mandarin files are reused by
   inode from the staging copy; 1,162 new Mandarin narration files are copied
   independently from committed source; 1,195 shared Cantonese files are hard
   linked to root `web/audio/` (no data duplication); the one edition-only
   clip is copied from committed additions source. No audio data is written
   to root.
5. Verifies staging content hashes, all 2,531 audio files/sizes, shared
   inode identity, edition-only clip hash, unchanged baseline files and
   mutable isolation; atomically swaps the edition directory (live → old
   temp, staging → live).
6. Verifies installed tree, protected English/root file hashes, immutable
   shared root audio fingerprints, full-tree mutable isolation and root clip
   absence. On a filesystem verification error the old tree is restored
   before failing.
7. If the user service `UNIT` is active and `DEPLOY_PORT != 0`, runs read-only
   loopback smoke (`mandarin_content_release.py smoke`): serves 48-lesson
   curriculum/deploy-meta/manifest, new build strings, preserved tutorial,
   new lesson bundle/narration/prompt, narration/shared/clip audio, and root
   English `version.js` still Pilot-12. If smoke fails, the wrapper
   automatically rolls back using the deployment record.
8. Writes `$ROOT/LAST-DEPLOY-mandarin-release-01`,
   `$ROOT/LAST-DEPLOY-mandarin-meta.json`, removes the marker and reports the
   backup record path. Set `DEPLOY_PORT=0` only for an intentional offline
   rehearsal; in production leave default 9455/active service so smoke runs.

Rollback and recovery are independent of the service process and database.

## 5. Rollback (restore beginner edition, preserve data)

```sh
# dry-run plan
DEPLOY_ROOT="$ROOT" \
  bash "$REPO/docs/design/mandarin-release-01/deploy/rollback-mandarin-content-01.sh" <TS>

# apply
DEPLOY_ROOT="$ROOT" \
  bash "$REPO/docs/design/mandarin-release-01/deploy/rollback-mandarin-content-01.sh" <TS> --apply
```

`<TS>` is the timestamp printed by apply (or path to the backup
`record.json`). Rollback:

- verifies current files still match the deployed candidate hashes (refuses
  if unexpectedly modified) and the backup files match their SHA-256;
- stages a copy of the current edition, removes only the recorded added
  content/audio files (133 content files including `script-map.json` + 2,278
  added audio names), restores
  the 20 overwritten files from backup, verifies the entire 1,102-file
  baseline tree including the absence of the edition-only clip, and atomically
  swaps the directory back;
- never touches DB/runtime/accounts/teacher/English/root audio; keeps the
  backup record and write `LAST-ROLLBACK-mandarin-release-01`.

## 6. Interrupted operation recovery

If apply or rollback is interrupted, a marker remains and preflight/apply
refuse until recovery:

```sh
DEPLOY_ROOT="$ROOT" \
  bash "$REPO/docs/design/mandarin-release-01/deploy/recover-mandarin-content-01.sh"
# inspect marker output; then:
DEPLOY_ROOT="$ROOT" \
  bash "$REPO/docs/design/mandarin-release-01/deploy/recover-mandarin-content-01.sh" --apply
```

Recovery output always explicitly reports the live edition and verification
state, e.g. `MANDARIN_CONTENT_RECOVER_LIVE: beginner verified=true` and JSON
`{"live":"beginner"|"release","verified":true,...}` (R-M4). It never removes a
marker or returns success with `/courses/mandarin/` missing.

Marker/order and recovery matrix (all 10 `mr_interrupt.py` kill points tested):

- **Deploy `staging` / `staged`** (D1/D2): live beginner untouched; drop
  staging tree, validate beginner, remove marker.
- **Deploy `swapping` written before the first rename** (D3 kill between
  renames, D4 kill after both renames before `swapped` marker): old beginner
  tree is preserved as `.mandarin-pre-<TS>`. If live is absent or release,
  validate `oldTemp` as baseline, restore it to live, remove staging/broken,
  validate live beginner, remove marker.
- **Deploy `swapped`** (D5): same restore-old path -> verified beginner.
- **Deploy `verified`** (D6 kill before old tree removal): verify installed
  release with candidate/baseline, remove leftover `.mandarin-pre-*` (R-M3),
  remove marker, report `live=release verified=true`.
- **Rollback `staging` / `swapping` / `swapped` before swap** (R1/R2): restore
  direction is release live, beginner stage, release oldTemp. Validate live
  release against the deployment record/candidate, drop staging, remove
  marker, leave release.
- **Rollback between renames** (R3): live absent, stage is the verified
  beginner tree, oldTemp is release. Validate stage as baseline, rename stage
  to live, remove oldTemp, re-validate live beginner, remove marker.
- **Rollback completed renames before cleanup** (R4): live is verified
  beginner, oldTemp is release. Remove oldTemp (never put release back live),
  validate beginner, remove marker.

`recover()` validates against the matching reference (baseline for beginner,
candidate/record for release) and removes the marker only after validation
succeeds. Deployment/rollback `release_test.py` (47 checks) exercises dry run,
isolated apply, full rollback byte-equality and script-map removal,
interrupted-staging recovery, marker/tamper refusal, immutable shared-audio
preservation (same inode/mtime/bytes, rejection of rewritten shared manifest
entry), protected English/root preservation and mutable isolation. Claude's
`mr_interrupt.py` on the kept stack was run for all 10 kill points: **10/10
PASS**. Browser acceptance (`browser_acceptance.py`/`browser_test.js`, 48
checks) verifies real account/lesson/script-map/narration/SW behaviour with
zero unexpected HTTP errors and zero production changes.

## 7. Evidence and retention

Keep the backup directory
`$ROOT/backups/mandarin-release-01-pre-<TS>/` for rollback/audit until the
operator retires it under the standing backup/retention policy. Do not delete
the live database, student data, accepted Pilot-12 preview or candidate
overlay as part of this release. No old artefacts were deleted during
preparation. Record actual deployment/rollback timestamps, disk use and smoke
results in the operator deployment record and OpenViking.
