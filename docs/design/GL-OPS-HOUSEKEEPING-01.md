# GL-OPS-HOUSEKEEPING-01 — backup and temporary-directory cleanup

Date: 2026-12-10
Scope: development VPS; no service, database, independent test or engineering
record was removed.

## Disk

| | Before this cleanup | After |
|---|---:|---:|
| Root filesystem used | 32 GB (83%) | 24 GB (63%) |
| Available | **6.4 GB** | **14 GB** |
| `~/glon-languages` | 5.8 GB | 2.0 GB |
| `web.bak-*` directories | 63 | 11 |

This follows the earlier manual recovery from 97% to 6.4 GB free. This cleanup
recovered a further **7.6 GB**, exceeding the 5 GB target.

## Active deployments preserved

- Accounts staging 9456 → 9455, build `20261210-srs8-06`.
- FSI preview 9466, build `20261210-fsi28-complete-01`.
- FSI authoring stage 9445/9446/9447, another agent's active working tree.
- `~/glon-languages` service on 9545/443, active web build
  `20261207-content04`.
- Production release `/var/tmp/glon-prod-release-20261207T185932Z` and
  `/var/tmp/glon-servernew2`.
- SRS6 test server on 9545, `/var/tmp/glon-srs6-build`.
- Accounts Caddy 9456.

## Website backups retained (11)

Three newest: `web.bak-audit1-final-20261206-204029`,
`web.bak-audit1-daily-20261206-192551`, `web.bak-audit1-20261206-185943`.

Milestones: `web.bak-cur2-final-20261206-183650`,
`web.bak-tutorial1b-20261206-145800`,
`web.bak-char2-20261206-094155`, `web.bak-char1a-20261205-215157`,
`web.bak-audio-20261205-132435`, `web.bak-publish-20261205-194216`,
`web.bak-ux1-20261204-044720`, `web.bak-ped5-20261205-065725`.

Removed **52** older/duplicate backups. The full list and hashes are in
`~/glon-languages/backups/unique-web-resources-20261210/INVENTORY.json` and
`MANIFEST.json`.

## Unique resources archived

SHA-256 comparison against active web, retained backups, FSI releases, FSI25
complete, accounts staging, production web, SRS6 web and tracked lesson
content found:

| Archive | Files | Bytes |
|---|---:|---:|
| `backups/unique-web-resources-20261210` | 1,007 | 23,685,722 |
| `backups/unique-fsi-staging-20261210` | 855 | 61,110,984 |

These preserve early audio clips, manifests, tutorial video, staging-only
fonts/text and other files not present in a retained root.

## FSI staging removed (20)

`glon-fsi-fsi26-preview-web`, `glon-fsi-fsi27-preview-web`,
`glon-fsi-fsi25-source-preview-web`, `glon-fsi-fsi25-06-preview-web`,
`glon-fsi-layout-fix`, `glon-fsi-accessible`, `glon-fsi-week3-stage`,
`glon-fsi-week4-stage`, `glon-fsi-fsi16-stage`, `glon-fsi-intermediate-stage`,
`glon-fsi-fsi25-source-stage`, `glon-fsi-fsi25-06-stage`, `glon-fsi26`,
`glon-fsi27`, `glon-fsi28`, `glon-fsi-fsi26-stage`, `glon-fsi-fsi27-stage`,
`glon-fsi-fsi28-stage`,
`glon-fsi-intermediate-preview-web.bak-20261209T093459Z`, `fsi25-baseline`.

Preserved: `/var/tmp/glon-fsi-stage`, `/var/tmp/glon-fsi-intermediate-preview`,
`/var/tmp/glon-fsi-preview-current`, `/var/tmp/glon-fsi-preview-releases`
(26/27/28), `/var/tmp/glon-fsi25-complete` and the small stage/backup
snapshots.

## Rollback set

- Website: three newest backups plus the named milestones.
- FSI: FSI25 complete tree and FSI26/27/28 releases.
- Accounts: SRS8 current; SRS7 rollback at
  `/var/tmp/glon-srs8-build/srs7-rollback`; SRS6 `app9455`/orig tree.
- Production: `/var/tmp/glon-prod-release-20261207T185932Z`,
  `/var/tmp/glon-servernew2`.
- Databases: pre-SRS8 backup and all DB backups under
  `~/glon-languages/backups` and `/var/tmp/glon-card-accounts-stage/backups`.

## Preservation checks

- Accounts staging DB `integrity_check ok`, 123 students.
- `~/glon-languages/private/accounts.db` ok.
- `/var/tmp/glon-servernew2/io/accounts.db` ok.
- Independent suite worktree `/tmp/glon-accept-baseline` and
  `tests/independent/glon-languages-acceptance` untouched.
- Repository and OpenViking engineering records untouched.
- No removed path was a live process working directory or a live service root.

## Policy

The normative policy is in `AGENTS.md` under “Housekeeping and backup
retention”. The dated operational record and unique manifests are under
`~/glon-languages/backups/`.
