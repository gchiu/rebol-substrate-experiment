# GL-LANG-OPS-JAN27 — operational readiness report

Date 2026-12-23. Branch `ops/gl-lang-ops-jan27` from `bb15edcf` (production
lineage). Status: **implementation complete; awaiting independent acceptance
(DeepSeek) and Graham's decisions. Not production-ready by this report alone.**

Production changes made: **one**, the vocabulary-01 preview redirect fix
(§7). No change to the classroom service, its database, accounts, Quin's
recorder or recordings.

| # | Requirement | Verdict | Evidence |
|---|---|---|---|
| 1 | Persistent storage | **PASS (rehearsed); BLOCKED on approval** | STORAGE-MIGRATION-PLAN.md; migration 2.3 s, rollback 2.7 s, 0 lost saves |
| 2 | Backups and recovery | **PASS (rehearsed); BLOCKED on key setup and install** | BACKUP-AND-RESTORE.md; restore 0.4 s verify, 6.9 s to serving |
| 3 | Server resources | **PASS** | RESOURCE-INVENTORY.md; 10 obsolete processes proposed |
| 4 | Classroom login protection | **PASS (candidate); BLOCKED on deployment approval** | LOGIN-PROTECTION.md; candidate 15/15, live 5/15 |
| 5 | 30-student rehearsal | **FAIL (responsiveness); PASS (data safety)** | LOADTEST-REPORT.md |
| 6 | Classes and rosters | **PASS** | ENROLMENT-PROCEDURE.md; roster tool tested on a replica |
| 7 | Defects and monitoring | **PASS**, with the quarantine fix and N1 still open | §7 |
| 8 | Capacity investigation | **PASS (reconnaissance)** | CAPACITY-INVESTIGATION.md |

## 1. Persistent storage
`/var/tmp` is age-cleaned after 30 days; the live classroom (runtime, app,
web, database, recovery backups) and all previews live there. First live
files eligible around **16–18 January 2027**. Immediate protection: a
one-line `tmpfiles.d` exclusion (sudo). Migration to
`/home/graham/glon-languages-prod` scripted with automatic revert and
rollback; rehearsed on a production-shaped copy with real units while a
student saved: downtime 2.3 s, 37/37 and 35/35 acknowledged saves kept.

## 2. Backups
Consistent SQLite snapshot (backup API) + Seyip recordings + Cantonese teacher
recordings and review metadata + recovery config; SHA-256 manifest, integrity
and row counts; secrets only in the encrypted archive (CMS AES-256-GCM to a
key held on Windows); retention 7 daily + 4 weekly; disk guard; status file
and alerts. Windows pull over a restricted SSH key with catch-up and
missed-pull detection (PowerShell scripts statically reviewed; not run: they
need Graham's computer). Rehearsed with a rehearsal-only key: backup 26 s,
archive 3.1 MB; restore verified and served by a replica in 6.9 s; all 11 table
counts and 23 recording checksums match.

## 3. Resources
Baseline: MemAvailable 770–900 MB; 1.9 GB swap **allocated but no active
swapping** (≈1 page/s; mostly DeepSeek's idle opencode sessions); load ~0.
Ten obsolete processes (old previews and orphaned rehearsal runtimes) hold
~50 MB RSS and ~90 MB swap and ~0.2% CPU each; retirement proposed, nothing stopped.

## 4. Login protection
Root cause confirmed: the proxy chain makes every visitor 127.0.0.1, so 30
wrong passwords from anyone lock out everyone. Candidate app (8 exact edits,
no new top-level definitions) + `trusted_proxies` in the accounts Caddy:
classroom-aware address limit, case-insensitive account limit, purge. 15/15
scenarios (live configuration 5/15). Residual: username timing enumeration.

## 5. Load test
Data safety held under saturation: 0 of 22,307 acknowledged saves lost, no
duplicates, integrity ok, recovery from an app restart in 0.51 s, the live
classroom unaffected (p95 0.135 s), memory 59 MB, no swapping. But the app
saturates **one CPU core at ~7 signed-in requests/s**; with 30 students at the
modelled pace, p95 save 3.8 s and sign-in 2.9 s, sync 4.3 s. 10 students stay
near target; 20 are borderline. **The VPS is not the limit** (3 cores idle,
memory ample): a bigger VPS would not help. The real per-student pace is
unknown (no access log on the learn site).

## 6. Rosters
`glon_roster.py`: CSV check/apply (classes, temporary passwords with
compulsory change, Mandarin access), printable owner-only slips, transfer,
reset; idempotent reruns. Tested with 30 synthetic students on a replica:
slip sign-in → forced change → old password refused; transfer; reset.
A defect found in testing (rerun created duplicates) was fixed and retested.

## 7. Defects and monitoring
- **Cantonese preview redirects: fixed live.** `/student` and `/evaluation`
  redirected to the site root; now they stay under `/experimental/vocabulary-01/`.
  Backup `Caddyfile.pre-redirect-fix-20261223T104229Z`; graceful reload, preview
  Caddy PID 3214692 unchanged; Seyip recorder unaffected.
  **Incident during this step:** my first apply attempt selected the process
  by command-line text and sent SIGUSR1 to PID 3214690, an unidentified
  process (most likely a leftover launcher shell from when the preview was
  started 8 days ago) which then exited. The script's check then restored the
  original config. The preview Caddy and all routes were unaffected (verified).
  The script now signals only a process named exactly `caddy` with this config.
- **Quarantine message:** regression test reproduces it (one rejected
  cross-course row counted 3 times after 3 edition switches). Fix not
  implemented (shared client code); the test will pass once fixed.
- **N1:** documented with the capture plan (N1-NETWORK-ISSUE.md); needs root.
- **Monitoring:** `glon_health.py` (services, restarts, listeners, HTTPS and
  certificates, disk, memory, active swapping, PSI, backup age, off-server pull
  age, /var/tmp exposure) + timers. Tested: HEALTH_OK; not installed.
- **Runbook:** TEACHER-RUNBOOK.md (one page).

## 8. Capacity ("three more functions")
Measured: 3 more top-level functions (512-value outer block), but the binding
limit is the **640-entry function-site table: 6 sites left, 4 after login-01**.
Globals: 109 left. Runtime capacity reached because of the app's monolithic
CPS structure. Options: share repeated callbacks (~60–80 sites), split into
2–3 processes (also fixes the CPU limit), or a larger site table (runtime
experiment, separate approval).

## Decisions for Graham
1. Install the `/etc/tmpfiles.d/glon-languages.conf` exclusion (sudo) — before mid-January.
2. Create the backup key pair on Windows and install the recipient
   certificate; run `Register-GlonBackupPull.ps1` and add the restricted
   `authorized_keys` line; then I install the backup and health timers.
3. Deploy login-01 (app + `trusted_proxies` in the accounts Caddy) after
   DeepSeek's acceptance.
4. Approve the storage migration window.
5. The 30-student responsiveness: accept for supervised classes (data safe,
   slower), and/or authorise one of: longer client save debounce, faster sync
   reply, multi-process app. Also: enable a learn-site access log to measure a
   real lesson.
6. Session lifetime: one hour absolute causes a re-login wave at 60 minutes;
   keep, lengthen, or make sliding?
7. Retire the 10 obsolete processes listed in RESOURCE-INVENTORY.md.
8. Port 9456 (accounts Caddy) listens on all interfaces; restrict to loopback?
9. The authoring worker on 9447 (behind `/author/`) runs in a login session,
   not a unit; it will not survive a reboot.
10. Confirm the root Caddyfile sets no `trusted_proxies` (I cannot read it).

## Test artefacts to retire after acceptance (approval needed)
VPS `/home/graham/scratch/ops27.zCpP` (≈300 MB actual; web files are hard
links): replicas rep1, base1, cand1, load1, rest1, rest2, mig1, mig2,
`--db copy` replicas contain real student data; rehearsal backups `bk-test`
(rehearsal-only key); load-test results; roster test outputs (synthetic
passwords). Also `~/scratch/vocab-caddy-candidate.*` (5 small files) and
`/tmp/*.ops27v`, `/tmp/ops27-sess.py`. All replica units are stopped.
