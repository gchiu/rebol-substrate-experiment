# Phase 2: `candidate-pilot-10` and the account-management preview (2026-12-16)

These two were deferred in phase 1 because Pilot-12 depended on them.
DeepSeek removed the dependencies (`class-enrolment-01` 25f00fc). I checked
the removal independently, then retired both, as previously approved.

## Dependency removal checked independently

| Dependency | Result |
|---|---|
| Pilot-12 preview TLS | `Caddyfile:10` now uses `/var/tmp/glon-class-enrolment-01-preview/candidate.crt` and `.key` (key 0600, link count 1). The cert served on `:9499` has SHA-256 fingerprint `38:13:E9:…:F6:10`, matching the new file and different from pilot-10's (`21:D8:8E:…:52:C0`). |
| Test fixtures | `/var/tmp/glon-pilot12-fixtures/` (0700, files 0600): three databases, each passing `integrity_check`, with **0 live usernames, password hashes or salts**. |
| Tests and scripts at 25f00fc | No path or port reference outside historical docs and evidence. The two remaining hits are `pre_acceptance.py`, which checks that the old paths are absent, and a release-policy sentence banning raw ports. |
| Symlinks and processes | No symlink into either tree from the previews, fixtures, live stage, rollback tree or DeepSeek's checkout. No other process had a cwd, fd or mapping inside them. |
| Proxying | No established connections to 9470, 9476, 9496 or 9497. Their access logs were last written on 2026-12-15 (pilot-10 18:53, preview 19:08). No repository copy of a Caddy config routes to them. The root `/etc/caddy/Caddyfile` can't be read without sudo, so it wasn't inspected directly. |

**Correction to phase 1:** the account-management preview's database is
synthetic (0 live usernames, hashes or salts), not a copy of live as the
phase 1 record stated. The same applies to pilot-10's database.

## Retirement

- **Stopped by exact PID:** 2960926 (pilot-10 backend, 9476), 2960927
  (pilot-10 Caddy, 9470), 3403389 (preview backend, 9496) and 3403390
  (preview Caddy, 9497). The identities were confirmed from each process's
  cmdline and listening sockets. All exited within 10 s, and the ports
  closed.
- **Classification (`classify.py`), per file:**
  - `retained-copy`: same inode as, or byte-identical to, a file in a
    retained tree (live web, `web.pre-pilot11`, `web.pre-pilot10`,
    `web.pre-srs9`, Pilot-12 preview, Mandarin preview, fixtures);
  - `git`: an object in DeepSeek's checkout;
  - `dropped-throwaway`: TLS key, teacher password file, synthetic `cand*`
    passwords, PID files;
  - `archive`: everything else.

  | Tree | Files | Retained copies | Archived | Dropped |
  |---|---|---|---|---|
  | `candidate-pilot-10` | 4,465 | 4,452 | 8 | 5 (incl. `private-candidate-students.json`) |
  | account-management preview | 4,458 | 4,445 | 10 | 3 |

- **Databases:** WAL checkpointed after the services stopped, then
  `integrity_check` ok, and archived.
- **Archives:**
  `backups/retired-candidates-20261216/candidate-pilot-10-unique.tar.gz`
  (519,178 B) and `glon-account-management-01-preview-unique.tar.gz`
  (106,703 B), both mode 0600. Each was verified with `tar -d` and a
  member-count check before its directory was removed.
- **Manifests:** gzipped copies of the per-file manifests (SHA-256, size,
  class) are here; the full manifests are in the backups folder.

## Measurements (`measure.txt`)

| | Before | After |
|---|---|---|
| `/` used / free | 24,861 MB / 13,572 MB | 24,843 MB / 13,589 MB |
| `/tmp` | 210 MB (22%) | 210 MB (22%) |
| Memory available | 690 MB | 696 MB |
| Swap used | 1,343 MB | 1,298 MB |

About 17 MB of disk was freed. The trees looked like 630 MB, but nearly all
of it was hard links to files that retained trees still use.

## Verified afterwards

- Pilot-11 live: `20261215-srs9-pilot-11`, NRestarts 0, PID 3444079.
- Teacher dashboard: 200 with credentials, 401 without.
- Pilot-12 preview `:9499`: student page, Mandarin curriculum and
  `/api/session` all 200. Its backend (PID 3611367) was started by DeepSeek
  at 09:00, before this work.
- Mandarin, vocabulary and shared previews: up, PIDs unchanged.
- Rollback pair: all 8 files match published pilot-10.
- Fixtures intact.
