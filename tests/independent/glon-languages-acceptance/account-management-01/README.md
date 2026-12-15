# GL-LANGUAGES-ACCOUNT-MANAGEMENT-01 — independent acceptance tests

These are independent of the candidate's own tests in
`tests/account-management-01/`. They use disposable accounts and isolated
databases only, and never the live classroom or its database. The reports are
`../reports/GL-LANGUAGES-ACCOUNT-MANAGEMENT-01-INDEPENDENT-ACCEPTANCE.md` (AM01)
and `../reports/GL-LANGUAGES-ACCOUNT-MANAGEMENT-01A-INDEPENDENT-ACCEPTANCE.md`
(01A / pilot-11), which re-runs the same tests against the corrected candidate.

| File | Where it runs | What it does |
|---|---|---|
| `mksynth_pilot10.py` | VPS (SRS9 runtime) | Builds a synthetic pilot-10 database with the pilot-10 app: 5 active and 3 quarantined accounts, lessons and sessions. The candidate's API acceptance (`acceptance.py`) migrates a **copy of the live database**; for this review its `LIVE_DB` was pointed at this synthetic database instead. |
| `am01_probe.py` | VPS | API probes on a fresh isolated server, started with the candidate's own `Server` helper. Sections: (1) a student change overlapping a teacher reset; (2) two devices changing at once; (3) fault injection: a step failing part-way (SQLite triggers on the isolated database); (4) password policy, long and Unicode passwords; (5) auth, CSRF, origin, rate limit; (6) stale sessions, forced change, progress; (7) plaintext search of the database, WAL and log; (8) scrypt cost and the latency other students see; (9) rollback to pilot-10 and re-deploy. |
| `am01a_guard_probe.py` | VPS | 01A: applies the database step of `rollback-pilot11.sh` to a copy of a probe database with a flagged account. It then checks that pilot-10 can't open a session for the flagged account, that other students keep working, and that the server never halts. |
| `am01_browser.py` | here (Playwright, Chromium) through an SSH tunnel to an isolated candidate + Caddy stack | Part U is a check-for-check port of the candidate's `browser.js` (Node is not installed). X1: another device's offline verifier and offline queue after a password change. X2: a teacher reset while the device holds unsynchronised progress. X3: the forced change on a phone. |

The P1–P7 shared-device privacy regression is the unchanged
`pilot09/privacy_probe.py`, run through `pilot10/run_status_all.py`.

## Running

```sh
# VPS: TREE = git archive of the candidate, plus tests/https-g1/.cert/server.pem and p10/app.glon
python3 -I mksynth_pilot10.py TREE TREE/synth/io
python3 -I am01_probe.py TREE TREE/p10/app.glon OUT
# here, with an isolated candidate behind Caddy reachable on 127.0.0.1:PORT (SSH tunnel)
GLA_HOST=127.0.0.1 GLA_PORT=PORT GLA_SITE_USER=none GLA_SITE_PASS=none GLA_VERIFY_TLS=0 \
GLA_TEACHER_USER=teacher GLA_TEACHER_PASS=... python3 am01_browser.py WORK
GLA_... python3 ../pilot10/run_status_all.py ../pilot09/privacy_probe.py WORK
```

The test teacher password is generated per stack and kept in a 0600 file. It
isn't stored here.

**Expected duration:** the probe about 3 minutes, the browser test about 7,
P1–P7 about 8. The probes print `FINDING` for candidate behaviour that the
report classifies. A `FINDING` is not a test failure.
