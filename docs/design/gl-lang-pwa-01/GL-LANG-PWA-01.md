# GL-LANG-PWA-01 — Unified Glon Languages PWA

Date: 2026-12-24. Status: **candidate prepared and tested on an isolated replica;
not deployed. Awaiting Graham's approval** (and G13 tutorial verification at
deployment, because the tutorial's install section changes).
Base: live web tree of learn.tungjung.nz (build `20261216-srs9-pilot-12`, Mandarin
edition `20261218-mandarin-release-01`); branch from `bb15edcf`.

## 1. What already existed (pilot-08, GL-LANGUAGES-PWA-01)
- `/student/manifest.webmanifest`: "Glon Cantonese", id `/student/`, start URL and
  **scope `/student/`**, standalone, navy `#182235`; 192/512 icons with maskable
  variants, 180 px Apple touch icon, 16/32 px favicons and ICO (粵, Noto Sans HK Bold).
- `student/index.html`: manifest, icons, Apple meta tags.
- Site service worker `/sw.js` (scope `/`): static assets only, never `/api/`;
  the Mandarin edition has its own path-scoped worker.
- Missing: the Mandarin edition, the teacher classroom and authoring declared no
  manifest or icons; the scope excluded both; the icon and name were Cantonese-only.

## 2. Changes (24 web files; `make_candidate.py` regenerates them from live copies)
| File | Change |
|---|---|
| `student/manifest.webmanifest` | name and short name **Glon Languages**; description; **scope `/`** (Mandarin edition and classroom open inside the app); **id `/student/` unchanged**, so existing installs keep their identity; start URL `/student/`; icons `?v=20261224-pwa-01`; shortcut **Teacher classroom** → `/classroom/` |
| `student/icons/*` (8) | new **文** artwork, same files, sizes, colours and placement as the 粵 set (reproduced to within 0.4–3/255 mean difference before swapping the glyph); maskable glyph inside the safe zone |
| `favicon.ico`, `apple-touch-icon.png`, `apple-touch-icon-precomposed.png` (root, new) | so automatic fetches get 200 instead of 404 |
| `student/index.html` | asset versions, Apple title Glon Languages, `cloud.js` version |
| `courses/mandarin/student/index.html` | same manifest and icons (absolute URLs), Apple tags, `cloud.js` version |
| `classroom/index.html`, `author/index.html` | manifest, icons, Apple tags |
| `classroom/{progress,review,substitution,teacher}.html` | icons |
| `student/cloud.js`, `courses/mandarin/student/cloud.js` | **installed app only**: a student whose class uses the other edition is taken to it on launch (`location.replace(editionPath)`); never to the page already open. Browser behaviour unchanged |
| `sw.js` | never intercepts `/classroom/` or `/author/` (teacher basic-auth paths); cache version `20261224-pwa-01` |
| `student/tutorial.html` | install section: Glon Languages, 文 icon, other editions, teachers, iOS 16.4+ browsers; no offline promise |

No runtime, server, Caddy, database, API or dependency change. No new storage:
the service worker's existing static-asset cache is unchanged apart from the
teacher-path exclusion; `/api/` is never cached (tested).

## 3. Decisions
- **One identity across the site.** The site has one origin and editions are paths
  (`/student/`, `/courses/mandarin/`), so one manifest with scope `/` covers all
  of them, and any future edition under `/courses/…` automatically.
- **Keep id `/student/`.** Changing the id would make existing installs a different app.
- **Launch.** Start URL `/student/` (sign-in). The edition jump makes the installed
  app open the student's class edition; the classroom is one tap (CLASSROOM) or the shortcut.
- **Seyip stays private.** It exists only on the password-protected preview origin
  (`preview.canto.tungjung.nz`), a different origin, so it cannot be part of this
  app without being published on learn.tungjung.nz. When Seyip is released as a
  course edition (course_editions + enrolment, as Mandarin is), it falls inside
  scope `/` and needs no PWA change. The preview origin is not made installable:
  its manifest and icons would sit behind basic auth, which browsers do not send
  for manifest fetches by default and which iOS home-screen apps handle poorly.
  The preview's automatic-fetch conflict was fixed separately (Seyip pages declare
  an inline icon, commit `b1f47b93`).

## 4. Tests (isolated replica; synthetic accounts only)
Replica: production runtime, live app and web tree (hard links, with the 24
candidate files as separate copies; live files verified unchanged), fresh
database, two synthetic students (Cantonese class; Mandarin-speakers class with
supplementary access) created with the roster tool, the replica's own teacher
login. Browser: full Chromium (new headless mode, which fetches icons), its own
login handling (DevTools `Fetch.authRequired` counts login boxes), reached as
`https://learn.tungjung.nz` through a loopback CONNECT proxy (`map_proxy.py`) with
the replica certificate pinned, so origin and cookie checks behave as in production.

`test_pwa_unified.py`: **37/37** (`evidence/run4.txt`), including:
- manifest parses with no errors and Chromium reports **installable** from
  `/student/`, `/courses/mandarin/student/` and `/classroom/`, all with the same
  name, id, scope and start URL;
- manifest icons, `/favicon.ico` and Apple touch icons: 200 without credentials;
- no 401 on any page or automatic request; students see no login box; the teacher
  sees exactly one (first visit);
- sign-in and compulsory password change; **relaunch** (browser closed and reopened)
  keeps the student signed in (cookie Secure, HttpOnly, SameSite=Lax, 1-hour expiry);
- audio plays in both editions; Cache Storage holds no `/api/` response;
- installed-app launch: Mandarin-class student at `/student/` → Mandarin edition;
  Cantonese-class student on the Mandarin page → `/student/`; own edition: stays;
  in a browser nothing changes (display-mode forced in the page, because headless
  Chromium cannot open an app window);
- teacher API works in the classroom; a student session gets 401 on it.

## 5. Found while testing
1. **Teacher pages and the site service worker (pre-existing).** The classroom
   page registers `/sw.js` (scope `/`). With the worker installed, `/classroom/`
   failed with `ERR_INVALID_AUTH_CREDENTIALS` and no login box: the worker fetched
   the page itself, and a worker cannot show a login box. **Fixed** by the `sw.js`
   exclusion (`evidence/repro2.txt`, step 1: one login box, 200).
2. **After a browser restart, still failing in headless Chromium** while any site
   worker is registered, even with credentials supplied up front; with the worker
   unregistered or blocked, 200 every time. Playwright documents that its
   credential and routing handling does not see service-worker traffic, so this
   may be a test-harness limit. **Not resolved here; needs a desktop check (§7).**
3. The replica tool binds its accounts Caddy to all interfaces (reachable from the
   internet, like production's 9456). Rehearsal replicas made with `--db copy`
   held copies of real accounts while they ran; all are stopped. Belongs to
   GL-LANG-OPS-JAN27.

## 6. Not tested here
Real devices: iPhone/iPad Safari (Add to Home Screen, launch without Safari UI,
文 icon and title, sign-in once inside the app, audio, relaunch), Android Chrome
(install, WebAPK icon, Teacher classroom shortcut, basic-auth prompt inside the
app), desktop Chrome/Edge (install, relaunch). WebKit cannot run on the VPS.

## 7. Before production (approval)
1. Desktop check of §5.2 on today's production (1 minute): in Chrome, open
   learn.tungjung.nz/student/, close Chrome completely, reopen, go to
   learn.tungjung.nz/classroom/. A login box → fine. An error page → the
   service-worker scope needs narrowing (a further change; ask first).
2. Approve the candidate; deploy the 24 files with the usual backup of the
   replaced files (no restart needed: static files), then G13 tutorial verification.
3. Live checks: `test_pwa_unified.py` against learn.tungjung.nz with two
   synthetic accounts created and then deactivated, or read-only manifest,
   icon and installability checks only; then the device checks in §6.
Rollback: restore the 21 replaced files from the backup and leave the three new
root icons (harmless). Clients pick up the restored worker on their next load.
Existing installs: Android and desktop pick up the new name and icon from the
manifest; iOS keeps the name and icon from when the app was added (re-add to update).
