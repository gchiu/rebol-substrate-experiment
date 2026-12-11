# Classroom release candidate — 20261211-srs9-pilot-08

Status: candidate only; **NOT deployed**. Live classroom remains
`20261211-srs9-pilot-06` with public teacher mutations contained. This
candidate makes the student application installable as a PWA and fixes an
account-isolation defect found during the required isolation test.

## Identity

build:        20261211-srs9-pilot-08
base:         20261211-srs9-pilot-07 (B1/B2/B3 fixes)
live tree:    /var/tmp/glon-card-accounts-stage/candidate-pilot-08/web
candidate URL: https://160.30.240.168:9468/student/ (outer canto:test auth,
               self-signed staging certificate)
teacher credential: mode-0600 private file
  candidate-pilot-08/private-candidate-teacher.txt (not in this bundle)
version.js:   1c45e178...
sw.js:        1bdb36e0... (version only; /api/ still excluded)
host.js:      7d6333fc... (unchanged)
style.css:    f792b042...
student/app.js: 95b593a3... (unchanged)
student/cloud.js: 48ad914f... (account-isolation fix)
tutorial.html: 32920050... (tut-20261211d, install section)
manifest:     4e240833... (student/manifest.webmanifest)
icons:        icon-192 9ad1bf27…, icon-512 a5ec9cde…,
              icon-192-maskable 939b1371…, icon-512-maskable 8cd7a9c4…,
              apple-touch-icon 28e5ad41…, favicon.ico 60d32bfd…
app live:     3718679d... (app-pilot-08-live.glon, port 9455)
candidate DB: isolated copy, 5 active / 224 archived / 2 quarantined,
              0 temporary test accounts after the final reset; not deployed.
bundle:       docs/design/pilot-pwa-01/pilot-08-pwa-candidate.tar.gz

## PWA changes

- `/student/manifest.webmanifest`: id/start/scope `/student/`, standalone,
  Glon Cantonese, theme/background `#182235`, 192/512 any + maskable icons.
- 粵 icon set: 192/512 any, 192/512 maskable, 180 Apple touch, 16/32 favicon,
  favicon.ico.
- `student/index.html`: manifest, theme colour, favicon links, Apple touch
  icon and iOS standalone metadata.
- `student/tutorial.html`: “Install Glon Cantonese as an app” section with
  Android, iPhone/iPad and desktop instructions and the 粵 icon.
- Build version bumped to pilot-08; SW cache and asset URLs derive from it.
- `student/cloud.js`: PWA-A1 fix — a signed-in account never inherits the
  browser's previous local profile; stale shared bindings are repaired.

## Verification (detail in docs/design/GL-LANGUAGES-PWA-01.md)

- tests/pwa.js: 58/58 via Caddy 9468, 58/58 via the Glon host 9459, 58/58 on
  the final clean DB.
- Chromium manifest parse: `kStandalone`, student start/scope/id, 0 errors;
  `Page.getInstallabilityErrors` empty.
- SW update rehearsal: 8/8 (activation replaces the old cache; updated app
  boots offline).
- Tutorial: 20/20.
- Persistence 17/17 (`Synced.` after lesson and review), restore, offline,
  SW/API exclusion and old-cache migration: PASS.
- Account isolation A → B → A: 7/7; poisoned shared binding repair: 5/5.

## Not executed here

- **iOS Safari Add to Home Screen / standalone launch**: no iOS device and no
  Safari/WebKit runtime available; WebKit host libraries cannot be installed
  without root. Apple metadata is present and unit-checked, but the behaviour
  is not claimed as observed. This remains an acceptance item.
- **Installed standalone window**: this host has no display/Xvfb and cannot
  create an app window; Chromium's display-mode override is not honoured.
  The manifest parser reports standalone and zero installability errors, and
  the app contains no display-mode-dependent code. Device observation remains
  required.

## Deployment

Apply `app-pilot-08-live.glon` (port 9455), the changed web files, and restart
the staging backend. Do not copy the candidate DB. Production needs no Caddy
manifest header: the Glon HTTP host serves `.webmanifest` as
`application/manifest+json`. Remove teacher-mutation containment only after the
promoted app passes the same-origin/parameterisation checks. Then run
tests/pwa.js, tests/tutorial.js, the pilot-07 38-check/sign-in suite and the
B2/B3 negatives, record restart counts and tutorial hashes, and only then
enable the five students.
