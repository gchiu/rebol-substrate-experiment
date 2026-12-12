# GL-LANGUAGES-SHARED-DEVICE-PRIVACY-01

Date: 2026-12-11
Status: **candidate `20261211-srs9-pilot-09` prepared and tested; NOT deployed.
Live remains `20261211-srs9-pilot-06` with teacher mutations contained.
Independent acceptance is required before deployment. G13 remains open.**
Policy: `docs/GLON-LANGUAGES-RELEASE-POLICY.md`
Evidence: `docs/design/shared-device-privacy-01/`

## 1. Finding and objective

Pilot-08 resolved cloud-account isolation, but independent acceptance found
that locally stored offline progress was still visible across accounts on one
browser profile:

- the learner profile selector listed every local profile;
- signing out still displayed the last local profile's lessons and review;
- two tabs could write the same local profile array, and a second tab signing
  out could erase another tab's unsynchronised queue;
- a stale tab could still call `/api/sync` with the new session cookie and pull
  the new student's rows into its old profile.

Sharing a computer between two students — particularly a married couple — is a
supported use case. The objective is:

- show only the authenticated student's data;
- hide all personal progress when signed out;
- preserve unsynchronised progress for its originating account;
- stop stale tabs displaying or modifying another student's progress;
- keep the same rules in the installed PWA;
- preserve offline learning;
- assess local encryption and offline reauthentication;
- test two students on one computer, browser profile and IP address.

No pending learning progress may be deleted to achieve isolation.

## 2. What changed in pilot-09

### 2.1 Account-scoped local storage

`learner.js` now stores learner profiles under a per-account key
`glon-l3-profiles-v1:<studentId>` (and the active profile under
`glon-l3-active-v1:<studentId>`). The old single array is split on first load
by the existing cloud binding keys:

- a profile bound to one account is moved to that account's scope;
- if the legacy shared-browser bug bound one profile to two accounts, the
  lowest session id owns it and the other account creates a fresh profile on
  its next sign-in;
- unbound profiles are preserved in the hidden `guest` scope;
- the old global key is removed only after every target write succeeds.

`saveProfile(profile)` merges one profile by id, so a tab no longer writes the
whole profile array. The profile selector and New/Import controls are hidden
for accounts; only the bound profile is displayed. Other accounts' data is
never loaded into the page.

### 2.2 Signed-out and locked views

When there is no authenticated account, the Learn page renders a lock notice,
hides the profile box, empties the unit list, sets due counts to zero and
blocks lesson/review entry. The Cloud account panel remains the sign-in path.
A lock event also closes a lesson and clears the review area, so a stale tab
cannot keep showing cards.

The signed-out page does not show the last account's name, lesson titles or
progress. The old local copy remains stored under its account key but is not
read or rendered.

### 2.3 Stale-tab fence

- A session marker (`glon-cloud-session-v1`, with account id and tab id) is
  written on sign-in and offline unlock. Other tabs listen for `storage`
  changes; when the marker names a different account, they lock immediately
  and clear the display.
- On focus/visibility and before pulls/flushes, the tab revalidates
  `/api/session`. A different or missing student locks the tab.
- `/api/sync` now requires the session CSRF token, just like `/api/lesson`
  already did. A stale tab's old CSRF token under the new session cookie is
  rejected with **403** before any row is read. The tab then locks and keeps
  its queue. Normal pilot-09 clients send the token on every API call.
- The server check is deliberate defence in depth: it closes the race where a
  tab checks the session and the cookie changes before the pull.
- A page restored from the back/forward cache reloads through the session check
  instead of trusting the restored DOM.

### 2.4 Pending progress is merged, never discarded

`persistPending()` merges this tab's queue with the stored queue and removes
only rows this tab actually synced or quarantined. A second tab that loaded an
older queue, or signs out with an empty in-memory queue, can no longer erase
another tab's unsynchronised rows. Sign-out, lock and account switching keep
the per-account pending key.

### 2.5 Offline reauthentication

A successful online sign-in derives a PBKDF2-SHA256 verifier (210,000
iterations, random 16-byte salt) and stores only the verifier and the last
account id. The password is never stored.

On an offline reload the application shows no progress. If a verifier exists,
it offers “Continue with the account saved on this browser”; the student must
enter the password to unlock that account's local profile. Wrong passwords are
refused. Unlocked offline study keeps pending rows under the account key; when
the connection returns, the app revalidates the session, then pulls and flushes.

Offline unlock is unavailable if the student signed out (sign-out removes the
verifier and last-account marker), if the browser is a new profile, or if the
student has not signed in online once since this build.

## 2.6 Candidate identity

| Item | Value |
|---|---|
| Build | `20261211-srs9-pilot-09` |
| Base | `20261211-srs9-pilot-08` (PWA + cloud-account isolation) |
| Tree | `/var/tmp/glon-card-accounts-stage/candidate-pilot-09/web` |
| URL | `https://160.30.240.168:9469/student/` (staging auth, self-signed) |
| Bundle | `docs/design/shared-device-privacy-01/pilot-09-shared-device-candidate.tar.gz` |
| Bundle SHA-256 | `622d36dc1ed2caee495c5feab694044d6a423a56d9f2c8f3e7d6cefadc248fb5` |
| `student/cloud.js` | `add76d93…` |
| `student/learner.js` | `2373e3e9…` |
| `student/app.js` | `c9e81acc…` |
| `student/tutorial.html` | `bef516a9…`, `tut-20261211e` |
| `app-pilot-09-live.glon` | `25327974…` (port 9455) |

Full hashes: `candidate-identity.json` and `candidate-pilot-09/SHA256SUMS`.
The bundle contains the changed files, tests and evidence; no passwords,
database or certificate key.

## 3. Isolation model and boundary

| Data | Where it lives | Who can see it in the app |
|---|---|---|
| Account profile, lessons, SRS items | `glon-l3-profiles-v1:<sid>` | only that account's tab |
| Pending unsynced rows | `glon-cloud-pending-v1:<sid>` | only that account's tab |
| Session marker (id/name/tab) | `glon-cloud-session-v1` | used for cross-tab locking |
| Offline verifier (salt + PBKDF2) | `glon-offline-auth-v1:<sid>` | only the offline unlock prompt |
| Guest/legacy profiles | `glon-l3-profiles-v1:guest` | not rendered |
| Cloud rows | server DB | session + CSRF; per-account API |

The boundary is the browser profile: two students sharing one browser profile
are separated by the app, but a user with access to the browser's developer
tools can read localStorage. A personal OS/browser profile remains the stronger
boundary and is now stated in the tutorial.

A signed-in session that is left open is still usable by the next person at
that browser until sign-out, as with any website. The tutorial asks students to
sign in before studying, use a personal browser profile where possible and sign
out when finished.

## 4. Encryption assessment

Offline reauthentication is appropriate now and is implemented. Local data
encryption is **not** added in this candidate:

- encrypting localStorage with a key stored in the same origin does not stop a
  user with developer tools; it only obscures the data;
- password-derived encryption would require asynchronous encrypted load/save
  in the learner store and an unlock on every new tab or installed-app launch.
  That is a larger storage-format change and belongs in shared infrastructure,
  not a privacy hotfix;
- the practical controls for this pilot are account-scoped storage, a hidden
  signed-out view, stale-tab locking, the server-side session fence, offline
  reauthentication and personal browser profiles.

If the foundation later adds an encrypted learner store, the verifier and
unlock flow here can seed it; the current plaintext profiles can be migrated
once and re-encrypted at that point.

## 5. Reuse in GLON-WEB-FOUNDATION

The solution should become reusable infrastructure. Extract, without migrating
this release now:

1. **Account-scoped learner store** — per-account keys, save-one-profile merge,
   legacy migration and the guest scope.
2. **Session fence** — session marker, tab binding, focus revalidation and the
   CSRF/account check on read and write endpoints.
3. **Offline unlock** — password-derived verifier, no stored password, and a
   clear signed-out/no-verifier state.

These are generic to any Glon web app with local offline data and accounts.
The pilot keeps them app-local to avoid a GLON-WEB-FOUNDATION migration in this
release, as instructed.

## 6. Verification

All tests ran against the candidate at `https://127.0.0.1:9469` (Caddy test
edge) and `https://127.0.0.1:9460` (the Glon host). The candidate DB was reset
to the clean 5 active / 224 archived / 2 quarantined copy after testing; the
temporary accounts `p09a`, `p09b` and `p09demo` were removed.

| Suite | Result | Evidence |
|---|---|---|
| `tests/pwa.js` (manifest, icons, offline, SW/API) | **58/58** | `pwa.txt` |
| `tests/tutorial.js` | **20/20** | `tutorial.txt` |
| PWA update rehearsal | **8/8** | `update.txt` |
| Lesson/review persistence | **17/17**, `Synced.` twice | `persistence.json` |
| Signed-out hiding (fresh and after sign-out) | PASS | `signed-out.txt` |
| A → B → A cloud/local isolation | PASS | `isolation.txt` |
| Stale tab on account switch | PASS | `stale-tab.txt` |
| Stale-tab server fence | **403** with old/missing CSRF | `csrf-fence.txt` |
| Legacy migration + poisoned binding | PASS | `migration.txt` |
| Offline unlock (wrong/right password, sync) | PASS | `offline-unlock.txt` |
| Back/forward-cache restore after sign-out | PASS (locked, no name) | `bfcache.txt` |

Key stale-tab result: A's tab locked when B signed in; B saw no A data; A's
pending row survived B's sign-in; A's tab synced it after signing back in; B's
tab then locked and showed no A data. Both tabs were in one browser context,
one browser profile and one IP address (the same shared-machine conditions).

The tests are in `docs/design/shared-device-privacy-01/tests/`; they take
`SHARED_BASE`, `SHARED_USER_A`, `SHARED_USER_B` and `SHARED_PASS` from the
environment and contain no credentials.

## 7. PWA and standalone

The manifest, icon set, standalone display, offline shell and update path are
unchanged from pilot-08 except the build/cache version. `tests/pwa.js` passes
58/58, the update rehearsal passes 8/8, and the signed-out/offline unlock
screens are part of the same application code the installed PWA runs. The
installed window's display-mode and iOS Safari behaviour still require a
physical device check; that remains open from PWA-01.

## 8. Tutorial and G13

The tutorial adds the required shared-device guidance: sign in before studying,
prefer a personal browser profile, sign out when finished, and note that
offline progress stays with the account and is hidden when signed out.

Tutorial asset version is `tut-20261211e`. Screenshots `d01` (signed out),
`d02` (signed in), `d03` (Unit 2), `d27` (pending), `d28` (synced) and `d29`
(restored) were recaptured against pilot-09. Lesson/card screenshots are
unchanged. A full frame review and live tutorial verification remain part of
G13; G13 stays open until independent acceptance and deployment.

## 8.9 Superseded candidates

On 2026-12-12 the pilot-07 and pilot-08 candidate backends (9458/9459) and
Caddy edges (9467/9468) were stopped. Their trees, databases, logs, hashes and
bundles remain intact as evidence. Pilot-09 on 9460/9469 remains available for
independent acceptance. Live remains pilot-06.

## 9. Deployment gate

This candidate is **not deployed**. The pilot-08 promotion was paused before
any live file change when this finding arrived; the only action taken was a
pre-deployment backup of the live database and application at
`/var/tmp/glon-card-accounts-stage/backups/pilot08-pre-deploy-20261211T185027Z`.

Before deployment:

1. independent acceptance of pilot-09 on the exact candidate;
2. a fresh live database and application backup;
3. deploy the candidate web files and `app-pilot-09-live.glon` (port 9455);
   do not copy the candidate DB;
4. restart the backend; open old tabs must reload because `/api/sync` now
   requires the CSRF token (pilot-09 clients send it);
5. verify sign-in, sign-out hiding, two-student shared-browser isolation,
   stale-tab lock, offline unlock/sync, PWA install/offline, tutorial 20/20 and
   the teacher protections;
6. record the deployment and hand G13/final live acceptance to the independent
   reviewer.

## 10. Limits

- Same-account concurrent tabs can still race on different fields of the same
  profile; per-profile save and pending merge prevent cross-profile and
  cross-account loss, but this is not a conflict-free editor.
- Local profiles are plaintext at rest; see §4.
- An open signed-in session is accessible at that browser until sign-out.
- iOS Safari/standalone device behaviour remains unverified on this host.
- Independent acceptance of pilot-07's 38 checks and pilot-08 PWA (and now this
  candidate) is still required; this record is not an acceptance report.
