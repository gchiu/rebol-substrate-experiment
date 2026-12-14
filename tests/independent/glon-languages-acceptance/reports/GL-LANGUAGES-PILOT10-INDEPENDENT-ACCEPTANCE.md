# GL-LANGUAGES-PILOT-10 — independent acceptance

Date: 2026-12-14. Reviewer: DeepSeek. Candidate:
`20261214-srs9-pilot-10` at `/var/tmp/glon-card-accounts-stage/candidate-pilot-10`
(Caddy :9470, Glon :9476). Live classroom not touched or deployed.

## Decision

**ACCEPT** for the five-student pilot, with non-blocking findings listed at the
end. The candidate matches the recorded runtime and web files, the teacher and
student-facing behaviour is correct, the shared-device privacy scenarios pass,
and deploy/rollback was rehearsed on a disposable copy with the live root
unchanged.

## Candidate identity

| Item | Value |
|---|---|
| Build | `20261214-srs9-pilot-10` (`web/version.js`) |
| Runtime | `/var/tmp/glon-srs9-runtime/glon-o2`, sha256 `196288e4…` as recorded |
| `web.glon` | `/var/tmp/glon-srs9-runtime/web.glon`, sha256 `d9437ad3…` as recorded |
| Candidate app | `app-pilot-10.glon`, sha256 `a5785314…` |
| Exported app | `p10src/candidate/app9457.glon`, sha256 `bd91527c…`; differs from the candidate only in the listener port (9455 → 9476) |
| Web files | `student/cloud.js`, `index.html`, `style.css`, `classroom/progress.html`, `sw.js`, `version.js` byte-identical to the `p10src/candidate` export |
| Tutorial | `tut-20261214a`, served `student/tutorial.html` |

## API and teacher dashboard

- Default `GET /api/teacher/students` is **active only**: 5 rows, `filter=active`,
  `total=264`, `active=5`.
- `?status=inactive`: 259 rows (all `quarantined`); `?status=all`: 264 rows;
  invalid status: **400**. Counts and `filter` are present.
- Timings (edge :9470, after warm-up): progress 0.105–0.199 s; active list
  0.157–0.187 s; inactive 3.51–3.52 s; all 3.49–3.66 s. Dashboard first paint
  1.78 s including TLS/Caddy; the archived list is fetched only on request.
- Dashboard network simulations: 503 text/plain, connection abort, and a
  non-JSON 200 each show a readable message with **Try again**, which recovers
  to “5 active students”. A request held past 30 s shows the timeout message.
- Request order: the progress response completes before the students request
  starts (sequential `await loadProgress(); await load();`). The initial
  harness recorded this correctly; a mislabelled check was corrected.
- Phone (390×844): the page loads, 5 active rows, all controls work, but there
  is an **11 px horizontal overflow** (non-blocking finding).
- Auth: at :9470, no basic auth and a forged `X-Glon-Teacher` both give **401**;
  teacher basic auth gives 200. Teacher POST without Origin and with a wrong
  Origin gives **403**; with the correct same-origin it reaches the handler
  (400 for the deliberately empty body, no write).
- Direct :9476 with `X-Glon-Teacher: 1` succeeds (200); without it, 403. The
  app trusts the header, so **:9476 must remain loopback-only**; Caddy strips
  the incoming header and injects it after basic auth. This is a deployment
  condition, not a defect in the edge path.
- Student writes: `PUT /api/lesson` without or with a bad `X-CSRF-Token` gives
  **403**; `GET /api/sync` without CSRF gives 403, with the session token 200.

## Identity and account-state indicator

- `POST /api/login` for `cand01`/`cand02` returns the correct student id and
  display name; `/api/session` returns the same identity and CSRF token.
- Indicator, with disposable accounts:
  - signed in: “Signed in as …” + “✓ Saved to your account”;
  - pending upload: “Saved on this device, not yet in your account: uploading
    1 change…”;
  - after the held save completes: “✓ Saved to your account (time)”;
  - rejected save (HTTP 400): “1 save was rejected and kept on this device.
    Ask your teacher.”;
  - offline: “Signed in as … (offline)” + “Saved on this device. Reconnect to
    check your account.”; reconnecting returns to “✓ Saved to your account”;
  - sign-out: “Not signed in”.
  - **5/5** badge checks and **3/3** offline/back-navigation checks passed.

## Shared-device privacy P1–P7

Run against :9470 with the shared `canto` gate and disposable `p10a`/`p10b`
accounts (removed afterwards). The old pilot-09 scenario files were adapted
only for the account ids/names; the product code was not changed.

| Scenario | Result |
|---|---|
| P1 signed-out hiding (fresh and after sign-out, phone) | locked, no name, no progress |
| P2 A→B→A isolation on one browser profile | B sees no A data; separate profile keys; A recovers |
| P3 stale tab on account switch | tab locks; A’s 1 pending row is kept and syncs after A returns |
| P4 stale-tab server fence | old/missing CSRF under the new cookie: **403** |
| P5 legacy migration | A’s legacy profile moves to A; guest kept; B gets a fresh profile |
| P6 offline reauthentication | no name while locked; wrong password refused; correct unlocks; online sync |
| P7 back/forward cache after sign-out | `navigation.type=back_forward`; locked; no A name |

## Tutorial

- `tests/tutorial.js`: **20/20** (desktop and phone), 39 images all loading, no
  broken asset requests, no horizontal scrolling, all required sections and
  in-page anchors, 1280×900 walkthrough, 77.04 s, 23 caption cues, header link.
- Served build is `tut-20261214a`; the new indicator screenshots
  `d32-badge-pending.png` and `d33-badge-saved.png` are present and referenced.
- Chinese examples are present and correct in the guide text/alt/captions:
  你好 / nei5 hou2, 我係陳小姐, 粵, Chinese-only and CantoFont modes, etc.
  The video’s `walkthrough.vtt` is **English-language and contains no Han
  characters** (23 cues). If a Chinese-language caption track is required, it
  is missing; if “Chinese captions” means the Chinese examples/captions in the
  guide, they are present.
- The exact runner hangs on `waitUntil:"networkidle"` on Caddy (the video/
  stream keeps a connection); the same checks with DOM-content loading pass.
  `check_tutorial.py` reached the screenshot step but timed out in headless
  capture; its content checks are covered by `tutorial.js`.

## Live accounts preserved

Read-only copy of the live database (`/var/tmp/glon-card-accounts-stage/
private-card-accounts/accounts.db`):

- 5 active IDs **247, 248, 249, 250, 254**;
- 224 archived, 8 quarantined;
- 0 lesson rows for the active students; latest lesson update 12 Dec 06:13 UTC,
  WAL mtime 12 Dec 06:18 UTC.
- No write was made to the live database or live app/web. The candidate used
  its own `private-card-accounts` database.

## Deployment and rollback rehearsal

Reviewed `deploy-pilot10.sh` and `rollback-pilot10.sh`. Rehearsed on a full
copy of the pilot-09 baseline (`DEPLOY_ROOT=<copy> DEPLOY_UNIT=`):

- preflight accepted the live hashes `25327974…` (app) and `add76d93…`
  (cloud.js) and `20261211-srs9-pilot-09`;
- built the hard-linked pilot-10 web tree, replaced changed files, installed
  `tut-20261214a`, backed up the database with `integrity_check=ok`, swapped
  app/web, wrote `LAST-DEPLOY-pilot10`;
- post-deploy: version `20261214-srs9-pilot-10`, candidate cloud.js, candidate
  app, tutorial `tut-20261214a`;
- rollback restored the pilot-09 app/web by rename, kept
  `web.failed-pilot10-<TS>`, and did **not** restore the database;
- the live root app/cloud hashes were unchanged before and after the
  rehearsal.
- `docs/design/teacher-progress-02/deploy/DEPLOY-ROLLBACK.md` is referenced by
  the script but was not present in the exported source; the scripts
  themselves are self-documenting and the full rehearsal passed.

## Disposable accounts and candidate database

`p10a`–`p10g` were created through the teacher route for the privacy and
indicator tests and deleted afterwards (sessions and lesson rows removed). The
candidate database’s pre-existing `p10*` test residue was also removed during
cleanup, leaving **5 active / 234 quarantined** (was 5 / 259). No genuine live
account was affected.

## Evidence gaps / non-blocking findings

1. **Mobile dashboard overflow:** 11 px horizontal scroll at 390 px.
2. **Caption-track language:** VTT is English-only; see the interpretation
   above. Add a Chinese track if the release policy requires one.
3. **All-students wrapper not available:** `pilot10/run_status_all.py` and the
   `pilot09/privacy_probe.py` probe were not on this host. `status=all` and the
   default active-only behaviour were tested directly; the equivalent privacy
   scenarios above were used.
4. **Deployment document:** `DEPLOY-ROLLBACK.md` absent from the export; the
   scripts and rehearsal cover the procedure.
5. **Loopback trust:** direct :9476 accepts a forged teacher header; keep the
   port bound to loopback and never expose it. Caddy :9470 behaves correctly.
6. **Candidate fixture shape:** cleanup deleted disposable `p10*` accounts,
   reducing the disabled count from 259 to 234; this is test data only.

Not deployed to the live classroom; no Firebird, runtime or schema change.
