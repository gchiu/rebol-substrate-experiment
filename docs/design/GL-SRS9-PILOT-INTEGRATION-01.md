# GL-SRS9-PILOT-INTEGRATION-01

Date: 2026-12-10
Status: **deployed to accounts staging 9456; Claude final independent acceptance pending**
Scope: staging only. Production, the canonical runtime branch and both
independent acceptance suites were not changed.

## Identity

| Item | Value |
|---|---|
| Build | `20261210-srs9-pilot-01` |
| Runtime | `/var/tmp/glon-srs9-runtime/glon` (server profile) |
| Runtime SHA-256 | `a0fd4e9c1ab8724506da62795f845d8ae4ee0e0d1e92e4633363cb08a5f0c32d` |
| `modules/web.glon` | `d9437ad362e2f82a6d87d9fa93838bc5ebb23b9e1319dfb566400526e145f54b` |
| Runtime basis | `integration/runtime-sqlite-reply-containment` `df12b5f`, based on acceptance baseline `66ebe33` |
| App | `app9457.glon` `66bfd3d4…aa40` |
| `cloud.js` | `1fbb8a91…3554` (SRS9 bounded history + legacy ownership) |
| `student/app.js` | `082dcdde…dd77` (accounts/SRS + narration/audio preferences) |
| `student/curriculum.json` | `55f8ead1…ca2c` (70 lessons) |
| `Caddyfile` | `7e2d4155…cac7` |
| Backend | `127.0.0.1:9455`, service `glon-accounts-staging.service` |
| Public staging endpoint | `https://canto.tungjung.nz:9456` |
| Student auth | Caddy basic auth `canto` + app student login |
| Teacher auth | Caddy basic auth `teacher`; teacher-only routes add `X-Glon-Teacher` |

The service was started at **13:01:12 UTC**. `NRestarts=0` after the final
start. Three earlier start attempts failed because `glon-lib` had not yet been
copied beside the new binary; those were corrected before the service became
active.

## Backups and evidence

| Item | Path |
|---|---|
| Pre-deployment database | `/var/tmp/glon-card-accounts-stage/backups/pre-srs9-20261210T125312Z/accounts.db` |
| Pre-deployment web tree | `/var/tmp/glon-card-accounts-stage/backups/pre-srs9-20261210T125312Z/web.tar.gz` |
| Pre-deployment app/Caddy/version | same directory |
| Pre-repair database | `backups/accounts-pre-repair-20261210T125312Z.db` |
| Pre-repair s7stage database | `backups/accounts-pre-repair-s7stage-20261210T125312Z.db` |
| Pre-overflow-repair database | `backups/accounts-pre-repair-overflow-20261210T125312Z.db` |
| Previous live web tree | `web.pre-srs9-20261210T125312Z` |

The pre-deployment database passed `PRAGMA integrity_check` and held 159
students / 7,060 rows. The production database and the Claude SRS8 evidence
directory were not modified.

## Content and audio

- 70 lessons, 1,629 cards, 792 used audio resources, 565 used characters.
- 45 narrated lessons; 25 foundation lessons intentionally have no narration.
- Three independent audio preferences are present: English narration,
  target-language narration, target-language answers. Defaults on; settings
  persist; manual and phrase replay remain.
- Live content validator against 9456: **0 errors**, 41 pre-existing warnings
  (21 character decomposition, 20 source geometry), 70 lessons / 1,629 cards.

## SRS9 verification

### 14,336-byte history bound

Five 40-event batches against a fresh history row:

```text
batch 0  incoming 5,214  200  version 1
batch 1  incoming 5,214  200  version 2
batch 2  incoming 5,214  409  (stored 10,404; union would exceed 14,336)
```

The stored row remained 10,404 bytes. The three server predicates use 14,336;
the accepted runtime cap is 16,384, so every legitimate SRS9 row fits.

### Automatic segmentation

Candidate test with a 150-event profile and two simulated device uploads:

```text
rows 4
codes 200 ×8
events 150, unique 150
max row 5,884 bytes, min 4,434
```

No row approached 7,000 bytes per chunk, the 14,336 server bound or the 16,384
runtime cap. No save was quarantined or permanently rejected.

### Sustained SRS9 workload and fragmentation

Account `s9pilotcheck` received 2,086 history events across five item keys:

```text
queued 59 rows
uploads 65
status Synced., pending 0, quarantine 0
100 consecutive syncs: 100 × HTTP 200
server rows 62, events 2,091, max row 10,404
```

Runtime RSS after the workload: about 43 MB. No halt, drain failure, restart or
unexpected termination occurred.

### Legacy migration

A pre-SRS8 event set was uploaded twice (two simulated devices) to the same
content-addressed bucket rows:

```text
events 5, unique ids 5, version 1 → 2
```

No duplication. Id-less repeats use one row per occurrence.

### Oversized records and student progress

A disposable 19,787-byte history row was inserted for `s9pilotcheck`:

- Sync with `history=1` excluded that history row but returned **11 materialised
  `__srs_*` item rows**, so item progress remained available.
- Repair split the row into 44 bounded rows, **80/80 events preserved**, largest
  7,586 bytes; the next sync returned all 80 events.

Repair results for the disposable test histories:

| Account | Before | After |
|---|---|---|
| `s8pgrow` | 1 row, 63,624 B, 400 events | 190 rows, 400 events, max 1,137 B |
| `s8state` | 132 rows, 1,265 events (1,212 unique), 34,374 B max | 421 rows, 1,218 events (1,212 unique), max 6,894 B; duplicate copies collapsed |
| `s7stage` | 22 rows, 333 events (103 unique), 9,273 B max | 67 rows, 333 events (103 unique), max 6,799 B |

`s8state` kept all 70 materialised item rows unchanged (20,540 bytes) and all 1,212 unique event ids; only duplicate copies were collapsed. No
history row anywhere in the live database now exceeds 14,336 bytes; the current
maximum is 10,404 bytes. `s8pgrow` remains quarantined; its history is preserved
in bounded rows, not deleted.

### Genuine data

`carduser` before and after:

```text
2 lesson rows, SHA-256 cb1b491c05ddef5d…
```

Unchanged. The 159 original accounts remain; the only new student is the
quarantined `s9pilotcheck` test account. Database `integrity_check` is `ok`.

## Teacher-controlled enrolment

Verified on live staging:

1. `POST /api/teacher/hash` with teacher basic auth returned a salt and hash.
2. `POST /api/teacher/students?username=…&display_name=…` returned **201**.
3. The new account logged in with the generated password (**200**).
4. `GET /api/teacher/students` returned the list; `/classroom/` returned 200.

The test account `s9pilotcheck` was then set to `quarantined` and its sessions
revoked; its rows remain for evidence. No public self-enrolment route was added.

## HTTPS

`https://canto.tungjung.nz:9456` presents a certificate with
`DNS:canto.tungjung.nz`, issued by the staging Caddy local CA. The chain
verifies when that root CA is supplied:

```text
curl --cacert <stage-caddy-root> --resolve canto.tungjung.nz:9456:127.0.0.1 …
→ 200
```

The public `https://canto.tungjung.nz/` on port 443 is a separate production
proxy and was not changed. A publicly trusted certificate on 9456 needs an edge
ACME site or installing the staging root CA; this is a staging trust
limitation, not a protocol failure.

## Remaining limitations

- Claude’s final independent SRS9 acceptance has not run.
- The 443 edge certificate is production; the 9456 certificate is local-CA
  trusted only.
- The runtime allocator still fail-stops on a genuine OOM; the reply cap
  contains the known SQLite path only.
- `s8pgrow` remains quarantined; `s9pilotcheck` is quarantined after testing.
- The constrained-profile D1 correction is a separate task; see
  `GL-D1-CONSTRAINED-PROFILE-CORRECTION-TASK.md`.
- Production and the canonical runtime were not modified.
