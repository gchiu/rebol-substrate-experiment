# SRS8 independent probes

These probes were added for GL-SRS8-INDEPENDENT-ACCEPTANCE-01. They run **after** the unchanged baseline suite, `../srs7/run_all.sh`, committed at 4d752d41. They never replace or relax a baseline check; the baseline remains the acceptance gate.

Like the rest of `tests/independent/`, they are independent of DeepSeek's implementation tests (`tests/srs7/` and `tests/srs8/` in the application checkout). They talk only to the public endpoint, and they never import application code.

## Requirements and configuration

The requirements and the `GLA_*` environment variables are the same as for the baseline: see `../README.md`. Nothing site-specific is stored here.

The host-side scripts in `vps/` run on the staging host and take their paths from the environment:

| Variable | Used by | Meaning |
|---|---|---|
| `GLA_UNIT` | `monitor.sh`, `crash_timeline.py` | systemd `--user` unit of the glon server |
| `GLA_SERVER_LOG` | `crash_timeline.py` | the server's stdout/stderr log |
| `GLA_ACCESS_LOG` | `hangs.py`, `logscan.py` | glob of the Caddy access log and its rotations |
| `GLA_DB` | `quarantine.py` | the accounts SQLite database |
| `GLA_TEST_PREFIXES` | `quarantine.py` | comma-separated prefixes of disposable accounts; any other username is refused |
| `GLA_CADDYFILE` | `monitor.sh` (optional) | text identifying the staging Caddy process |

## Running

```
srs8/run_srs8.sh                               # about 75 minutes
GLA_ALLOW_SERVER_CRASH=1 srs8/run_srs8.sh      # also runs the P1 reproducer (staging only)
```

The last line printed is `SRS8 PROBES: PASS` or `FAIL`, and the exit status matches it. Against build `20261210-srs8-06` the expected result is **FAIL**, from P2 and, with the opt-in step, P1. A corrected build must pass without any assertion being changed.

| Step | Script | Time | Checks |
|---|---|---|---|
| 1 | `scheduler_probe.py` | 1 min | SRS7 B2: 12,000 scheduler calls in one page, the 3,650-day interval cap, recovery after invalid states |
| 2 | `growth_s8ids.py` ×2, then `../srs7/reconcile.py` | 35 min | 5,000 and 10,000 accumulated reviews with SRS8-format event ids: upload, fresh restore, study, two devices, exact reconciliation |
| 3 | `../srs7/growth.py` (unchanged), then `legacy_duplicates.py` | 15 min | **P2**: pre-SRS8 event ids are stored once per device |
| 4 | `../srs7/oversize_row.py` (unchanged) | 5 min | SRS7 B3: one long-keyed item does not block later saves |
| 5 | `oversized_history.py grow`, then `resync` (opt-in) | 2 min | **P1**: a history row grown by the server-side union crashes the server when read, and again on every later sync |
| 6 | `login_rate.py` | 1 min | Per-client failed-login limit, the shared-address (classroom) side effect, `X-Forwarded-For` spoofing. **Runs last**, because it locks the client address out of logins for up to 5 minutes |

`data/item-keys-712.json` lists the course's 712 real SRS item keys, used for the growth runs. It is course content, not student data.

## Disposable accounts and the crash reproducer

Every account is created by the runner with the prefix `GLA_PREFIX`, and its random password is kept only in `$WORK/accounts.json`.

The P1 reproducer leaves its account (`<prefix>pg`) **poisoned**: any later history sync of that account stops the server again. Straight after the run, quarantine it on the host:

```
GLA_DB=... GLA_TEST_PREFIXES=<prefix> python3 vps/quarantine.py <prefix>pg <evidence dir>
```

`quarantine.py` first takes a full online backup of the database and exports the account's rows (sizes, event counts, SHA-256 and content) as evidence. Only then does it set that one account's status to `quarantined` and revoke its sessions. The app refuses login and sessions for any account that isn't `active`, and leaves such accounts off the teacher dashboard. The rows themselves remain, so the failure can still be studied. No other row is touched.

## Host-side scripts (`vps/`), all read-only except `quarantine.py`

- `monitor.sh`: every 10 s, records the glon PID and restart count, its RSS and high-water mark, Caddy's RSS, available memory, free swap, free disk on `/` and `/tmp`, and the kernel `oom_kill` counter.
- `crash_timeline.py`: matches each run in the server log to its systemd start and exit, and lists every crash (`** halted` or `service drain failed`), together with the binary that was running.
- `hangs.py`: for client-side times of hung requests, checks whether the requests reached Caddy at all.
- `logscan.py`: checks that no secrets appear in any rotation of the access log.
