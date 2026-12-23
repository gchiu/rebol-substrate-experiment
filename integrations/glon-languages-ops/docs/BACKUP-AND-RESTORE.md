# Backups, off-server copies and restoration

## What is backed up (backup/glon_backup.py)
| Group | Content |
|---|---|
| database | `accounts.db` via the SQLite online-backup API (consistent while the classroom runs): students, password hashes, classes, enrolments, supplementary access, all lesson/SRS progress |
| seyip-recordings | `~/glon-seyip-recorder/data` (recordings.json, corrections.json, originals/, takes/), queue.json |
| cantonese-teacher-recordings | pronunciation-review recordings.json, drafts/, decisions, selection, lexicon.json, audio/manifest.json, approved `word-teacher-*.wav` |
| classroom-config | app9457.glon, Caddyfile, deploy records, version files, edge snippet, systemd user units |
| preview-config | vocabulary and Mandarin preview Caddyfiles, Seyip recorder app |
| secrets (encrypted archive only) | `~/glon-languages/private`, `~/.config/glon-languages`, the app's TLS directory |

Each set has `MANIFEST.json`: SHA-256 and size of every file, database
`integrity_check`, row counts per table, students by status, newest progress time.

## Schedule and retention
- systemd user timer `glon-backup.timer`: 14:30 UTC (03:30 NZDT, after the
  school day) and 07:30 UTC; `Persistent=true` catches up after downtime.
- Local sets: newest 7 plus one per week for 4 weeks (~35 MB each today).
- Encrypted outbox for the Windows pull: 14 days (~3 MB each today).
- Disk guard: refuses to run unless free space ≥ 2 × (data size) + 2 GB.
- Failure or a missing run → `status.json` → health check alert and the
  Windows pull shows a warning.

## Encryption
`openssl cms -encrypt -aes-256-gcm` to a recipient certificate. The server
holds only the certificate (public). The private key and its passphrase stay
on Graham's computer (and a second offline copy, e.g. a USB key in a safe
place). **Without the key the off-server archives cannot be read.**

One-time key setup on Windows (Git Bash or WSL `openssl`):
```
openssl req -x509 -newkey rsa:4096 -days 3650 -subj "/CN=glon-backup-recipient" \
  -keyout glon-backup-key.pem -out glon-backup-recipient.pem      # asks for a passphrase
```
Copy only `glon-backup-recipient.pem` to the VPS as
`~/.config/glon-ops/backup-recipient.pem`.

## Off-server pull to Windows (backup/windows)
1. `powershell -ExecutionPolicy Bypass -File Register-GlonBackupPull.ps1`
   creates `%USERPROFILE%\GlonBackups` (owner-only), a dedicated SSH key and a
   scheduled task (at logon, daily 09:00, catch-up when missed).
2. Add the printed line to `/home/graham/.ssh/authorized_keys` on the VPS. It
   allows only `glon_backup_serve.py` (list, get, ack, status) with
   `restrict` (no shell, no forwarding, no PTY).
3. Each run fetches every outbox archive not yet held (so missed days are
   recovered while the server keeps 14 days), checks SHA-256, sends an ack,
   and warns (message box + `pull.log`) on any failure, a server backup older
   than 36 h, or server health alerts.
4. The server records each ack; the health check alerts when no verified
   pull happened for 50 h (enable `pull_enabled` after the first pull).

## Restore
Verify only (any time): `glon_restore.py verify ~/glon-backups/sets/<STAMP>`
or, for an archive, add `--key glon-backup-key.pem --pass-file FILE`.

Rehearsal (isolated; never touches live): `tests/restore_rehearsal.sh ARCHIVE KEY PASSFILE WORKDIR PORT`.
Measured 2026-12-23: decrypt+verify 0.4 s; replica serving the restored data
6.9 s after start; 262 students, 17,862 lesson rows, all row counts and 23
recording checksums match.

Putting a backup into service (operator, after approval):
1. Extract: `glon_restore.py extract ARCHIVE /home/graham/restore-<STAMP> --key … --pass-file …`
2. `systemctl --user stop glon-accounts-staging.service`
3. Move the current `accounts.db*` aside (do not delete), copy the restored
   `accounts.db` into the io-root, `chmod 600`.
4. `systemctl --user start glon-accounts-staging.service`; check
   `https://learn.tungjung.nz/api/session` and the teacher page.
5. Recordings: copy back only the files reported missing or changed.
Expected classroom downtime: under 10 seconds for the database step.
