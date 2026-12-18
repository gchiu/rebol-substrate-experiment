# GL-LANGUAGES-TEACHER-UI-01 — Targeted re-acceptance of the corrections

**Verdict: ACCEPT `6a46548e` for deployment.**

- All the targeted corrections (N1–N5) are verified, and N6's site headroom improved as claimed.
- Existing API behaviour is unchanged, and student-facing files and tutorials are untouched.
- The deployment and rollback procedure works when rehearsed. Before the operator runs it, two
  procedure fixes are required (D1, D2) and two are recommended (D3, D4). They are listed in §5,
  together with the production values to fill in.

| | |
|---|---|
| Candidate | DeepSeek `teacher-ui-01` at `6a46548ed8f29c7ea20b7c7e99e370464b6a4d98` (one commit on the accepted `9869d40a`) |
| Source | VPS `~/repos/glon-acct-r`, bundled as `teacher-ui-01 ^9869d40a` (sha256 `89853ab0…`), fetched as `deepseek/teacher-ui-01` |
| Overlay | app `9253d0c3…`, `teacher.html` `5e6e825d…`, `progress.html` `832b3494…` (unchanged); all three match the handover |
| Baseline | Pilot-12 `b27f422`: live app `5f2f56bb…`, live classic dashboard `2e94b7f8…` |
| Environment | the existing isolated stack `~/.cache/agent-tmp/tuiacc.sYam`, reused with synthetic SQLite only; it grew from 457 to 469 MB and is now stopped |
| Prior acceptance | `9869d40a` accepted 2026-12-18 (report `GL-LANGUAGES-TEACHER-UI-01-INDEPENDENT-ACCEPTANCE.md`, commit `9d386c79`) |

Production was not touched: it was only read, to check the deployment baselines and the live tutorial
hashes. Nothing was deployed, merged or deleted.

## 1. Code review (`9869d40a..6a46548e`)

**App changes.** The app changes are confined to the two listing handlers.

- **Bound parameters.** `q`, `course_id`, the status filter and `class_id` are bound parameters `?1`–`?4`
  through the existing `app/db-bind`, in both the count and row queries, and `?1`–`?3` in progress.
  - Example: `(?3='' OR s.username LIKE ?3 ESCAPE '!' OR …) AND (?4='' OR c.course_id=?4)`.
  - Apostrophes are no longer doubled. `!`, `%` and `_` are still escaped for LIKE.
  - Still concatenated: only whitelisted ORDER BY keys and the validated integer LIMIT and OFFSET.
- **NUL.** `app/find-byte q 0 0` (−1 when absent) rejects NUL before any pattern is built.
- **Paging.** `page` and `per_page` strings longer than 15 characters are refused before `parse-int`. At
  most 15 digits, `(page−1)×per_page` stays below 2⁶³.
- **Error text.** `"valid class_id required"` is restored for invalid `class_id`.

**Page changes.** `teacher.html` changes CSS only for wrapping: `overflow-wrap:anywhere`, the drawer at
`min(480px,100vw)`, and the header wraps.

**Size.** `func` literals: 527 → 524 by my count, 560 → 557 by DeepSeek's.

**Other files.** Outside `docs/design/teacher-ui-01/` and `tests/teacher-ui-01/`, the commit changes only
`GLON-ARCHITECTURE-MEMORY.md`, `MEMORY.md` and `docs/design/GL-LANGUAGES-TEACHER-UI-01.md`.

## 2. Results

| Check | Result |
|---|---|
| Unchanged COMPAT, FUNC and SEC suites (`tui_accept.py`, candidate = `6a46548e`) | **424 / 0**. Legacy responses are identical to Pilot-12; the earlier NUL failures and integer-wrap finding are gone. |
| Focused probe `tui_corr.py` (new) | **42 / 0** (C1–C5 below) |
| 320 px phone check `tui_narrow.py` (new) | **27 / 0** |
| Deployment rehearsal `tui_rehearse.sh` (new) | **35 / 1**. The one failure is procedure defect D1. |
| Function sites and outer-block room `tui_sites.py` | sites: 3 → **6** free; outer block unchanged (§3) |
| Student files and tutorials | unchanged (§4) |

**Focused probe `tui_corr.py`:**

- **C1 — NUL.** A NUL anywhere in `q` (`\0`, `a\0b`, `\0x`, `x\0`) returns exactly **400** with a JSON error,
  on both students and progress.
- **C2 — error text.** Invalid `class_id` (`abc`, `0`) gives `400 {"error":"valid class_id required"}` on
  both endpoints. Other 400s keep the JSON error shape.
- **C3 — literal search.** Results equal a model built from the database:
  - `O'Brien` 3, `'` 5, `100%` 2, `%` 4, `50%_off` 2, `_` 12, `under_score` 2, `bang!mark` 2, `!` 4;
  - `back\slash` 2, `\` 2, `say "hi"` 3, `陳` 17, `Zoë`/`zoë` 17, `ZOË` 0;
  - progress search gives the same results for active students.
- **C4 — paging boundary.**
  - `page=999999999999999` (15 digits) returns 200 with 0 rows.
  - `page=000000000000002` returns page 2 with 25 rows.
  - 16-character values (`1000000000000000`, `0000000000000002`) return 400.
  - `per_page`: 15 characters returns 200, 16 returns 400.
  - Through SEC: the earlier wrap-around values `18446744073709551617`, `99999999999999999999999` and
    `18446744073709551716` all return 400.
- **C5 — concurrency.** 48 concurrent teacher list requests over six different queries all returned
  exactly their sequential answers. This was untested before: the handlers keep request state in globals
  across SQLite callbacks.

**320 px phone check `tui_narrow.py`.** Four 96-byte names were tested: 96 unbroken ASCII characters,
32 CJK, 20 CJK + 36 Latin (DeepSeek's case) and 24 emoji.

- Page 1 has no horizontal overflow (0 px), with all four names present.
- Each row fits: right edge 292 of 320.
- Opened by a real tap, the drawer spans 0–320 and Close sits at 16–70; it is the topmost element and is
  tappable.
- The title wraps.
- After scrolling the drawer, the bottom-most action, **Grant access**, is on-screen and hit-testable.
- A tap on Close closes the drawer.
- No console or page errors; the test names were restored afterwards.

## 3. Function sites (N6) — confirmed, with a second limit

Probes are inserted inside the app's single top-level block, and each build is measured two ways:

| Free capacity | Pilot-12 `b27f422` | `9869d40a` | **`6a46548e`** | Runtime error at the limit |
|---|---|---|---|---|
| Function sites (`func` literals in one nested block) | 3 | 3 | **6** | `site_table_full` (640) |
| Elements in the app's outer block (plain assignments, 2 each) | 14–15 | 14–15 | 14–15 | `parse error: too_large` (a block holds at most 511 elements) |

- **Sites.** The correction does free three sites, as claimed.
- **Outer block.** The app's outer block was already almost full and is unchanged. A top-level
  `name: func [...] [...]` costs four elements, so **only three more top-level definitions fit**, whatever
  the site count. Adding four fails at load with `too_large`.
- **Planning.** Both limits need planning before the next feature: new helpers belong in a nested block
  or context. This is non-blocking; the DEPLOYMENT.md start check catches either failure.
- **Correction to my earlier report.** The site method in the earlier run measured sites correctly only
  because the site table filled first. For `6a46548e` the outer block fills first, so the original method
  reports `too_large` at +4.

## 4. Student-facing files and tutorials

- **The commit.** `b27f422..6a46548e` changes no student page, tutorial, service worker, manifest,
  `version.js` or schema file. The overlay is two classroom pages and the app.
- **Live tutorials.** These live files are byte-identical to the accepted copies in Git:
  `/student/tutorial.html` (`35917a0e…`), `/student/tutorial/tutorial.css` (`ddbcd88f…`) and
  `/courses/mandarin/student/tutorial.html` (`a8c2b8c5…`).
- **Deployment scope.** The rehearsed deployment copies only the three overlay files.

## 5. Deployment procedure (`docs/design/teacher-ui-01/DEPLOYMENT.md`)

**Rehearsal.** The procedure's own commands were run on the stack, set up as a Pilot-12 stand-in: app
`5f2f56bb`, classic dashboard `2e94b7f8`, no `teacher.html`, and a 100-student database. Substitutions,
marked in the script: [S1] stack stop/start for `systemctl --user restart`; [S2] python3 for the `sqlite3`
CLI; [S3] `mv` instead of `rm`; [S4] a pre-deployment capture of the parameterless list.

| Stage | Result |
|---|---|
| Preflight | all hash gates pass; integrity ok |
| Backup | mode-700 backup directory; SQLite backup-API copy passes integrity; checksums written |
| Install | atomic install; hashes verified |
| Restart (deploy) | **2.5 s** |
| Smoke | both pages 200; additive fields present; parameterless list and progress **identical** to before; NUL, 97-byte `q`, overflow page and `per_page=501` all 400; student sign-in and save ok; integrity ok; only the smoke session and save added rows |
| Rollback | app back to `5f2f56bb`, dashboard to `2e94b7f8`; `teacher.html` gone (404, kept in the backup); list identical to before; student sign-in and save ok; the deploy-time save retained (no data rollback); integrity ok |
| Restart (rollback) | **4.0 s** |

**Procedure defects:**

| # | Class | Defect | Fix |
|---|---|---|---|
| D1 | **must fix before execution** | Preflight runs `sqlite3 "$DB" 'PRAGMA integrity_check;'`. The VPS has **no `sqlite3` CLI** (exit 127, rehearsed). | Use python3 `sqlite3` read-only (`file:…?mode=ro`), as the backup step already does. |
| D2 | **must fix (policy)** | Rollback uses `rm -f "$WEB/classroom/teacher.html"`, which conflicts with the standing no-deletion rule. | `mv "$WEB/classroom/teacher.html" "$BK/teacher.html.removed-by-rollback"` (rehearsed). |
| D3 | recommended | Smoke step 3 says the parameterless list "remains unchanged", but nothing records it beforehand. | Capture `GET /api/teacher/students` and `/progress` in preflight and compare in smoke (rehearsed). |
| D4 | recommended | `systemctl --user … \|\| sudo systemctl …` also falls back when a *start* fails, and would then address a different, non-existent system unit. | Production is the **user** unit `glon-accounts-staging.service`: use `systemctl --user` only. |
| D5 | note | `CAND` points at DeepSeek's working tree `/home/graham/repos/glon-acct-r`, which can change. The hash gates protect against this. | Prefer `git archive 6a46548e` into a fresh directory. |

**Production values to fill in:**

```sh
PROD_ROOT=/var/tmp/glon-card-accounts-stage
APP=$PROD_ROOT/app9457.glon
WEB=$PROD_ROOT/web
DB=$PROD_ROOT/private-card-accounts/accounts.db
SERVICE=glon-accounts-staging.service
```

Today these show app `5f2f56bb…`, `progress.html` `2e94b7f8…`, no `teacher.html`, PID 3873803 and
0 restarts. Expect about 3–4 s of student unavailability during each restart, so deploy at a quiet time.

## 6. Findings

N1–N5 are **resolved**. N6 is **improved** (6 sites), with the outer-block limit recorded in §3. N7
(classic dashboard over 64 KiB) and N8 (`per_page` ceiling 500) are unchanged and non-blocking, as before.

**New non-blocking findings:**

| # | Class | Finding |
|---|---|---|
| R1 | pre-existing | `POST /api/teacher/manage?action=edit` without `new_username`/`display_name` in the **query string** raises inside `app/teacher-edit`. The response is a plain-text `500 internal error`, not a JSON 400. The service survives. Found when my test first sent the fields in the form body; `teacher.html` sends them in the query. |
| R2 | pre-existing server; new menu | The **Supplementary** menu lists the student's own primary course, and the server accepts that grant (201), creating a redundant grant. Harmless but confusing. The UI should omit the primary course and existing grants; the server could refuse with 409. The teacher guide warns about it. |
| R3 | pre-existing, documented | Search folds case for ASCII only (SQLite LIKE): `zoë` finds "Zoë", but `ZOË` does not. Explained in the teacher guide. |

**Test-harness notes:**

- The first `tui_narrow.py` run sent the edit fields in the body, which exposed R1; that log is kept as
  `evidence-r2/narrow-run1-editbody.log`.
- Before the exact cause was known, the stack was restarted once to rule out leftover process state.

## 7. Teacher guide

`integrations/glon-languages-tutorial/teacher-guide/README.md` has 13 screenshots of a fictional
36-student class, made with the corrected candidate.

- **Covers:** search, filters, sorting and pages; password reset (with a link to the student tutorial's
  `#password` section); primary class; supplementary access; disable and enable; classes; progress; and
  use on a phone.
- **Produced by:** `tui_guide_seed.py` (the class, built through the candidate's teacher API) and
  `tui_guide_shots.py` (one browser, sequential).
- **Deployment:** the guide is not part of the three-file overlay, and the classic dashboard remains.
  Publishing it at `/classroom/` would be a separate, optional step.

## 8. Evidence

New files in `tests/independent/glon-languages-acceptance/teacher-ui-01/`:

- **Tools:** `tui_corr.py`, `tui_narrow.py`, `tui_rehearse.sh`, `tui_guide_seed.py`, `tui_guide_shots.py`.
- **Updated tools:** `tui_accept.py` gains the `TUI_CANDIDATE` setting and the `UPPILOT12` phase;
  `tui_sites.py` gains the `nested` and `cells` modes.
- **Logs and screenshots:** `evidence-r2/` holds the VPS logs, the backup checksums and `STAT` (no
  database), and the 320 px screenshots.
- **Credentials:** none are stored. Everything was scanned for the stack password.

## 9. Addendum — deployment-procedure corrections `b211937d` (2026-12-18)

DeepSeek `teacher-ui-01` at `b211937d8e5db3c67639eedf8c8e7a5e866b8686` is one commit on `6a46548e`. It came
from the VPS repository as a bundle `teacher-ui-01 ^6a46548e`, sha256 `f667b08c…`.

**Application files are unchanged.** `git diff 6a46548e b211937d -- docs/design/teacher-ui-01/candidate`
is empty, so the overlay hashes stay app `9253d0c3…`, `teacher.html` `5e6e825d…` and `progress.html`
`832b3494…`. Outside `docs/design/teacher-ui-01/` the commit changes only `GLON-ARCHITECTURE-MEMORY.md`,
`MEMORY.md` and the design document.

**Procedure corrections, all verified:**

| # | Correction in `DEPLOYMENT.md` | Verified |
|---|---|---|
| D1 | The preflight integrity check uses python3 `sqlite3` read-only (`…?mode=ro`). The backup source is also opened read-only. | yes |
| D2 | Rollback moves `teacher.html` to `$BK/teacher.html.removed-by-rollback.$STAMP`, or restores a pre-existing page; no `rm`. | yes |
| D3 | The legacy student list and progress are captured into `$BK` before installing, and compared after the restart, before the student smoke test. | yes, see below |
| D4 | `systemctl --user` only, for show, restart and is-active. The unit is documented as a **user** unit, with no `sudo` fallback. | yes |
| D5 | `git archive 6a46548e` is preferred to the working tree. The production values are documented. | yes |

**Testing D3.** The D3 comparison requires every whole student object to be identical, not just names and
order. I ran the procedure's own comparison code, extracted verbatim from `b211937d`, on the isolated
stack:

- **Before:** Pilot-12 app `5f2f56bb` on the 100-student synthetic database.
- **After:** candidate `9253d0c3` on an identical copy of that database.
- **Result:** "teacher listings before/after identical (legacy fields/rows)", across all 78 students and
  their progress. A correct deployment therefore passes D3; only a real data or format change would fail it.

**Notes:**

- The D3 captures go through `TEACHER_API_BASE` with `TEACHER_CURL_CONFIG`. To keep credentials off the
  disk, pass the config by process substitution (`--config <(…)`) rather than as a file.
- A genuine student saving progress between the two captures would make the progress comparison fail. In
  that case, look at the difference rather than rolling back straight away.
- **Teacher guides.** `b211937d` adds a second guide at `docs/design/teacher-ui-01/teacher-guide/`, which
  cites this one. Keep one canonical copy, `integrations/glon-languages-tutorial/teacher-guide/README.md`
  (beside the student tutorial), so the two cannot drift.

**Verdict:** the D1–D4 corrections are **ACCEPTED**, and `b211937d` is ready for operator-approved
deployment.
