# GL-LANGUAGES-PILOT09 — independent acceptance (candidate)

Date: 2026-12-12. Reviewer: Claude (independent of the implementer, DeepSeek).
Candidate: `20261211-srs9-pilot-09`, port 9469 (staging basic auth, self-signed
certificate), backend `glon-pilot-09-backend` on 9460.
Source: `integration/glon-languages` at dc05f15d (pilot-09 commits c79a9c6,
3b1f4e6, fd573a6; dc05f15d records retirement of earlier candidates).

## Decision

**PASS for ordinary-browser classroom enrolment**, provided pilot-09 is deployed
together with the updated tutorial at f85c557c (`tut-20261212a`, gate G13; see
"Tutorial" below). Installed-app (PWA) behaviour on physical devices — iOS
Safari home-screen, installed window — remains unobserved and, as instructed,
does not block browser enrolment.

## Provenance

- Bundle `pilot-09-shared-device-candidate.tar.gz` (sha256 622d36dc…) matches
  its recorded checksum; all 18 entries of its SHA256SUMS and all 16 files in
  `web-changed/` match what the candidate serves over HTTPS.
- The running backend loads `app-pilot-09.glon` (5483c26f); the file to be
  deployed live, `app-pilot-09-live.glon` (25327974), differs only in the listen
  port (9460 → 9455).
- Runtime: `/var/tmp/glon-srs9-runtime/glon-o2`, unchanged from pilot-08.

## Results

| Check | Result |
|---|---|
| `pilot06/live_acceptance.py` (unchanged, 75a881b4) via the Origin shim | 34/38 as written; see note 1 |
| same suite via `pilot09/run_scoped_state.py` (account-scoped local-state reader only) | 35/38; with the known `[]`/`null` history detail and the concurrent-run H artefact, equivalent to pilot-08's 36/38 (note 1) |
| `pilot09/privacy_probe.py` (new, P1–P7) | **58/58** |
| `pilot07/b2b3_probe.py` (B2 SQL, B3 Origin), run alone | **29/29** |
| `pilot07/sw_probe.py` (B1 /api never cached, upgrades from pilot-04/06, switching, offline) | **23/23** (note 2) |
| `srs7/isolation.py` (unchanged) via the shim | **38/38** |
| `pilot08/pwa_probe.py` with the real pilot-08 worker as the old version | **25/25** (note 2) |
| `player-ux/ux02_check.py pilot` via `pilot09/run_ux02_signed_in.py` | 25/26, and the one failure passes 7/7 on a fresh account (note 3) |
| `tools/check_tutorial.py` on the candidate tree with the new tutorial | **12/12** |
| Candidate backend | 0 restarts in 8 h, RSS 43 MB, no 5xx in the access log |

Note 1. Pilot-09 deliberately removed the single global profile key
`glon-l3-profiles-v1`; the unchanged suite reads local state from it, so its
three fresh-browser D checks saw an empty profile. Re-run with only that reader
changed to the app's signed-in profile: D history (15/15 events) and lesson
completion pass; D item states differ only in `history: [] (local) vs null
(server)` on all 15 item modalities — the same harmless detail as pilot-07/08,
confirmed field by field with `pilot07/d_restore_diag.py`. G (400 instead of
404 for a crafted username) is unchanged from pilot-07/08. H counted 10 active
accounts because the privacy probe's five accounts were active at the same
time; the five genuine copies were verified separately (below).

Note 2. Two probe adaptations, neither weakening a check: `sw_probe.py` now
sends the session's own CSRF token on `GET /api/sync`, which pilot-09 requires
(stale-tab fence), and B's check now also requires HTTP 200 so a refused request
cannot pass vacuously; `pwa_probe.py` takes the expected build name from
`GLA_BUILD` (default pilot-08) instead of hard-coding it.

Note 3. The UX check runs its situational cards first on the same account,
leaving lesson 1 at slide 20; the signed-in player resumes there and the
forward-only navigator cannot reach slide 6 for the first viewport. On a fresh
account the 720×450 character suite passes 7/7. Pilot-09 hides lessons when
signed out, so the UX check must run signed in; the wrapper creates its account
through the authenticated teacher route.

## Shared-device privacy (privacy_probe.py)

- **P1** fresh browser, desktop and phone: locked "Sign in to study", no lesson
  circles, no profile, sign-in form offered.
- **P2** shared phone browser A → sign out → B → A: after sign-out nothing of A
  is visible (no name, username, lessons, profile); B sees only B's profile and
  B's server rows are empty; A sees its completed lesson again.
- **P3** A completes a lesson with saves failing (503), signs out with 9
  changes pending: nothing visible; B signs in: nothing of A's reaches B; A's
  queue stays under A; A signs in again: the lesson reaches A and the queue
  empties.
- **P4** two tabs, saves blocked in every tab: tab 1 (A) holds 11 real pending
  changes; in tab 2 A signs out and B signs in: tab 1 locks and shows nothing;
  A's queue survives; A's lesson is not delivered while locked; A's old CSRF
  token under B's cookie is refused for `GET /api/sync` and `PUT /api/lesson`
  (403), as is a missing token; nothing reaches B. A signs in again on tab 1:
  the queued lesson reaches A, tab 2 locks, B stays empty.
  (DeepSeek's own stale-tab evidence recorded "pending 0", so it did not test
  queue survival; this probe does.)
- **P5** Back after signing out from another page shows nothing of A.
- **P6** legacy single-array storage with a poisoned shared binding: signed out,
  neither the legacy nor the guest profile is visible; the guest profile is
  kept in the guest scope; the old global key is removed; F (lower id) keeps the
  legacy profile and its lesson; G gets a fresh profile and its server is empty.
- **P7** offline (service worker through a local secure-context proxy): the
  page loads locked and anonymous; a wrong password and another student's
  password are refused; the correct password unlocks C's progress; Sync after
  reconnecting reports "Synced." and the lesson is on the server. The stored
  verifier holds only salt, hash, iterations and time — never the password.

## Tutorial (frame review and G13)

DeepSeek's candidate tutorial (bef516a9, `tut-20261211e`) is accurate in its
text and six recaptured shared-device screenshots, but it kept two of my
pilot-06 assets that pilot-09 made wrong:

- the walkthrough video's opening (0:00–0:05) and home frames showed a
  signed-out page with all lessons, "Learner 1" and New/Export/Import, and the
  page said the video came from pilot-09;
- the phone screenshot `m01-home` showed the same pre-pilot-09 signed-out page.

I re-recorded both against the candidate (tutorial tooling only; the player was
not changed) and committed the result as **f85c557c** (`tut-20261212a`):
DeepSeek's pilot-09 page and screenshots, the new video (captions unchanged)
and phone Learn page, and the capture dates. All 24 caption frames and all 37
images were reviewed against pilot-09; `check_tutorial.py` 12/12; the
assertions of `tests/tutorial.js` were checked directly (15/15 required
headings, 37 images, 1280×900, 77.04 s, 23 cues) because Node is not available
here — DeepSeek runs it after installation.

## Deployment conditions

1. Deploy the pilot-09 web files and `app-pilot-09-live.glon` as planned in
   GL-LANGUAGES-SHARED-DEVICE-PRIVACY-01, **with the tutorial from f85c557c**
   (`integrations/glon-languages-tutorial/tools/install.sh <web root> --apply`),
   without the candidate database, after a fresh live backup.
2. Restart the backend; open tabs must reload because `/api/sync` now needs
   CSRF.
3. Disable the five copied genuine accounts on the candidate, or stop it: their
   real passwords work on port 9469 for anyone with the staging site login.
4. Then the live checks: sign-in, sign-out hiding, two-student isolation,
   stale-tab lock, offline unlock and sync, PWA, tutorial identity, and the five
   genuine accounts unchanged.

## Limitations (not blocking)

- Local progress remains readable through browser developer tools on a shared
  device (DeepSeek's documented boundary; at-rest encryption deferred).
- iOS Safari, installed standalone windows and real phones not observed.
- `tests/tutorial.js` not executed here (no Node).

## Accounts

All disposable accounts on the candidate are quarantined (prefixes `p09q`,
`p09s`, `p09r`, `p09b`, `p09w`, `p09i`, `p09p`, `p09u`, `p09v`, and tutorial
`demo.09d917`, `demo.555ea8`, `demo.7d5511`); the suite's `p06x…` account was
re-enabled and quarantined again by the B2/B3 probe. The candidate ends with 5
active accounts (the genuine copies), 224 archived, 27 quarantined. The live
classroom was not touched.
