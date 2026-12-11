# GL-LANGUAGES-PILOT06-FINAL-ACCEPTANCE — independent post-deployment verification

Date: 2026-12-11 (UTC). Reviewer: Claude (independent). Implementer/deployer: DeepSeek.
Target: the permanent classroom, build `20261211-srs9-pilot-06` (deploy-meta source `fa1e756`; policy branch `52466041`).

## Decision

| Question | Result |
|---|---|
| Five-student pilot enrolment | **FAIL** — three blockers below |
| G13 condition 4 (post-deploy UX and persistence) | **Not closed** — UX passes, persistence fails (P06-B1) |
| Tutorial accuracy and identity | PASS |
| Player UX corrections (player-ux-02) | PASS |
| Authentication boundaries (student/teacher, forged headers) | PASS |
| Historical test accounts | PASS — none can authenticate |
| Teacher account management (functional) | PASS |
| Teacher account management (security) | **FAIL** — P06-B2, P06-B3 |

Genuine student accounts: not modified. The five active accounts and the teacher
progress view were snapshotted before and after; both identical.

## Blockers

### P06-B1 — the service worker caches the session and sync API (students cannot stay signed in)
`/sw.js` (sha256 af7d81d1…, unchanged from pilot-04 apart from its version string)
sends every same-origin GET that is not an HTML page to `cacheFirst`, which
includes `/api/session` and `/api/sync`. On a fresh browser the first
`/api/session` reply (`{"student":null}`) is cached; after signing in (POST
`/api/login` 200, session cookie stored correctly) the app reloads and the
service worker answers `/api/session` from cache, so the app shows "Local
progress only. Sign in to sync." and nothing is ever saved. The cached `/api/sync`
reply would also serve stale or another learner's progress on a shared browser
profile.

Evidence: reproduced in every fresh desktop and phone browser tried (6 of 6).
After a sign-in, Cache Storage `glon-static-20261211-srs9-pilot-06` holds
`/api/session` and `/api/sync?after=&course=cantonese-foundations&history=auto`,
both marked as answered by the service worker. The server itself is correct:
the same login, sync and session sequence over the API returns the signed-in
student, with and without browser-like headers. DeepSeek's live check
("login/sync/logout 200") was API-level and could not see this.

Why earlier acceptance passed: the same logic shipped in pilot-04; whether the
first session check is cached depends on the service worker taking control of
the page before the app's first `/api/session` request. On the live classroom it
does so every time.

Fix (presentation file only): in `sw.js` return early for `url.pathname.startsWith("/api/")`
(never call `respondWith` for API requests) and bump the build version so the
activate step deletes the poisoned caches. Re-run `pilot06/live_acceptance.py`
and `pilot06/sw_session_cache.py`.

### P06-B2 — teacher manage route splices request values into SQL
`/api/teacher/manage` builds `UPDATE students … WHERE username='<username>'`
(disable, enable, the session revoke) and `SET salt='<salt>',hash='<hash>'`
(reset) by string concatenation. Demonstrated on the disposable account only:
`action=disable&username=p06-nobody' OR username='<disposable>` returned 200 and
quarantined the disposable account (a parameterised query returns 404). Any
`username` value can therefore address every student, e.g. resetting all
passwords to an attacker-chosen salt/hash.

Fix: bind `username`, `salt` and `hash` as parameters (as the create and edit
paths already do) and validate the salt/hash format.

### P06-B3 — teacher routes accept cross-site requests
A POST to `/api/teacher/manage` carrying the teacher's Basic login with
`Origin: https://attacker.example`, `Sec-Fetch-Site: cross-site` was accepted
(200) and applied (display name changed on the disposable account). Browsers
attach cached Basic credentials to cross-site form submissions, so a page the
teacher opens while signed in to the dashboard can disable or reset students;
with P06-B2 it can reset every student's password.

Fix: refuse teacher POSTs whose `Origin` (or `Sec-Fetch-Site`) is not the
classroom's own origin, in the app or as a Caddy matcher in front of
`/api/teacher/*`; a CSRF token for the dashboard is the longer-term fix.

## Passed

- HTTPS: Let's Encrypt (YE1) certificate verifies, valid to 2027-03-11; HTTP → 308 HTTPS; student pages `Cache-Control: no-store`.
- Teacher boundary: `/classroom/`, `/classroom/progress.html` and `/api/teacher/*` return 401 without the teacher login; forged `X-Glon-Teacher` (with `X-Forwarded-For`/`X-Real-IP`) on 9 path variants and POST hash/create: all 401. `/api/sync` without a session: 401.
- Historical test accounts: 13 of 13 refused with their correct passwords (SRS6–SRS8 accounts, `s8pgrow`, `claudetest`, `srs5review`, `c1a`).
- Identity: `version.js` 75354b23…, `host.js` 7d6333fc…, `style.css` f6544007…, `student/app.js` 95b593a3… match the candidate record; all 40 tutorial assets byte-identical to commit 01d1f17a (`tutorial.html` 855fe1cd…).
- Player UX (signed out, live): `player-ux/ux02_check.py` 32/32 (seven situational cards, build-card encouragement absent and FSI 25 kept, word panel and stroke explorer at 720×450, 1440×900, iPhone 13); `player-ux/ux_check.py` 46/47 — the failure is the known instant-scripted-click stroke link at 720×450, superseded by ux02's realistic-pointer check. 70/70 prompt-role sidecars; no page errors.
- Account creation: valid 201, duplicate 409, invalid username 400; API login 200.
- Browser lesson flow: lesson `fsi-01-day-01` completed and 15 review cards graded in the browser; no page errors; "Synced." never shown with pending changes (3,646 samples) — but nothing reached the server because of P06-B1.
- Teacher dashboard: progress loads; the active / archived-disabled / all filter shows 6 / 225 / 231 during the test, matching the API.
- Management: edit display name 200; password reset — new password 200, old 401, existing sessions revoked; disable — login 401 and sessions revoked, listed as quarantined; enable — login 200.

## Failed checks (live_acceptance.py, 29/38)

B status reads Synced.; C server events = ledger (0 of 15), Again count, lesson completion stored; D lesson restore, grading after restore, server total = ledger — all P06-B1. G username spliced into SQL — P06-B2. G cross-site request applied — P06-B3.
(D's item and history restore checks passed only because both sides were empty; the script now requires non-empty data.)

## Future hardening (not blocking)

- No `Strict-Transport-Security` header on the classroom.

## Disposable account and cleanup

One disposable account (`p06x…`, recorded in the private work folder only) was
created through the teacher API, re-enabled briefly seven times for the P06-B1
diagnosis, and left **quarantined** with every session revoked (login 401).
Account counts afterwards: 5 active, 224 archived, 2 quarantined (pilot05 and
the disposable account), 231 total. No genuine account or progress row was touched.
Credentials were read from a private file and never logged or stored.

## Re-test after fixes

1. `pilot06/live_acceptance.py WORK` with a new disposable account — must pass 38/38 (B–D exercise P06-B1, G exercises P06-B2/B3).
2. `pilot06/sw_session_cache.py WORK` — no cached `/api/` entries, signed-in status.
3. `player-ux/ux02_check.py` and `ux_check.py` against the classroom.
Then close G13 condition 4.
