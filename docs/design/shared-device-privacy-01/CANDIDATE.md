# Classroom release candidate — 20261211-srs9-pilot-09

Status: candidate only; **NOT deployed**. Live classroom remains
`20261211-srs9-pilot-06` with public teacher mutations contained. This candidate
fixes local offline progress visibility on a shared browser and fences stale
tabs, while keeping offline learning.

## Identity

build:        20261211-srs9-pilot-09
base:         20261211-srs9-pilot-08 (PWA + account isolation)
live tree:    /var/tmp/glon-card-accounts-stage/candidate-pilot-09/web
candidate URL: https://160.30.240.168:9469/student/ (outer canto:test auth,
               self-signed staging certificate)
teacher credential: mode-0600 private file
  candidate-pilot-09/private-candidate-teacher.txt (not in this bundle)
version.js:   35deeb50...
sw.js:        106a3f53... (build/cache version only; /api/ still excluded)
host.js:      7d6333fc... (unchanged)
style.css:    44840512...
student/app.js: 81ff1c29...
student/cloud.js: add76d93... (session fence, pending merge, offline unlock)
student/learner.js: 2373e3e9... (account-scoped storage + migration)
tutorial.html: bef516a9... (tut-20261211e, shared-device guidance)
manifest:     55fbae32...
app live:     25327974... (app-pilot-09-live.glon, port 9455)
candidate DB: isolated copy, 5 active / 224 archived / 2 quarantined after the
              final reset; temporary p09a/p09b/p09demo accounts removed; not
              deployed.
bundle:       docs/design/shared-device-privacy-01/pilot-09-shared-device-candidate.tar.gz

## Fix

- Profiles are stored per account (`glon-l3-profiles-v1:<sid>`) and migrated
  from the legacy array; the lowest session id owns a profile bound twice by
  the old shared-browser bug; unbound profiles stay in a hidden guest scope.
- Signing out shows no profile, lessons, review cards, due count or account
  name. The signed-in UI shows only the bound profile.
- A session marker, focus revalidation and a CSRF check on `/api/sync` stop a
  stale tab reading or writing through a session that now belongs to another
  student. The tab locks, keeps its queue and clears its display.
- Pending queues merge with the stored queue; a second tab/sign-out cannot
  erase unsynchronised rows.
- Offline unlock uses a PBKDF2 verifier; the password is not stored. Offline
  progress unlocks only for the saved account, then syncs when online.
- `/api/sync` now requires the session CSRF token like `/api/lesson`; old tabs
  must reload after deployment.

## Verification (detail in docs/design/GL-LANGUAGES-SHARED-DEVICE-PRIVACY-01.md)

- tests/pwa.js 58/58; tests/tutorial.js 20/20; PWA update 8/8.
- Persistence 17/17 with `Synced.` after lesson and review.
- Signed-out hiding PASS; A→B→A isolation PASS.
- Two tabs, one browser profile and one IP: A's tab locks when B signs in; B
  sees no A data; A's pending row survives and syncs after A returns; B's tab
  then locks.
- Stale-tab `/api/sync` with old/missing CSRF: 403.
- Legacy migration (including a poisoned shared binding): A keeps its profile,
  B gets a fresh one, guest data preserved, old key removed.
- Offline unlock: wrong password refused; correct password unlocks; sync after
  reconnecting. Temporary test accounts were removed.

## Not executed / open

- iOS Safari and installed standalone window checks (device required).
- Independent acceptance of pilot-07 38 checks, pilot-08 PWA and this
  candidate.
- Full tutorial frame review; d01/d02/d03/d27/d28/d29 were recaptured, other
  lesson/card screenshots are unchanged. G13 remains open.

## Deployment

Requires independent PASS first. Then back up the live DB and application,
apply the changed web files and `app-pilot-09-live.glon`, restart the backend,
and verify sign-in, sign-out hiding, shared-browser A/B isolation, stale-tab
lock, offline unlock/sync, PWA offline, tutorial 20/20 and teacher protections.
Do not copy the candidate DB. Old open tabs must reload after deployment
because sync now carries the CSRF token.
