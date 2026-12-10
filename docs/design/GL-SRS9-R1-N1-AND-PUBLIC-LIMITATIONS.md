# SRS9 R1/N1 and public-production limitations

Date: 2026-12-10
Status: **recorded, not fixed in the pilot release**
Source: GL-SRS9-INDEPENDENT-ACCEPTANCE-01 (`b7acf1db`)

## R1 — legacy id-less history is duplicated on the server

**Symptom.** The unchanged `srs7/run_all.sh` fails `legacy/identical repeats`
and `legacy/reconcile`: the server holds 6 id-less events where the client has
3. A fresh restore still shows 3, because the client deduplicates locally.

**Cause.** SRS9 migration creates `_legacy_` bucket rows for pre-SRS9 events
but leaves the original pre-SRS9 history row
(`__srs_h_<item>_<device>_<n>`) in place. Events without ids cannot be
deduplicated across rows by the server union, so the same id-less event is
counted in both the original row and the migrated row.

**Scope.** Only histories created before SRS9 that contain id-less events.
SRS9-format events have stable ids and reconcile exactly. The five fresh pilot
accounts have no legacy progress, so they are unaffected.

**Pilot workaround.** Do not import pre-SRS7/SRS8 histories. The five pilot
accounts are empty; no legacy migration is performed in this release.

**Required fix (separate task).** After a successful `_legacy_` migration,
retire the original row (or move its id-less events into the legacy rows and
delete it) in the same transaction; add an id-less repeat/server-count
regression. Verify the client still restores 3 events. Do not ship the fix
without the unchanged suite.

## N1 — requests lost before Caddy

**Symptom.** The first `srs7/run_all.sh` run had isolation 37/38 and canaries
1/2: a small number of client requests timed out without reaching Caddy.
The focused rerun of the error-path and isolation steps passed: 1,000 requests,
20/20 canaries, 0 timeouts, 0 responses ≥500, isolation 38/38.

**Cause.** Not established. The requests never appear in Caddy's access log;
this is a network-path/TLS-connection issue before the application. A root
packet capture is needed.

**Pilot impact.** Low in the acceptance run; data was not lost and clients
retry. A five-student supervised pilot can tolerate it; public production
cannot ship without a root-cause trace.

## Other public-production limitations

- 9456 uses a staging Caddy local-CA certificate (short lifetime). Condition 1
  requires the public edge certificate/DNS change.
- The runtime allocator still fail-stops on a genuine OOM outside the capped
  SQLite reply path.
- Restores of 2,000–10,000 reviews take 53–77 s at the accepted page size; at
  `-O0` the 60 KB sync pages took 10–15 s, so the `-O2` deployment should be
  re-measured before a large cohort.
- A legacy 5,000-review account is stored as 4,222 rows; storage growth and
  sync-page count need monitoring.
- Classroom shared-address lockout: 30 failed logins from one IP lock out all
  students behind that NAT for up to five minutes. A dedicated edge limiter and
  self-service unlock are needed for production.
- The history-bound refusal returns a 409 whose message says “stale lesson
  version”; it is operationally ambiguous with a real version conflict.
- `crash_timeline.py` misattributes runs when a startup failure prints no
  “listening” line; fix the parser before using it for production evidence.
- The constrained-profile D1 correction is a separate task; the 3,616-byte
  constrained reply cap is not documented in the D1 packages yet.
- No Mandarin localisation or further curriculum development is started in this
  release.
