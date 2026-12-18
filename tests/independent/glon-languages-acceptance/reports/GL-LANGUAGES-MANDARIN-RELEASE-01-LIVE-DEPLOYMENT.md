# GL-LANGUAGES-MANDARIN-RELEASE-01 — live deployment and verification

**Date:** 2026-12-18T22:45:51Z (deployment timestamp `20261218T224551Z`) · **Operator approval:** 2026-12-19
**By:** Claude (independent reviewer), using DeepSeek's accepted deployment procedure
**Deployed:** `mandarin-release-01` at `bb15edcf659b9ff468b1c407d0c4a41f46aea554`, build
`20261218-mandarin-release-01`, on learn.tungjung.nz (`/var/tmp/glon-card-accounts-stage`)

## Result: deployed and verified

The 48-lesson Mandarin edition (4 beginner and 44 intermediate lessons) is live. Accounts, progress,
enrolments, Mandarin grants, the English course, the teacher interface, the app, the SQLite database and the
runtime are unchanged.

**Release status (operator decision, 2026-12-19):** the Mandarin intermediate course is released for
**supervised student evaluation, pending native-speaker review**. All 2,531 audio manifest entries remain
`approved: false`; the 1,335 Mandarin narration clips are synthetic speech; the explanations have had no
native review. Students reach the course through the existing Mandarin supplementary grant; no grant was
changed by this deployment.

## 1. Publication (confirmed before deployment)

`git ls-remote origin`:

| Branch | Commit |
|---|---|
| `design/gpk-2-acct-r` | `61c53da8bff68df1735ee4eb9141d8e447c6b00b` (acceptance records) |
| `mandarin-release-01` | `bb15edcf659b9ff468b1c407d0c4a41f46aea554` (candidate) |

## 2. Deployment

- **Source:** a clean `git archive` of `bb15edc` in a private work directory
  (`~/.cache/agent-tmp/mrlive.Lsr1`). The candidate `SHA256SUMS` verified.
- **Preflight:** `MANDARIN_CONTENT_PREFLIGHT_OK`, `dry run: nothing changed`.
- **Apply:** `MANDARIN_CONTENT_APPLY_OK`, then `MANDARIN_CONTENT_SMOKE_OK` (48 lessons, 2,531 manifest entries)
  against the live service on loopback port 9455. Exit code 0.
- **Rollback record:**
  `/var/tmp/glon-card-accounts-stage/backups/mandarin-release-01-pre-20261218T224551Z/record.json`
  (backup 1 MB), named in `LAST-DEPLOY-mandarin-release-01`.
- **Clean-up:** no `*-INCOMPLETE.json` marker and no `.mandarin-*` directory remain.
- **Service:** `glon-accounts-staging.service`, MainPID 5584 and NRestarts 0 before, after and at the end
  (no restart; content-only).
- **Disk:** about 55 MB as rehearsed; VPS free 11 GB.

## 3. Files (whole-tree snapshots before and after, `mr_snap.py`)

- 8 files changed and 2,411 added, all inside `web/courses/mandarin/`.
- Everything else is byte-identical with the same inodes: the English course and root, `classroom/teacher.html`,
  `classroom/progress.html`, `app9457.glon` and `accounts.db`.
- The only other effect is that 1,115 root audio files gained a link (shared with the edition), exactly as
  rehearsed. `SNAP_COMPARE OK`.

## 4. Records (`tui_live_records.py`, read-only SQLite)

- **Deployment window:** all five genuine students (ids 247, 248, 249, 250, 254) are **unchanged**. All counts
  are identical: students 261, sessions 1,551, class enrolments 9, Mandarin grants 4, lesson rows 17,859,
  password events 12. Status counts: active 5, archived 224, quarantined 32. Integrity ok.
- **After the live checks:** the five genuine students are still unchanged. The only differences are the
  disposable check account `mrlive-4a61` (§6): +1 student (now quarantined), +1 class enrolment, +1 Mandarin
  grant (revoked), +1 session (revoked) and +3 lesson rows. Integrity ok.

## 5. Public checks (https://learn.tungjung.nz)

| Check | Result |
|---|---|
| `/courses/mandarin/version.js` | `20261218-mandarin-release-01` |
| `/version.js` (English root) | `20261216-srs9-pilot-12`, unchanged |
| `/courses/mandarin/script-map.json` | 200, same sha256 as `/script-map.json` (`23746a0a…`); 404 before deployment |
| Curriculum | 2 main units, 7 units, 48 lessons |
| Audio manifest | 2,531 entries, all `approved: false` |
| `/student/`, `/courses/mandarin/student/` | 200 |
| Caching of edition files | `no-cache, no-store, must-revalidate, private, max-age=0` |
| Teacher pages without login | 401 (unchanged boundary) |
| Teacher pages with the teacher login | `teacher.html` 200, `progress.html` 200 |
| Teacher APIs | students: 261 total, 5 active listed by default; classes and progress respond normally |

## 6. Lessons in a real browser (`mr_live.py`: 17/17)

The live Mandarin page lists lessons only after sign-in (the Pilot-09 shared-device privacy behaviour), so
the check used one **disposable** student. No genuine account was used.

- **Setup:** `mrlive-4a61` was created in the Cantonese class with a Mandarin grant, as genuine students have.
  Its password was random and held in memory only.
- **Browser:** one headless Chromium, closed afterwards.
  - Signed in on `/courses/mandarin/student/`; the page shows the new build and 2 main units.
  - Opened `mandarin-01-day-01`, `mandarin-intermediate-25-day-01` and `mandarin-intermediate-30-day-07`
    (the first beginner, and the first and last intermediate). Each opened with a card.
  - `script-map.json` returned 200 every time.
  - **No 404, page error, console error or API error.**
- **Clean-up:** the grant was revoked and the account disabled (quarantined). The old session is signed out,
  sign-in is refused, no session is open, and the active list is unchanged (5).

## 7. Remaining

- **Native-speaker review** of the 1,196 shared Cantonese recordings, the 1,335 Mandarin narration clips and
  the Mandarin explanations, then teaching-quality feedback from the supervised evaluation.
- **GL-LANGUAGES-CROSS-COURSE-QUARANTINE-01** (separate milestone, pre-existing). For students with Mandarin
  access who also use the English page, the client may show "rejected saves quarantined" for one phantom row.
  No data is lost or misfiled. Teachers supervising the evaluation may see students mention it.
- **Rollback, if ever needed:** `rollback-mandarin-content-01.sh 20261218T224551Z --apply` from the same
  `bb15edc` tree, which restores the beginner edition in about 5 s (rehearsed byte-exact).
- **Retirement** of the test environments, after the operator approves (§8).

## 8. Retention

Keep:
- the deployment backup `backups/mandarin-release-01-pre-20261218T224551Z` (1 MB);
- the earlier recovery files and database backups, unchanged.

Proposed for retirement (needs approval):

| Item | Size |
|---|---|
| VPS stack `~/.cache/agent-tmp/mr01.sVfv` | 1.7 GB |
| VPS bundle directories `~/.cache/agent-tmp/mr01b.NTiE`, `~/.cache/agent-tmp/mr01c.KHcy` | 42 MB |
| VPS deployment work directory `~/.cache/agent-tmp/mrlive.Lsr1` (source tree and private records snapshots) | 150 MB |
| Local scratch | 63 MB |

The rollback needs only a `bb15edc` tree, which can be recreated from Git at any time.

## 9. Evidence

`mandarin-release-01/evidence/live-deployment/` contains the preflight, apply and smoke log, the snapshot
comparison, both records comparisons (ids and categories only) and the browser check result. The private
records snapshots stay on the VPS (mode 600). No credentials appear anywhere.
