# GL-LANGUAGES-PWA-01

Date: 2026-12-11
Status: **candidate `20261211-srs9-pilot-08` prepared and tested; not deployed.
Live remains `20261211-srs9-pilot-06` with teacher mutations contained.
Independent acceptance and the iOS/standalone device checks remain open.
Promotion was paused on 2026-12-11 when shared-device local-progress visibility
was found; pilot-09 superseded this candidate and was deployed on 2026-12-12.
See `GL-LANGUAGES-PILOT09-PROMOTION-01.md`. Physical-device PWA testing remains
a separate gate.**
Policy: `docs/GLON-LANGUAGES-RELEASE-POLICY.md`
Candidate evidence: `docs/design/pilot-pwa-01/`

## 1. Objective

Make the accepted Cantonese classroom installable as a Progressive Web App
without migrating to `GLON-WEB-FOUNDATION`, without changing the runtime or the
frozen S1 substrate, and without touching the current acceptance candidate.

Required: manifest and stable id; Glon Cantonese name; standalone display;
student-only scope and start URL; 192/512 icons with maskable variants; Apple
touch icon and iOS metadata; favicon and theme colours; installation guidance
in the student tutorial. The icon is the traditional character **粵**.

## 2. What was added

| Item | Value |
|---|---|
| Manifest | `/student/manifest.webmanifest` |
| Application id | `/student/` |
| Name / short name | `Glon Cantonese` |
| Start URL / scope | `/student/` (student application only) |
| Display | `standalone`, with `minimal-ui` as `display_override` fallback |
| Colours | `theme_color` and `background_color` `#182235` |
| Icons | 192×192 and 512×512 PNG, `any`; 192×192 and 512×512 PNG, `maskable` |
| Apple | 180×180 `apple-touch-icon`, `apple-mobile-web-app-capable=yes`, status-bar `default`, title `Glon Cantonese` |
| Favicon | 16×16 and 32×32 PNG, plus a 32×32 PNG-in-ICO |
| Document metadata | `<link rel="manifest">`, `theme-color`, description, icon links |
| Tutorial | New section “Install Glon Cantonese as an app” (Android, iPhone/iPad, desktop), asset version `tut-20261211d` |
| Build | `20261211-srs9-pilot-08`; SW cache `glon-static-20261211-srs9-pilot-08` |

The service-worker scope remains `/` because shared runtime assets
(`/lexicon.json`, `/libs/*`, `/audio/manifest.json`, `/glon.wasm`) sit outside
`/student/`. The manifest scope is `/student/`, so the manifest is student-only
even though the worker can cache the shared static assets the classroom loads.
`/api/` is still never cached. The worker is unchanged except for the version.

The 粵 icon is gold `#f2c14e` on navy `#182235`, rendered from Noto Sans HK
Bold (SIL OFL). The font is not shipped; only the raster icons are.

## 3. Candidate identity

| Item | Value |
|---|---|
| Build | `20261211-srs9-pilot-08` |
| Base | `20261211-srs9-pilot-07` (B1/B2/B3 fixes) |
| Tree | `/var/tmp/glon-card-accounts-stage/candidate-pilot-08/web` |
| URL | `https://160.30.240.168:9468/student/` (outer `canto` auth, self-signed) |
| Bundle | `docs/design/pilot-pwa-01/pilot-08-pwa-candidate.tar.gz` |
| Bundle SHA-256 | `fbef73bc2a72df16c5121f6d23f4d968b597249f31faa0bbec7f4263930db484` |
| `version.js` | `1c45e178…` |
| `sw.js` | `1bdb36e0…` |
| `student/cloud.js` | `48ad914f…` (account isolation) |
| `student/tutorial.html` | `32920050…`, `tut-20261211d` |
| `student/manifest.webmanifest` | `4e240833…` |
| `app-pilot-08-live.glon` | `3718679d…` (port 9455) |

Full hashes: `docs/design/pilot-pwa-01/candidate-identity.json` and
`candidate-pilot-08/SHA256SUMS`. The bundle contains the changed files,
the patch, the tests and the evidence; it contains no passwords, database or
certificate key.

## 4. Account-isolation defect found and fixed

The required account-isolation test found a real defect in the login path that
also exists in pilot-06 and pilot-07:

- the login form called `pullMerge(true)` immediately after `/api/login`;
- `linkedProfile()` had no binding for the new account, so it fell back to the
  browser's **active** local profile — the previous student's profile;
- it then bound the new account to that profile and uploaded its lessons to the
  new account. On a shared browser, student B inherited student A's completed
  lesson and review state in B's cloud account.

Fix in `web/student/cloud.js` (no server, schema or scheduler change):

1. a signed-in account with no binding gets a **fresh** profile;
2. the signed-in account's profile is kept as the active profile;
3. a stale binding that points at another account's profile is discarded and
   rebound, repairing browsers already carrying the old state.

Evidence:
`docs/design/pilot-pwa-01/isolation.txt` (A → B → A: B has no progress, A is
restored, none of A's rows reach B) and
`docs/design/pilot-pwa-01/stale-binding.txt` (a deliberately poisoned shared
binding is repaired). The candidate database was reset after testing; the
temporary test accounts were removed.

Residual limit: local device profiles remain listed in the profile selector by
design, so a person with physical access to a shared browser can switch to
another local profile and see its offline progress. Cloud progress and cloud
writes are isolated per account. The pilot guidance is to sign out on shared
devices; this is recorded rather than silently changed.

## 5. Verification

All results are against the candidate at `https://127.0.0.1:9468` (Caddy test
edge) and `https://127.0.0.1:9459` (the Glon HTTP host, the production static
path). The candidate edge uses a self-signed staging certificate and an outer
`canto` basic-auth prompt; those are staging artefacts, not part of the app.

| Suite | Result | Evidence |
|---|---|---|
| `tests/pwa.js` via Caddy 9468 | **58/58** | `pwa-test.txt` |
| `tests/pwa.js` via Glon host 9459 | **58/58** | `pwa-test-backend.txt` |
| `tests/pwa.js` clean-DB rerun | **58/58** | `pwa-test-final.txt` |
| Service-worker update rehearsal | **8/8** | `update.txt` |
| `tests/tutorial.js` | **20/20** | `tutorial.txt` |
| Lesson + review persistence | **17/17**, `Synced.` twice | `persistence.json` |
| Fresh-browser restore | PASS | `restore.txt` |
| SW scope, API exclusion, old-cache migration | PASS | `sw-test.txt` |
| Offline reload | PASS | `offline.txt` |
| Account isolation A → B → A | **7/7** | `isolation.txt` |
| Poisoned shared-profile repair | **5/5** | `stale-binding.txt` |

Manifest checks included:

- Chromium `Page.getAppManifest` parsed the manifest with `display:
  kStandalone`, start URL `…/student/`, scope `…/student/`, id `…/student/`,
  and **no errors**;
- `Page.getInstallabilityErrors` returned an empty list;
- every required icon returned 200 `image/png` at its declared size, was
  opaque to its edges, and contained the 粵 mark;
- the manifest and icons are cached for offline use, and `/api/` entries are
  absent from Cache Storage;
- the tutorial's install section and in-page anchor resolve.

The application-update rehearsal serves the candidate root on a loopback
origin, changes the worker's cache version, and observes `controllerchange`,
deletion of the old cache, creation of the new cache, and an offline boot of
the updated application. It does not touch the candidate tree.

## 6. Installation guidance (also in the tutorial)

- **Android, Chrome:** open `https://learn.tungjung.nz/student/`, menu **⋮** →
  **Install app** (or **Add to Home screen**), launch from the gold 粵 icon.
- **iPhone/iPad, Safari:** Share → **Add to Home Screen** → **Add**. Safari is
  required; other iOS browsers cannot add a home-screen web app.
- **Desktop, Chrome or Edge:** install icon in the address bar, or menu →
  **Install Glon Cantonese**.
- **Shared devices:** sign out when finished; use your own account.

## 7. iOS and standalone display — not executed here

Chromium's manifest parser and installability checks pass, but this Linux host
cannot observe an installed window:

- no display/X server and no Xvfb, so a headed installed/app window cannot be
  opened;
- Chromium's headless shell does not create app windows; the full Chrome binary
  lacks desktop libraries that cannot be installed without root;
- the DevTools `Emulation.setEmulatedMedia` display-mode override is not
  honoured by this browser build;
- the Playwright WebKit runtime cannot launch because host libraries are
  missing and there is no root.

The application has no `display-mode`-dependent CSS or JavaScript (the only
`standalone` match is a prompt-layout class), so standalone behaviour is not
expected to differ from the tested mobile viewport. That is an argument, not a
device observation.

**iOS Safari remains an explicit acceptance item.** On a physical iPhone or
iPad, verify: Add to Home Screen from Safari; launch without Safari chrome;
粵 icon and “Glon Cantonese” title; sign in; complete a card; relaunch and see
the saved progress; one online load then airplane-mode relaunch opens the app
shell; deploy-update relaunch picks up the new cache; sign out A and sign in B
shows no A progress.

## 8. Deployment plan (after independent PASS)

The candidate also contains the pilot-07 security fixes (B1/B2/B3), so one
promotion closes both candidates.

1. Stop the candidate verification services (9459 backend, 9468 Caddy) and
   keep the candidate tree as the rollback/source record.
2. Apply `app-pilot-08-live.glon` as the live app (port 9455) and the changed
   web files: `version.js`, `sw.js` (version only), `student/index.html`,
   `student/manifest.webmanifest`, `student/icons/*`, `student/tutorial.html`,
   `student/cloud.js`, `deploy-meta.json`, `student/tutorial/TESTED-BUILD.json`.
   Do **not** copy the candidate database.
3. Restart `glon-accounts-staging.service`. No runtime rebuild and no Caddy
   manifest header are required in production: `glon_http.c` already serves
   `.webmanifest` as `application/manifest+json` (verified on 9459).
4. Remove the live teacher-mutation containment only after the same-origin and
   parameterised-mutation checks pass against the promoted app.
5. Run `tests/pwa.js`, `tests/tutorial.js`, the pilot-07 38-check/sign-in suite
   and the B2/B3 negative tests against the promoted origin; record the
   tutorial asset hashes and restart counts.
6. Enable the five genuine student accounts only after all of the above.

The service-worker cache name changes with the build, so installed clients pick
up the new assets and purge old caches on activation (rehearsed in
`update.txt`).

## 9. Rollback

- Live pilot-06 remains untouched while the candidate is evaluated.
- Rollback before promotion: stop the candidate units, delete nothing.
- Rollback after promotion: restore the pre-deployment web tree, app file,
  Caddyfile and database snapshot recorded at deployment; the pilot-06 tree and
  `backups/Caddyfile.pre-pilot07-containment-20261211T035227Z` remain available.
- Candidate services and the self-signed certificate are temporary and must be
  removed after acceptance.

## 10. Gate status

- G13: tutorial verified 20/20 against this build (`tut-20261211d`) but remains
  **open** until promotion and independent verification, per policy §13.
- Independent acceptance of pilot-07's 38 checks is still required; pilot-08
  regression-tested the same security behaviour and adds PWA/account changes.
- The five-student enrolment remains blocked on independent PASS and
  deployment, not on `GLON-WEB-FOUNDATION`.
