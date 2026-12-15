# GL-LANGUAGES-ACCOUNT-MANAGEMENT-01 — student password self-service and administrator temporary-password recovery

Date: 2026-12-15
Branch: `account-management-01`
Status: **initial 01 implementation accepted conditionally for the five-student
classroom; corrected by `GL-LANGUAGES-ACCOUNT-MANAGEMENT-01A`
(`docs/design/GL-LANGUAGES-ACCOUNT-MANAGEMENT-01A.md`) for atomicity, CAS,
rollback safety and pilot-10 baseline reconciliation. Production not deployed.**
Scope: isolated account preview only. The live classroom database, genuine
student accounts/progress, live web root/app, production runtime and SQLite
were not modified.

## 1. Objective and baseline

Students already had individual accounts and requested password changes.
This task adds:

- student self-service password change from account settings;
- administrator-issued temporary passwords for existing students, with a
  required password change at next login and revocation of existing sessions;
- CSRF/authentication/rate-limit protections, event recording without
  passwords, shared-device privacy and progress/SRS preservation.

The working baseline was the deployed pilot-10 account application and web
files (`/var/tmp/glon-card-accounts-stage/app9457.glon`,
`web/student/cloud.js`, `web/classroom/progress.html`, candidate copy
`candidate-pilot-10`). The repository copies of `app.glon`, `cloud.js` and
`progress.html` were brought up to that current baseline and extended. No
runtime code was changed; the existing `glon-o2` runtime, `web.glon`, SQLite
and `sec/`/`sqlite/`/`http/` vocabulary are retained.

## 2. Existing account vocabulary investigation

Before adding code, the existing account application vocabulary was reviewed:

- `sec/random`, `sec/scrypt`, `sec/sha256`, `sec/ct-eq`, `sec/hex` for tokens,
  salts, password verifiers and constant-time comparison;
- `sqlite/prepare`, `sqlite/bind-int`, `sqlite/bind-text`, `sqlite/step`,
  `sqlite/finalize`, `sqlite/exec` for parameterized SQL and callbacks;
- `http/header`, `http/body`, `http/query`, `http/respond-with`,
  `wp/form-scan`, `wp/form-check-loop` for request parsing and JSON replies;
- existing sessions table (hashed tokens, CSRF token, expiry, `revoked_at`),
  `login_rate` table, teacher header/origin checks, `/api/teacher/hash` and
  `/api/teacher/manage?action=reset`, and the existing scrypt scheme
  (`N=16384, r=8, p=1, dklen=32`, 16-byte random salt).

No new runtime primitive was needed.

## 3. Backend implementation

### 3.1 Additive schema (idempotent, no existing table columns changed)

```sql
CREATE TABLE IF NOT EXISTS student_password_state(
  student_id INTEGER PRIMARY KEY,
  must_change_password INTEGER NOT NULL DEFAULT 0,
  updated_at INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS password_events(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  student_id INTEGER NOT NULL,
  event_type TEXT NOT NULL,
  actor TEXT NOT NULL,
  created_at INTEGER NOT NULL,
  detail TEXT NOT NULL DEFAULT '');
CREATE INDEX IF NOT EXISTS password_events_student ON password_events(student_id);
```

Startup creates the tables with `CREATE TABLE IF NOT EXISTS`; existing
`students`, `sessions`, `student_lessons` and `login_rate` tables are untouched.
Existing students default to `must_change_password=0` via `COALESCE`.

### 3.2 Student password change

`POST /api/account/password` (`application/x-www-form-urlencoded`):
`current_password`, `new_password`, `confirm_password`.

- Requires an active session (`401 login required`), matching `X-CSRF-Token`
  (`403 CSRF token required`) and, when an `Origin` header is present, a
  same-origin HTTPS origin (`403 invalid request origin`).
- Validates required fields, UTF-8, 8–128 byte new password, matching
  confirmation, and rejects reusing the current password with clear messages.
- Verifies the current password with the existing scrypt verifier and
  constant-time compare; wrong current passwords return `401 current password
  is incorrect` and increment `login_rate` key `pw:<username>` (five failures
  lock for 300 seconds, sixth attempt `429 too many password attempts`).
- On success: generates a new 16-byte random salt and scrypt verifier using the
  same parameters; updates only the password columns in `students`; sets
  `student_password_state.must_change_password=0`; revokes **other** sessions
  for that student while keeping the current session; clears the user's
  `u:`/`pw:` rate keys; inserts a `password_events` row with
  `event_type='student_change'`, actor=username, detail=`self_service` or
  `temporary_password_changed`; returns `{"ok":1,"must_change_password":0}`.
- `student_lessons` rows (progress and opaque SRS JSON) are never touched.

### 3.3 Administrator temporary-password reset

Existing teacher flow is retained: `POST /api/teacher/hash` computes a salt +
scrypt verifier client-side for the teacher-entered temporary password, then
`POST /api/teacher/manage?username=…&action=reset` receives `salt` and `hash`.
The teacher route still requires the Caddy teacher boundary, the internal
`X-Glon-Teacher: 1` header, and same-origin POST.

The reset handler now:

1. validates salt/hash shape and updates only the student's password columns;
2. sets `student_password_state.must_change_password=1`;
3. revokes **all** existing sessions for that student;
4. clears the student's login/password rate-limit keys;
5. inserts `password_events` with `event_type='teacher_reset'`,
   `actor='teacher'`, detail `temporary_password` (no password/hash/salt);
6. responds `{"ok":1,"must_change_password":1}` — no existing password,
   hash or salt is ever returned. Teacher UI never displays or recovers an
   existing password; it asks the teacher to issue a temporary password and
   states that existing sessions are revoked and the student must change it
   at next sign-in.

### 3.4 Forced password change at next login

- `/api/login` and `/api/session` include `must_change_password` inside the
  `student` object and at top level for login. Existing accounts report `0`.
- A temporary-password login succeeds and creates a session flagged
  `must_change_password=1` so the student can change the password.
- While flagged, `GET /api/sync` and `PUT /api/lesson` return
  `403 {"error":"password change required"}` (after CSRF check), and the
  client shows only the forced password-change panel and hides progress.
- `POST /api/account/password` remains available with CSRF; on success clears
  the flag, preserves progress/SRS and reloads the student app.

### 3.5 Web UI

`integrations/glon-languages/student/cloud.js`:

- signed-in Cloud panel includes **Account settings** with current password,
  new password and confirm new password fields, custom validation messages and
  server error display;
- after a successful change, the offline-unlock verifier for that account is
  removed (old password cannot unlock offline), the current session remains,
  and other sessions are revoked server-side;
- temporary-password login shows a forced **Change temporary password** form
  with no progress loading/merging and a sign-out control; success reloads the
  app and restores the server progress;
- existing account-scoped storage, stale-tab locks, CSRF headers, pending
  progress queue and shared-device privacy behavior are retained.

`integrations/glon-languages/classroom/progress.html`:

- teacher reset prompt is explicitly a temporary password; success message
  states existing sessions were revoked and the student must change it at
  next sign-in; existing password is never displayed.

## 4. Security review

### 4.1 Password hashing

The existing scheme is preserved: scrypt `N=16384 (2^14)`, `r=8`, `p=1`,
`dklen=32`, 16-byte random salt, stored metadata `password_algo='scrypt',
n=16384, r=8, p=1`. Salts are fresh per create/change/reset; comparisons use
`sec/ct-eq`; passwords are never logged or returned.

Review note: `N=16384, r=8` requires ~16 MiB and is the historical deployment
parameter; current OWASP guidance for new systems recommends a higher scrypt
work factor (e.g. `N=2^17, r=8, p=1`, ~128 MiB). Raising it requires an
approved coordinated change/rehash-on-login migration and runtime memory
review, so it is deliberately not changed here. The implementation retains the
existing scheme and does not weaken it.

### 4.2 Authentication, CSRF, origin, rate limits

- Student password change requires an active session, CSRF token and
  same-origin (when Origin is supplied). Session cookies remain
  `HttpOnly; Secure; SameSite=Lax; Path=/`.
- Wrong-current-password attempts are rate-limited per username under the
  existing `login_rate` table with a separate `pw:` key (5 failures/300 s);
  login keeps its existing `u:` and per-client `ip:` limits. Admin reset
  clears both rate keys for that student.
- Teacher reset retains teacher basic-auth + internal `X-Glon-Teacher: 1` +
  same-origin POST enforcement and validates salt/hash hex/bounds.
- Admin reset revokes all existing sessions; self-service change revokes other
  sessions and keeps the caller's current session. Old/temporary passwords
  stop working immediately.

### 4.3 Event recording and privacy

`password_events` stores only student id, event type, actor, timestamp and a
fixed non-secret detail; passwords, hashes and salts are never stored in
events. Server logs and Caddy access logs are checked for plaintext test
passwords. API responses expose no password/hash/salt fields. The admin path
never displays or recovers an existing password (no email recovery added).

### 4.4 Shared-device privacy

- Local learner storage remains account-scoped (`glon-l3-profiles-v1:<sid>`).
- Forced-change sessions hide progress (`Cloud.access().signedIn=false`,
  locked main panel, empty unit list), do not merge/sync until password
  change completes, and remove any saved offline verifier.
- Successful password change removes the old offline verifier; sign-out
  clears the visible account/progress and session marker as before.
- Browser test verifies A → sign out → B on the same browser context cannot
  see A's display name/progress, A's local scope remains separate, and the old
  session is locked after reset.

## 5. Isolated preview and verification

Preview environment: `/var/tmp/glon-account-management-01-preview`
- backend loopback `https://127.0.0.1:9496` using existing
  `/var/tmp/glon-srs9-runtime/glon-o2` + `web.glon` and copied candidate DB;
- preview Caddy loopback `https://127.0.0.1:9497` (self-signed test cert,
  not a teacher/student URL, not production);
- build string `20261215-account-management-01` in preview web assets;
- live `/var/tmp/glon-card-accounts-stage/private-card-accounts/accounts.db`
  was not modified (`mtime 2026-12-14 08:07:21`, sha256 `5f3000…`); live
  services 9455/9456 and candidate services 9470/9476 were not restarted or
  modified.

### 5.1 API acceptance: `tests/account-management-01/acceptance.py` →
`ACCOUNT_MANAGEMENT_API_OK`

Runs a fresh isolated server/DB and covers:

- auth/teacher-header boundaries; additive schema creation;
- validation errors: missing fields, 8–128 bytes, mismatched confirm, same
  password, missing/wrong CSRF, foreign Origin, wrong current password;
- self password change: current session preserved, second session revoked,
  other student session untouched, old password fails, new password works;
- progress/SRS exact preservation before/after self change and admin reset +
  forced change; account isolation;
- scrypt scheme/params and salt/hash shape; no plaintext password in SQLite
  file or server log; event rows without password;
- wrong-current rate limit (five 401 then 429);
- teacher reset without header/foreign Origin/invalid hash rejected; reset
  response has no password/hash/salt; all existing sessions revoked; temp
  login has `must_change_password=1`; sync and lesson blocked 403; wrong temp
  current rejected; forced change clears flag; temp password fails afterwards;
  new password works; events recorded;
- existing login rate limiter, admin reset clears lock, logout revocation,
  teacher progress/backup still work;
- **safe migration preservation:** copies/backs up the live database via
  read-only SQLite backup to a temp dir, starts the new app on the copy, and
  verifies byte-for-byte content digests and row counts for all existing
  `students`, `student_lessons` and `sessions` rows, active real-student count,
  and presence of both old and new tables. Live DB is never opened writable.

### 5.2 Browser acceptance: `tests/account-management-01/browser.js` →
`ACCOUNT_MANAGEMENT_UI_OK`

Against isolated preview at 9497 with private teacher credential file (not
printed) and self-signed test cert:

- teacher dashboard reset prompt/status (temporary password, sessions revoked,
  must change next sign-in; no old/temp password shown in page);
- student Account settings validation messages and successful change, current
  session preserved, remote progress/SRS preserved, offline verifier removed;
- old password rejected, new password signs in; sign-out hides progress;
  second account on same browser context cannot see first account's data;
- forced-change screen hides progress/unit list, sync returns 403, validation
  messages work, success reloads/unlocks and preserves server progress; temp
  password rejected afterwards;
- test accounts disabled after test; preview server/access logs contain no
  test password values.

### 5.3 Running

```sh
python3 tests/account-management-01/acceptance.py
# with isolated preview running and teacher credential path set:
LD_LIBRARY_PATH=/var/tmp/acct-r4-browser-libs/root/usr/lib/x86_64-linux-gnu \
NODE_PATH=/var/tmp/pw/node_modules \
node tests/account-management-01/browser.js
```

## 6. Production status and next gate

Not deployed to production. Production approval still requires operator
review/backup/deployment per `docs/GLON-LANGUAGES-RELEASE-POLICY.md`: back up
the live SQLite DB consistently, deploy app + updated `cloud.js`/`progress.html`
to the production/classroom release under normal gates, restart the account
service in a controlled window, verify genuine accounts/progress and clean up
test accounts as applicable. Email-based recovery is intentionally not
implemented.
