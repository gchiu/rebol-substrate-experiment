# Run logs from the AM01 and 01A independent acceptance

These are copied from the retired VPS test folder
`/home/graham/.cache/agent-tmp/am01t.0oii`, which was removed on
2026-12-16 under the artefact-retirement policy. Every account in these runs
was disposable and every database was synthetic. The only passwords shown
are the fixture strings hard-coded in the candidate's own published test.

| Log | Run |
|---|---|
| `api-run1.log` | AM01: candidate `acceptance.py` on a synthetic pilot-10 database (72/72) |
| `probe1.log`, `probe2.log` | AM01: `am01_probe.py` (the second run is the final one: 33 pass, 6 findings) |
| `a-api.log` | 01A: candidate `acceptance.py` (72/72) |
| `a-res.log` | 01A: `resilience.py` (`ACCOUNT_MANAGEMENT_RESILIENCE_OK`) |
| `a-rb.log` | 01A: `rollback_rehearsal.py` on an isolated copy (35 PASS) |
| `a-rb2.log` | pilot-11 release: rehearsal with the tutorial (36/36) |
| `a-probe.log` | 01A: `am01_probe.py` (33 pass, 4 findings) |

`SHA256SUMS` lists their checksums.
