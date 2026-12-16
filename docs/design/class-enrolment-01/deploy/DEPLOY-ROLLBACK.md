# Class enrolment candidate — deployment and rollback procedure (prepared, not deployed)

Candidate: `docs/design/class-enrolment-01/candidate` (build `20261216-srs9-pilot-12`, extended by GL-LANGUAGES-CLASS-ENROLMENT-01A with supplementary access and mutable-inode isolation enforcement).
Baseline: independently accepted published Pilot-11 (`20261215-srs9-pilot-11`).
No production/live deployment has been performed for this candidate.

## Preflight (no changes)

```sh
bash docs/design/class-enrolment-01/deploy/deploy-class-enrolment-01.sh \
  docs/design/class-enrolment-01/deploy/LIVE-SRC-TREE
```

The script verifies the exact published Pilot-11 live hashes for app9457.glon,
cloud.js, progress.html, student index/style, version.js, sw.js and app.js,
candidate SHA256SUMS and build string, and `/var/tmp` free space. It shares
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
- while any `supplementary_course_access` row (active or historical) or any
  progress row outside active primary/supplementary authorisation exists unless
  `--allow-supplementary` is passed explicitly (otherwise Pilot-11 could read
  revoked/previous-course progress via an explicit course query).
Rollback installs `student_lessons` INSERT/UPDATE triggers admitting a matching
active primary OR active supplementary grant, so Pilot-11 cannot silently save
progress for unassigned students/courses; forced rollback revokes affected
sessions (non-default primary and, with `--allow-supplementary`, supplementary
students). Re-deploying drops the guards and restores HTTP 403 read/write
enforcement.
