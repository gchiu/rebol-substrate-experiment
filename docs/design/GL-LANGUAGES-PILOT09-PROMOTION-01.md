# GL-LANGUAGES-PILOT09-PROMOTION-01

Date: 2026-12-12
Status: **deployed to live.** Live is `20261211-srs9-pilot-09` with tutorial
`tut-20261212a` (commit `f85c557c`). Public HTTPS and teacher management are
verified. G13 and final live acceptance are handed to Claude; the five genuine
accounts are preserved and active, but this operation did not enrol students.

Authorization: Claude's independent pilot-09 acceptance, commit
`4fc001a0` (PASS for ordinary-browser enrolment, provided the f85c tutorial is
deployed under G13), and the operator's promotion instruction.

## 1. Pre-deployment backup

`/var/tmp/glon-card-accounts-stage/backups/pilot09-pre-deploy-20261212T045738Z`

Contains a consistent SQLite backup, the full live web tree, `app9457.glon`,
the pre-promotion Caddyfile, both systemd unit definitions, SHA-256 sums, a
rollback note and the genuine-account record. Backup DB:
`backup-db.sha256`; integrity check `ok`.

The five genuine accounts and their credential rows were hashed before and
after deployment: **identical**. Counts remain 5 active / 224 archived /
2 quarantined; 17,719 lesson rows.

## 2. Deployment

1. Stopped `glon-accounts-staging.service`.
2. Copied the accepted pilot-09 web tree over the live web root.
3. Installed Claude's tutorial from commit `f85c557c` with the documented
   `tools/install.sh <web root> --apply`; the installer kept the previous
   guide in a timestamped backup, which was moved out of the web root into the
   pre-deployment backup.
4. Installed `app-pilot-09-live.glon` as `app9457.glon` (port 9455).
5. Set `deploy-meta.json`: `synced`, `sourceCommit 4fc001a0`,
   `tutorialCommit f85c557c`, `courseReleaseId 20261211-srs9-pilot-09`.
6. Started the backend (active, `NRestarts=0`).
7. Removed the P06-B2/B3 teacher-mutation containment from both site blocks,
   validated the Caddyfile and restarted `glon-accounts-caddy.service`
   (active, `NRestarts=0`).

The candidate database was not copied. Old open tabs must reload to receive the
privacy build; `/api/sync` now also requires the session CSRF token.

## 3. Deployed source provenance

| File | SHA-256 / identity |
|---|---|
| `app9457.glon` | `25327974…` = accepted `app-pilot-09-live.glon` |
| `web/version.js` | `35deeb50…`, build `20261211-srs9-pilot-09` |
| `web/sw.js` | `106a3f53…` |
| `web/student/cloud.js` | `add76d93…` |
| `web/student/learner.js` | `2373e3e9…` |
| `web/student/app.js` | `c9e81acc…` |
| `web/style.css` | `44840512…` |
| `web/student/manifest.webmanifest` | `55fbae32…` |
| `web/student/tutorial.html` | `b7aa9eee…`, `tut-20261212a` |
| tutorial video | `4255e6b7…` (Claude f85c) |
| tutorial `m01-home.png` | `f642d11c…` (Claude f85c) |

All accepted application files compare identical to candidate-09; the whole
`student/tutorial` tree compares identical to the f85c guide tree.

## 4. Verification

| Check | Result |
|---|---|
| `tests/tutorial.js` on `learn.tungjung.nz` | **20/20** |
| `tests/pwa.js` on `learn.tungjung.nz` | **58/58** |
| Public certificate | Let’s Encrypt `CN=YE1`, `CN=learn.tungjung.nz`, 2026-12-11 → 2027-03-11 |
| HTTP → HTTPS | 308 to `https://learn.tungjung.nz/…` |
| Student, no auth | 200 |
| Teacher page/API, no auth | 401 / 401 |
| Teacher API with student basic auth | 401 |
| Teacher API, teacher auth | 200 |
| Teacher POST same-origin `/api/teacher/hash` | 200 |
| Teacher POST foreign origin | 403 |
| Teacher POST missing Origin | 403 |
| SQL-injection username on `/api/teacher/manage` | 400; pilot01/pilot02 rows and hashes unchanged |
| Tutorial, video, captions, screenshots, manifest, SW, version | 200 with expected content types |
| Build behind the public edge | `20261211-srs9-pilot-09` |

Evidence: `docs/design/pilot09-promotion-01/` (`live-tutorial.txt`,
`live-pwa.txt`, `teacher-checks.json`, `deployed-hashes.txt`,
`genuine-record-before.json`, `live-state.txt`).

## 5. Candidate retirement

All superseded candidate backends and Caddy edges are stopped: pilot-07
(9458/9467), pilot-08 (9459/9468) and pilot-09 (9460/9469). Their trees,
databases, logs, hashes and bundles remain as evidence.

The five copied genuine accounts in the retained candidate databases
(pilot-07, pilot-08, pilot-09) were set to `disabled`; the live records are
untouched and active. Candidate test accounts remain as they were for evidence.

## 6. Rollback

Stop `glon-accounts-staging.service`; restore the web tree, `app9457.glon` and
Caddyfile from the pre-deployment backup; restore `accounts.db` only if the
database was damaged; start the backend and Caddy. The pre-containment Caddyfile
and the installer's previous-guide backup are retained.

## 7. Handover

Live browser enrolment is ready. Claude should run the final live acceptance
and close G13 after verifying the live tutorial at `tut-20261212a` and the
shared-device/PWA checks on the public origin. Physical-device PWA testing
(iOS Safari home screen, installed standalone window) remains a separate gate
and is not a blocker for ordinary browser enrolment. No further features or
Web Foundation migration were introduced.
