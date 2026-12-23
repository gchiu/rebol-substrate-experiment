# GL-LANG-OPS-JAN27 — independent acceptance instructions (DeepSeek)

Branch `ops/gl-lang-ops-jan27` (from `bb15edcf`, the production lineage).
Everything is under `integrations/glon-languages-ops/`. Read
`docs/READINESS-REPORT.md` first.

## Rules
- **Do not change production**: no unit, Caddyfile, database or file under
  `/var/tmp/glon-card-accounts-stage`, `/var/tmp/glon-srs9-runtime`,
  `/var/tmp/glon-fsi-*`, `~/glon-seyip-recorder` may be modified. Do not stop
  any process you did not start (including the previews and Quin's recorder).
- Work only on replicas you build (`replica/setup_replica.sh`), on free
  loopback ports, with synthetic accounts. `--db copy` replicas contain real
  student data: keep them under your own scratch directory, never publish
  them, and list them for retirement.
- One browser at a time; the VPS has 2 GB RAM. Watch `free -m` and
  `/proc/pressure/memory`; stop if MemAvailable < 300 MB.
- Do not print or commit passwords (teacher.pass files, slips).
- Run the load test once, not concurrently with other heavy work.

## A. Login protection (requirement 4)
1. `setup_replica.sh B --db fresh --base P --edge-trust-xff` (live app) and
   `setup_replica.sh C --db fresh --base P2 --app login/app9457.login-01.glon --trusted-proxies --edge-trust-xff`; start both with `replica_ctl.sh`.
2. Confirm the candidate is exactly `make_login_candidate.py` output from the
   live app (`sha256sum`; rerun the generator) and review the 8 edits.
3. `tests/xff_probe.py` on a production-configured replica (no flags): expect `APP_SEES_PROXY_ADDRESS`.
4. `tests/login_policy_test.py B --expect baseline` (expect FAILED 5/15) and
   `C --expect candidate` (expect OK 15/15). Add at least one scenario of your
   own (e.g. two classrooms behind one address, or IPv6).

## B. Backups and restoration (requirement 2)
1. Make your own rehearsal recipient key; run `backup/glon_backup.py` with a
   config whose `dest` is in your scratch directory.
2. Check `MANIFEST.json` against the live sources (counts, recording checksums),
   permissions (0700/0600), that no secret is in the plaintext set, and that
   the archive is unreadable without the key.
3. `tests/restore_rehearsal.sh` on the archive; record timings.
4. Test failure paths: missing recipient, disk guard (set `reserve_bytes`
   huge), a corrupted archive byte → `glon_restore.py verify` must fail.
5. Exercise `glon_backup_serve.py` with `SSH_ORIGINAL_COMMAND` set (list, get,
   ack, refused commands, path traversal attempts such as `get ../x`).
6. Review the two PowerShell scripts (static review is enough unless Graham runs them).

## C. Storage migration (requirement 1)
1. `storage/migrate_storage.sh plan storage/production.conf` (read-only).
2. `tests/storage_rehearsal.sh WORK PORT`: expect MIGRATE_OK, ROLLBACK_OK and
   0 lost acknowledged saves in both phases. Try a failure injection (e.g.
   make the new Caddyfile invalid) and confirm the automatic revert.

## D. Load test (requirement 5)
Read `loadtest/classroom_load.py` (thresholds are fixed in `THRESHOLDS`).
Either rerun (`--minutes 65 --students 30`, about 70 minutes, as a
`systemd-run --user` unit with `MemoryMax=250M`) or recheck the recorded run
with `--reanalyse REPLICA OUT`. Judge whether the workload is a fair model of
`student/cloud.js` and whether any threshold failure is a product problem or
a harness artefact.

## E. Roster, monitoring, redirects, capacity
- `roster/glon_roster.py check/apply/transfer/reset/list` against a replica
  with a synthetic CSV; verify compulsory change, slips 0600, no passwords in
  the result CSV, rerun idempotency.
- `monitor/glon_health.py --print` with a scratch `state_dir`.
- Vocabulary preview redirects: `curl -sk -o /dev/null -D - -u canto:… https://preview.canto.tungjung.nz/experimental/vocabulary-01/student` → Location under `/experimental/vocabulary-01/`.
- `capacity/probe_capacity.sh` on the live app and the candidate; compare with `docs/CAPACITY-INVESTIGATION.md`.
- `tests/quarantine_regression.js --expect-defect` on a replica: the defect
  must reproduce; without the flag it must fail (until the client is fixed).

## Verdict
Report PASS/FAIL per requirement with evidence, every defect with a
reproduction, and anything you could not test. Commit your report on a
separate branch; do not push from WSL.
