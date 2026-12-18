# GL-LANGUAGES-TEACHER-UI-01 — live deployment and verification

**Date:** 2026-12-18 12:02–12:07 UTC (2026-12-19 01:02–01:07 NZDT)
**Deployed by / verified by:** Claude
**Operator approval:** 2026-12-18 ("Approved. Confirm publication, deploy b211937d and perform live verification…")
**Result: DEPLOYED and VERIFIED. No rollback was needed.**

| Item | Value |
|---|---|
| Deployed commit | `teacher-ui-01` at `b211937d8e5db3c67639eedf8c8e7a5e866b8686`. The overlay is identical to the accepted `6a46548e`. |
| Overlay staged from | `git archive b211937d` in DeepSeek's VPS repository (D5) |
| Live app | `9253d0c391be154ded5cac3f3b6cbf3562d323897b62fb611a58cd700e93cca4`, replacing Pilot-12's `5f2f56bb…` |
| `classroom/progress.html` | `832b3494c48382002e685ad79f5faa9ee8ef434f4f585ca52db36592bb3d7a10`, replacing `2e94b7f8…` |
| `classroom/teacher.html` (new) | `5e6e825db5e0ab55c0a3158a8b0574e277b5e1632015a971364486deb3f87167` |
| Student build | `20261216-srs9-pilot-12` (unchanged) |
| Service | `glon-accounts-staging.service` (user unit). Main PID 3873803 → 5584; NRestarts 0 → 0. |
| Restart window | 3.9 s from restart until `/student/` returned 200 |
| Backup | `/home/graham/glon-languages/backups/teacher-ui-01-20261218T120243Z/`, mode 700 |

**New teacher management interface:** https://learn.tungjung.nz/classroom/teacher.html
**Classic dashboard (unchanged URL):** https://learn.tungjung.nz/classroom/progress.html
**Authoritative teacher guide:**
https://github.com/gchiu/rebol-substrate-experiment/blob/design/gpk-2-acct-r/integrations/glon-languages-tutorial/teacher-guide/README.md

## 1. Publication confirmed before deployment

`git ls-remote origin` showed both branches published at the expected commits:

- `design/gpk-2-acct-r` = `3087d6d11950f585b2bfc4783867c09ad1e491fc`
- `teacher-ui-01` = `b211937d8e5db3c67639eedf8c8e7a5e866b8686`

## 2. Procedure

The deployment followed `docs/design/teacher-ui-01/DEPLOYMENT.md` at `b211937d`, run by the script
`teacher-ui-01/tui_deploy_live.sh`. It departed from the document in three marked ways:

- **[L1] Teacher login.** curl got the login through process substitution, read from the private
  environment file. The login was never written to disk, put on a command line or logged.
- **[L2] Overlay source.** The overlay came from `git archive` of the exact commit.
- **[L3] Automatic rollback.** Automatic rollback was limited to the service or `/student/` being down after the
  restart. Any other smoke failure would stop for an operator decision. None occurred.

**Timing.** At 01:02 NZDT the most recent genuine lesson save was 17.4 hours old, so the restart fell in a quiet
period.

**Preflight:**

- The unit's `ExecStart`, main PID, working directory (`/var/tmp/glon-card-accounts-stage`) and listener
  (127.0.0.1:9455) were confirmed.
- All three candidate hashes and the Pilot-12 app hash matched before any change.
- `teacher.html` was absent.
- Disk: 12 GB free.
- Integrity check: `ok`, via Python `sqlite3`, read-only.

**Backup** (`SHA256SUMS` and `STAT` in the backup directory and in `evidence-live/`):

- `app9457.glon.pre` (5f2f56bb…) and `progress.html.pre` (2e94b7f8…);
- `accounts.db`, a consistent copy made with the SQLite backup API (a57869ad…, 27.5 MB), integrity `ok`;
- `teacher-students.before.json` and `teacher-progress.before.json` (D3).

**Install:** atomic `mv` of the three staged files, with ownership and mode copied from the files they replace.

## 3. Smoke checks after the restart: 11/11

| Check | Result |
|---|---|
| Service log since deployment: no halt, site-table, SQLite or bind errors | PASS |
| D3: teacher listings before and after identical (legacy fields and rows), captured before any student save | PASS |
| `teacher.html` and `progress.html` with teacher login: 200 | PASS |
| Paged students list and paged progress: 200 | PASS |
| NUL search, overflowing page, `per_page=501`: 400 | PASS |
| Integrity check `ok`; backup database hash unchanged | PASS |

## 4. Live verification: 41/41 (`tui_live_verify.py`, public HTTPS with a verified certificate)

- **Teacher authentication.**
  - All three teacher paths return 401 without a login, and also with a forged `X-Glon-Teacher` header.
  - They return 200 with the teacher login.
  - The backend contacted directly, without the trusted header, returns 403.
  - A teacher POST from a foreign Origin returns 403.
- **Both course editions.**
  - `/student/` and `/courses/mandarin/student/` both return 200.
  - Both tutorials are byte-identical to the accepted versions: `35917a0e…` (Cantonese), `a8c2b8c5…` (Mandarin).
  - The build is still `20261216-srs9-pilot-12`.
- **New interface data.**
  - With all accounts listed, `matched` equals `total`.
  - The default view lists exactly the 5 active students.
  - Both course editions are listed.
  - The only active class is *English (default)*, which uses the Cantonese course. Mandarin is reached by
    supplementary grant, as it is for two genuine students.
- **Disposable student `tuilive-eacb` (id 286).** It was created in *English (default)* and given a Mandarin
  grant. It then:
  - signed in, and its session showed the grant;
  - saved and read back a lesson in each edition;
  - appeared in the new interface with the correct class and grant, in the new paged progress API and in the
    classic dashboard's API.
- **Clean-up.**
  - The grant was revoked and the account disabled.
  - Its old cookie then reads as signed out, gets 401 on sync and 401/403 on save, and sign-in is refused.
  - The active list was unchanged at 5 throughout.

**First live run: 30 passed, 2 failed, both test errors.** The second run above used the corrected script.

1. The script assumed an active Mandarin *class*, but production has none.
2. After disabling, it expected `/api/session` to fail. That endpoint returns 200 with `"student":null` to
   anyone not signed in, so it never fails. The database showed the session revoked at the moment of disabling
   (`revoked_at` set, 0 open sessions), and the corrected run checks it properly.

That first run created a second disposable account, `tuilive-en-9707` (id 285). It is also quarantined, with no
open sessions and no grants.

## 5. Browser: 14/14 (`tui_live_browser.py`, one Chromium at 1280×800 and 320×640, then closed)

- `teacher.html` loads; the Students section shows the 5 active students; nothing overflows horizontally.
- The Manage panel opens within the viewport. At 320 px it was opened by a real tap.
- `progress.html` loads.
- No console errors and no failed requests on either page at either width.
- Read-only: nothing that changes data was clicked.
- No screenshots were saved, because the live pages show genuine students.

## 6. Genuine students: records preserved (`tui_live_records.py`)

**Method.** Read-only snapshots were taken before the deployment and after all checks. They cover, for each of
the five active students (247, 248, 249, 250, 254):

- the account, password state and events;
- sessions, enrolments and supplementary grants;
- every lesson row.

Secrets are reduced to hash prefixes, and the snapshots stay private on the VPS. Every difference is classified
as one of:

- student activity: new lessons or sign-ins after the deployment start;
- a recorded teacher action: an event or row with a teacher actor;
- **unexplained**: anything else, including lost or regressed progress.

**Result: all five students unchanged.** No student was active during the window, and nothing was unexplained.

Database-wide changes are accounted for by the disposable accounts alone:

| Table | Change |
|---|---|
| students | +2 |
| enrolments | +2 |
| sessions | +2, both revoked |
| supplementary grants | +1, revoked |
| lesson rows | +3 |
| password events | +0 |

Status counts: active 5 → 5, archived 224 → 224, quarantined 30 → 32. Integrity `ok`.

## 7. Retained

The following were not altered or removed:

- the runtime (`/var/tmp/glon-srs9-runtime/glon-o2`) and the SQLite database;
- student pages, tutorials and the service worker;
- all earlier backups in `/var/tmp/glon-card-accounts-stage/backups/`, the Pilot-12 recovery scripts and
  `~/glon-languages/backups/`;
- every genuine student's enrolment and credentials.

**Recovery.** If needed, run the rollback block in `DEPLOYMENT.md` §6 with
`BK=/home/graham/glon-languages/backups/teacher-ui-01-20261218T120243Z`. It restores the app and
`progress.html`, moves `teacher.html` into the backup directory and restarts. It does not roll back data.

**Temporary working directory:** `~/.cache/agent-tmp/tuilive.UkHR` on the VPS (the private record snapshots and
the staged overlay, about 0.2 MB). It is kept until retirement is approved.

## 8. Teacher guide

The single authoritative guide is `integrations/glon-languages-tutorial/teacher-guide/README.md`. It now gives
the live URLs and explains how Mandarin is reached. The second copy, which DeepSeek added at
`docs/design/teacher-ui-01/teacher-guide/` on `teacher-ui-01` (`b211937d`), is marked as a design-time draft.
DeepSeek has been asked through OpenViking to replace it with a link, or retire it, in their next commit. That
branch was not changed here.

## 9. Findings carried forward (not blocking)

- **R1:** an edit request missing its fields gets a plain-text 500 (pre-existing).
- **R2:** the supplementary menu offers the student's own primary course.
- **R3:** case folding is ASCII-only.
- **Capacity:** 14–15 free outer-block elements, so at most 3 more top-level functions.
- **HSTS** and **F5** remain deferred.
