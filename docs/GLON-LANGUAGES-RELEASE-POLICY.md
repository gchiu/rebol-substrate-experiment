# Glon Languages release policy

Status: **authoritative**
Version: 1.2
Date: 2026-12-15
Owner: human operator
Applies to: Glon Languages curriculum preview, accounts staging/student
classroom, public production, runtime integration used by those releases, and
all tutorial, account, persistence and content changes.

This document consolidates the release rules previously spread across
`AGENTS.md`, `MEMORY.md`, design reports, independent acceptance reports and
OpenViking records. Where this policy and an older instruction disagree, this
policy wins and the older instruction is recorded in §15 as resolved.

Git is the authoritative version-controlled source for this policy and its
evidence. OpenViking is the discovery and engineering-context index. A
conflicting OpenViking note does not override this file.

**Any change to a release rule must update this document in the same commit.**
A release that changes a rule without updating this policy is not compliant.

---

## 1. Terms and release classes

| Class | Purpose | Authentication | Current example |
|---|---|---|---|
| **Curriculum preview** | Present and review lessons and player changes without student accounts | Optional shared preview credential | `https://preview.canto.tungjung.nz/student/` |
| **Experimental preview** | Isolated development/evaluation feature mounted on a separate path without replacing shared preview | Preview credential; teacher-only paths require teacher auth | `https://preview.canto.tungjung.nz/experimental/vocabulary-01/` |
| **Student classroom / pilot** | Real learners, accounts, progress, SRS, teacher administration | Student app login; separate teacher boundary | `https://learn.tungjung.nz/student/` (production hostname only) |
| **Public production** | Publicly reachable service on standard HTTPS | Student app login; separate teacher boundary | `https://learn.tungjung.nz/` |
| **Runtime integration** | Build and accept the Glon runtime used by a release | Not a learner service | `integration/runtime-sqlite-reply-containment` |

The preview and the classroom are **separate releases with separate build
identities**. Sharing player assets does not make them the same deployment.
The classroom must never be replaced wholesale by the preview tree. See §7.

“Release” below means a named build and all of its static assets, application
code, curriculum, content, runtime binary, Caddy configuration and service
units. A change to any of those is a new release.

### 1.1 Standing deployment and URL policy (2026-12-14)

This subsection is normative for every Glon Languages development, preview,
evaluation, teacher and student interface.

1. **Trusted preview origin only.** All browser-facing development, preview
   and evaluation URLs use `https://preview.canto.tungjung.nz/...` on standard
   HTTPS port 443 with a publicly trusted certificate. The shared preview
   remains at `https://preview.canto.tungjung.nz/student/` and its existing
   paths and functionality are preserved.
2. **Separate experimental paths.** An experimental feature that needs its own
   assets, API or auth boundary is mounted under a path-isolated prefix:
   `https://preview.canto.tungjung.nz/experimental/<feature>/`. It must not
   replace the shared preview root, its `/student/` application, its service
   worker scope, its storage keys or its credentials. The current vocabulary
   experiment uses `/experimental/vocabulary-01/`.
3. **Trusted HTTPS for every teacher/student interface.** No teacher or
   student is asked to accept a self-signed certificate, use `-k`, ignore a
   certificate warning, or browse an app over plain HTTP. Certificate-ignoring
   browsers are permitted only inside isolated automated tests against a
   loopback fixture, never as a user-facing URL.
4. **No raw IPs or non-standard ports in browser-facing URLs.** Never publish,
   link, document or hand a teacher/student an address such as
   `https://160.30.240.168:9481/...`, `:9466`, `:9456` or `:9470`. Loopback
   and high-port listeners are internal implementation/test backends only;
   they must bind loopback where practical and must not appear in UI, lesson,
   evaluation, teacher or student URLs. Standard `:443` is omitted from URLs.
5. **`learn.tungjung.nz` is production-only.** Do not host preview,
   experimental, staging, evaluation or test-account flows on
   `learn.tungjung.nz` and do not use it as a development URL. Production
   remains `https://learn.tungjung.nz/`; existing legacy production hostnames
   must not be used for development or evaluation either.
6. **Path isolation mechanics.** Experimental features on the shared preview
   origin must use relative asset/API URLs under their prefix, a path-scoped
   service-worker registration and cache namespace, namespaced
   `localStorage`/`sessionStorage` keys so shared preview state is not
   overwritten, and path-specific auth boundaries (teacher-only recording
   routes keep teacher basic auth and the internal recording header).
7. **Operator-owned edge.** The root Caddy on port 443 is operator-owned.
   Implementation agents prepare reviewed additive Caddy snippets in Git, e.g.
   `integrations/glon-languages-card-lessons/vocabulary/evaluation/preview.canto.tungjung.nz.caddy`.
   Live completion requires the operator to apply/reload the root edge and
   verify the trusted hostname path; a loopback fixture or self-signed check
   does not satisfy that live gate.

Canonical vocabulary experiment URLs after this policy:

```text
Evaluation landing:
  https://preview.canto.tungjung.nz/experimental/vocabulary-01/evaluation/

Normal lesson (61 cards):
  https://preview.canto.tungjung.nz/experimental/vocabulary-01/student/?lesson=fsi-original-25-day-01&track=normal

Fast lesson (53 cards):
  https://preview.canto.tungjung.nz/experimental/vocabulary-01/student/?lesson=fsi-original-25-day-01&track=fast

Teacher pronunciation review:
  https://preview.canto.tungjung.nz/experimental/vocabulary-01/pronunciation-review/

Teacher audio recording:
  https://preview.canto.tungjung.nz/experimental/vocabulary-01/pronunciation-review/record.html

Shared curriculum preview (existing, preserved):
  https://preview.canto.tungjung.nz/student/

Production only (never development/evaluation):
  https://learn.tungjung.nz/student/
```

---

## 2. Authority and separation of duties

| Role | May do | Must not do |
|---|---|---|
| **Implementation agent** | Change code, content, configuration and deployment in an approved scope; run implementation tests; prepare build identity, backup, rollback and deployment record | Declare its own work independently accepted; approve a public release; hide a failing test; modify the independent suite during acceptance |
| **Independent auditor** | Read the release and evidence; run the immutable acceptance suite and additive probes; create disposable test accounts and isolated copies; issue PASS / FAIL / conditional PASS with named conditions | Change application, runtime, content or production data to make a test pass; accept the implementer's summary as evidence; deploy the release |
| **Human operator** | Authorise pilot and public releases; own DNS, root Caddy/443, domain certificates and production credentials; approve backup retention, risk acceptance and rollback; perform or authorise privileged changes | Silently waive a mandatory gate; rely on an unrecorded verbal approval; expose credentials in Git, OpenViking, reports or chat |

Rules:

1. The implementer and the independent auditor are different agents/people.
2. A **conditional PASS** is not a release approval. Each condition has an
   owner and must be verified and recorded before the release class it blocks.
3. The operator may grant a written, time-bounded risk acceptance for a
   **pilot** limitation only. It is recorded in Git and OpenViking with impact,
   mitigation and expiry. It cannot waive public-production gates in §6.
4. Disagreement is resolved by the evidence in Git and by this policy, not by
   the most recent message. The operator decides only where this policy leaves
   a choice.

---

## 3. Mandatory release gates

Legend: **M** = mandatory, **R** = recommendation, **D** = deferred engineering
improvement (not a gate for the class shown unless stated).

| # | Gate | Preview | Pilot | Public | Evidence |
|---|---|---|---|---|---|
| G1 | Named build identity and asset hashes | M | M | M | §4 |
| G2 | Reproducible runtime identity for the profile used | M | M | M | §4 |
| G3 | Frozen S1 check passes | M | M | M | `./check-frozen-s1.sh` |
| G4 | Independent acceptance on the immutable baseline | R | M | M | §5 |
| G5 | All pilot conditions from the independent report verified | — | M | M | §5 |
| G6 | Database backup, integrity check and restore rehearsal | R | M | M | §8 |
| G7 | Rollback snapshot and rehearsed rollback path | M | M | M | §8 |
| G8 | Authentication/isolation checks; no shared teacher credential | M | M | M | §9 |
| G9 | Persistent service units, enabled at boot, restart count recorded | R | M | M | §10 |
| G10 | Publicly trusted TLS on 443 verified in an ordinary browser | M | M | M | §1.1, §10 |
| G11 | Service-log and restart-count inspection after deployment | M | M | M | §11 |
| G12 | Curriculum coverage statement and native-review register | R | M | M | §12 |
| G13 | Tutorial regenerated and verified against the exact build | R | M** | M | §13 |
| G14 | Resource and backup-retention check | R | M | M | §14 |
| G15 | Operator authorisation and recorded release decision | — | M | M | §2 |

\* High-port staging listeners are internal backends only and are never a
teacher/student URL. Every teacher/student interface must present a publicly
trusted 443 certificate; internal loopback fixtures are exempt from user-facing
URL checks.
\** Mandatory if the tutorial is linked or shown to pilot students. If the
tutorial is hidden, the release record must say so and G13 remains open for
public production.

G2/G3 are N/A for a static-only preview with no runtime change; record the
reason. G8 is N/A only for a preview with no accounts and no teacher paths;
record the reason. Every other N/A must also be justified in the release record.

A release with any failed mandatory gate is **not approved**, even if it is
already running. The correct action is to stop promotion, record the failure
and roll back if learner data or availability is at risk.

---

## 4. Release identities and reproducible builds

### 4.1 Build identity

Every release has one build identifier of the form
`YYYYMMDD-<task>-<sequence>` (for example
`20261210-srs9-pilot-04`). It must be:

- served by `version.js` and used as the cache-busting version for static
  assets;
- recorded in the deployment record, release report, tutorial metadata (when a
  tutorial exists) and OpenViking index entry;
- unique and monotonic; never reused for a changed asset;
- used consistently across the static build and any application/curriculum
  bundle released with it.

A release record lists at minimum:

```text
build id
Git commit(s) and tag(s)
runtime source commit, profile, modules, CFLAGS
runtime binary SHA-256, size, debug-section count
modules/web.glon SHA-256
app / cloud.js / learner.js / scheduler.js / curriculum SHA-256
host.js / style.css / version.js SHA-256
Caddyfile and service-unit SHA-256
database backup path, size, SHA-256 and integrity result
service unit names, ActiveState and NRestarts
preview, classroom and public URLs as applicable
```

### 4.2 Reproducible runtime

A runtime binary is accepted only when:

1. Its source commit and integration branch are named.
2. The memory profile (for example `server`) and modules (for example
   `http,sec,sqlite,loop`) are named.
3. The compiler flags are named. Release builds use the approved optimisation
   level (currently `-O2`) and no debug sections.
4. The binary SHA-256 and size are recorded.
5. An independent rebuild reproduces the executable code. Debug/path-section
   differences are acceptable only when the `.text`, `.rodata` and `.data`
   sections are byte-identical and the difference is explained.
6. The runtime is used by the service unit that was actually inspected, not a
   similarly named binary elsewhere.

The current accepted pilot runtime is the `df12b5f` integration rebuilt at
`-O2` (`196288e4…`, 350,128 bytes) for the `server` profile. `a4133ff6` is the
historical SRS6–SRS8 runtime, not the current pilot runtime. The canonical
runtime merge is a separate decision; see §12.

### 4.3 Static and application identity

Player and classroom files are hashed individually. The student shell
(`student/app.js`, `student/index.html`, `cloud.js`, `learner.js`,
`scheduler.js`) is part of the application identity even when only presentation
files change. A build that changes only CSS or JS still gets a new build id and
invalidates the service-worker cache.

---

## 5. Independent acceptance and immutable baselines

### 5.1 Independence

Acceptance is performed by an auditor independent of the implementation, with
no write access to the release, runtime, content or production data. The
auditor may create disposable accounts and an isolated copy. The auditor must
not rely on the implementer's regression results.

### 5.2 Immutable regression baseline

The current frozen independent baseline is:

- commit **`66ebe33e`** on `acct-r/runtime`;
- independent suite directory tree **`7ad35789`**;
- gate: `srs7/run_all.sh` together with `lib/`, `srs7/`, `srs6-original/` and
  `README.md`, exactly as committed;
- additive probes: `srs8/` and `srs9/`, run by their own scripts;
- `srs9/compat/sitecustomize.py` is an environment navigation shim only. It
  must not change an assertion.

The earlier SRS8 baseline was `4d752d41` (tree `88ce9359`). `66ebe33e` is its
successor and is the baseline for SRS8/SRS9 acceptance. The runtime-containment
reports at `48d7ad02` and `828adf11` are additive evidence on top of
`66ebe33e`; they do not replace the gate.

Rules:

1. Run the gate **unchanged**. Any assertion change invalidates the run.
2. Additive probe suites are allowed, must be versioned and must report their
   own verdict.
3. A failing check is preserved and reported. It is never deleted or marked
   skipped to obtain a pass.
4. The implementer may not change the baseline during an acceptance cycle.
5. A new baseline requires an explicit policy amendment and a recorded reason.
6. Re-run the gate and the relevant probes after any change to runtime,
   application, database schema, authentication or persistence. Testing a
   similar earlier build is not acceptance.
7. The independent report is committed to Git and indexed in OpenViking. It
   names the build, runtime hash, suite commit/tree, commands, accounts,
   results, limitations and verdict.

### 5.3 Conditional PASS

A conditional PASS names each condition, its owner and the evidence needed to
close it. The release remains blocked for the class the condition protects
until closure is recorded. A condition cannot be closed by an implementer's
assertion alone; the operator or auditor verifies it.

---

## 6. Pilot versus public-production acceptance

### 6.1 Five-student pilot

A pilot is approved only when:

1. The build identity and runtime identity are recorded (§4).
2. The independent gate and probes have a PASS, or a conditional PASS whose
   conditions are all verified.
3. The named participant accounts are active with the intended zero rows, and
   any spare is quarantined. Account state is read from the database and
   teacher API, not from prose.
4. A consistent pre-enrolment database backup exists and a restore has been
   rehearsed on a copy.
5. Services are persistent, enabled at boot, and show `NRestarts=0` after a
   controlled restart.
6. Student login, teacher administration, lesson progression, answer reveal,
   dictionary access, audio, review grading and cloud saving have focused
   browser evidence.
7. R1/N1 and other known data-integrity limits are documented; the pilot uses
   fresh accounts where legacy duplication could occur.
8. Native-review status is visible as badges and the register is maintained.
9. The tutorial is regenerated and verified against the exact classroom build
   if it is linked to students.
10. The operator authorises the pilot in writing.

A high-port staging certificate is not acceptable for any teacher/student
interface under §1.1; it may be used only for internal loopback services that
users never browse. `learn.tungjung.nz` remains production-only.

### 6.2 Public production

Public production requires every pilot gate plus:

1. Publicly trusted TLS on port 443, verified with an ordinary browser against
   the public hostname. A local CA, a 12-hour staging certificate or a
   `-k` curl check does not satisfy this.
2. No known silent-data-loss or request-loss blocker. R1 (legacy id-less
   duplication) and N1 (requests lost before Caddy) must be fixed, or a written
   operator risk acceptance must define impact, mitigation and monitoring. A
   risk acceptance cannot cover silent loss of new learner data.
3. Persistent root/edge services that survive reboot, with the certificate
   renewal path tested.
4. Student authentication distinct from teacher authentication; no shared
   `teacher:test` and no shared student basic-auth prompt on the public learner
   hostname.
5. Database migration and backup/restore rehearsed on production-like data;
   no disposable or test accounts in the production learner set.
6. Tutorial regenerated and frame-reviewed against the exact public build, and
   `tests/tutorial.js` plus the manual frame check passed.
7. Native-speaker review closed for all learner-facing content and audio, or a
   documented, visible policy that withholds unreviewed material. “Register
   open” is not sufficient for unqualified public teaching content.
8. An accurate curriculum-coverage statement. The current 70 lessons are 6
   complete FSI chapters (25–30), 5 partial/adapted chapters and 19 missing
   chapters (5–15, 17–24); do not claim FSI 1–30 completeness.
9. Independent acceptance PASS with no conditional deployment items.
10. Load, resource, rate-limit and lockout behaviour reviewed for the expected
    classroom and public traffic pattern.
11. Rollback rehearsed, including database restore and certificate/service
    recovery, and the operator has signed the release decision.

Public production is **not** implied by a successful pilot, by a deployed old
production site, or by a passing implementation test.

---

## 7. Curriculum preview and student classroom separation

1. The preview may use a shared preview credential and may omit student login.
   It is for review, screenshots and player iteration.
2. The classroom uses the authenticated student application, accounts,
   sessions, cloud saving, SRS and teacher administration. Its shell must not be
   replaced by the preview shell.
3. Presentation changes may be promoted from preview to classroom only as a
   reviewed diff of the specific player files:
   `host.js`, `style.css`, cards/bundles, prompt-role sidecars and the minimal
   loader change required by the classroom `student/app.js`.
4. Never `rsync --delete`, copy the whole preview web root over the classroom,
   or overwrite `student/app.js`, `cloud.js`, `learner.js`, `index.html`,
   `Caddyfile` or the accounts app with preview versions.
5. Before promotion, diff the classroom files against the accepted base and
   list every non-presentation difference. Each one needs a reason and a test.
6. After promotion, bump the classroom build id and re-run the focused browser
   regression: login, lesson progression, answer reveal, dictionary, audio,
   review grading and cloud saving.
7. A preview build may be newer than the classroom. That is normal. It is not
   evidence that the classroom has the change.
8. Experimental previews on `preview.canto.tungjung.nz` use separate
   `/experimental/<feature>/` paths and isolated storage/service-worker scopes
   as required by §1.1; they must not overwrite the shared preview root or
   promote content to production/`learn.tungjung.nz` without the normal gates.

---

## 8. Database integrity, backups, migration and rollback

### 8.1 Backup before change

Before any release that changes accounts, authentication, schema, SRS data or
learner progress:

1. Take a **consistent** online backup with the SQLite backup API or
   `VACUUM INTO`; do not copy a live database with `cp` alone.
2. Run `PRAGMA integrity_check` (not only `quick_check`) and record the result,
   size, page count and SHA-256.
3. Record the pre-change counts: students, sessions, lesson rows, SRS/history
   rows, and the hash of the protected student data.
4. Store the backup outside the served web root with restrictive permissions.
5. Rehearse the restore on an isolated copy and verify login plus a known
   progress row before the production change.

### 8.2 Migration

- Schema and data migrations are versioned, idempotent where possible and
  applied from a reviewed script or application migration path.
- Preserve student IDs, usernames, display names and all progress/SRS rows
  unless the migration explicitly changes them with operator approval.
- Bound stored rows to the accepted limits. The SRS9 app uses a 14,336-byte
  history bound and a 7,000-byte chunk target. Do not create unbounded
  `__srs_h_*` rows.
- Test the migration on a copy with realistic large histories and with a fresh
  account.
- A failed migration is rolled back; do not patch live rows by hand without a
  backup and an audit record.

### 8.3 Rollback

Every release has a rollback package containing:

```text
previous web tree (or changed files plus manifest)
previous app / cloud / learner / scheduler files
previous Caddyfile and service unit
previous runtime binary and its hash
consistent database backup
restore commands and smoke commands
rollback owner and trigger
```

Rollback steps are rehearsed before the release. A database restore stops the
service, preserves the failed database as evidence, restores the backup, removes
stale `-wal`/`-shm` files, starts the service, and verifies integrity plus one
student login. Static-only rollback does not require a database restore.

### 8.4 Rollback authorisation safety

A rollback to an earlier app/build that lacks the current authorisation rules
must not expose preserved learner data or allow unauthorised writes:

1. Preserved student records, passwords, primary/supplementary enrolment
   history and progress/SRS rows must remain intact. Never temporarily change
   `students.status` (or delete/rewrite progress or grants) as a rollback
   workaround.
2. Rollback must unconditionally refuse when any preserved progress row belongs
   to an inactive/quarantined or missing account, or to an active student outside
   every currently authorised course (active primary enrolment in an active
   class with an active course edition, or active supplementary grant with an
   active course edition). This includes ended primary enrolments, transferred
   or previous primary courses, revoked supplementary access, archived classes
   and unassigned students. No override flag may permit this read exposure or
   bypass write authorisation; acknowledgement flags may exist only for
   otherwise-safe active non-default/supplementary configurations whose progress
   is fully authorised.
3. The refusal preflight is read-only and leaves the running candidate untouched.
   After stopping the service, the eligibility check, session revocation, write
   guards and app/web switch must run while holding an exclusive SQLite
   transaction/lock so eligibility cannot change between the final check and
   the switch. A locked refusal must leave candidate files and DB unchanged and
   restart the service.
4. An allowed rollback revokes all active sessions and installs SQLite
   `BEFORE INSERT`, `BEFORE UPDATE` and `BEFORE DELETE` guards on
   `student_lessons` admitting only an active student with an active primary or
   active supplementary course authorisation. Re-deploying the corrected app
   drops the guards and restores normal HTTP 403 enforcement.
5. The rollback procedure must include a tested forward-recovery path (for
   example re-deploy the corrected candidate over the existing DB, or over the
   rolled-back tree with guards dropped) preserving all records and progress.
   Rehearse ended/previous courses, active/revoked supplementary access, archived
   classes, unassigned accounts, existing sessions, fresh logins and teacher
   reactivation on synthetic data. When the production database has historical
   progress for archived/quarantined accounts, Pilot-11 rollback is prohibited
   there and forward recovery (re-deploying the corrected candidate) is the
   production recovery strategy.
6. Incomplete deployment and rollback must fail closed. Write an atomic
   incomplete-operation marker before stopping/changing service files; install
   the candidate app atomically before web swap; preserve a complete previous
   app/web backup; keep rollback guards until the new app/web is installed and
   smoke-verified; drop guards last; only remove the marker after all checks.
   On rollback, commit session revocation and write guards before any Pilot-11
   file appears and hold the SQLite lock across the filesystem switch so an
   interruption cannot serve unguarded Pilot-11. Provide and rehearse an
   explicit recovery script covering interruption at database and filesystem
   transition points, preserving accounts, credentials, enrolments and
   progress. Do not print a Pilot-11 rollback timestamp that refers to a
   Pilot-12 forward-recovery backup. Service-managed deployment smoke tests
   must verify expected HTTP status codes and read full response bodies without
   early-exit `curl | grep -q` pipelines under `pipefail` (which cause false
   SIGPIPE failures on large responses); the actual smoke path must be exercised
   in rehearsal with a non-empty service unit.

---

## 9. Authentication, authorisation and credentials

1. Student authentication is the application login. Teacher authentication is
   the Caddy basic-auth boundary. They are separate.
2. The teacher-only paths (`/classroom/*`, `/api/teacher/*`, `/author/*`, and
   experimental teacher recording routes such as
   `/experimental/vocabulary-01/pronunciation-review/api/recording/*` and
   `/pronunciation-review/record*`) must require the teacher credential. Caddy
   strips client-supplied internal headers and injects them only after
   authentication (for example `X-Glon-Teacher` / `X-Glon-Recording-Auth`).
3. The backend trusts that internal header only on loopback. It must remain
   bound to loopback and must never be exposed publicly. A stronger app-level
   teacher credential is a recommendation, not a pilot substitute for the
   loopback boundary.
4. `teacher:test` is disabled and must not be reintroduced. The current teacher
   credential is private, random and stored in a mode-0600 file outside Git.
   `canto:test` is a staging convenience only; it is not a public-production
   student credential and must not appear on the public learner hostname.
5. Passwords are never stored or reported in plaintext. Generate random values,
   keep them in mode-0600 files, and redact them from logs, reports, screenshots
   and OpenViking.
6. Password reset and account disable revoke sessions. Editing a username or
   display name changes only those columns; the internal student id, sessions
   and progress rows remain intact.
7. Public registration is disabled unless a separately approved release adds
   it with abuse controls, verification and a privacy review.
8. Any observed credential leak is an incident: rotate the credential, revoke
   sessions, inspect logs, record the incident and re-run the authentication
   checks.

---

## 10. Service persistence and publicly trusted HTTPS

1. Release services run under persistent systemd units, enabled and active,
   with `Restart=on-failure`, a short restart delay and user linger where user
   units are used.
2. A transient `systemd-run` unit is not a release service.
3. Record `ActiveState`, `NRestarts`, `ExecStart`, unit-file hash and the
   controlled-restart result. `NRestarts=0` after a deliberate restart is the
   expected baseline; an unexplained increase blocks sign-off.
4. Every teacher/student browser interface uses a publicly trusted certificate
   on standard HTTPS port 443, verified in an ordinary browser against a
   domain name (`preview.canto.tungjung.nz` for preview/evaluation;
   `learn.tungjung.nz` for production only). Self-signed/high-port listeners
   are internal loopback backends only and must not be exposed in URLs (§1.1).
5. The root edge configuration is operator-owned. Implementation agents may
   prepare additive path/site snippets in Git but may not claim live completion
   until DNS resolves, the operator reloads the root edge, and a browser
   validates the trusted certificate, path isolation, shared-preview
   preservation and the student/teacher boundaries.
6. Certificate expiry and renewal are monitored. A certificate with only hours
   of life is a staging certificate, not a public release certificate.
7. After a reboot or restart, verify the service, the database, one student
   login and the teacher boundary.
8. **Standard root Caddy graceful reload is `SIGUSR1`.** The root Caddy
   (`glon-languages-caddy.service`, Caddy v2.11.9) runs with `admin off`, so
   `caddy reload` / `systemctl reload` via the admin API fails. Apply a
   validated config change in place, then send `SIGUSR1` to the service's
   `MainPID` (`sudo kill -USR1 "$(systemctl show glon-languages-caddy.service -p MainPID --value)"`).
   Verify `MainPID` and `NRestarts` are unchanged and the service remains
   active. Do not restart Caddy when a SIGUSR1 reload suffices. The proposed
   `ExecReload=/bin/kill -USR1 $MAINPID` unit correction is in
   `integrations/glon-languages-card-lessons/vocabulary/evaluation/glon-languages-caddy.service.sigusr1`
   pending operator approval/install.

---

## 11. Mandatory log and restart inspection

After every deployment and before sign-off, inspect and record:

- `systemctl --user show <unit> -p ActiveState -p NRestarts -p ExecStart`;
- `journalctl --user -u <unit> --since <deploy time>` for halt, panic, OOM,
  bind/listen failure, SQLite statement exhaustion and repeated restarts;
- the application `server.log` for `** halted`, `service drain failed`,
  `http: stopped`, SQLite errors and start-up failures;
- Caddy access/error logs for 5xx, 502/503/504, TLS failures and request
  bodies that exceed the limit;
- peak RSS, available memory, swap and free disk during the observation window;
- absence of passwords, tokens, session ids and private keys in logs and
  reports.

A deployment with unexplained 5xx responses, a halt, a restart-count increase
or a resource trend toward exhaustion is not signed off. “The service is active”
alone is not evidence of health.

---

## 12. Curriculum coverage and native-speaker review

1. Every release states its coverage explicitly. The current 70-lesson release
   has 6 complete FSI chapters (25–30), 5 partial/adapted chapters (1–4 and 16)
   and 19 missing chapters (5–15, 17–24). It must not be described as a complete
   FSI 1–30 conversion.
2. The native-review register is the authoritative list of open pronunciation,
   tone, naturalness, historical-usage and audio questions. It is maintained
   with every content release.
3. Visible review badges are mandatory while review is open:
   `NEEDS REVIEW`, `TEACHER REVIEW`, `DRAFT`. They must reflect the actual
   register state.
4. Audio approval is tracked per clip. The current register records 0 of 3,201
   clips approved. An unapproved clip may be used in a pilot with a visible
   draft/teacher-review badge, but it is not approved teaching audio.
5. Public production requires native-speaker sign-off for all learner-facing
   text and audio, or an approved policy that withholds unreviewed material
   from learners. “The register exists” is not sign-off.
6. Content and audio changes are data-only where the authoring contract allows.
   A content release that changes bundles, lexicon, audio or curriculum still
   gets a new build id and a content-validator result.
7. Preserve source-era vocabulary as source usage with a contemporary gloss or
   alternative where the register requires it; do not silently modernise it.

---

## 13. Tutorial verification

1. The tutorial is part of the learner-facing release. A player interface
   change (layout, prompts, popup, navigation, settings, lesson flow) makes the
   existing tutorial stale.
2. Before a classroom or public release that exposes the tutorial:
   - regenerate or recapture the tutorial against the **exact student
     classroom build**, not the preview;
   - run `tests/tutorial.js` and record the result; its required guide content
     includes the account password section (`Your password`, `Changing your
     password`, `If you forget your password`, `Change temporary password`,
     `Password change required before studying`, `Devices that are offline`)
     and the class-enrolment sections (`Your class`, `Supplementary course`) as
     well as any later account/class-enrolment sections added for the release;
   - perform a timestamped frame review of the encoded video and screenshots;
   - record the tutorial asset hashes and the build id it was generated
     against in a new-version `TESTED-BUILD.json` (a new `asset_version`, not
     reused from an earlier build) together with passing `tests/tutorial.js`
     and `tools/check_tutorial.py` evidence and **actual browser evidence**
     (JSON result/browser/url/build/captured_at/check counts and a hashed
     browser log recording the PASS run);
   - install the genuine versioned tutorial package: `student/tutorial.html`,
     `student/tutorial/{TESTED-BUILD.json,tutorial.css,img/,video/}` with
     screenshots, walkthrough video, poster and captions. The deployment script
     must verify build id, metadata, asset SHA-256 values, required sections,
     real PNG dimensions/file sizes, valid MP4 structure/duration/video/audio
     streams, VTT cue count/timing/coverage and passing test/browser evidence
     before deploy, and must never `sed`-relabel an earlier build's tutorial
     material;
   - provide the separate operator-approved Simplified-Chinese Mandarin tutorial
     as its own versioned package under
     `courses/mandarin/student/tutorial.html` and
     `courses/mandarin/student/tutorial/` with `lang="zh-Hans"`, a visible
     working Simplified-Chinese tutorial link in the Mandarin header
     (`/courses/mandarin/student/index.html`), Simplified-Chinese
     class/supplementary/password sections, accepted Mandarin narration
     (`zh-CN-XiaoxiaoNeural`, rate `-5%`) declared in its metadata, screenshots,
     video, captions and verified `TESTED-BUILD.json`;
   - keep rehearsal-only synthetic fixtures explicitly marked and separate from
     production validation; the production deployment path must reject
     synthetic/fixture packages and 1x1/fake media;
   - verify the guide, video, captions and screenshots return 200 from the
     classroom host.
3. A tutorial generated against a preview build, an earlier build id, an
   unauthenticated shell, or produced by string-relabelling an older tutorial
   package does not satisfy this gate.
4. If the tutorial is hidden for a release, the release record says so and the
   public-production gate remains open until it is regenerated.
5. The published Pilot-11 tutorial and its relabelled preview copy are stale
   relative to the current class-enrolment/Mandarin player and are **not**
   accepted for the Pilot-12 classroom or public release without genuine
   Pilot-12 English and Simplified-Chinese Mandarin tutorial packages verified
   by the deployment preflight and independent acceptance.

---

## 14. Resource management and backup retention

Follow `AGENTS.md` housekeeping rules. In summary:

1. Keep the active web root and the three newest recoverable `web.bak-*`
   directories. Keep named milestone backups only.
2. Before deleting a backup, SHA-256 every file and compare it with active
   roots, retained backups, FSI releases, accounts/production web and tracked
   lesson content. Archive unmatched files with a manifest.
3. Do not delete an active service root, a process working directory, a live
   Caddy/systemd target, a student database or its backups, the independent
   acceptance suite, OpenViking resources or frozen S1 files.
4. `/tmp` is a small tmpfs for short-lived scratch. Large builds, worktrees,
   benchmark accounts and acceptance runs use `/var/tmp` or `~/scratch`.
   Keep `/tmp` below 25% utilisation.
5. Temporary build/test directories expire after 7 days unless they are named
   evidence, an active rollback, a student database, or another agent's active
   worktree.
6. Record before/after `df -h /`, `df -h /tmp`, `free -h` and swap when cleaning
   up. Update the housekeeping record and OpenViking.
7. Backups containing credentials, sessions or learner data are mode 0600 and
   outside the served web root. Test-restore them before relying on them.

---

## 15. Conflicts resolved

This section is normative. It records the resolution of older, conflicting
instructions rather than silently choosing one.

| Conflict | Older positions | Resolution |
|---|---|---|
| **Pilot verdict** | SRS8 says five-student pilot FAIL until P1/P2 fixed; SRS9 says conditional PASS | SRS9 supersedes SRS8 **only** for the five-student pilot, because P1/P2 were fixed and the four conditions were defined. Public production remains FAIL. A post-condition verification must be recorded; a conditional PASS is not an unconditional release. |
| **Acceptance baseline** | `4d752d41` (SRS7/SRS8) vs `66ebe33e` (SRS8/SRS9) vs `828adf11` (runtime integration) | `66ebe33e` / tree `7ad35789` is the frozen gate. `4d752d41` is historical. `48d7ad02` and `828adf11` are additive evidence, not a replacement gate. |
| **Runtime identity** | `a4133ff6` (SRS6–SRS8) vs `df12b5f` (SRS9 integration) vs older production `c94eb7e2` | The current pilot uses `df12b5f` rebuilt at `-O2` with the `server` profile. `a4133ff6` is historical. The old production runtime is not the current release. No canonical merge without D1 correction and approval. |
| **D1** | Runtime containment gives PASS for the SRS9 pilot server profile; D1 is still uncorrected | PASS applies only to the `server` profile. Constrained and canonical profiles remain blocked until D1 uses the managed-heap limit. Do not generalise the pilot PASS to a canonical runtime. |
| **Browser-facing URLs / domains** | Older docs use `https://160.30.240.168:9481`, `https://160.30.240.168:9466`, `learn.tungjung.nz:9456` and other high ports | Superseded by §1.1 (2026-12-14): browser-facing development/evaluation uses only `https://preview.canto.tungjung.nz/...` on trusted 443; experimental features use `/experimental/<feature>/` paths; no raw IPs or non-standard ports in teacher/student URLs; `learn.tungjung.nz` is production-only. |
| **TLS** | Staging local CA / high-port pilot vs trusted 443 everywhere | Every teacher/student interface requires a publicly trusted 443 certificate under §1.1; self-signed/high-port listeners are internal loopback backends only. Production uses `learn.tungjung.nz`; preview/evaluation uses `preview.canto.tungjung.nz`. |
| **Service units** | Early deployments used transient `systemd-run`; later deployments use persistent units | Persistent, enabled units are mandatory for pilot and public. Transient units may be used only for disposable experiments, never described as a release service. |
| **Teacher credentials** | Older docs use `teacher:test` / `canto:test`; current setup has a private teacher password | `teacher:test` is disabled and must not return. The teacher credential is private and separate. `canto:test` is staging-only and must not be the public student credential. |
| **Pilot account state** | One pilot record says the five accounts are active; a later safety paragraph says they are quarantined | The database and teacher dashboard are authoritative: `pilot01`–`pilot04` and `graham` active with zero rows; `pilot05` quarantined. The prose error must be corrected in the release record. |
| **Preview vs classroom** | Preview and classroom share player files; earlier promotions copied whole trees | Presentation files may be promoted by reviewed diff only. The authenticated shell, accounts app, Caddy/auth and version must never be replaced by the preview tree. |
| **Production status** | An older report says production `presentation3` is deployed; the current 70-lesson release is separate | The old public site is a legacy deployment, not acceptance of the current curriculum or SRS9 pilot. Current public production remains gated by §6. |
| **Tutorial** | Old tutorial reports say the tutorial is deployed and verified; player has changed since | The old tutorial is stale. It must be regenerated and verified against the exact classroom build before classroom/public exposure. |
| **Test ownership** | `tests/srs7`, `tests/srs8`, `tests/independent/...` | The independent suite is the acceptance authority. Implementation suites are useful but are not independent acceptance. |
| **Native review** | Content is deployed; register says 0/3,201 audio approved | Deployment is not approval. Pilot may show draft/teacher-review badges; public production needs sign-off or withholding. |

---

## 16. Mandatory release checklist

Use this as the release record template. Mark each item PASS / FAIL / N/A with
a link to evidence.

```text
[ ] Build id, Git commit/tag and all asset hashes recorded
[ ] Runtime source, profile, modules, flags, SHA-256 and debug sections recorded
[ ] ./check-frozen-s1.sh passes
[ ] Independent gate run unchanged; report commit/tree recorded
[ ] Additive probes run; verdict recorded
[ ] Pilot conditions closed, or public production has no conditions
[ ] Database backup, integrity_check, counts and SHA-256 recorded
[ ] Restore rehearsal on an isolated copy passed
[ ] Rollback package and rollback rehearsal recorded
[ ] Domain/URL policy: trusted https://preview.canto.tungjung.nz path (no raw IP/port); learn.tungjung.nz production-only
[ ] Student login, teacher login and teacher-path isolation tested
[ ] Lesson progression, reveal, dictionary, audio tested
[ ] Review grading and cloud save/reload tested
[ ] Accounts/IDs/progress preserved; no test accounts in the learner set
[ ] Services enabled, active, NRestarts=0 after controlled restart
[ ] Logs inspected: no halt/OOM/5xx/secrets; resource peaks recorded
[ ] Public TLS verified in an ordinary browser (public only)
[ ] Tutorial regenerated and frame-reviewed against this build
[ ] Native-review status and badges match the register
[ ] Backup retention and disk/resource check recorded
[ ] Operator release decision recorded in Git and OpenViking
```

Suggested evidence commands:

```sh
./check-frozen-s1.sh
sha256sum glon web/host.js web/style.css web/version.js web/student/app.js
systemctl --user show glon-accounts-staging.service \
  -p ActiveState -p NRestarts -p ExecStart
journalctl --user -u glon-accounts-staging.service --since '2026-12-10 00:00'
curl -fsS https://<host>/version.js
openssl s_client -connect <host>:443 -servername <host> </dev/null 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates
```

For a database backup when the `sqlite3` CLI is unavailable, use the SQLite
backup API from Python (as in §8.1), never a bare `cp` of a live database.

---

## 17. Recommendations, not release gates

These improve safety but do not replace a mandatory gate:

1. Automate a preflight script that checks build id, hashes, service state,
   backup age and certificate expiry.
2. Add a Caddy rate limit and a smaller login-body limit; keep the
   classroom-NAT lockout limitation visible.
3. Add an app-level teacher credential so the loopback header is not the only
   teacher control.
4. Redact client IPs from long-lived application logs, or shorten retention.
5. Encrypt backups at rest and store an off-host copy.
6. Add a release dashboard that links Git commit, build, deployment record,
   acceptance report and tutorial build.
7. Automate tutorial capture and frame comparison.
8. Make the native-review register machine-readable and fail the content
   validator when a learner-facing card has an unapproved audio clip without a
   badge.
9. Record peak RSS and disk trends automatically for every release.

---

## 18. Deferred engineering improvements

These are known and recorded, but they are **not** permission to weaken a gate
for the class they affect.

| Item | Status | Gate impact |
|---|---|---|
| D1: SQLite reply cap uses the wrong heap limit on constrained profiles | Open | Blocks canonical/constrained runtime, not the SRS9 `server` pilot |
| Canonical runtime merge | Not authorised | Separate approval after D1 and re-acceptance |
| R1: legacy id-less history duplication | Open | Pilot uses fresh accounts; public production blocked without fix/risk acceptance |
| N1: requests lost before Caddy | Open; root packet capture needed | Public production blocked or formally risk-accepted; pilot documented |
| Restore time for 2,000–10,000 reviews | 47–77 s observed | Usability limitation; monitor |
| Classroom NAT login lockout | Open | Public-production review item |
| 409 “stale lesson version” wording for bound refusal | Cosmetic | Recommendation |
| 60 s pre-Caddy hangs | Not reproduced consistently | Public-production investigation |
| Crash-timeline misattribution for start-up failures | Tooling | Recommendation |
| Stronger app-level teacher auth | Not implemented | Recommendation; loopback boundary mandatory |
| P1/P2 legacy repair evidence | Retained | Do not delete evidence |

---

## 19. Change control for this policy

1. Any change to a mandatory gate, baseline, credential rule, backup rule or
   release class requires an explicit commit to this document.
2. The commit message names the policy section and the reason.
3. The corresponding OpenViking index entry is updated in the same change.
4. A release cannot cite a rule that exists only in a chat message, a transient
   note or an uncommitted local file.
5. If a release must deviate, the deviation is recorded in the release record
   with the policy section, the operator decision and the expiry. Silent
   deviation is a governance failure.

---

## 20. Current status snapshot (2026-12-11)

This snapshot is context, not a substitute for the release record.

| Area | Status |
|---|---|
| Curriculum preview | Shared root build `20261210-player-ux-02` remains at `https://preview.canto.tungjung.nz/student/`; vocabulary experiment build `20261214-preview-path-01` is live on the trusted path `https://preview.canto.tungjung.nz/experimental/vocabulary-01/` after operator SIGUSR1 reload (root Caddy PID preserved; no IP/high-port user URLs); preview teacher credential rotated, root hash activation pending operator |
| Student classroom pilot | Build `20261211-srs9-pilot-09` deployed 2026-12-12 with teacher management restored (same-origin POST 200, foreign 403); 5 genuine active, 224 archived, 2 quarantined; pre-deployment backup retained; old tabs must reload |
| Shared-device privacy | pilot-09 deployed: per-account local profiles with migration, signed-out lock hiding all progress, account-only profile UI, stale-tab session/CSRF fence, pending-queue merge and PBKDF2 offline unlock; independent acceptance PASS `4fc001a0`; superseded candidates stopped and copied accounts disabled |
| Student PWA | pilot-08 candidate: student-only manifest and `粵` icon set (192/512 any+maskable, Apple, favicon), standalone display, iOS metadata; Chromium installability errors 0; offline, update, persistence and account isolation PASS; iOS/standalone device checks open |
| Pilot runtime | `df12b5f` rebuilt `-O2`, `196288e4…`, server profile |
| Pilot services | `glon-accounts-staging.service`, `glon-accounts-caddy.service` enabled/active, `NRestarts=0` |
| Pilot TLS | **PASS** — `learn.tungjung.nz` public HTTPS on Let’s Encrypt; Host-header correction and staging-CA upstream verification verified; canto/preview sites unaffected |
| Independent acceptance | SRS9 conditional PASS (`b7acf1db`); pilot-09 browser-enrolment PASS (`4fc001a0`) with tutorial `f85c557c`; final live acceptance and G13 closure pending Claude |
| Public production | Old `canto.tungjung.nz` presentation3 deployment; current 70-lesson release **not** accepted for public production |
| Tutorial | Published Pilot-11 password tutorial `tut-20261216a` on live staging; Pilot-12 preview carries it with Pilot-12 build references and `tests/tutorial.js` 20/20 including the password section; G13 remains open pending regeneration/recapture against the exact deployed Pilot-12 build with class-enrolment/supplementary sections, frame review and live verification |
| Native review | Register open (78 items + 5 word entries); 0/3,201 audio clips approved; badges mandatory |
| Canonical runtime | Not merged; D1 open |
| Open blockers | G13 final live acceptance; physical-device PWA checks (separate gate); R1, N1, native review, D1 for canonical, policy GitHub push |

References: `AGENTS.md`, `MEMORY.md`,
`docs/design/GL-LANGUAGES-PILOT-RELEASE-01.md`,
`docs/design/GL-SRS9-PILOT-INTEGRATION-01.md`,
`docs/design/GL-SRS9-FAILURE-CONTAINMENT-01.md`,
`docs/design/GL-SRS9-R1-N1-AND-PUBLIC-LIMITATIONS.md`,
`docs/design/GL-LANGUAGES-PLAYER-UX-REFINEMENT-01.md`,
`docs/design/GL-CANTONESE-NATIVE-REVIEW-REGISTER-01.md`,
`docs/design/GL-CANTONESE-CURRICULUM-AUDIT-01.md`,
`tests/independent/srs6-claude/ACCEPTANCE-REPORT.md`.
