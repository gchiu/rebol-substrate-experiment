# Pilot-11 deployment and rollback (prepared, not executed on live)

Deploy only after independent acceptance of GL-LANGUAGES-ACCOUNT-MANAGEMENT-01A.
The live classroom, production services and genuine student database were not
modified by this preparation.

## Inputs (from Git)

| Input | Source |
|---|---|
| App and changed client files | `design/account-management-01a`, `docs/design/account-management-01a/candidate/` |
| Scripts | `design/account-management-01a`, `docs/design/account-management-01a/deploy/` |
| Tutorial `tut-20261216a` | `design/gpk-2-acct-r` (`acct-r/runtime`, 9280c0a1 or later), `integrations/glon-languages-tutorial/` |

The corrected branch contains the published pilot-10 baseline commits
(`5840a4e8`, `a04831ad`, `8b199a86` from `design/glon-languages-policy`).
Build a source folder on disk (not `/tmp`):

```sh
SRC=$(mktemp -d ~/.cache/agent-tmp/p11src.XXXX)
git archive origin/design/account-management-01a docs/design/account-management-01a \
  | tar -x -C "$SRC"
mv "$SRC/docs/design/account-management-01a/candidate" "$SRC/candidate"
mv "$SRC/docs/design/account-management-01a/deploy" "$SRC/deploy"
git archive origin/design/gpk-2-acct-r integrations/glon-languages-tutorial | tar -x -C "$SRC"
mv "$SRC/integrations/glon-languages-tutorial" "$SRC/tutorial"
```

`SRC/candidate/` contains the complete overlay over published pilot-10:
`app9457.glon`, `web/classroom/progress.html`, `web/student/cloud.js`,
`web/student/index.html`, `web/student/style.css`, `web/version.js`,
`web/sw.js`, and `SHA256SUMS`. Build `20261215-srs9-pilot-11`.

`SRC/tutorial/` is the pilot-11 student guide (`tut-20261216a`): a new
"Your password" section, every screenshot and the walkthrough video
recaptured on pilot-11, and `TESTED-BUILD.json` with the pilot-11 file hashes
and checks. The deploy script installs it into the new web tree before the
build-string pass (as pilot-10 did), so the tutorial ships with the player
and is never relabelled.

## Deploy

```sh
bash "$SRC/deploy/deploy-pilot11.sh" "$SRC"            # preflight only
bash "$SRC/deploy/deploy-pilot11.sh" "$SRC" --apply
```

Preflight checks the exact published pilot-10 hashes of the live app and all
seven web files, the pilot-10 build string, candidate `SHA256SUMS`, candidate
port `9455`, and at least 300 MB free on `/var/tmp`. It prints the plan and
changes nothing without `--apply`.

On `--apply` the script:

1. builds a hard-linked copy of the live web tree beside it, replaces only the
   changed files (never edits live files in place), installs the pilot-11
   tutorial, and bumps the build string in the remaining static pages;
2. backs up the live app as `app9457.glon.pre-pilot11-TS`;
3. stops `glon-accounts-staging.service` and takes a consistent SQLite backup
   with SQLite's backup API into `backups/accounts-pre-pilot11-TS.db`
   (mode 0600), checking `PRAGMA integrity_check` and student status counts;
4. drops `rollback_must_change_guard` if a previous rollback installed it;
5. swaps `web` and `app9457.glon` by rename and records `LAST-DEPLOY-pilot11`;
6. starts the persistent service and smoke-checks both the new build string and
   the new `/api/account/password` route (`401 login required` without a
   session). On failure it prints the rollback command.

The service is down only for stop, database backup and start. The additive
password tables are created idempotently by the new app at startup; existing
student, session and progress/SRS rows are not altered.

## After deploying

1. Confirm the five active students and progress counts are unchanged.
2. As teacher, issue a temporary password to a disposable student and confirm
   the old session is revoked and next login shows the forced-change screen.
3. Change the temporary password, verify the dismissal and progress recovery,
   and confirm the old/temporary passwords fail.
4. Confirm the normal Account settings self-service change preserves progress.
5. Disable/clean disposable accounts and run the normal privacy/regression
   checks and tutorial gate.
6. Tutorial: `tools/check_tutorial.py https://learn.tungjung.nz OUT` (12
   checks) and `tests/tutorial.js` or its Python port (20 checks); the live
   `student/tutorial/TESTED-BUILD.json` must name `tut-20261216a`.

## Rollback

```sh
bash "$SRC/deploy/rollback-pilot11.sh" <TS>     # TS from LAST-DEPLOY-pilot11
```

This restores the pilot-10 app and web tree by rename and keeps the pilot-11
tree as `web.failed-pilot11-TS`. The database is **not** restored, because
restoring the backup would lose progress saved since deploy. The additive
password tables remain in place.

Safe handling of accounts awaiting a mandatory password change:

- before pilot-10 starts, the rollback script revokes every active session of
  an account flagged `must_change_password=1`;
- it installs the SQLite trigger `rollback_must_change_guard` which aborts any
  insert into `sessions` for a flagged account. Old pilot-10 therefore cannot
  log a temporary-password account in or bypass the forced change; normal
  unflagged accounts continue normally;
- the flagged state and all progress/SRS rows are preserved for diagnosis or
  re-deployment.

Re-deploying pilot-11 removes the guard trigger and restores the forced-change
flow, with the flagged state and progress still intact.

### Rollback restriction: accounts awaiting a password change

While pilot-10 is running after a rollback, **a student whose account awaits a
mandatory password change cannot sign in at all**, on any device:

- with the correct temporary password the sign-in fails with the error
  "session store failed" (HTTP 500); a wrong password still gives "invalid
  username or password", so the two cases can be told apart;
- **a teacher reset under pilot-10 does not help**: pilot-10's Reset password
  replaces the password but cannot clear the flag, so the student is still
  refused (verified: reset 200, then sign-in 500);
- other students are not affected, the server keeps running, and the flagged
  student's progress is kept;
- the only remedy is to re-deploy pilot-11, after which the student signs in
  with the latest temporary password and is asked to change it.

Before rolling back, list the affected accounts so the teacher can tell those
students to wait (read-only; run on the VPS):

```sh
python3 -I - /var/tmp/glon-card-accounts-stage/private-card-accounts/accounts.db <<'PY'
import sqlite3, sys
db = sqlite3.connect("file:%s?mode=ro" % sys.argv[1], uri=True)
print(db.execute("SELECT u.username FROM students u JOIN student_password_state p ON p.student_id=u.id "
                 "WHERE p.must_change_password=1 AND u.status='active'").fetchall())
PY
```

The pilot-11 tree (with its tutorial) is restored to pilot-10's tree and
tutorial `tut-20261214a` by the same rename.

## Rehearsal (2026-12-15)

`tests/account-management-01a/rollback_rehearsal.py` runs both scripts on a
disposable hard-linked copy of the live tree with a copy of the synthetic
candidate database (`DEPLOY_ROOT`, empty `DEPLOY_UNIT`), never the live
database. It checks:

- preflight dry run, apply, candidate hashes, build string, DB backup/integrity;
- creation of a normal account and a flagged account with temporary password
  and progress;
- rollback restores exact pilot-10 hashes/build, preserves progress and
  must-change state, revokes the flagged session, and installs the guard;
- old pilot-10 rejects the flagged temporary login with no session created,
  while a normal account still logs in and sees its progress;
- re-deploy drops the guard, preserves state/progress, and the flagged account
  again gets the forced-change screen, cannot sync before changing, and after
  changing sees its progress;
- live DB and live files remain unchanged throughout.

Result: **34/34 checks passed — `PILOT11_ROLLBACK_REHEARSAL_OK`** (first version); with the tutorial (2026-12-16, isolated `cp -a` copy of the live app and web, synthetic database): **36/36** (`evidence/acceptance-rollback-rehearsal-tutorial.txt`).
Evidence: `docs/design/account-management-01a/evidence/acceptance-rollback-rehearsal.txt`.
