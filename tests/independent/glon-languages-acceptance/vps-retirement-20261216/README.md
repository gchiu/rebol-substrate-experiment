# VPS test-environment retirement, 2026-12-16

The operator approved retiring the pilot-06 to pilot-10 candidate
environments and the account-management preview, provided each was checked
for dependencies first. The work followed the AGENTS.md artefact-retirement
policy.

## Result

| Environment | Size | Decision |
|---|---|---|
| `candidate-pilot-06` | 78,948 KB | **Retired.** Unique material archived first. |
| `candidate-pilot-07` | 31,728 KB | **Retired.** Unique material archived first. |
| `candidate-pilot-08` | 32,996 KB | **Retired.** Unique material archived first. |
| `candidate-pilot-09` | 35,624 KB | **Retired.** Unique material archived first. |
| `candidate-pilot-10` (Caddy 9470, backend 9476, running) | 330,160 KB | **Deferred: Pilot-12 depends on it.** |
| `/var/tmp/glon-account-management-01-preview` (9496/9497, running) | 318,068 KB | **Deferred: Pilot-12 tests depend on it.** |

No service was stopped, since both running environments are deferred.

## Dependency checks

For candidates 06 to 09, nothing referred to them:
- no process had its cwd or an open file inside them;
- no systemd unit, timer, cron entry or tmux pane;
- no Caddy configuration, symlink or hard link;
- no reference in DeepSeek's active `class-enrolment-01` branch, its
  uncommitted Pilot-12 and Mandarin work, or the Pilot-12 and Mandarin
  preview trees.

Every file had a link count of 1. Their references in DeepSeek's repository
are only in historical design documents.

Pilot-12 depends on the two deferred environments in four ways:
1. `/var/tmp/glon-class-enrolment-01-preview/Caddyfile` line 10 loads its
   TLS certificate and key from `candidate-pilot-10/candidate.crt` and
   `candidate.key`. Removing them would break the Pilot-12 preview at its
   next Caddy start or reload.
2. `tests/class-enrolment-01/isolation_check.py`, lines 86–92, compares the
   Pilot-12 preview against `glon-account-management-01-preview/web` and its
   `accounts.db`. If those were removed, the check would silently skip that
   comparison.
3. `tests/account-management-01a/rollback_rehearsal.py:32` defaults
   `SYNTH_DB` to `candidate-pilot-10/private-card-accounts/accounts.db`.
4. `tests/account-management-01{,a}/browser.js` default the teacher file and
   logs to the account-management preview.

DeepSeek has been asked through OpenViking to repoint these. Both
environments can then be retired.

## Preservation

The policy says never to remove genuine database copies, and each candidate
held a copy of the student database. Each candidate's files that are not in
any Git object were packed into
`/var/tmp/glon-card-accounts-stage/backups/retired-candidates-20261216/candidate-pilot-NN-unique.tar.gz`.
The directory is mode 0700 and each archive 0600. The archives hold:
- the student databases, all passing `integrity_check` before archiving;
- access and Caddy logs;
- application copies, presentation and tutorial tarballs;
- pilot-06's pilot-04 tutorial backup (narration WAVs and video);
- prompt-role files and patches.

Each archive was verified byte for byte against the originals with
`tar -d`, and its member count was checked, before its directory was
removed. Throwaway secrets weren't archived: candidate TLS keys, candidate
teacher-password files, PID files and the Caddy local-CA state. Files whose
content already exists as a Git object in DeepSeek's checkout weren't
archived either; the manifest lists them as `git`.

Totals across the four candidates: 226 files archived, 75 already in Git, 39
throwaway files dropped. `manifest-pilot-NN.txt` lists every original file
with its SHA-256, size and how it was preserved.

## Disk and memory (`measure.txt`)

| | Before | After |
|---|---|---|
| `/` used / free | 24,982 MB / 13,450 MB (66%) | 24,846 MB / 13,586 MB (65%) |
| `/tmp` | 209 MB (22%) | 209 MB (22%) |

That frees 179,296 KB, minus 40,231 KB of archives: about **136 MB net**.
Memory and swap are unchanged, because no process was stopped.

## Verified afterwards

| Environment | Result |
|---|---|
| Pilot-11 live | `20261215-srs9-pilot-11`; student page and tutorial 200; NRestarts 0 |
| Teacher dashboard and API | 401 without credentials; with the private teacher credentials, 200 for both, listing 5 active students |
| Pilot-12 preview (127.0.0.1:9499) | 200, `20261216-srs9-pilot-12`; `/api/session` 200 |
| Mandarin (9483/9484) and vocabulary (9481) previews | still answering (401 behind their own logins) on unchanged PIDs 3454667 and 3214692; public preview paths 301 to the login |
| Shared preview (9466) | unchanged, PID 1214254 |
| Pilot-10 rollback pair (`app9457.glon.pre-pilot11-…`, `web.pre-pilot11-…`) | untouched |
| `backups/` | untouched, apart from the new `retired-candidates-20261216/` |

## Files

- `retire.sh`: the exact script run, first with `dry` and then with `apply`.
- `apply.log`, `measure.txt`: its output, and the measurements.
- `manifest-pilot-06.txt` to `manifest-pilot-09.txt`: per-file SHA-256,
  size and preservation class.
