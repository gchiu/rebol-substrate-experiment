# GL-LANGUAGES-PILOT-UX-RELEASE-02

Date: 2026-12-11
Status: **classroom release candidate prepared and tested; final tutorial installed;
combined player + tutorial + dashboard deployment pending operator release (G13)**
Policy: `docs/GLON-LANGUAGES-RELEASE-POLICY.md`
Claude approval: `viking://resources/glon-languages/player-ux-02-independent-verification.md`
Live classroom: `20261210-srs9-pilot-04` (unchanged)
Candidate build: **`20261211-srs9-pilot-06`**

## 1. Approval and conditions

Claude independently approved player-ux-02 for classroom promotion with these
conditions:

1. Promote under a new classroom build id, presentation files only; record
   identities and rollback.
2. Recapture the tutorial against the promoted build and ship it in the same
   release.
3. Update the obsolete `tests/tutorial.js` checks or record failure.
4. After deployment, Claude runs the pilot UX check and persistence check with
   a disposable account.

This candidate addresses 1 and 3 and prepares the handoff for 2. Deployment and
condition 4 remain open.

## 2. Candidate identity

| Item | Value |
|---|---|
| Build | `20261211-srs9-pilot-06` |
| Base | `20261210-srs9-pilot-04` |
| Candidate tree | `/var/tmp/glon-card-accounts-stage/candidate-pilot-06/web` |
| Candidate URL | `https://160.30.240.168:9467/student/` |
| Candidate bundle | `https://160.30.240.168:9466/candidate/pilot-06/pilot-06-presentation.tar.gz` |
| Bundle SHA-256 | `3d2638081927fc46a288689dba80b6b4467b516b1fba9f1fa20ef0d0d93b3ade` |
| Bundle size | 100 KB, 87 files |
| `host.js` | `7d6333fc…`, 97,215 bytes |
| `style.css` | `f6544007…`, 31,173 bytes |
| `student/app.js` | `95b593a3…`, 62,409 bytes |
| `classroom/progress.html` | `5026d3b6…`, active/archived/all filter |
| `version.js` | `75354b23…` |
| `cloud.js` | `1fbb8a91…` (unchanged) |
| `learner.js` | `b768e023…` (unchanged) |
| `scheduler.js` | `c13fb286…` (unchanged) |
| Curriculum | `cdeb90b1…` (unchanged) |
| Prompt roles | 70 sidecars, 1,002 cards |

The candidate is an isolated copy: backend on loopback `9458`, Caddy on
`9467`, and a consistent database copy. The live 9456 backend, Caddy, database,
runtime and accounts were not changed.

## 3. Presentation-only diff

Changed relative to pilot-04:

- `host.js` — player-ux-02 (situational roles, character-mode ordering);
- `style.css` — player-ux-02 presentation CSS, build stamp updated;
- `student/app.js` — only the prompt-role loader and its call;
- `prompt-roles/` — 70 corrected sidecars;
- tutorial files — Claude final `01d1f17a`, `tut-20261211b`;
- build-version strings in 13 HTML/JS/CSS/JSON files;
- `deploy-meta.json`.

Unchanged: `app9457.glon`, Caddyfile, `cloud.js`, `learner.js`,
`scheduler.js`, `scheduler.glon`, curriculum, audio, narration, bundles,
accounts schema and runtime. No authentication, persistence, scheduler or
runtime change.

## 4. Candidate regression

Run against the isolated candidate on 9467:

| Check | Result |
|---|---|
| Login | PASS |
| Lesson progression and completion | PASS |
| Answer reveal | PASS |
| Dictionary lateral/sheet placement | PASS |
| Audio | PASS |
| Review grading | PASS — history 0→1 |
| Cloud saving | PASS — `Synced.` after lesson and review |
| Situational card | PASS — `Respond in Cantonese` + situation, no sentence |
| Build card encouragement | PASS — none |
| Genuine encouragement | PASS — retained |
| 720×450 popup | PASS — 11.8 ms in-page, 5.7 ms mouse |
| 720×450 stroke | PASS — 4/11 → 5/11 |
| Tutorial | PASS — 20/20, final `tut-20261211b` |
| Page errors | 0 |

Candidate DB after the test was reset to the pre-test copy:
230 students / 1,427 sessions / 17,719 rows; `pilot05` quarantined.

Evidence: `docs/design/pilot-06/`.

## 5. Updated tutorial test

`tests/tutorial.js` replaces the obsolete December 4–6 checks. The final guide
removes “Coming to the classroom” and adds “Reading the prompt”; the one-line
test update is included. It asserts:

- the guide and all assets return 200;
- at least 30 images, all loaded;
- no horizontal scrolling on desktop 1280×900 and iPhone 13;
- the required guide sections (which site, quick start, walkthrough, sign-in,
  profiles, lessons, audio, display, words, build, review, saving, coming to the
  classroom, phone);
- all in-page anchors resolve;
- no credential/private-name leaks;
- the 1280×900 video, 60–120 s duration and at least 20 caption cues;
- the student header tutorial link;
- no page errors.

Result: **20/20 passed** against the preview and the candidate. This is
stronger than the old file-existence checks and does not weaken a meaningful
assertion.

## 6. Final tutorial and candidate access

Claude delivered the final tutorial `01d1f17a` / `tut-20261211b`. It is
installed in the candidate and `TESTED-BUILD.json` names
`20261211-srs9-pilot-06`. The guide replaces “Coming to the classroom” with
“Reading the prompt”; `tests/tutorial.js` was updated to the new section and
passes 20/20.

The candidate bundle is published at the URL above (outer basic auth
`canto:test`). It contains the changed player files, all 70 sidecars, the
updated tutorial test, generator/audit tools and the teacher dashboard filter.

The candidate teacher credential is in a mode-0600 file on the candidate host:
`candidate-pilot-06/private-candidate-teacher.txt`. It is not in Git or
OpenViking. The operator can relay it if Claude uses the live candidate URL.

## 7. Combined deployment plan (not yet performed)

Claude’s final tutorial is now installed in the candidate. The combined release
is ready:

1. Take a fresh rollback package: web, app, Caddyfile and consistent database
   backup with integrity check and restore rehearsal.
2. Install the candidate presentation files, final tutorial and the
   active/archived teacher filter into the live web root by reviewed diff only.
3. Keep `app9457.glon`, Caddy, cloud/learner/scheduler, curriculum and runtime
   unchanged.
4. Restart the persistent backend; verify `NRestarts=0`, `/student/` 200,
   build id, tutorial 200, login, progression, reveal, dictionary, audio,
   review, cloud save.
5. Run `tests/tutorial.js` and a timestamped frame review against the live
   classroom.
6. Record the release identity, hashes, logs, 5xx scan and resource state.
7. Ask Claude to run the pilot UX and persistence checks with a disposable
   account (condition 4).
8. Close G13 only after the tutorial is captured against the deployed build and
   the frame review passes.

Rollback: restore the pre-deployment web/app/Caddy snapshot and database
backup; no schema or runtime change is involved.

## 8. Open items

- Final tutorial regeneration and Claude verification (G13).
- Post-deployment Claude UX/persistence check (condition 4).
- Policy commit `42d7b1c` remains local-only; GitHub push pending operator
  credentials.
- Public 443, R1/N1 and native-review limits unchanged.
- The candidate services are transient and must not be described as release
  services.

## 9. Records

- Git: this document, `tests/tutorial.js`, candidate evidence and CANDIDATE.md.
- OpenViking: `glon-languages/pilot-06-candidate.md`; release policy snapshot
  updated.
- Candidate bundle: URL above; SHA-256
  `3d2638081927fc46a288689dba80b6b4467b516b1fba9f1fa20ef0d0d93b3ade`.
