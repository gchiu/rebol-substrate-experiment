# GL-LANGUAGES-ACCOUNT-MANAGEMENT-01 — independent acceptance

**Verdict: ACCEPT for the five-student classroom, with two conditions before
live deployment:**
1. Publish the branch.
2. Correct the order of the teacher reset steps (D2a).

The feature works as designed in the API, in the browser and across devices.
P1–P7 shared-device privacy is intact, no password appears anywhere it
shouldn't, and progress survives every password path tested.

The one confirmed defect class is atomicity. A failure part-way through a
change leaves a partial state, and in the teacher reset that partial state is
unsafe. Triggering it needs a SQLite write error, which no test without fault
injection produced. Everything else found is an architectural limitation
(§4).

| | |
|---|---|
| Reviewer | Claude (Opus 5.5), independently of the implementer (DeepSeek) |
| Date | 2026-12-16 |
| Candidate | `account-management-01` **e9b5ee479be5b242536b4ae61ff2204a8dad2769**, one commit on top of 11a76e6 in DeepSeek's VPS checkout `~/repos/glon-acct-r` |
| Publication | **not on GitHub** (`git ls-remote origin` has no such branch). Imported locally from a bundle (sha256 20d0110a…). |
| Kept as before | SQLite, the SRS9 runtime (`glon-o2`, `web.glon`), frozen S1. No runtime change. |
| Not touched | the live classroom, its database and services; DeepSeek's preview (read only). |

## 1. Provenance

**The candidate keeps all of pilot-10.** The commit message reads as a
1,297-line app change, because the repository's
`apps/glon-languages-accounts/app.glon` was an older copy. The commit first
brings that file up to the deployed pilot-10 app, then adds the feature. That
older copy lacked, for example, `Cache-Control: no-store` and the 8 KB state
limit.

Compared with the committed pilot-10 files (`design/glon-languages-policy`
8b199a86, `docs/design/teacher-progress-02/candidate/`), ignoring the listening
port:

| File | Lines removed | Lines added |
|---|---:|---:|
| `app.glon` | 11 | 383 |
| `cloud.js` | 14 | 187 |
| `progress.html` | 3 | 9 |

All 11 removed app lines are rewritten in place: the session and login
queries gain the `must_change_password` join; save, sync and reset gain the
new gate. Nothing from pilot-06 to pilot-10 is lost.

**DeepSeek's preview** at `/var/tmp/glon-account-management-01-preview`:
- its `app.glon` equals the commit except for its listening port;
- its `cloud.js` and `progress.html` equal the commit;
- its other web files equal live pilot-10 except for the build string
  `20261215-account-management-01`.

**History:** the candidate branch doesn't contain the pilot-10 publication
commits 5840a4e8, a04831ad and 8b199a86. The app content is the same, but the
branch must be reconciled with `design/glon-languages-policy` before release.
Pilot-10's `deploy-pilot10.sh` deploys from
`docs/design/teacher-progress-02/candidate/` and checks pilot-09 hashes, so
this release needs its own deploy and rollback procedure.

## 2. Reproduced candidate tests

| Test | Result |
|---|---|
| `tests/account-management-01/acceptance.py` (API, fresh isolated server) | **72/72 PASS**, `ACCOUNT_MANAGEMENT_API_OK`, server peak 36.7 MiB |
| `tests/account-management-01/browser.js` | Node isn't installed on the VPS or here, so I ported it check for check to Python Playwright (`am01_browser.py` part U). **All of its assertions pass**: account settings validation messages, change, session kept, offline verifier removed, old password refused, second student isolated, teacher UI reset, old tab locked, forced-change screen hiding progress, sync 403, progress restored, temporary password refused afterwards. |

**One deliberate deviation:** the candidate's API test migrates a **copy of
the live database**, real password hashes included, into `/var/tmp`. Under
"isolated databases only" I pointed its `LIVE_DB` at a synthetic pilot-10
database built with the pilot-10 app instead (`mksynth_pilot10.py`: 5 active
and 3 quarantined accounts, 24 lesson rows, 8 sessions). No other line was
changed. Recommendation: the candidate's test should take the migration
source as a parameter and not read the live database by default.

## 3. Independent results

The isolated stack was the candidate backend (`glon-o2 --http-bridge`, 32
threads) behind a Caddy copy of the preview configuration (`request_header
-X-Glon-Teacher`, teacher `basic_auth`, `header_up X-Glon-Teacher "1"`), with
a throwaway teacher credential, on a fresh database. Browser tests ran here
through an SSH tunnel.

| Area | Result |
|---|---|
| **1. Atomicity** | **Confirmed defect D2** (§4): with fault injection, a failing later step leaves a partial state |
| **4. Concurrency:** student change vs teacher reset, 10 timing offsets 0–0.30 s | No reset was overridden. Every trial ended with the temporary password active, `must_change_password=1` and the right events. Two devices changing at once: exactly one succeeds each time; the other gets 401 "current password is incorrect" and its session is revoked. |
| **2. Multiple devices, stale sessions** | A stale device's save after a reset gets 401, not silent acceptance. After reconnecting with a revoked session it is signed out and never shows "Synced.". |
| **2. Offline verifiers** | **Limitation L1:** another device's verifier still unlocks offline with the OLD password (§4) |
| **3. Unsynchronised progress** | Kept and delivered on both paths. X1: studied offline on another device after a change, it reaches the account after signing in with the new password. X2: queued while saves failed, it survives the teacher reset, the revoked session and the forced change, then uploads. |
| **5. Auth, CSRF and forged headers (through Caddy)** | No session 401; missing or wrong CSRF 403; foreign Origin 403, also with a forged `X-Forwarded-Host`, because Caddy overwrites it; forged `X-Glon-Teacher` without teacher login 401; teacher POST from a foreign origin 403 |
| **5. Rate limit** | Five wrong current passwords then 429, and the correct one is also refused while locked. The lock doesn't block ordinary login, and a teacher reset clears it. |
| **6. Password policy** | 7 bytes refused, 8 accepted; 128-byte Unicode accepted, 129 refused. 128 bytes of form metacharacters (`&=%+;"'<>`) round-trip; login works with both. Invalid UTF-8 400, malformed percent-encoding 400, 3,000-byte body 413. The teacher's temporary password follows the same 8–128 policy (5 bytes refused). |
| **7. Plaintext** | No probe or browser password in the database file, WAL, server log or Caddy access log (1,735 entries). `password_events` has no secret-bearing column; its rows hold event type, actor (username or `teacher`) and a fixed detail. API responses carry no salt or hash. |
| **8. Migration** | Additive `CREATE TABLE IF NOT EXISTS`; every existing students, sessions and lesson row is preserved byte for byte (synthetic pilot-10 database) |
| **8. Rollback and re-deploy** | Pilot-10 starts on a migrated database and keeps progress (**L2**, §4). Re-deploying the candidate restores `must_change_password=1`, and sync is refused (403) until the change is made. |
| **9. Pilot-10 regression, P1–P7** (unchanged `pilot09/privacy_probe.py`) | **58/58 PASS** on the candidate |
| **9. Phone** | The forced-change form fits an iPhone 13 screen and completes |
| **10. Hashing cost** | See §5 |

**Totals:**
- `am01_probe.py`: 33 PASS, 0 FAIL, 6 FINDING.
- `am01_browser.py`: 62 PASS, 0 FAIL, 2 FINDING.
- P1–P7: 58/58.

## 4. Findings

### Confirmed defects

**D2 — multi-step password changes aren't atomic.** Each step is a separate
autocommitted statement in a callback chain. Self-service runs UPDATE
password, then must-change flag, then revoke others, then clear rate keys,
then audit event. Teacher reset runs UPDATE password, then flag, then revoke
all, then clear rate keys, then event. There's no transaction, so a failure
part-way leaves the earlier steps applied. I proved this by fault injection
with SQLite triggers on the isolated database:

| Case | What the user sees | Actual state |
|---|---|---|
| **D2a (teacher reset), revocation fails** | teacher gets 500 "session revoke failed" | the password is already replaced and `must_change=1`, but the student's existing session **stays valid** and no event is recorded |
| **D2b (self-service), audit insert fails** | student gets 500 "password event record failed" | the password **has** changed (new works, old doesn't) and other sessions were revoked, with no event. The student believes the change failed and is locked out until a teacher reset. |

D2a fails unsafe for the case a reset exists for: a password the teacher
believes is compromised. The 500 makes a retry likely, and a retry
succeeds, but the window is real. The trigger is any SQLite write error; the
VPS root disk is 94% full.

**Correction for D2a (condition):** reorder the reset to
1. revoke all sessions;
2. set `must_change_password=1`;
3. replace the password;
4. clear the rate keys;
5. record the event.

An early failure then leaves the student signed out with the old password,
which is safe.

**Correction for D2b (recommended):** replace the password first and record
the event last, as now, but let the response say that the password may have
changed. Better: perform the student-row update, the flag and the event as one
`sqlite/exec` of a `BEGIN IMMEDIATE … COMMIT` script. The values are
validated hex and integers, so they can be embedded safely.

A general per-request transaction isn't available with the asynchronous
single-connection API; that is architectural limitation **L4**.

**D1 — not reproduced, hardening only.** The self-service `UPDATE students …
WHERE id=?` (`app.glon:969`) doesn't check that the hash is still the one it
verified (compare-and-swap). In 10 timed trials no interleaving overrode a
reset, and the dual-device trials always gave one success. Recommend `AND
hash=?verified` plus a `RETURNING` check, and returning 409 when it fails.

### Architectural limitations (not defects of this candidate)

- **L1 — offline verifiers can't be revoked remotely.** After a change on
  device Y, device X still unlocks offline with the **old** password until
  it reconnects and signs in again. The new password doesn't unlock it.
  Offline study there is preserved and uploads after signing in. X also
  keeps the stale verifier after reconnecting with a revoked session, until
  its next sign-in.

  For a pilot this is acceptable. Tell students that changing a password
  doesn't lock out devices that are offline. A teacher reset after a lost
  device can't remove that device's offline access to its own cached
  progress.

- **L2 — rollback to pilot-10 loses the forced change.** Pilot-10 ignores
  `student_password_state`, so an account awaiting a change signs in with
  its temporary password and isn't asked to change it. The temporary
  password works until the student or teacher changes it. Re-deploying the
  candidate restores the requirement. Operators should list accounts with
  `must_change_password=1` before any rollback.

- **L3 — scrypt runs one at a time and blocks other requests.** One
  self-service change does two scrypt (N=16384, r=8) and takes 0.18 s. 4, 8
  and 16 simultaneous logins took 0.61, 1.04 and 2.15 s, and another
  student's `/api/session` waited 0.55, 0.74 and 1.97 s.

  Memory stays flat (VmHWM 36.6 MiB), because only one 16 MiB scrypt runs at
  a time. That is good for the VPS (549 MB available), but it means a whole
  class signing in at once queues. Login has the same cost in pilot-10. For
  five students it is negligible; for a classroom of 30 expect about 4 s at
  the start of a lesson.

  The OWASP-recommended N=2^17 would make each hash about 8× slower and use
  about 128 MiB. It isn't feasible on this VPS without moving hashing off
  the request path.

- **L4 — no per-request transaction.** The asynchronous SQLite API has one
  connection shared by all requests, so a `BEGIN … COMMIT` spanning callbacks
  would include other requests' statements. This is why D2 needs reordering
  or a single exec script, not a transaction around the callback chain.

- **L5 — no Unicode normalisation.** Passwords are compared as bytes: "Café"
  entered as NFC works, the same text as NFD doesn't. NUL inside a password
  is accepted. This is usually harmless.

- **L6 — `app/origin-ok?` trusts `X-Forwarded-Host`** (`app.glon:808`, the
  same pattern as the existing check at `:1353`). Through Caddy the header is
  overwritten, and the backend listens on loopback only. So it is safe in
  this deployment, and CSRF still applies. Directly at the backend, a forged
  value passes the origin check.

## 5. Hashing measurements (VPS, 4 vCPU, isolated server)

| Measure | Value |
|---|---|
| one self-service change (2 × scrypt) | 0.18–0.19 s |
| 4 / 8 / 16 concurrent logins, wall time | 0.61 / 1.04 / 2.15 s |
| another student's request during the burst | 0.55 / 0.74 / 1.97 s |
| server VmHWM | 36.6–36.7 MiB, unchanged by the bursts |
| VPS available memory during tests | 549–583 MB of 1,973 (swap 1.25 GB used, pre-existing) |

## 6. Conditions and recommendations

**Required before live deployment:**
1. Publish the candidate branch to GitHub and reconcile it with
   `design/glon-languages-policy`. Commit a deploy and rollback procedure for
   this release, with a database backup and integrity check as pilot-10's
   had.
2. Correct the teacher reset order (D2a), and rerun `am01_probe.py` §3 and
   the candidate's API test.

**Recommended:**
- the D2b message or a single-exec update;
- D1 compare-and-swap;
- `acceptance.py` taking its migration source as a parameter, not the live
  database;
- telling students that offline devices keep the old password until they
  reconnect (L1);
- a rollback note to list accounts awaiting a forced change (L2).

## 7. Evidence locations
- **Tests:** `tests/independent/glon-languages-acceptance/account-management-01/`
  (`am01_probe.py`, `am01_browser.py`, `mksynth_pilot10.py`, README).
- **Run outputs on the VPS:** `/home/graham/.cache/agent-tmp/am01t.0oii/`,
  owner-only:
  - `api-run1.log`, `probe1.log`, `probe2.log`;
  - the synthetic and test databases (disposable accounts only; no real
    data).
- **Browser outputs here:** in the session scratch area (`br2.log`,
  `priv.log`); they may be cleared on reboot.
- **Stack and accounts:** the isolated stack was stopped by exact PID. All
  disposable browser accounts were quarantined (checked).
