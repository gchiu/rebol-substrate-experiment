# GL-LANGUAGES-PILOT12 — Final independent re-acceptance

Reviewer: Claude (independent of the implementer, DeepSeek). Date: 2026-12-17 (UTC).
Candidate: `class-enrolment-01` at **7185b9fb6694a690419b631b15c874cb12975daa** (one commit on 25f00fc4),
build `20261216-srs9-pilot-12`. Imported from `~/.cache/agent-tmp/class-enrolment-01-7185b9f.bundle`
(sha256 fba5e783…). At the time of writing it is **not on GitHub**.

Previous review: `GL-LANGUAGES-PILOT12-INDEPENDENT-ACCEPTANCE.md` (4e425eab), with blockers B1 (rollback read
exposure) and B2 (relabelled Pilot-11 tutorial).

## Verdict

| Area | Verdict |
|---|---|
| B1: rollback read exposure (both cases) | **Corrected.** |
| Application (enrolment, supplementary access, authorisation, records) | **ACCEPT.** |
| Forward recovery | **ACCEPT**, with documentation corrections (F2, F4). |
| Interrupted rollback | **Recoverable** by deploying again (F3); the procedure must be written down. |
| Synthetic tutorial fixtures blocked from production | **FAIL** (F1). |
| English tutorial | **Complete.** Checks 12/12 and 20/20 (port). |
| Mandarin tutorial | **Complete, but its gate fails:** the Mandarin edition has no link to its tutorial (F6). |
| Release G13 | **NOT READY.** Blockers F1 and F6. |

No production change was made. The production database was only read.

## Environment

- **Stack:** an isolated stack at `/home/graham/.cache/agent-tmp/p12re.tC49` on the VPS, made with
  `pilot12/p12stack.sh`.
  - Its own Caddy edge on a loopback port, and the backend on loopback.
  - The database is synthetic, restored before every phase from the stack's own pre-deploy backup.
  - It holds no genuine password hashes.
- **Starting point:** Pilot-11 as published, then deployed with DeepSeek's `deploy-class-enrolment-01.sh --apply`.
- **Tutorial fixture:** DeepSeek's synthetic fixture (`rollback_rehearsal.py`) was used only to get past the
  validator for the rollback tests, through `pilot12/mkfixture.py`. It was then replaced by the real packages.
- **Deployed files:** the hashes match the candidate's `SHA256SUMS` (`evidence/reaccept/app-hashes.txt`).

## 1. Targeted acceptance

**API probe:** `p12_probe.py` gives **87 pass, 0 fail**. The earlier version depended on state left over from the
previous run. It now sets the temporary password for synthreal5 itself and passes from a clean database.

**Rollback and recovery probe:** `p12_rollback2.py` gives **48 pass, 0 fail, 2 findings**.

| Requirement | Result |
|---|---|
| Unsafe rollback cannot be forced by any flag combination | All four combinations of the two acknowledgement flags, and an unknown flag, are refused while exposure exists. The guard names both B1 cases (5 rows of active students outside their authorised courses; 9 rows of inactive accounts). Candidate files, triggers, sessions and records are unchanged after each refusal. |
| Existing sessions, fresh sign-ins, reactivation | Covered by the allowed rollback, which only runs after teacher actions authorise every row. All sessions are revoked, and an old session gets 401. A fresh authorised sign-in can read and write. A re-enabled student reads no unauthorised rows. A student created under Pilot-11 gets "no class assigned" (403) and can't write. Three guard triggers (`_ins`, `_upd`, `_del`) block enrolment changes under Pilot-11. |
| Records, passwords, enrolments, progress intact | The digest of students, enrolments and grants is unchanged through every cycle. Password hashes are unchanged. Progress only grows. |
| Inactive and quarantined accounts cannot get new grants | Refused (API probe). |
| Forward recovery without restoring an older database | Works over a refused candidate and over Pilot-11. The guards are dropped and 403s come back. |
| Interrupted switch or transaction | Crash simulated after the file switch, before COMMIT: see **F3**. Interrupted deploy: see **F4**, inspection only. |
| Synthetic fixtures can't satisfy production | **Fails**: see **F1**. |

### Findings

- **F1 (blocker for G13): a synthetic fixture passes `validate_tutorial.py`.**
  - The package from `rollback_rehearsal.py` has 1×1 PNGs and a fake MP4, yet the deploy preflight prints
    "genuine English+Mandarin tutorial packages verified".
  - The validator only checks file counts, img tags, hashes, version strings and check-result text, all of
    which a script can produce.
  - **Fix:** reject packages marked synthetic or fixture, and check real PNG dimensions, MP4 duration and
    video stream, and VTT cue count.
- **F2: misleading rollback hint after forward recovery.**
  - After a forward-recovery deploy, the script records and prints a rollback timestamp whose backup is
    Pilot-12 (20261216T205518Z in the run).
  - Rollback with that timestamp refuses safely; the usable Pilot-11 backup was 20261216T205452Z.
  - **Fix:** record the timestamp only when the backed-up app is Pilot-11, or print the last Pilot-11 one.
- **F3: interrupted rollback leaves Pilot-11 unguarded.**
  - A crash after the app/web rename but before COMMIT leaves Pilot-11 files serving a database without the
    guard triggers, and with sessions not revoked, because the transaction is rolled back.
  - Exposure is limited, because the eligibility check had already passed.
  - Running the rollback again fails ("no pilot-11 backup").
  - **Tested recovery:** run the deploy again (it detects Pilot-11 and upgrades). Document this.
- **F4: no written procedure for an interrupted deploy** (between the app copy and the web rename).
  - **Recovery, from reading the script:** restore `app9457.glon.pre-class-enrolment-TS`, and
    `web.pre-class-enrolment-TS` if `web` is missing, then run the deploy again.
- **F5 (minor): empty brackets in the edition-lock text.** For example "Your class is assigned to Mandarin
  Edition (). Open /courses/mandarin/", visible in tutorial shot `d42-other-edition.png`.
- **F6 (blocker for G13): the Mandarin edition has no TUTORIAL link.**
  - `/courses/mandarin/student/index.html` has no link to `tutorial.html`, so Mandarin students can't find
    their tutorial.
  - Both tutorial checkers fail on this one check: `check_tutorial.py` 11/12 and the `tutorial.js` port 19/20.
  - `validate_tutorial.py` therefore refuses the package, correctly.
  - **Fix:** add a 教程 tab to the Mandarin header, as on `/student/`.

### Production database (read-only)

- **Accounts:** students 5 active, 224 archived, 28 quarantined.
- **Lesson rows:** active 6 (1 student); archived 17,719 (151 students); quarantined 127 (15 students); and 2 rows
  with invalid course ids (`../x`, `bad`).
- **Consequence:** once Pilot-12 is live, rollback to Pilot-11 will **always** be refused, because inactive
  accounts own progress rows. Forward recovery is the only recovery path. That is safe, but it should be stated
  in the deployment record.

## 2. Tutorials

Both were captured from the real Pilot-12 build on the stack, with synthetic demonstration accounts. No
Pilot-11 image is relabelled.

**English:** `integrations/glon-languages-tutorial/site/student/`, asset version `tut-20261217a`.
- 44 shots recaptured, plus 6 new ones (d39–d44): your class, supplementary link, the Mandarin edition opened
  already signed in, the other-edition lock, no class assigned, and a revoked supplementary course.
- `p01-preview-profiles` is the curriculum-preview shot, labelled as preview in the page and in
  TESTED-BUILD.json.
- New "Your class" and "Supplementary course" sections, covering course navigation, separate progress per
  course, offline work in each course, revocation and unassigned states.
- New quick-start line and progress note.
- Video: 98.6 s, 35 frames, 28 English captions.

**Mandarin:** `integrations/glon-languages-tutorial/site-mandarin/courses/mandarin/student/`,
`<html lang="zh-Hans">`, asset version `tut-20261217a-zh`.
- 33 shots, all reviewed by eye. 11 sections:
  - sign-in;
  - class and supplementary course (with revocation and no class);
  - opening a lesson with Mandarin narration and Cantonese-only replay (重听粤语);
  - listening and recall with the answer concealed;
  - settings and the four display modes;
  - words and stroke order;
  - sentence building;
  - review;
  - progress and offline study (云端保存等待中 → 已同步, and restore on a new device);
  - passwords (change, temporary password, offline devices);
  - phone.
- Video: 225.7 s, 32 frames, with spoken Mandarin narration from **zh-CN-XiaoxiaoNeural at -5%**.
  - The audio was made through DeepSeek's `make_mandarin_narration.py synthesize()`: 32 clips, 868 characters,
    24 kHz mono.
  - The 32 Simplified Chinese captions are the narration text.
  - Azure usage after synthesis: 12,338 characters this month.

**Checks** against the served stack:

| | `check_tutorial.py` | `tests/tutorial.js` (Python port) |
|---|---|---|
| English | 12/12 PASS | 20/20 PASS |
| Mandarin | 11/12, FAIL on the header link (F6) | 19/20, FAIL on the header link (F6) |

- **Port:** `tutorial_js_port.py` is a line-for-line port of `tests/tutorial.js` at 7185b9f, including the two
  new required sections, because Node is not installed on WSL or the VPS. That is stated in TESTED-BUILD.json.
  For the Mandarin page, the port was given the Simplified Chinese section list and video bounds of 60–240 s.
- **TESTED-BUILD.json:** generated by `tools/make_tested_build.py` from the check logs, the deployed application
  hashes and the capture time. A failing check is written as FAIL.
- **Deploy validator:** passes the English package and refuses the Mandarin one because of F6, as it should.
- **Installation:** the deploy script installs both packages. It copies `student/tutorial*` explicitly and the
  whole `courses/mandarin` tree (lines 122–128), then runs the validator again on the new tree.

## 3. Release readiness

- **Blockers:** F1 (validator accepts fixtures) and F6 (no Mandarin tutorial link). Both are small
  application or tooling changes for DeepSeek.
- **After the fixes:** I need to re-run both tutorial checkers, regenerate the Mandarin TESTED-BUILD.json and
  re-run the validator. No new capture is needed unless the Mandarin header's appearance changes.
- **Documentation before deploy:** F2, F3, F4 and the "rollback always refused in production" consequence.
- **Deploy and forward recovery:** ready.
- **Tutorial packages:** committed on `acct-r/runtime`, not on DeepSeek's candidate branch. DeepSeek should
  copy them into `docs/design/class-enrolment-01/candidate/web/` and `SHA256SUMS` together with the F6 fix.

**Disk use:**

| Item | Size |
|---|---|
| New VPS test stack `p12re.tC49` | 614 MB, including five restored database runs and the replaced fixtures |
| Old stack `p12acc.53Za` (stopped) | 453 MB |
| Tutorial packages | 9.7 MB (95 files) |

VPS `/` has 12,494 MB free (68% used). Both stacks are candidates for retirement after this review is
published, which needs approval.

## Evidence

All under `tests/independent/glon-languages-acceptance/pilot12/`:
- `evidence/reaccept/`: `p12_probe.log`, `p12_rollback2.log`, `deploy.log`, `repo.commit`, `app-hashes.txt`,
  the four tutorial check logs, and `narration.json`.
- Probes: `p12_rollback2.py` (new), `mkfixture.py` (new), `p12_probe.py` (fixed).

Tutorial tools are under `integrations/glon-languages-tutorial/tools/`: `capture12.py`, `narrate_zh.py`,
`make_video_zh.py`, `make_tested_build.py`, `tutorial_js_port.py`, and updated `capture.py` and
`check_tutorial.py`.

## Addendum (2026-12-17): interrupted deployment and forward recovery (F3 treated as release-blocking)

The operator asked for F3 to be treated as release-blocking, and for interrupted deployment and forward recovery to
be verified independently before production deployment is recommended.

**Test:** `pilot12/p12_interrupt.py`, run on the stack. Result: **135 pass, 0 fail, 3 findings**. Log:
`evidence/reaccept/p12_interrupt.log`.

**Method:**
- The unchanged deploy script is run from a test copy with `kill -9 $$` inserted after one line, so bash dies
  exactly there.
- The two starting states are:
  - **U:** the published Pilot-11 baseline with the original synthetic Pilot-11 database;
  - **F:** Pilot-12 already live (forward recovery).
- For each case:
  1. The interrupted state is recorded.
  2. The service is started in that state, as after an operator restart or a reboot. I check what it serves and
     whether an English-only student can read Mandarin progress.
  3. I try recovery A: run `deploy --apply` again.
  4. If that fails, I try recovery B: restore `app9457.glon.pre-class-enrolment-TS`, rename
     `web.pre-class-enrolment-TS` back to `web` if `web` is missing, then run `deploy --apply` again.
  5. I verify the end state.
- **Limitation:** the deploy ran with DeepSeek's synthetic tutorial fixture, because the real Mandarin package
  is refused until F6 is fixed. The fixture only gets past the validator (that it passes at all is F1); it
  doesn't affect the deploy steps being tested.

| Kill point | State left | Service if restarted | `deploy --apply` again | Result |
|---|---|---|---|---|
| U-K1 after the new tree is copied | live untouched (Pilot-11), stray `web.pilot12-TS` | Pilot-11, as before | works | recovered |
| U-K2 after the database backup and guard drop | Pilot-11 app and web | Pilot-11, as before | works | recovered |
| U-K3 after the app is switched | Pilot-12 app, Pilot-11 web | Pilot-12 app enforces access (Mandarin 403); old pages | **refused** ("forward recovery requires live … web build") | manual B, then deploy: recovered |
| U-K4 after `web` is renamed away | Pilot-12 app, **no web** | 502 for everything | **refused** | manual B, then deploy: recovered |
| U-K5 after the new web is moved in | Pilot-12 complete, LAST-DEPLOY not written | Pilot-12 | works | recovered |
| F-K1, F-K3, F-K5 | Pilot-12 (candidate app unchanged) | Pilot-12 | works | recovered |
| F-K4 after `web` is renamed away | Pilot-12 app, **no web** | 502 | **refused** | manual B (rename web back), then deploy: recovered |

**End state after every recovery:**
- the candidate app and the Pilot-12 web are live, with no rollback guard triggers;
- the service starts and the English tutorial is served;
- the synthetic student signs in, reads English progress and is refused Mandarin;
- each student has at most one active primary enrolment, including where the Pilot-12 app migrated the
  database during an interrupted restart and again after recovery;
- students (including password hashes) and lesson rows are identical to before the interrupted deploy.

**Exposure while interrupted:**
- No interrupted state exposed progress.
- A deploy never puts the Pilot-11 app on a Pilot-12 database. The only way to reach that combination is an
  interrupted rollback, which is F3 proper, verified in `p12_rollback2.py` phase X (recovered by running the
  deploy again).
- In the U cases, the Pilot-11 states answer `?course=` with the student's own English progress, and the
  student has no Mandarin rows, so the check there proves little. In the other states the Pilot-12 app refuses
  the read.

**Findings:**
- **F4 confirmed in practice:** after a crash at K3 or K4, running the deploy again is refused. Recovery needs
  manual step B. At K4 the classroom answers 502 until someone acts.
- **Recommendations for DeepSeek** (either clears F4):
  - Let the deploy detect a half-finished deploy and finish or undo it: app is the candidate, while `web` is
    missing or old and `web.pre-class-enrolment-TS` exists.
  - Or write procedure B into `DEPLOY-ROLLBACK.md` as tested here.
- **F3:**
  - Recommended change: commit the guard triggers and session revocation **before** the file switch in the
    rollback, so that an interruption leaves Pilot-12 files running with guards in place. That fails closed.
  - At minimum, document "if a rollback is interrupted, run `deploy --apply`", which was tested.
- **Leftovers:** interrupted runs leave `web.pilot12-TS` and `.pre-`/`.failed-` copies. They are harmless but
  take disk space.

**Disk:** the stack grew from 614 MB to 1,511 MB over the 18 deploys in these runs. VPS `/` has 11,567 MB free.

**Verdict on F3/F4:** interrupted deployment and forward recovery are **safe**: no exposure and no data loss at
any interruption point. They are **not yet operable without undocumented manual steps**. I recommend production
deployment once DeepSeek has automated or documented recovery B and the interrupted-rollback procedure, and has
fixed F1 and F6. I'll re-run `p12_interrupt.py` and `p12_rollback2.py` on their corrections.

## Superseded by the 6c8ed88 verification
The addendum above tested 7185b9f. For 6c8ed88 (F1–F6), see `GL-LANGUAGES-PILOT12-6C8ED88-VERIFICATION.md`.
F1, F2, F3 and F6 are fixed, and F5 is partly fixed (cosmetic). A new blocker, F7, is the deploy smoke test
failing under `pipefail`.
