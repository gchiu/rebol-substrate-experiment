# SRS9 independent additions

These were added for GL-SRS9-INDEPENDENT-ACCEPTANCE-01. The acceptance gate is still the unchanged baseline: `../srs7/run_all.sh` (4d752d41) and `../srs8/run_srs8.sh` (66ebe33e). Nothing here edits, replaces or relaxes a baseline check. Configuration uses the same `GLA_*` variables (see `../README.md`); nothing site-specific is stored here.

## `compat/`: navigation shim for the unchanged driver

From build `20261210-srs9-pilot-01`, the student home page shows one main unit at a time and opens on Unit 2. The baseline driver (`lib/browser.py`) looks for a lesson circle on the page as loaded. Run unchanged, it therefore finds none of the Unit 1 lessons it studies, logs `no lesson circle`, and studies nothing.

`compat/sitecustomize.py` wraps only `complete_lesson()`. When the circle is missing, it clicks each main unit in turn, as a learner would, and then calls the original function. Load it with `PYTHONPATH`:

```
PYTHONPATH=$PWD/srs9/compat sh srs7/run_all.sh
PYTHONPATH=$PWD/srs9/compat sh srs8/run_srs8.sh
```

Scripts started with `python3 -I` ignore `PYTHONPATH`, but none of them uses the browser. Each lesson the shim had to find logs `srs9 shim: chose main unit N for <lesson>`.

## Probes

| Script | Where it runs | Checks |
|---|---|---|
| `oversized_recovery.py WORK USER before\|after N` | client, against an **isolated copy** only | `before`: with a pre-SRS9 oversized history row planted, a fresh restore and a full history sync answer 200 without the row, a save into the row is refused (4xx), and later logins work. `after`, once the operator's repair tool has split the row: all N distinct events come back exactly once, every row within 14,336 bytes |
| `vps/inject_row.py USER EVIDENCE.json` | staging host | Plants a preserved evidence row (from `../srs8/vps/quarantine.py`) in a disposable account. Refuses accounts without a `GLA_TEST_PREFIXES` prefix, and refuses the database named by `GLA_STAGING_DB` |
| `curriculum_prefs.py WORK USER` | client | Every curriculum lesson has a circle in its main unit and a served bundle; the first and last lesson of each unit open. English narration, target-language narration and mute, set through the settings panel, survive a reload and a sign-out and sign-in. A fresh browser is recorded for information only, because these preferences are stored on the device |

## Isolated copy for crash-inducing probes

`../srs8/oversized_history.py` (P1) and `oversized_recovery.py` must not run against a service that students use. For SRS9 they ran against a second instance on the staging host:
- the same runtime binary and `web.glon`, and a copy of the app with only its listen port changed;
- an empty database;
- a copy of the staging Caddyfile with only its site address, upstream port and access-log path changed, and its own Caddy data directory, so it has its own local CA;
- reached through an SSH tunnel, with `GLA_HOST=127.0.0.1` and `GLA_PORT` set to the tunnel's local port;
- `GLA_ALLOW_SERVER_CRASH=1` set only for that instance.

Sequence:
1. `oversized_history.py grow 12`, then `resync`.
2. Create a disposable account.
3. `vps/inject_row.py <account> <evidence>.json`.
4. `oversized_recovery.py ... before 0`.
5. Stop the instance and run the operator's repair tool with `--apply --backup`.
6. Restart the instance and run `oversized_recovery.py ... after <events>`.

## Note on running the gate after the SRS8 probes

`../srs8/run_srs8.sh` ends with `login_rate.py`, which locks the client address out of logins for up to 5 minutes. Wait at least 6 minutes before running any baseline step from the same address, or its logins fail with 429.
