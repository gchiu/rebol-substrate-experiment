# Pilot-10 deployment and rollback (prepared, not executed)

Deploy only after independent acceptance of pilot-10 is complete.

## Inputs (from Git)

| Part | Source |
|---|---|
| App and changed client files | `glon-languages-policy` `docs/design/teacher-progress-02/candidate/` |
| Tutorial `tut-20261214a` | `acct-r/runtime` `integrations/glon-languages-tutorial/` |
| Scripts | `glon-languages-policy` `docs/design/teacher-progress-02/deploy/` |

Build the source folder on the VPS (disk-backed scratch, not `/tmp`):

```
SRC=$(mktemp -d ~/.cache/agent-tmp/p10src.XXXX)
git -C <repo> archive glon-languages-policy docs/design/teacher-progress-02 | tar -x -C $SRC
mv $SRC/docs/design/teacher-progress-02/candidate $SRC/candidate
mv $SRC/docs/design/teacher-progress-02/deploy $SRC/deploy
git -C <repo> archive acct-r/runtime integrations/glon-languages-tutorial | tar -x -C $SRC
mv $SRC/integrations/glon-languages-tutorial $SRC/tutorial
```

## Deploy

```
bash $SRC/deploy/deploy-pilot10.sh $SRC            # preflight only
bash $SRC/deploy/deploy-pilot10.sh $SRC --apply
```

The script:
1. **Preflight:** live `app9457.glon` and `student/cloud.js` must be the recorded pilot-09 files
   (sha256 `25327974…` and `add76d93…`), live build `20261211-srs9-pilot-09`, more than 300 MB free.
2. **Builds the new tree beside live:** a hard-linked copy of `web/`. Changed files are replaced, never
   edited in place; the tutorial is installed; then the build string becomes `20261214-srs9-pilot-10`.
   It stops if any pilot-09 build string remains, and re-checks that live `cloud.js` is untouched.
3. **Backs up:** `app9457.glon.pre-pilot10-TS`; stops the service; copies the database with SQLite's backup
   API into `backups/accounts-pre-pilot10-TS.db` (mode 0600) and checks its integrity.
4. **Swaps by rename:** `web` → `web.pre-pilot10-TS`, new tree → `web`; installs the new app; starts the
   service; checks that the backend serves `20261214-srs9-pilot-10`.

The service is down only between stop and start (a few seconds). Student browsers pick up the new build
through the service worker; open tabs need a reload.

## After deploying

1. As teacher: the dashboard shows the five active students and "Showing 5 active of 237 accounts".
2. One disposable student, created from the dashboard:
   - the indicator states "Not signed in", "Signed in as …", "Saved on this device…" and "✓ Saved to your account";
   - a lesson reaches the teacher's progress table.
3. Independent suite: `pilot10/run_status_all.py pilot09/privacy_probe.py` (P1–P7).
4. The five genuine accounts: same IDs, statuses and lesson rows as before.
5. Disable the disposable accounts.
6. Tutorial: `tools/check_tutorial.py` (12 checks) and `tests/tutorial.js` (20 checks).

## Rollback

```
bash $SRC/deploy/rollback-pilot10.sh <TS>     # TS is in LAST-DEPLOY-pilot10
```

This restores the pilot-09 app and web tree by rename and restarts the service. The pilot-10 tree is kept as
`web.failed-pilot10-TS`. **The database is not restored:** pilot-10 does not change the schema, and restoring
the backup would lose progress saved since the deploy. Use the backup only if the data itself is damaged.

## Rehearsal (2026-12-14)

Both scripts were run on a hard-linked copy of the live tree with the candidate's synthetic database
(`DEPLOY_ROOT=…`, `DEPLOY_UNIT=` empty: no service changes). Results:
- **Ordering bug found and fixed:** the first rehearsal stopped safely because the tutorial was
  installed after the build-string pass. The script now installs the tutorial first.
- **Second rehearsal:** the deployed tree matched the candidate file for file, the database backup passed
  its integrity check, and rollback restored the pilot-09 app and tree.
- **Live:** the files and database were unchanged throughout (checksums before and after).
