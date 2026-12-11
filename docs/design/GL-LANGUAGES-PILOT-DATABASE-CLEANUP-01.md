# GL-LANGUAGES-PILOT-DATABASE-CLEANUP-01

Date: 2026-12-11
Status: **PASS — live database cleaned, genuine accounts preserved, regression
dataset archived, teacher dashboard filtered**
Policy: `docs/GLON-LANGUAGES-RELEASE-POLICY.md`
Live classroom: `20261210-srs9-pilot-04`
Pilot-06: candidate unchanged on 9467; not promoted

## 1. Inventory before cleanup

| Measure | Value |
|---|---:|
| Students | 230 |
| Active | 225 |
| Quarantined | 5 |
| Sessions | 1,427 |
| Active sessions | 0 |
| Lesson/SRS rows | 17,719 |

Genuine participants:

| ID | Username | Role |
|---:|---|---|
| 247 | `pilot01` | active student |
| 248 | `pilot02` | active student |
| 249 | `pilot03` | active student |
| 250 | `pilot04` | active student |
| 251 | `pilot05` | quarantined spare |
| 254 | `graham` | active student |

All 224 remaining accounts were historical regression/test accounts.

## 2. Archive before change

Two consistent SQLite copies were made with the backup API:

```text
backups/pre-account-cleanup-20261211T011458Z.db
backups/regression-dataset-20261211T011458Z/accounts.db
SHA-256 a3b494d6063b10fba471cc5e0ede0cc1b0de25bc7a55ddb03377adca8baab585
27,291,648 bytes, PRAGMA integrity_check = ok
```

The regression archive directory also contains:

```text
manifest.json          full private manifest (credentials not in Git)
manifest-public.json   sanitized account/status/count manifest (in Git)
README.md              restore warning: isolated test copy only
```

The archive retains all historical test accounts, sessions and progress rows
for future independent testing. It is not served and must never be restored
over the live database.

## 3. Cleanup operation

One `BEGIN IMMEDIATE` transaction:

```sql
UPDATE students
   SET status='archived'
 WHERE username NOT IN
       ('graham','pilot01','pilot02','pilot03','pilot04','pilot05');

UPDATE students
   SET status='quarantined'
 WHERE username='pilot05';

UPDATE sessions
   SET revoked_at=strftime('%s','now')
 WHERE revoked_at IS NULL
   AND student_id IN (
     SELECT id FROM students
      WHERE username NOT IN
            ('graham','pilot01','pilot02','pilot03','pilot04'));
```

The five genuine accounts keep `active`; `pilot05` remains `quarantined`; the
224 historical accounts are `archived`. Their live progress/SRS rows remain
attached for audit; the complete dataset is separately archived. They are not
visible in the active dashboard.

After:

| Status | Accounts |
|---|---:|
| active | 5 |
| archived | 224 |
| quarantined | 1 (`pilot05`) |
| active sessions | 0 |
| unrevoked non-genuine sessions | 0 |

`PRAGMA integrity_check` = `ok`. Live DB SHA-256 after cleanup:
`1543b1ff691b985b9ca87b8bc9255990c304c63729a5f7094865f1245945495c`.

## 4. Genuine account preservation

The five active rows were compared to the archive before and after:

- IDs unchanged: 247, 248, 249, 250, 254;
- usernames, display names and statuses unchanged;
- password algorithm, salt, verifier, scrypt parameters and creation time
  unchanged;
- `pilot05` ID 251 remains the quarantined spare;
- genuine progress rows: 0 before and 0 after.

No genuine credential was reset or rehashed.

## 5. Authentication verification

| Account | Login | Sync | Logout |
|---|---:|---:|---:|
| `pilot01` | 200 | 200 | 200 |
| `pilot02` | 200 | 200 | 200 |
| `pilot03` | 200 | 200 | 200 |
| `pilot04` | 200 | 200 | 200 |
| `graham` | 200 | 200 | 200 |
| `pilot05` (correct password) | 401 | — | — |
| `editdemo2` (archived) | 401 | — | — |

Public endpoint `https://learn.tungjung.nz`:

```text
graham login 200, sync 200, logout 200
pilot05 login 401
editdemo2 login 401
```

The login handler checks `status='active'` before password verification, so
`archived` and `quarantined` accounts cannot authenticate even with a valid
historical password. All sessions for non-genuine accounts are revoked.

## 6. Teacher dashboard

`web/classroom/progress.html` now filters the Manage-students table client-side:

- **Active students** (default) — 5 rows;
- **Archived / disabled** — 225 rows (`224 archived + pilot05`);
- **All accounts** — 230 rows.

The progress table remains server-filtered to active accounts and shows
“5 active students”. No accounts-app or schema change was needed.

Teacher API smoke:

| Check | Result |
|---|---:|
| `/api/teacher/progress` | 200, 5 students |
| `/api/teacher/students` | 200, 230 total (5 active / 224 archived / 1 quarantined) |
| `enable pilot05` | 200 |
| `disable pilot05` | 200; final status quarantined |
| `/api/teacher/hash` | 200 |

Screenshots: `dashboard-active.png`, `dashboard-archived.png`.

## 7. Pilot-06 coordination

- The dashboard filter was copied into the pilot-06 candidate
  (`candidate-pilot-06/web/classroom/progress.html`, SHA-256
  `5026d3b6…`) so the later player/tutorial deployment cannot restore the old
  230-row table.
- The candidate presentation bundle was regenerated:
  `https://160.30.240.168:9466/candidate/pilot-06/pilot-06-presentation.tar.gz`
  SHA-256 `3d2638081927fc46a288689dba80b6b4467b516b1fba9f1fa20ef0d0d93b3ade`.
- Claude’s final tutorial `01d1f17a` / `tut-20261211b` is installed in the
  candidate; `tests/tutorial.js` now requires “Reading the prompt” instead of
  the removed “Coming to the classroom” section.
- Candidate tutorial test: **20/20**.
- The combined player + final tutorial + dashboard release was deployed as
  `20261211-srs9-pilot-06` on 2026-12-11. The live database was preserved;
  Claude’s post-deployment UX/persistence check remains open for G13.

## 8. Rollback

Restoring the pre-cleanup database would re-activate the historical test
accounts. Use only if cleanup caused an unrelated defect:

```sh
systemctl --user stop glon-accounts-staging.service
cd /var/tmp/glon-card-accounts-stage/private-card-accounts
cp accounts.db accounts.db.pre-cleanup-rollback-$(date -u +%Y%m%dT%H%M%SZ)
cp /var/tmp/glon-card-accounts-stage/backups/pre-account-cleanup-20261211T011458Z.db accounts.db
rm -f accounts.db-wal accounts.db-shm
systemctl --user start glon-accounts-staging.service
```

Restore the regression archive only into an isolated test copy, never over the
live classroom.

## 9. Limits

- The 17,719 historical lesson/SRS rows remain in the live database attached to
  archived accounts; they are not visible in the active dashboard. A separate
  approved purge can remove them later if desired.
- `archived` is a new status value understood by the login check (active only)
  and the dashboard filter; no schema migration was required.
- The candidate database remains a separate copy; this cleanup did not modify
  it.
- Public HTTPS, R1/N1, native review and pilot-06 tutorial/deployment gates are
  unchanged.

## 10. Records

- Git: this document, `docs/design/pilot-db-cleanup-01/`, dashboard file.
- OpenViking: `glon-languages/pilot-db-cleanup-01.md`.
- Private archive: `backups/regression-dataset-20261211T011458Z/` (mode 0600).
- Pre-cleanup rollback: `backups/pre-account-cleanup-20261211T011458Z.db`.
