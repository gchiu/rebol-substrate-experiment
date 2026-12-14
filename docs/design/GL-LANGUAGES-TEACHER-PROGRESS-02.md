# GL-LANGUAGES-TEACHER-PROGRESS-02 — dashboard and account-state corrections

Status: **implemented and tested on an isolated staging candidate; awaiting independent acceptance; not deployed.**
See "Final acceptance work" at the end for the PILOT-10 follow-up (P7 resolved, VPS cleanup, tutorial, deployment procedure).
Date: 2026-12-14. Follows the diagnosis in GL-LANGUAGES-TEACHER-PROGRESS-01 (dea79d70).

## Candidate

| | |
|---|---|
| Build | `20261214-srs9-pilot-10` |
| Base | live pilot-09 (`20261211-srs9-pilot-09`) files, byte-identical to the recorded deployment hashes |
| Location (VPS) | `/var/tmp/glon-card-accounts-stage/candidate-pilot-10` |
| Endpoint | `https://<staging-host>:9470/student/` and `/classroom/progress.html` |
| Runtime | the live binary and `web.glon`, same flags as live, Glon on 9476 |
| Database | fresh synthetic database: 5 active students, 232 disabled — the live shape (5 / 237) |
| Credentials | new random teacher password and student passwords in 0600 files on the VPS; not in Git |

The live classroom, its database and its files were not modified. Every step that touched the
candidate's hard-linked tree re-checked the live files' hashes.

## Provenance gap found

The live `app9457.glon` (sha256 `25327974…`) and `student/cloud.js` (`add76d93…`) were not committed
in any repository; only their hashes were recorded in `docs/design/pilot09-promotion-01/deployed-hashes.txt`.
The committed `integrations/glon-languages/{student/cloud.js, classroom/progress.html}` are older.
This record therefore commits the exact live pilot-09 files first (`baseline/`), then the candidate
(`candidate/`), so the change is a reviewable diff.

## Corrections

1. **Active students by default.** `GET /api/teacher/students` takes `status=active|inactive|all`
   (default `active`; anything else gives 400). One parameterised query with a bound filter, `LIMIT 500`.
   The reply adds `filter`, `total` and `active` counts (one `COUNT` query).
2. **Sequential loading.** The dashboard loads progress, then the student list.
3. **Status before JSON.** `teacherApi()` checks the HTTP status and Content-Type before parsing,
   with a 30 s client timeout, and shows plain messages with a **Try again** button:
   - 503/504: "The server is busy and took too long to answer. Please try again in a moment."
   - 401/403: "Your teacher sign-in is not accepted. Reload the page and sign in again."
   - network failure, client timeout, and a non-JSON 200 each have their own message.
4. **Developer text removed** — the Caddy basic-auth paragraph is gone from the dashboard.
5. **Student identity** — a badge at the top of the student app: "Signed in as *Name*".
6. **Where progress is** — the badge has three states:
   - *Not signed in*: "Sign in to study. Nothing is saved to an account until you sign in."
   - *Saved on this device, not yet in your account* (pending uploads, offline, or a rejected save).
   - *✓ Saved to your account (time)*, only when nothing is pending.
   The account panel says "Signed in as *Name*" instead of "Cloud: *Name*".

Scope: `app9457.glon`, `classroom/progress.html`, `student/cloud.js`, `student/index.html`,
`student/style.css`, plus the build string in 15 files (`version.js`, `sw.js`, `deploy-meta.json`,
`index.html`, `preview.html`, `style.css`, `sw-demo.js`, `author/index.html`, `classroom/{index,review,substitution}.html`,
`demo/index.html`, `student/{index.html,manifest.webmanifest,tutorial.html}`; `student/tutorial/TESTED-BUILD.json` unchanged).
No change to the runtime, authentication, persistence format, scheduler or SQL schema.

## Results

| Test | Result |
|---|---|
| `tests/apitest.py` (API, run on the VPS and remotely) | **12/12** |
| `tests/browser_test.py` (Chromium, desktop 1280×900 and phone 390×844) | **25/25** |
| `pilot09/privacy_probe.py` (independent suite, unchanged) P1–P7 | **58/58** after the VPS cleanup, through `pilot10/run_status_all.py` — see "Final acceptance work" |

Timings on the candidate (5 active of 237, later 252 with probe accounts):
- default student list 0.12–0.40 s (live: 2.9–3.0 s warm, 10.3 s cold, 503 at 10 s);
- archived list on request 3.3–3.9 s (still slow; only fetched when asked for);
- progress 0.09–0.35 s; list and progress at the same time 0.08–0.38 s;
- default list rejects an invalid `status` and SQL-shaped input with 400;
- no login, or a wrong password with a forged `X-Glon-Teacher` header, gives 401.

Browser checks include: no developer text; requests sequential; archived list on request;
503 text/plain, network failure and non-JSON 200 each give a readable message, Try again recovers,
and the other section still loads; badge visible without scrolling on desktop and phone; a real
lesson change shows "Saved on this device, not yet in your account" while the upload is held and the
cloud status never says Synced meanwhile; after the upload the badge returns to "Saved to your
account"; sign-out returns to "Not signed in"; no page errors. The uploaded lesson appeared in the
teacher progress table (started 1).

### P7 investigation

P7 (sign-in through a local secure-context proxy, then offline unlock) failed at "C signed in
through the proxy". To separate the cause, the candidate's student files were temporarily swapped
back to the exact pilot-09 files (cloud.js, index.html, style.css, build string `20261214-ab-baseline`)
and the unchanged probe re-run: **the same five P7 checks failed with the same view**, 47 passed.
A standalone reproduction of P7's steps (proxy, service worker controlling the page, sign-in) with
the pilot-10 files signed in within 2.8 s and showed the correct badge. P7 is therefore an
environment difference on this candidate (it passed 58/58 against the pilot-09 candidate and live),
not caused by these changes. Before live deployment P7 should pass against the candidate or be
re-run on live after deployment, as with pilot-09. The files were restored to pilot-10 afterwards.

## 7. Graham's upper-intermediate lesson

Decision (2026-12-14): no import mechanism; Graham repeats the lesson while signed in. The analysis below is kept for the record.

- The `graham` account (and all five active accounts) has no lesson rows on live; the database has
  not been written since 2026-12-12 06:18 UTC. On 13 Dec there were two failed sign-ins (401) at
  22:37 UTC and no saves.
- The classroom cannot be studied signed out ("Sign in to study"), so the lesson was most likely
  studied on the preview site (no accounts, local only) or in another browser profile. The preview
  keeps no access log and the edge log needs root, so this is not confirmed.
- Since pilot-08/09, local progress is deliberately **not** moved into an account at sign-in
  (account isolation). Recovery options, for the owner to choose:
  1. **Graham exports** the progress from the browser where he studied (preview: Learner → Export),
     and the teacher imports it into the `graham` account with a one-off, audited server-side
     tool that checks the lesson IDs and writes only to that account. Preferred: no change to the
     student app's isolation.
  2. A **signed-in self-import** limited to the student's own profile. Requires an application
     change and its own acceptance; not recommended for the pilot.
  3. Graham repeats the lesson in the classroom (simplest; loses only the one session).
- Lesson and course IDs must be checked between the preview build and the classroom before any import.

## VPS memory and service audit (read-only; nothing terminated)

- 1,973 MB RAM, about 66–160 MB free; about 1,000 MB of 4 GB swap in use; 4.9 M pages swapped in and
  5.4 M out since boot; load about 1.1–2.0; memory pressure (PSI) currently 0.
- **Runaway process:** PID 329787 `python3 -` (cwd `~/repos/glon-worlds-w5.7.3`), single-threaded,
  100% of one CPU for 13 days. Candidate for termination.
- **Largest users:** DeepSeek's opencode (about 650 MB RSS plus 100 MB swap) and `opencode serve`
  (about 350 MB). Not touched.
- **Likely obsolete** (mostly swapped out; candidates for stopping, pending approval):
  - `glon --http-root /var/tmp/glon-prod-release-…` on 127.0.0.1:8482;
  - the FSI stage stack: Glon 9445, Python authoring 9447, Caddy 9446;
  - the SRS6 build Glon on 9545;
  - Python `http.server` instances on 9461, 9471, 9477–9479 and 9957–9958 (several with deleted cwds);
  - `tcp-close-many.py` on 19015 and 19017 (TCP-01 tests, about 34 h).
- **Keep:** live classroom (accounts Caddy 9456 and Glon 9455), the edge Caddy, the preview Caddy 9466
  and `glon-fsi-preview.service`, `glon-languages.service` (8446) and its Caddy (8443),
  `glon-authoring.service` (8444), DeepSeek's Firebird 3051 and fbproxy 3052.
- The pilot-10 candidate adds about 95 MB (Glon 41 MB, Caddy 54 MB) while running.

## Approved deletion

`/home/graham/.cache/agent-tmp/tprog.Vo2Y` (PROGRESS-01 measurement copy with an accounts-database
backup). Verified first: exact path, no process using it, its test port not listening, and no unique
evidence (results already recorded in PROGRESS-01). Deleted; confirmed absent.

## Proposed live deployment (not done)

1. Back up the live database and web tree.
2. Install `candidate/app9457.glon` and the changed web files with the build string bumped, restart
   `glon-accounts-staging.service`.
3. Re-run `apitest.py` (read-only parts), the dashboard checks, the badge checks with a disposable
   student, and `pilot09/privacy_probe.py` P1–P7 on live; disable the disposable accounts afterwards.
4. Tutorial screenshots do not show the new badge; regenerate them after deployment (G13).

## Final acceptance work (GL-LANGUAGES-PILOT-10, 2026-12-14)

### VPS cleanup

Each target was checked first. The checks:
- the process identity and listening port matched the audit;
- no Caddy configuration readable by the user routes to it;
- no TCP connections and no read/write I/O over a 60 s sample;
- no unique data: logs untouched for days, and the folders are left in place.

They were then stopped with `kill -TERM` by exact PID, after re-checking each command line. No pkill was used,
and no service file or folder was deleted.

| Stopped | What it was |
|---|---|
| 329787 | `python3 -` from `~/repos/glon-worlds-w5.7.3`, 100% CPU for 13 days |
| 1422691, 1495670 | `http.server` 9461 (SRS9 segment test), 9471 (player-UX preview) |
| 1250624, 1251304, 1260830, 1132769, 1138690 | `http.server` 9477, 9478, 9479, 9957, 9958 (folders already deleted) |
| 1943823, 1944131 | `tcp-close-many.py` 19015, 19017 (TCP-01 tests) |
| 1068341 | SRS6 test Glon on 9545 (database last written 8 Dec; files kept) |

**Kept, not stopped:**
- **FSI authoring stage (9445, 9446, 9447):** the live classroom Caddyfile sends `/api/authoring/*`
  to 9447, the system Caddyfile copy of 7 Dec routes public demo paths to 9445, and DeepSeek's session
  database references it.
- **The 8482 server** (`glon-prod-release` + `glon-servernew2`): it is recorded as production in
  GL-OPS-HOUSEKEEPING-01, and the current root-owned edge Caddyfile cannot be read to rule out a route.

The owner should decide both, with root access to `/etc/caddy/Caddyfile`.

| | Before (01:05 UTC) | After (01:51 UTC) |
|---|---|---|
| RAM used / available | 1,288 / 685 MB | 949 / 1,023 MB |
| Swap used | 1,124 MB | 1,219 MB (pages stay in swap until touched) |
| Load average | 1.00 | 0.15 |
| CPU idle | 68% | 96% |
| Listening TCP ports | 34 | 24 |

### P7 resolved

The unchanged probe now passes all seven scenarios on pilot-10. Two separate causes:
1. **Timing.** P7 waits a fixed 9 s for sign-in through its local proxy. Before the cleanup the VPS was
   swapping with a runaway process on one CPU, and the sign-in did not finish in time. With pilot-09 files
   it failed identically. After the cleanup an instrumented run passed every P7 check, and the unchanged
   probe passed 58/58.
2. **API change.** The probe's final clean-up check lists students with a plain
   `GET /api/teacher/students`, which from pilot-10 returns active students only, so it could not see its
   quarantined accounts. They were quarantined, as the server confirmed with `?status=all`.

   `tests/independent/glon-languages-acceptance/pilot10/run_status_all.py` adds `status=all` to such GET
   requests and runs the unchanged probe. pilot06–pilot09 probes that list students need the same shim
   against pilot-10.

| Test, after the cleanup | Result |
|---|---|
| `pilot10/run_status_all.py pilot09/privacy_probe.py` (P1–P7) | **58/58** |
| `tests/apitest.py` | 11/12 on the first run: one default list took 1.02 s, just over the 1 s limit, right after the cleanup. Then **12/12 three times** (0.34–0.39 s) |
| `tests/browser_test.py` (dashboard and student sync, desktop and phone) | **25/25** |

### Five genuine accounts (live, read-only)

The live database files have not been written since 2026-12-12 06:18 UTC. The live accounts:
- 5 active (IDs 247, 248, 249, 250 and 254), 224 archived, 8 quarantined;
- no lesson rows for the active students.

They are unchanged.

### Tutorial `tut-20261214a`

Recaptured from candidate 9470:
- all classroom screenshots, the walkthrough video and its captions;
- new close-ups `d32-badge-pending` and `d33-badge-saved`;
- the text of Signing in, Saving your progress and the Quick start, plus two captions, now describe the indicator.

`p01` (preview) is kept, because the preview is unchanged. `capture.py` changes:
- its prompts step now signs in, since the signed-out page has hidden the units since pilot-09;
- `TUT_RESUME=prompts` resumes an interrupted run.

Checks on the candidate:
- `tools/check_tutorial.py`: **12/12**;
- `tests/tutorial.js` assertions: **20/20**, through a line-for-line Python port, because Chromium cannot
  start on the VPS (missing libraries) and WSL has no Node;
- all 23 caption frames reviewed.

The demo accounts were disabled afterwards.

### Deployment and rollback

`deploy/DEPLOY-ROLLBACK.md` with `deploy-pilot10.sh` and `rollback-pilot10.sh`, rehearsed on a hard-linked
copy of live. The rehearsal found and fixed an ordering bug (tutorial installed after the build-string pass).
Live files and the database were unchanged throughout. **Not deployed.**

### Left on the VPS

- the candidate on 9470 and 9476;
- the rehearsal copies `/var/tmp/glon-p10-rehearsal.vfMu` and `.hqGA` (hard links plus a synthetic database);
- upload folders `~/.cache/agent-tmp/pilot10.1kP8`, `tut10.ci83` and `p10src.tqlB`.

### Independent acceptance

Requested from another agent through OpenViking (`glon-languages/pilot10-acceptance-request.md`).
The implementer's results above are not a substitute.
