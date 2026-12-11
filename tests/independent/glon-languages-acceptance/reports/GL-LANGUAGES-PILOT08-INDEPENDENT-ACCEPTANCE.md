# GL-LANGUAGES-PILOT08-INDEPENDENT-ACCEPTANCE

Independent acceptance of classroom candidate `20261211-srs9-pilot-08`
(DeepSeek, commits `9303de3` and `48afe35` on the policy branch), served on the
isolated candidate port 9468 from `candidate-pilot-08/web`, backend
`glon-pilot-08-backend.service` (0 restarts). Tested 2026-12-11/12 from WSL
with disposable accounts only. Pilot-08 supersedes pilot-07, which was not
promoted.

**Classroom (ordinary browser) acceptance: PASS — pilot-08 may be promoted.**
All three pilot-06 corrections hold, the new `cloud.js` account-isolation
correction works in every scenario tested, existing browsers migrate, and
progress persists and restores.
**Installed-PWA acceptance: PASS in Chromium's own checks; installed-window
and iOS Safari behaviour not observed** (no display or WebKit here). This does
not block ordinary browser enrolment.
**Five-student enrolment: PASS once the live checks after promotion pass.**
G13 stays open until then.

## Identity and provenance

- Policy branch brought over by Git bundle; local `glon-languages-policy` is at
  `48afe355`.
- Bundle `pilot-08-pwa-candidate.tar.gz` sha256 `fbef73bc…` matches its record.
- The candidate serves exactly the committed files: all 9 entries of
  `pilot-pwa-01/SHA256SUMS` and all 15 served entries of
  `candidate-identity.json` match (the teacher page checked with the teacher
  login).
- `app-pilot-08-live.glon` (`3718679d…`) is byte-identical to pilot-07's live
  app; `app-pilot-08.glon` differs only in its port. No server change.
- The `pwa-01.patch` touches only `student/index.html`, `student/tutorial.html`,
  `student/cloud.js`, `version.js`, `deploy-meta.json` and the two
  `TESTED-BUILD.json` files, plus the new manifest and icons.
- The candidate backend runs with `--allow-file-read --allow-file-write`; the
  live service already does, so this is not a change.
- Runtime `glon-o2` (sha256 `196288e4…`), the accepted pilot runtime.

## Results

| Test | Result |
|---|---|
| `pilot06/live_acceptance.py` (unchanged, 75a881b4) via `pilot07/run_live_with_origin.py` | **36/38**, the same two assertion details as pilot-07 (below) |
| `pilot07/b2b3_probe.py` (B2 SQL, B3 origin) | **29/29** |
| `pilot07/sw_probe.py` (B1, upgrades from pilot-04/06, switching, offline) | **23/23** |
| `pilot08/isolation_probe.py` (new `cloud.js` correction, T1–T6) | **28/28** |
| `pilot08/pwa_probe.py` (manifest, icons, Chromium installability, pilot-07 → 08 update) | **25/25** |
| `srs7/isolation.py` (unchanged) via the shim | **38/38** |
| `player-ux/ux02_check.py preview` | **32/32** |
| Tutorial | 39 of 40 files identical to the committed tutorial; the page adds an install section (below) |

The two `live_acceptance.py` failures are unchanged from pilot-07 and are not
defects: "D fresh browser restores item states" differs only by an empty
`history: []` on each of the 15 card modes, where the server stores none (all
30 differences across two samples are of that kind; every scheduling field is
equal); "G manage username is not spliced into SQL" gets 400 from username
validation instead of the expected 404, with nothing changed. The assertions
were not changed.

## The account-isolation correction (isolation_probe.py)

Real Chromium against the candidate, five disposable accounts:

- **T1 shared browser.** A completes a lesson and signs out; B signs in on the
  same browser: B's server rows and visible profile hold nothing of A's; A
  signs in again and sees its lesson.
- **T2 unsaved progress at sign-out.** With A's lesson saves blocked, A
  completes a lesson (9 changes queued) and signs out; B signs in with saves
  unblocked: nothing reaches B, A's queue stays under A's key; when A signs in
  again the lesson reaches A's account.
- **T3 two tabs.** Tab 1 signed in as A; in tab 2, A signs out and B signs in;
  tab 1 then completes a lesson: nothing reaches B. Tab 1 shows "Cloud save
  pending — 11 changes will retry" and keeps the changes under A.
- **T4 progress made while signed out.** A lesson completed signed out, then
  C signs in for the first time: C's account receives nothing and the
  signed-out profile stays on the device as its own profile. This is the
  designed behaviour of the correction; see recommendations.
- **T5 returning pilot-06 student.** A browser already binding D to the
  profile D studied in (the state pilot-06 leaves): D keeps it and its
  progress reaches D.
- **T6 poisoned binding** (the state the old bug left): D and E bound to the
  same profile; E signs in and gets a fresh profile, none of D's progress
  reaches E, D's account is unchanged.

## PWA (pwa_probe.py)

Through a local proxy that makes the candidate a secure context:
- the manifest is served as `application/manifest+json` with name and short
  name "Glon Cantonese", id, start URL and scope `/student/`, display
  `standalone` (fallback `minimal-ui`) and theme colours;
- the four icons are PNGs of their declared sizes (192 and 512, `any` and
  `maskable`); the Apple touch icon and favicons are served; `index.html`
  carries the manifest link, theme colour and Apple metadata;
- Chromium's `Page.getAppManifest` reports no errors and
  `Page.getInstallabilityErrors` is empty;
- with the real pilot-07 worker in control and owning its cache, the pilot-08
  worker replaced it in the open tab within 1 s and deleted the pilot-07
  cache; only the pilot-08 cache remains and it holds no `/api/` entry.

Not observed here: an installed app window, `display-mode: standalone` in a
running app, iOS Safari's Add to Home Screen. DeepSeek's design lists the
physical-device checks (PWA-01 §7); they remain open and do not block ordinary
browser use.

## Tutorial

All screenshots and the video are unchanged and still match the player (no
player code changed). The page adds section 12, "Install Glon Cantonese as an
app" (Android, iPhone/iPad, desktop, shared devices), and renumbers "On a
phone" to 13. Its install steps match the manifest. Nothing in the tutorial
claims that progress made before signing in is uploaded.

## Recommendations (not blocking)

1. Add one sentence to the tutorial's sign-in section: sign in before
   studying; progress made before your first sign-in stays in that browser
   and is not added to your account (T4).
2. DeepSeek's documented residual limit stands: local profiles remain
   selectable on a shared browser, so someone at that browser can view
   another learner's offline progress. Cloud data is isolated.
3. The candidate database again holds the five genuine students as active
   accounts; quarantine them there or stop the candidate after promotion.
4. Physical-device PWA checks (iOS Safari and an Android install) before
   relying on the installed app.

## Disposable accounts (all quarantined)

The suite's `p06x…` account (password reset by the B2/B3 control), the
service-worker probe's two `p07sw…` accounts, the isolation probe's
`p08a…`–`p08e…`, and `srs7/isolation.py`'s `p08i0023iso1`, `p08i0023iso2`,
`p08i0023val-ok_88198`. After testing the candidate has 5 active accounts,
none of them test accounts. The genuine accounts were not modified (suite
check H).

## After promotion (closes G13)

On the live classroom with one disposable account, quarantined afterwards:
`run_live_with_origin.py` (only the two documented differences),
`pilot06/sw_session_cache.py` via the shim, `pilot07/b2b3_probe.py`,
`pilot08/pwa_probe.py`, `ux02_check.py`, file identities against
`candidate-identity.json`, tutorial hashes, and the five genuine accounts
unchanged.

## Credentials

The candidate teacher password came from the candidate's private file into a
local mode-0600 file and was not written to Git, OpenViking, logs or this
report.
