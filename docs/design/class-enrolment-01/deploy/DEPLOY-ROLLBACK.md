# Class enrolment candidate — deployment and rollback procedure (prepared, not deployed)

Candidate: `docs/design/class-enrolment-01/candidate` (build `20261216-srs9-pilot-12`, extended by GL-LANGUAGES-CLASS-ENROLMENT-01A with supplementary access and mutable-inode isolation enforcement, and by GL-LANGUAGES-MANDARIN-03 with the integrated `/courses/mandarin/` Mandarin edition shell).
Baseline: independently accepted published Pilot-11 (`20261215-srs9-pilot-11`).
No production/live deployment has been performed for this candidate.

## Integrated Mandarin edition (`/courses/mandarin/`)

The candidate overlay contains the mutable Simplified-Chinese Mandarin edition
shell under `web/courses/mandarin/` (student/account/cloud/lesson scripts,
four existing lesson bundles, curriculum/lexicon/narration sidecars, audio
manifest and deploy metadata) but does **not** duplicate shared audio, fonts,
characters, libs, WASM or the 173 Mandarin narration MP3s. Preflight verifies
the shell metadata (four accepted lessons, course id/path, narration
voice/rate/format), candidate `SHA256SUMS`, the builder tool and the 173 source
narration clips.

During build the script copies the shell into `NEWWEB`, runs mutable-inode
isolation `ensure`, then runs:

```sh
python3 integrations/glon-languages-card-lessons/tools/build_mandarin_edition.py \
  --web-root NEWWEB --install-assets-only
```

That installs the 80 shared Cantonese audio files and WASM/libs/fonts/characters
as immutable hard links from `NEWWEB` and copies the 173 accepted narration
MP3s from the repository source. The post-build isolation `check` covers the
edition too. The smoke test verifies `/courses/mandarin/student/curriculum.json`
and `/courses/mandarin/audio/manifest.json` after restart (in addition to the
build string, password endpoint and class API checks). Rollback restores the
Pilot-11 web tree (removing `/courses/mandarin/`) and keeps the supplementary
read-side refusal/write guards described below.

## Preflight (no changes)

```sh
bash docs/design/class-enrolment-01/deploy/deploy-class-enrolment-01.sh \
  docs/design/class-enrolment-01/deploy/LIVE-SRC-TREE
```

The script verifies the exact published Pilot-11 live hashes for app9457.glon,
cloud.js, progress.html, student index/style, version.js, sw.js, app.js and the
published password `tutorial.html` (including the `Your password` section),
candidate SHA256SUMS and build string, Mandarin edition metadata/narration
sources, and `/var/tmp` free space. It shares
only immutable assets and runs `scripts/glon_mutable_isolation.py ensure` on
the new web tree before any mutable edit, `check` after edits, and verifies the
installed app has an independent inode (see
`docs/design/GL-LANGUAGES-PREVIEW-ISOLATION-RULE.md`). It then
prints the plan and exits without touching anything unless `--apply` is given.

## Draft DB policy

Deploy backs up the live DB with SQLite's backup API and integrity check,
verifies the app/web baseline hashes did not drift while building, drops any
`rollback_must_change_guard` / `rollback_course_enrolment_guard_*` triggers from
an earlier rollback, swaps app and web by rename, starts the service and checks
the build, password endpoint and class API.

## Rollback (preserves data, keeps course restrictions)

`rollback-class-enrolment-01.sh TS` restores Pilot-11 app/web by rename and
keeps the failed tree as `web.failed-class-enrolment-TS`. The DB is not
restored; students, sessions, password state, progress and SRS rows remain.

Because Pilot-11 has no class/course-access enforcement (including read-side
`/api/sync?course=` restriction), rollback **refuses**:
- while any active primary class enrolment uses a non-default course unless
  `--allow-active-nonenglish` is passed;
- **always** while any progress row remains for a course whose supplementary
  grant was revoked (and is not re-authorised by an active
  primary/supplementary grant), even if `--allow-active-nonenglish` and
  `--allow-supplementary` are both passed: Pilot-11's unchecked
  `/api/sync?course=` would let that revoked student regain read access.
  Resolve/archive that revoked progress with the operator first;
- while any `supplementary_course_access` row (active or historical,
  including revoked grants) or any other progress row outside active
  primary/supplementary authorisation exists unless `--allow-supplementary`
  is passed explicitly; in this case the rehearsal confirms both allow flags
  cannot override revoked/off-primary read exposure.

The rehearsal covers the integrated `/courses/mandarin/` edition: revoke
denies read/write 403, normal rollback and both allow flags refuse while
revoked progress remains, regrant then explicit forced rollback removes the
static edition path and installs write guards, and re-deploy removes guards
and restores 403 enforcement.
Rollback installs `student_lessons` INSERT/UPDATE triggers admitting a matching
active primary OR active supplementary grant, so Pilot-11 cannot silently save
progress for unassigned students/courses; forced rollback revokes affected
sessions (non-default primary and, with `--allow-supplementary`, supplementary
students). Re-deploying drops the guards and restores HTTP 403 read/write
enforcement.
