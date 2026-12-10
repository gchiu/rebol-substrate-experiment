# GL-LANGUAGES-PILOT-RELEASE-01

Date: 2026-12-10
Status: **conditions 2–5 complete; condition 1 prepared but blocked on operator DNS and the root edge Caddy**
Independent acceptance: conditional PASS, report commit `b7acf1db`
Scope: accounts staging 9456 only. Production, preview, the canonical runtime and both independent suites were not changed.

## 1. Publicly trusted HTTPS — prepared, not completable from this account

Intended pilot addresses:

- Student: `https://classroom.canto.tungjung.nz/student/`
- Teacher: `https://classroom.canto.tungjung.nz/classroom/`

The staging application already serves `https://classroom.canto.tungjung.nz:9456` with a
hostname-matching certificate from the staging Caddy local CA. The student
hostname has **no shared basic-auth prompt**; teacher, classroom and teacher API
paths keep the teacher basic-auth boundary.

Public HTTPS on standard port 443 requires two operator actions outside this
account:

1. **DNS record**
   ```text
   classroom.canto.tungjung.nz.  A      160.30.240.168
   classroom.canto.tungjung.nz.  AAAA   2401:c060:1010:4012::3   (optional)
   ```
2. **Root edge Caddy** (the root-owned process already listening on 443/80)
   must add the site block in
   `/var/tmp/glon-card-accounts-stage/edge/classroom.canto.tungjung.nz.caddy`:

   ```caddy
   classroom.canto.tungjung.nz {
       encode gzip
       reverse_proxy https://127.0.0.1:9456 {
           transport http {
               tls_insecure_skip_verify
           }
       }
   }
   ```

   Then reload the root Caddy. It will obtain the publicly trusted certificate
   through the existing ACME HTTP challenge; ports 80/443 already reach the
   host. The staging Caddy on 9456 presents a hostname certificate for the
   internal hop.

This account cannot bind 443 (the root production/preview edge owns it) and
cannot edit `/etc/caddy/Caddyfile` (root-only). **Ordinary-browser verification
of the public certificate is therefore pending the operator change.** The
staging 9456 endpoint verifies against the staging root CA and is usable for
local testing only.

## 2. Optimised runtime — complete

| Item | Value |
|---|---|
| Source | `integration/runtime-sqlite-reply-containment` `df12b5f`, baseline `66ebe33` |
| Build | `make glon MODULES=http,sec,sqlite,loop MEM_PROFILE=server` |
| CFLAGS | `-std=c17 -fwrapv -Wall -Wextra -O2` (no `-g`) |
| Binary | `/var/tmp/glon-srs9-runtime/glon-o2` |
| SHA-256 | `196288e4be47d37f35a6b82040d7f7c8683b301c5dcee84ed62b55c32a2edec2` |
| Size | 350,128 bytes |
| Debug sections | 0 (`readelf -S`) |
| `modules/web.glon` | `d9437ad3…f54b` |
| Frozen S1 | `f90496c…`, unchanged |

The service ExecStart uses the O2 binary. Post-O2 smoke: 14,336-byte bound
(5,214-byte batches, third refused 409, stored 10,404), one SRS9 PUT 200, sync
200.

## 3. Persistent service — complete

Persistent user units replaced the systemd-run transients:

| Unit | File | Status |
|---|---|---|
| `glon-accounts-staging.service` | `~/.config/systemd/user/glon-accounts-staging.service` | enabled, active |
| `glon-accounts-caddy.service` | `~/.config/systemd/user/glon-accounts-caddy.service` | enabled, active |

Both use `Restart=on-failure`, `RestartSec=2s`, the existing working directory
`/var/tmp/glon-card-accounts-stage`, database, app and configuration. User
linger is enabled (`Linger=yes`), so they start without a login.

Controlled restart: `systemctl --user restart glon-accounts-staging.service` at
**18:42:45 UTC**; the service returned active and `/student/` returned 200.
`NRestarts=0` after the restart. No reboot was performed.

## 4. Database backup — complete

| Backup | Path | SHA-256 |
|---|---|---|
| Pre-enrolment final | `backups/pre-enrolment-final-20261210T184352Z.db` | `91265c20476b5ad3f967f76322dba4811d5129c5e7d6af57456eab3e2d879ad5` |
| Pre-activation (5 accounts) | `backups/pre-activation-20261210T184205Z.db` | `c4ec0804b1cf0611325e2f400f18a7537d11e67eaa0fda44000defd05250f9c5` |
| Before pilot deployment | `backups/pre-srs9-20261210T125312Z/accounts.db` | — |

All passed `PRAGMA integrity_check`; the final backup has 227 students /
17,717 rows and includes the five pilot accounts in `quarantined` state.

Restore procedure:

```sh
systemctl --user stop glon-accounts-staging.service
cd /var/tmp/glon-card-accounts-stage/private-card-accounts
cp accounts.db accounts.db.pre-restore-$(date -u +%Y%m%dT%H%M%SZ)
cp /var/tmp/glon-card-accounts-stage/backups/pre-enrolment-final-20261210T184352Z.db accounts.db
rm -f accounts.db-wal accounts.db-shm
systemctl --user start glon-accounts-staging.service
python3 - <<'PY'
import sqlite3
print(sqlite3.connect('accounts.db').execute('pragma integrity_check').fetchone())
PY
```

The pre-activation backup excludes the later disposable smoke account and is
the cleaner enrolment baseline if preferred.

## 5. Student experience — complete

- **Default Unit 1:** `defaultUnitId=unit-greetings`, `defaultMainUnitId=main-1`.
  Browser check: Cantonese Foundations selected; 5 chapters; Unit 2 selectable
  and shows its 7 chapters.
- **Review identification:** visible chapter badges:
  - foundation Units 1–4: `NEEDS REVIEW` (educational review);
  - FSI 16 and 25–30: `TEACHER REVIEW` (native-speaker review);
  - narration pilot: `DRAFT`.
- **70 lessons** preserved; 1,629 cards; 45 narrated lessons.
- **All three audio preferences** present and persistent: English narration,
  target-language narration, target-language answers.
- **Teacher-controlled creation:** teacher hash → student create `201`; login
  `200`; logout `200`; password reset verified by hash replacement, session
  revocation and login with the new password.
- **Five fresh accounts:** `pilot01`–`pilot05`, display names “Pilot Student
  1–5”, **0 lesson rows**, status `quarantined` so they cannot log in until the
  operator authorises enrolment. Credentials are in
  `private-card-accounts/pilot-accounts-20261210T184205Z.json`, mode 0600, not
  in Git.

Activation (operator, after authorisation):

```sh
python3 - <<'PY'
import sqlite3
p='/var/tmp/glon-card-accounts-stage/private-card-accounts/accounts.db'
db=sqlite3.connect(p)
db.execute("update students set status='active' where username in ('pilot01','pilot02','pilot03','pilot04','pilot05')")
db.commit()
PY
```

Public registration remains disabled; only the teacher endpoint creates
students.

## 6. Teacher and password instructions

Teacher administration:

```text
https://classroom.canto.tungjung.nz/classroom/progress.html
```

(sign in with the teacher basic-auth credential; the root edge site keeps that
boundary). Create a student there with username, display name and a password of
8–128 bytes. The page computes the scrypt verifier through
`/api/teacher/hash` and posts it to `/api/teacher/students`.

Student sign-in: `https://classroom.canto.tungjung.nz/student/`; the classroom
hostname does **not** ask for the shared staging basic auth. Logout is the
“Sign out” control in the cloud panel.

Password reset is operator-assisted (no self-service reset form):

```sh
# 1. Teacher supplies the new password; obtain a verifier:
H=$(curl -u teacher:TEST_PASSWORD -X POST \
  https://classroom.canto.tungjung.nz/api/teacher/hash \
  -d 'password=NEW_PASSWORD')
# 2. Replace salt/hash and revoke sessions:
python3 - "$H" <<'PY'
import json,sqlite3,sys,time
h=json.loads(sys.argv[1])
db=sqlite3.connect('/var/tmp/glon-card-accounts-stage/private-card-accounts/accounts.db')
sid=db.execute("select id from students where username=?",('USERNAME',)).fetchone()[0]
db.execute("update students set salt=?,hash=? where id=?",(h['salt'],h['hash'],sid))
db.execute("update sessions set revoked_at=strftime('%s','now') where student_id=? and revoked_at is null",(sid,))
db.commit()
PY
```

The teacher hash endpoint is teacher-basic-auth protected; the database step is
operator-controlled. No self-service reset route was added.

## 7. Smoke tests

| Test | Result |
|---|---|
| Build served | `20261210-srs9-pilot-02` |
| Lessons | 70 / 1,629 cards |
| Defaults | Unit 1, 5 chapters; Unit 2 selectable, 7 chapters |
| Review badges | NEEDS REVIEW / TEACHER REVIEW / DRAFT visible |
| Audio preferences | 3 controls present; defaults on |
| Teacher create/login/logout | 201 / 200 / 200 |
| Password reset | hash replacement + session revocation + new login 200 |
| SRS9 bound on O2 | 2 accepted batches, third 409; stored 10,404 |
| SRS9 PUT/sync | 200 / 200, 315-byte response |
| Persistent restart | active, `/student/` 200 |
| Genuine `carduser` | 2 rows, hash `cb1b491c05ddef5d`, unchanged |
| Content validator | 0 errors, 41 pre-existing warnings |

## 8. Deliverables

- **Student website:** `https://classroom.canto.tungjung.nz/student/` (pending
  condition 1); staging fallback `https://classroom.canto.tungjung.nz:9456/student/`.
- **Teacher administration:** `https://classroom.canto.tungjung.nz/classroom/progress.html`
  (teacher basic auth).
- **Account creation:** teacher Progress page; see §6.
- **Password reset:** operator-assisted procedure in §6.
- **Backup:** `backups/pre-enrolment-final-20261210T184352Z.db`.
- **Services:** `glon-accounts-staging.service`, `glon-accounts-caddy.service`;
  both enabled and active.
- **Identity:** build `20261210-srs9-pilot-02`; app `66bfd3d4…`; cloud
  `1fbb8a91…`; curriculum `cdeb90b1…`; runtime `196288e4…` (O2); web module
  `d9437ad3…`.
- **Remaining limitations:** public HTTPS pending DNS/edge; R1 legacy
  duplication and N1 network hangs recorded separately; 12-hour staging
  certificate; allocator OOM outside the capped SQLite path; classroom
  shared-address lockout; 409 wording; D1 constrained task.

## 9. Safety

No production service, production database, preview deployment, canonical
runtime branch or independent suite file was changed. The five pilot accounts
are quarantined with zero lesson rows. Disposable accounts were used for smoke
tests; `smokeo2`, `s9pilotcheck` and the acceptance `n9*` accounts remain
quarantined or untouched as evidence. No reboot was performed.
