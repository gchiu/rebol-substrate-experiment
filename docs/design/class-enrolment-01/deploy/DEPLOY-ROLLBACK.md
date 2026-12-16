# Class enrolment candidate — deployment, tutorial and rollback procedure (prepared, not deployed)

Candidate: `docs/design/class-enrolment-01/candidate` (build `20261216-srs9-pilot-12`, extended by GL-LANGUAGES-CLASS-ENROLMENT-01A with supplementary access and mutable-inode isolation enforcement, and by GL-LANGUAGES-MANDARIN-03 with the integrated `/courses/mandarin/` Mandarin edition shell).
Baseline: independently accepted published Pilot-11 (`20261215-srs9-pilot-11`).
No production/live deployment has been performed for this candidate.

## Genuine versioned tutorial packages (required before deploy)

The deploy script **requires** genuine Pilot-12 tutorial packages in the candidate overlay and verifies them with `deploy/validate_tutorial.py`; it never `sed`-relabels the Pilot-11 tutorial. The final Pilot-12 tutorial content is produced/verified separately (Claude) and installed into these exact paths before a classroom deploy:

```text
candidate/web/student/tutorial.html
candidate/web/student/tutorial/TESTED-BUILD.json
candidate/web/student/tutorial/tutorial.css
candidate/web/student/tutorial/img/*.png                 # >= 30 screenshots
candidate/web/student/tutorial/video/walkthrough.mp4
candidate/web/student/tutorial/video/walkthrough-poster.png
candidate/web/student/tutorial/video/walkthrough.vtt     # captions

candidate/web/courses/mandarin/student/tutorial.html     # separate Simplified-Chinese Mandarin tutorial
candidate/web/courses/mandarin/student/tutorial/TESTED-BUILD.json
candidate/web/courses/mandarin/student/tutorial/tutorial.css
candidate/web/courses/mandarin/student/tutorial/img/*.png
candidate/web/courses/mandarin/student/tutorial/video/walkthrough.mp4
candidate/web/courses/mandarin/student/tutorial/video/walkthrough-poster.png
candidate/web/courses/mandarin/student/tutorial/video/walkthrough.vtt
```

Validation requirements (enforced by `validate_tutorial.py`):

- Both `tutorial.html` files name the exact classroom build `20261216-srs9-pilot-12` and contain neither `20261215-srs9-pilot-11` nor the old tutorial asset version `tut-20261216a`.
- English required sections include the password section (`Your password`, `Changing your password`, `If you forget your password`, `Change temporary password`, `Password change required before studying`, `Devices that are offline`) plus `Your class` and `Supplementary course`, as well as the existing guide sections in `tests/tutorial.js`.
- Mandarin tutorial is Simplified Chinese (`<html lang="zh-Hans">`, metadata `"language": "zh-Hans"`) and contains the class, supplementary and password sections (`班级`, `补充`, `密码`).
- Mandarin metadata declares the operator-approved Mandarin narration voice: `"narration": {"voice": "zh-CN-XiaoxiaoNeural", "rate": "-5%", "lang": "zh"}`.
- Each `TESTED-BUILD.json` has a new `asset_version` (not `tut-20261216a`), `"classroom_player": {"build": "20261216-srs9-pilot-12"}`, a title not naming Pilot-11, and `checks` recording passing `tests/tutorial.js` and `tools/check_tutorial.py` results.
- Each `TESTED-BUILD.json` `assets` map uses paths relative to the student directory (`tutorial.html`, `tutorial/img/...`, `tutorial/video/...`, `tutorial/tutorial.css`) with matching SHA-256 for every listed file; required video/poster/captions/CSS/HTML and at least 30 screenshot PNGs are present and referenced by the HTML.
- Deploy copies both packages into the new web tree (`web/student/...` and `web/courses/mandarin/student/...`) without mutating the live tree until the swap, then validates the installed copies again and smoke-tests both served tutorials.

## Integrated Mandarin edition (`/courses/mandarin/`)

The candidate overlay contains the mutable Simplified-Chinese Mandarin edition shell under `web/courses/mandarin/` (student/account/cloud/lesson scripts, four existing lesson bundles, curriculum/lexicon/narration sidecars, audio manifest and deploy metadata) but does **not** duplicate shared audio, fonts, characters, libs, WASM or the 173 Mandarin narration MP3s. Preflight verifies the shell metadata (four accepted lessons, course id/path, narration voice/rate/format), candidate `SHA256SUMS`, the builder tool and the 173 source narration clips.

During build the script copies the shell into `NEWWEB`, runs mutable-inode isolation `ensure`, then runs:

```sh
python3 integrations/glon-languages-card-lessons/tools/build_mandarin_edition.py \
  --web-root NEWWEB --install-assets-only
```

That installs the 80 shared Cantonese audio files and WASM/libs/fonts/characters as immutable hard links from `NEWWEB` and copies the 173 accepted narration MP3s from the repository source. The post-build isolation `check` covers the edition too. The smoke test verifies `/courses/mandarin/student/curriculum.json` and `/courses/mandarin/audio/manifest.json` after restart (in addition to the build string, password endpoint, class API and tutorial checks). Rollback restores the Pilot-11 web tree (removing `/courses/mandarin/`).

## Preflight (no changes)

```sh
bash docs/design/class-enrolment-01/deploy/deploy-class-enrolment-01.sh \
  docs/design/class-enrolment-01/deploy/LIVE-SRC-TREE
```

`LIVE-SRC-TREE` is built from Git and must contain the full candidate overlay plus the genuine English and Mandarin tutorial packages. Preflight verifies:

- live files are the exact published Pilot-11 baseline (or a known deployed Pilot-12 candidate for forward recovery);
- candidate `SHA256SUMS`, build string, Mandarin metadata and source narration;
- both tutorial packages pass `validate_tutorial.py`;
- `/var/tmp` free space.

The script shares only immutable assets and runs `scripts/glon_mutable_isolation.py ensure` on the new web tree before any mutable edit, `check` after edits, and verifies the installed app has an independent inode (see `docs/design/GL-LANGUAGES-PREVIEW-ISOLATION-RULE.md`). It then prints the plan and exits without touching anything unless `--apply` is given.

## Deploy / forward recovery

Deploy backs up the live DB with SQLite's backup API and integrity check, backs up the live app, verifies the live app/web baseline hashes did not drift while building, drops any `rollback_must_change_guard` / `rollback_course_enrolment_guard_*` (including `_del`) triggers from an earlier rollback, swaps app and web by rename, starts the service and checks the build, password endpoint, class API, Mandarin edition and genuine served tutorial packages.

**Forward recovery over an existing candidate**: the same deploy script accepts a live known Pilot-12 candidate (`forward-recovery` mode) as well as Pilot-11. After a refused unsafe rollback, keep the corrected candidate running or re-run the deploy with the corrected candidate source to replace app/web while preserving the database. No student status is changed.

## Rollback (preserves data, refuses read/write exposure unconditionally)

`rollback-class-enrolment-01.sh TS [--allow-active-nonenglish] [--allow-supplementary]` restores Pilot-11 app/web by rename and keeps the failed tree as `web.failed-class-enrolment-TS` and failed app as `app9457.glon.failed-class-enrolment-TS`. The DB is not restored; student records, passwords, sessions history, primary/supplementary enrolments, progress and SRS rows remain. **Student account status is never temporarily changed.**

Because Pilot-11 has no class/course-access enforcement (including read-side `/api/sync?course=`), rollback **unconditionally refuses, with no override flag**, when any preserved `student_lessons` row:

- belongs to an inactive/quarantined or missing student account (a later teacher reactivation would expose it); or
- belongs to an active student and is outside every active authorised course: active primary enrolment in an active class with an active course edition, or active supplementary grant with an active course edition.

This explicitly covers ended primary enrolments, transferred-back / previous-primary-course history, revoked supplementary progress, archived classes and unassigned students. This reproduces and blocks the two independent B1 exposure cases (`/api/sync?course=` could serve ended-enrolment or transferred-back history). No allow flag can override exposure.

The acknowledgement flags apply **only** to otherwise-safe preserved configurations (all progress authorised) and never override exposure:

- `--allow-active-nonenglish`: active primary enrolment uses a non-default course;
- `--allow-supplementary`: `supplementary_course_access` rows (active or historical) or authorised supplementary-course progress exist.

Atomicity: a read-only preflight refuses while the candidate is still running and untouched. After stopping the service, `rollback_guard.py apply` acquires SQLite `BEGIN EXCLUSIVE`, repeats the eligibility check on the live DB, then revokes **all active sessions**, installs `student_lessons` BEFORE INSERT/UPDATE/DELETE triggers that admit writes only for an active student with an active primary or active supplementary course authorisation, and switches app/web by rename while the exclusive lock is held; only then commits. If the locked re-check or file switch fails, files/DB are left unchanged (and the service is restarted) and refusal leaves the candidate intact. If a lock-time refusal occurs the candidate files remain untouched.

Re-deploying the corrected Pilot-12 candidate (forward recovery) drops the guards and restores HTTP 403 read/write enforcement.

The rehearsal covers:

- the two Claude B1 exposure cases plus revoked supplementary progress, inactive/quarantined progress, archived-class/unassigned history and teacher reactivation;
- every flag combination refused without changing candidate files/triggers/DB/sessions;
- locked eligibility change detected under `BEGIN EXCLUSIVE` and refused atomically;
- safe allowed rollback with only authorised configurations, all active sessions revoked, old sessions invalid, fresh logins working, write guards blocking unassigned/revoked-course writes and DELETE, all records/passwords/enrolments/progress preserved, and inactive status unchanged;
- forward recovery over existing candidate after refused rollback and forward re-deploy over rolled-back Pilot-11 (guards dropped, 403 restored, progress preserved).
