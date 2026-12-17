# Class enrolment candidate — deployment, tutorial, rollback and recovery procedure (prepared, not deployed)

Candidate: `docs/design/class-enrolment-01/candidate` (build `20261216-srs9-pilot-12`, extended by GL-LANGUAGES-CLASS-ENROLMENT-01A with supplementary access and mutable-inode isolation enforcement, GL-LANGUAGES-MANDARIN-03 with `/courses/mandarin/`, and final release corrections F1–F6).
Baseline: independently accepted published Pilot-11 (`20261215-srs9-pilot-11`).
No production/live deployment has been performed for this candidate.

## Genuine versioned tutorial packages (production validation; F1/F6)

The candidate overlay carries both genuine Claude tutorial packages (copied from
`acct-r/runtime` `71e6b6d9`; the final Pilot-12 captures, `tut-20261217a` English
and `tut-20261217a-zh` Simplified-Chinese Mandarin, with real screenshots, real
MP4 walkthroughs and VTT captions):

```text
candidate/web/student/tutorial.html
candidate/web/student/tutorial/TESTED-BUILD.json
candidate/web/student/tutorial/tutorial.css
candidate/web/student/tutorial/img/*.png                 # real screenshots
candidate/web/student/tutorial/video/walkthrough.mp4     # real video stream
candidate/web/student/tutorial/video/walkthrough-poster.png
candidate/web/student/tutorial/video/walkthrough.vtt     # captions

candidate/web/courses/mandarin/student/tutorial.html
candidate/web/courses/mandarin/student/tutorial/TESTED-BUILD.json
candidate/web/courses/mandarin/student/tutorial/tutorial.css
candidate/web/courses/mandarin/student/tutorial/img/*.png
candidate/web/courses/mandarin/student/tutorial/video/walkthrough.mp4
candidate/web/courses/mandarin/student/tutorial/video/walkthrough-poster.png
candidate/web/courses/mandarin/student/tutorial/video/walkthrough.vtt
```

The Mandarin edition header in
`candidate/web/courses/mandarin/student/index.html` has a visible working
Simplified-Chinese `教程` link to `tutorial.html`.

`deploy/validate_tutorial.py` in production mode (the default used by
`deploy-class-enrolment-01.sh`) requires:

- exact classroom build id (`20261216-srs9-pilot-12`), a new `asset_version`
  (not `tut-20261216a`), no Pilot-11 build/asset strings;
- every asset SHA-256 in `TESTED-BUILD.json` relative to `student/`; required
  HTML/CSS/video/poster/captions and >=30 referenced screenshots; >=20 distinct
  screenshot hashes;
- real PNG dimensions/file sizes (rejects 1x1 synthetic PNGs);
- real MP4 boxes (`ftyp`/`moov`/`mdat`), duration 60–120 s English or 60–240 s
  Mandarin, recognised video codec/samples, and a real Mandarin narration audio
  stream (codec/samples); rejects fake/short MP4 fixtures;
- real WEBVTT captions: >=20 ordered, non-overlapping cues with non-empty text,
  covering the video duration; Mandarin captions contain Chinese text;
- required English sections (password terms plus `Your class` and
  `Supplementary course`) and Simplified-Chinese Mandarin `lang="zh-Hans"`,
  language `zh-Hans`, Chinese class/supplementary/password content and accepted
  narration metadata `voice: zh-CN-XiaoxiaoNeural`, `rate: -5%`, `lang: zh`;
- `checks`: passing full `tests/tutorial.js` (>=20) and
  `tools/check_tutorial.py` (>=12) results with no FAIL, plus `frame_review`;
- `browser_evidence`: JSON object with `result: PASS`, `browser`, `url` ending
  at the matching tutorial path, `build` equal to the classroom build,
  `captured_at`, `checks_passed == checks_total >= 20`, `log_path` (under
  `tutorial/`, included in `assets` with `log_sha256`) and a hashed browser log
  containing PASS and the check count;
- rejection of synthetic/rehearsal fixture markers and fixture asset names.

**Rehearsal fixtures are separate**: `--rehearsal-fixture` accepts only packages
explicitly marked `"rehearsal_fixture": true` with `REHEARSAL FIXTURE ONLY -
NOT PRODUCTION EVIDENCE` checks, performing structural/hash checks without
media/browser evidence. The production deployment path never passes that flag
and rejects synthetic fixtures before any change. Deployment mechanics
rehearsal sets `DEPLOY_REHEARSAL_FIXTURES=1` only with an empty `DEPLOY_UNIT` and
non-live root; production deploy must not set it.

**Claude refresh pending after F6/F5 header/message changes**: the genuine
packages need affected screenshots (Mandarin header pages and English
`d41-mandarin-edition.png`/`d44-supplementary-revoked.png` as applicable),
`classroom_player.application_sha256` hashes (`student/cloud.js`,
`courses/mandarin/student/cloud.js`, `courses/mandarin/student/index.html`),
fresh passing Mandarin check results and the new hashed `browser_evidence` logs
for both packages, then regenerated `TESTED-BUILD.json` and candidate
`SHA256SUMS`. Do not fabricate or relabel verification evidence. Until that
refresh, production preflight correctly refuses the candidate.

## Integrated Mandarin edition (`/courses/mandarin/`)

The candidate shell contains the mutable Simplified-Chinese account/client and
four accepted lessons (`deploy-meta.json`), but not duplicated shared audio,
fonts, characters, libs, WASM or 173 narration MP3s. Build copies the shell into
`NEWWEB`, runs mutable-inode isolation `ensure`, installs shared assets + 173
narration copies with `build_mandarin_edition.py --install-assets-only`, runs
isolation `check`, and smoke-tests `/courses/mandarin/` lessons/audio and both
tutorials. Rollback restores Pilot-11 web (removing `/courses/mandarin/`).

## Preflight (no changes)

```sh
bash docs/design/class-enrolment-01/deploy/deploy-class-enrolment-01.sh \
  docs/design/class-enrolment-01/deploy/LIVE-SRC-TREE
```

Preflight refuses if an incomplete deploy/rollback marker exists. It verifies
candidate inputs, tutorial packages (production validator by default), build
string, Mandarin metadata and 173 narration source clips, candidate
`SHA256SUMS`, live baseline (published Pilot-11 upgrade OR known Pilot-12
candidate forward-recovery), free space; then prints plan and exits without
changes unless `--apply`.

## Fail-closed deploy / forward recovery (F2/F4)

Deploy (`--apply`) ordering:

1. Build `NEWWEB` beside live with immutable hardlinks and independent mutable
   copies; verify isolation and installed tutorials; live still untouched.
2. Back up the existing app to `app9457.glon.pre-class-enrolment-TS`, then write
   atomic `DEPLOY-INCOMPLETE.json` (mode, TS, new build/app hash, previous
   app/version hashes, backup/new-web paths, `allow_complete_forward: false`).
3. Stop service; back up DB with SQLite backup API + integrity check.
4. Atomically replace app with candidate app (candidate enforces auth even
   before web swap). If interrupted here, no unguarded Pilot-11 is introduced.
5. Swap web by rename: live `web` → `web.pre-class-enrolment-TS`, then `NEWWEB`
   → `web`. A gap has no live web tree (fail closed).
6. Start and smoke-test version, password endpoint, class API, Mandarin edition
   and served tutorials. Smoke checks capture each complete response with
   `curl -w '\n%{http_code}'`, verify the expected HTTP status (200, or 401 for
   the unauthenticated password endpoint), then match the body with shell
   `case` — no `curl | grep -q` pipeline under `pipefail` (which caused curl
   SIGPIPE on the 241 KB manifest in F7). Smoke failure stops the service and
   leaves the marker for recovery. After smoke passes, marker is atomically
   updated `allow_complete_forward: true`.
7. Drop rollback guards last (after new app/web installed/smoke-verified).
8. Write `LAST-DEPLOY-class-enrolment`, `LAST-DEPLOY-MODE`; only a
   `pilot-11-upgrade` writes `LAST-PILOT11-ROLLBACK-TIMESTAMP`. Remove marker.
9. Output: `pilot-11-upgrade` prints the matching Pilot-11 rollback timestamp;
   `forward-recovery` explicitly prints **no new Pilot-11 rollback point
   created** and preserves the previous Pilot-11 backup timestamp, never
   recommending the candidate backup as a Pilot-11 rollback (F2).

Production recovery strategy: production has historical progress for 224
archived and 28 quarantined accounts, so Pilot-11 rollback is always refused by
the B1 eligibility guard; **forward recovery** (`deploy-class-enrolment-01.sh
SRC --apply` over the existing candidate, preserving the DB) is the production
recovery path. No student/account/credential/enrolment/progress records are
changed by deploy or recovery.

## Rollback (B1 guard; F3 fail-closed)

`rollback-class-enrolment-01.sh TS [--allow-active-nonenglish] [--allow-supplementary]`
validates that `TS` names a real published Pilot-11 app/web backup BEFORE
stopping the candidate (a forward-recovery backup is refused as not a Pilot-11
rollback point). It then performs read-only B1 eligibility preflight while the
candidate runs; refusal leaves candidate files/DB/sessions/service untouched.

B1 unconditional refusal: any preserved `student_lessons` row belonging to an
inactive/quarantined/missing account, or to an active student outside every
active authorised course (active primary in active class/active edition, or
active supplementary with active edition), blocks rollback with no flag
override. Student status is never changed; records, passwords, enrolments,
supplementary history and progress are preserved. Flags are acknowledgements
only for otherwise-safe fully authorised configurations.

After stopping the service, `rollback_guard.py apply`:

1. Writes atomic `ROLLBACK-INCOMPLETE.json`.
2. Opens SQLite with `PRAGMA locking_mode=EXCLUSIVE`, `BEGIN EXCLUSIVE`; repeats
   eligibility check under lock. Refusal rolls back and removes the marker
   (shell restarts the candidate).
3. Revokes all active sessions and installs INSERT/UPDATE/DELETE
   `student_lessons` guards, then **COMMITs while retaining the exclusive SQLite
   lock**. Guards/session revocation are durable BEFORE any Pilot-11 file
   appears.
4. Atomically replaces app with Pilot-11 app (preserving failed candidate app),
   then renames web to failed and Pilot-11 web into place, still holding the
   SQLite lock. Interruption before COMMIT leaves candidate files untouched;
   interruption after COMMIT leaves Pilot-11 guarded and sessions revoked — it
   can never serve unguarded Pilot-11 (F3). Marker remains for recovery.
5. On success removes marker; shell starts Pilot-11 and smoke-checks endpoints.

## Explicit interrupted-operation recovery (F4)

`recover-class-enrolment-01.sh` (dry-run plan) /
`recover-class-enrolment-01.sh --apply` reads `DEPLOY-INCOMPLETE.json` or
`ROLLBACK-INCOMPLETE.json`:

- Interrupted deploy before allowed completion: restores previous app and web
  from pre-deploy backups (keeping any rollback guards intact), moves partial/new
  trees aside, removes marker, leaves service stopped; rerun the deploy.
  Interrupted deploy after smoke (`allow_complete_forward: true`): finishes
  forward deployment (drops guards, writes markers, removes marker).
- Interrupted rollback before COMMIT: no Pilot-11 file was switched; verifies
  candidate files, removes marker; retry rollback or forward deploy.
  Interrupted rollback after COMMIT: completes guarded Pilot-11 switch,
  re-asserts session revocation and all 3 guards atomically, removes marker.

Recovery leaves the service stopped (fail closed). Rehearsal
`tests/class-enrolment-01/rollback_rehearsal.py` interrupts deploy at
marker/db-backup/app-swap/web-old-move/web-swap/after-smoke/before- and
after-guard-drop points and rollback at before-commit/after-commit/app-swap/
web-old-move/web-swap points, verifying fail-closed state, recovery, rerun,
forward recovery after rollback recovery, preserved accounts/credentials/
enrolments/progress, and rehearsal-only fixture rejection by production
validation.
