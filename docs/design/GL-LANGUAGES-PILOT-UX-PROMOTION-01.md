# GL-LANGUAGES-PILOT-UX-PROMOTION-01

Date: 2026-12-10
Status: **reverted from the classroom pending UX corrections and independent
verification; retained as the historical promotion and test record**
Policy: `docs/GLON-LANGUAGES-RELEASE-POLICY.md` (commit `42d7b1c`)
Previous classroom build: `20261210-srs9-pilot-04`
Promoted-then-reverted classroom build: `20261210-srs9-pilot-05`
Current classroom: `20261210-srs9-pilot-04`
Corrected preview: `20261210-player-ux-02`
See `docs/design/GL-LANGUAGES-PLAYER-UX-CORRECTIONS-02.md`.

## 1. Scope

Promote only the verified presentation-layer player UX changes into the
authenticated SRS9 student classroom:

- structured instruction, sentence and encouragement roles;
- responsive lateral / anchored / bottom-sheet word details;
- centred character explorer;
- the CSS and `prompt-roles` resources those depend on.

Not changed: runtime binary, `web.glon`, scheduler, authentication, accounts
schema, cloud/persistence architecture, curriculum content, Caddy
configuration, or the accounts application.

## 2. Policy publication status

`42d7b1c` exists locally and is the commit referenced from `AGENTS.md` and
OpenViking. It is **not yet on GitHub**:

- `origin/design/gpk-2-acct-r` is `b7acf1d` and does not contain `42d7b1c`;
- this environment has no GitHub HTTPS credential, no `gh`, and no working
  GitHub SSH key (`Permission denied (publickey)`).

Exact operator push (from a checkout that has credentials):

```sh
git push origin 42d7b1c:refs/heads/design/glon-languages-policy
# after this promotion commit:
git push origin integration/glon-languages:refs/heads/design/glon-languages-policy
```

Claude can then fetch:

```text
https://github.com/gchiu/rebol-substrate-experiment/commit/42d7b1cba95572089e5e4a924eb192c16f2c3faa
branch design/glon-languages-policy
```

Until that push, GitHub cannot be claimed as the preserved source for the
policy. The local Git commit remains authoritative on this host.

## 3. Build identity

| Item | Value |
|---|---|
| Build | `20261210-srs9-pilot-05` |
| Classroom URL | `https://learn.tungjung.nz:9456/student/` (staging certificate) |
| Student app | `student/app.js` `95b593a3…` |
| Player | `host.js` `5302caa9…`, 97,132 bytes |
| Styles | `style.css` `46a1f27d…`, 30,897 bytes |
| Version | `version.js` `121854e8…` |
| Cloud client | `student/cloud.js` `1fbb8a91…` (unchanged) |
| Learner/scheduler | `learner.js` `b768e023…`, `scheduler.js` `c13fb286…` (unchanged) |
| Curriculum | `cdeb90b1…` (unchanged) |
| Accounts app | `app9457.glon` `32b3dff9…` (unchanged) |
| Caddyfile | `5950a417…` (unchanged) |
| Runtime | `glon-o2` `196288e4…`, 350,128 bytes (unchanged) |
| Web module | `web.glon` `d9437ad3…` (unchanged) |
| Prompt-role sidecars | 70 lessons |
| Service unit | `glon-accounts-staging.service` `a82df426…` |
| Caddy unit | `glon-accounts-caddy.service` `ce10599e…` |

Only these files differ from the rollback snapshot:

- `host.js` — copied from the verified preview release (byte-identical);
- `style.css` — presentation CSS, with only the CantoFont cache version
  normalised to the classroom build;
- `student/app.js` — added `loadPromptRoles()` and its call; no other change;
- `prompt-roles/` — 70 JSON sidecars;
- build-version strings in 11 HTML/JS/CSS/JSON files.

`app9457.glon`, `Caddyfile`, `cloud.js`, `learner.js`, `scheduler.js`,
`curriculum.json`, `preview.html` (except version), audio, narration, bundles
and the runtime are unchanged.

## 4. Rollback package

`/var/tmp/glon-card-accounts-stage/backups/pilot-ux-promotion-20261210T204634Z/`

- full hardlinked `web/` pre-promotion tree;
- `app9457.glon` and `Caddyfile`;
- consistent SQLite backup `accounts.db`, size 27,287,552 bytes, SHA-256
  `864afb72170699dd960e79a13bdb6bb3cc78e0edcb927a28375dd5e88640662e`;
- `PRAGMA integrity_check` = `ok`; 230 students, 1,427 sessions, 17,719
  lesson/SRS rows;
- backup reopened read-only and queried successfully (students and pilot rows);
- `SHA256SUMS` and `ROLLBACK.txt`.

Rollback: stop the backend, restore `web/host.js`, `style.css`,
`student/app.js`, remove `prompt-roles/`, restore the pilot-04 version strings
(or restore the whole `web/` tree), start the service, verify `/student/` and
the build id. No database restore is needed for this static-only promotion.

## 5. Focused browser regression

Test account: `pilot05` (quarantined spare), enabled only for the test and
returned to quarantine afterwards. Password was read from the mode-0600 pilot
file and was never printed.

Viewport: 1440×900 desktop and 390×844 mobile.

| Check | Result |
|---|---|
| Student login | PASS — `Cloud: Pilot Student 5` |
| Lesson open and progression | PASS — 21-card `fsi-01-day-01`, reached recall, completed slide 21 |
| Instruction-only role | PASS — `Say hello.` rendered as instruction, no sentence |
| Three-role example | PASS — `Say in Cantonese` / `Although I am sleepy…` / `Take your time.` each once |
| Answer reveal | PASS — `.target` appeared |
| Answer/word audio | PASS — 19 audio responses (200/206), word audio request 1 |
| Dictionary/word details | PASS — lateral 352 px panel, in viewport, zero nav overlap, close button, Jyutping, audio, characters |
| Escape dismissal | PASS |
| Review card | PASS — 15 due; reading modality |
| Review grading | PASS — history 0 → 1 |
| Cloud save after lesson | PASS — `Synced.`; rows/SRS chunks in SQLite |
| Cloud save after grading | PASS — `Synced.` |
| Mobile word details | PASS — bottom sheet 390×523, in viewport, close button |
| Page errors | 0 |

Measured desktop popup: `word-pop word-pop-lateral`, 798,309 → 1150,614,
navigation overlap 0, internal scroll available.

Evidence: `docs/design/pilot-ux-promotion-01/regression-results.json`,
`db-evidence.json`, `classroom-roles-1440.png`,
`classroom-popup-1440.png`. Screenshots inject Noto Sans HK because the test
container has no system CJK font; layout/CSS are unchanged.

## 6. Test-account cleanup and data preservation

The test created 8 lesson/SRS rows and 6 sessions for `pilot05`. They were
recorded in `db-evidence.json`, then removed. Final state:

```text
pilot05 id 251, status quarantined, 0 lesson rows, 0 sessions
totals 230 students / 1,427 sessions / 17,719 lesson rows
PRAGMA integrity_check = ok
```

The pre-test totals were identical. `pilot01`–`pilot04` and `graham` remain
active with zero lesson rows. No other student ID or row was changed.

## 7. Authentication and persistence regression

| Check | Result |
|---|---|
| Teacher `/api/teacher/progress` | 200 |
| Student credential on teacher API | 401 |
| Teacher `/classroom/progress.html` | 200 |
| Student credential on classroom page | 401 |
| Student `/student/` | 200 |
| Teacher edit/reset/disable/enable | unchanged (no code change) |
| Accounts IDs and progress | preserved |
| SRS scheduler and cloud client | unchanged hashes |
| Audio preference controls | three toggles present; `preview.html` unchanged except version |

## 8. Service and log inspection

- `glon-accounts-staging.service`: active, `NRestarts=0`, controlled restart at
  20:46:56 UTC.
- `glon-accounts-caddy.service`: active, `NRestarts=0`.
- Since deployment: 480 requests — 418 × 200, 28 × 401, 31 × 206, 3 × 404,
  **0 × 5xx**.
- `server.log` after the last startup contains no halt, OOM, drain failure or
  SQLite reply failure. Historical halt lines remain from earlier acceptance
  probes and were not produced by this release.
- Memory 1,373 MB used / 599 MB available; swap 3,456 MB free; `/var/tmp`
  7.0 GB free.

## 9. Tutorial gate

Policy G13 is **open**. The classroom exposes a TUTORIAL tab, and the existing
tutorial predates the current player. It must be regenerated and frame-reviewed
against this exact build before the release is cleared for student or public
exposure.

Identity for Claude:

```text
build:        20261210-srs9-pilot-05
student URL:  https://learn.tungjung.nz:9456/student/
host header:  learn.tungjung.nz:9456 (staging Caddy local CA; -k/ignore cert)
auth:         outer staging basic auth canto + application pilot account
player:       host.js 5302caa9…
styles:       style.css 46a1f27d…
app:          student/app.js 95b593a3…
prompt roles: 70 sidecars
```

The tutorial must be captured against the authenticated classroom, not the
unauthenticated preview. Regeneration and `tests/tutorial.js` plus a timestamped
frame review close G13. Public 443 remains separately blocked on DNS/root edge.

## 10. Limits

- GitHub policy publication is blocked by missing credentials (§2).
- The classroom uses the staging local CA on high port 9456; public HTTPS is
  still pending operator DNS/root edge.
- R1 legacy duplication and N1 pre-Caddy loss remain recorded; the pilot uses
  fresh accounts.
- Native review remains open (0/3,201 clips approved); review badges remain.
- Tutorial is stale until regenerated against `20261210-srs9-pilot-05`.
- No change was made to the canonical runtime, D1, scheduler or persistence
  architecture.

## 11. Records

- Git: this document, `MEMORY.md`, pilot-release banner, evidence images/JSON.
- OpenViking: `glon-languages/pilot-ux-promotion-01.md`; pilot release resource
  updated with the current build.
