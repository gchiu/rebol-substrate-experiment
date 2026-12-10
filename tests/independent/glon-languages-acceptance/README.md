# Glon Languages: independent acceptance tests

These tests are the **independent acceptance** suite for the Glon Languages
accounts service (the student app plus `app9457.glon` on the canonical runtime).
They are kept apart from the implementation's own regression tests (DeepSeek's
`tests/srs7/` in the application checkout):
- they never import application code;
- they drive the deployed site through its public endpoint, as a learner's browser does;
- they judge the results against a ledger of what the test itself did, not against the app's local state.

Nothing here runs in CI. Every run targets a staging endpoint and creates
disposable accounts on it.

Latest report: [`reports/GL-SRS7-INDEPENDENT-ACCEPTANCE-01.md`](reports/GL-SRS7-INDEPENDENT-ACCEPTANCE-01.md).

## Requirements

- **Python** 3.10 or later, standard library only, plus **Playwright** with Chromium:
  `python3 -m pip install playwright && python3 -m playwright install chromium`.
  This suite was run with Python 3.10.12 and Playwright 1.63.0.
- **Network** access to the staging endpoint.
- **A staging server with the teacher API enabled.** Accounts are created through
  `POST /api/teacher/hash` and `POST /api/teacher/students`.
- **SSH access** to the server, only for the controlled-restart step and the server-side checks
  (process identity, memory, access-log scan, read-only database snapshot).
  Those steps are described in the report and are not automated here.

## Configuration

Everything site-specific comes from the environment. No host, credential or
token is stored in this directory.

| Variable | Meaning |
|---|---|
| `GLA_HOST`, `GLA_PORT` | Endpoint of the Caddy front end (required) |
| `GLA_SITE_USER`, `GLA_SITE_PASS` | Shared Basic credentials in front of the student app (required) |
| `GLA_TEACHER_USER`, `GLA_TEACHER_PASS` | Teacher Basic credentials, used to create accounts (required) |
| `GLA_PREFIX` | Prefix for every account name. `run_all.sh` picks a random one; the individual scripts default to `s7` |
| `GLA_COURSE` | Course id (default `cantonese-foundations`) |
| `GLA_VERIFY_TLS=1` | Verify the server certificate (default off, because staging uses a private CA) |
| `WORK` | Results directory for `run_all.sh` (default: a new `mktemp -d`) |
| `LATENCY_MS` | Latency added to browser students (default 1500) |

**Disposable accounts.**
- Each test creates its own accounts, with random passwords kept only in `$WORK/accounts.json`.
  `$WORK` is outside the repository; never commit it.
- Usernames must be new on each run. The server refuses duplicates with 409, which is why
  `run_all.sh` uses a fresh prefix every time.
- The accounts stay on the server after the run, and the report lists them for removal.
- The isolation test deliberately locks out one of its own accounts for 5 minutes.

## Running the whole suite

```sh
export GLA_HOST=… GLA_PORT=… GLA_SITE_USER=… GLA_SITE_PASS=… GLA_TEACHER_USER=… GLA_TEACHER_PASS=…
tests/independent/glon-languages-acceptance/srs7/run_all.sh     # about 2 hours; SKIP_GROWTH=1 saves about 25 minutes
```

`run_all.sh` exits 0 only if every scenario check passes, every account
reconciles, every login check after the error-path requests succeeds and every
isolation check passes. Against build `20261210-srs7` it fails. The report lists
the defects behind those failures, and each run reproduces them; the assertions
must not be relaxed to make the suite pass.

Approximate durations:

| Stage | Time |
|---|---|
| Concurrent browser students | 12 min |
| Sync scenarios | 30 min |
| Error-path requests and isolation | 10 min |
| Login bursts | 6 min |
| Growth runs (2,000 and 5,000 reviews) | 25 min |

## Running parts

All scripts take the results directory as their first argument. Run them from `srs7/`.

```sh
WORK=$(mktemp -d)
python3 -c "import sys; sys.path.insert(0,'../lib'); import gl; gl.new_accounts('$WORK',['a','b'],'t1')"
python3 student.py "$WORK" t1a desktop fsi-01-day-01,fsi-01-day-02 100 1 --latency 1500
python3 student.py "$WORK" t1b phone   fsi-01-day-01 100 2
python3 reconcile.py "$WORK"                  # RECONCILE PASS required
python3 sync.py "$WORK" stale three clocks lostack legacy offline slide
python3 load.py "$WORK" errorpath t1a 1000    # all checks after each 50 requests must pass
python3 isolation.py "$WORK"                  # isolation N / N required
```

## Layout

| Path | What it is |
|---|---|
| `lib/gl.py` | HTTP client: Basic auth, login, `PUT /api/lesson`, paged `/api/sync`, account creation, `server_summary()` |
| `lib/browser.py` | Playwright driver for the real student app. It signs in, completes lessons, grades reviews and adds latency (via CDP). It also contains the "Synced." probe and the JSONL ledger |
| `srs7/run_all.sh` | Runs the whole suite and gives a single verdict |
| `srs7/student.py` | One browser student, on desktop or iPhone 13: lessons and reviews, with optional latency |
| `srs7/reconcile.py` | Compares the ledger with the server: lost, extra and duplicate events, Again counts, completions |
| `srs7/load.py` | Three modes. `victim` saves every 2 s and times each request; `hostile` sends 26 kinds of malformed request; `errorpath` hits the SQLite error paths and checks after every 50 that login still works |
| `srs7/sync.py` | Extended sync scenarios: `stale`, `three`, `clocks`, `lostack`, `legacy`, `offline`, `slide` |
| `srs7/growth.py` | Long-term growth. It builds a due-driven history of N reviews with the app's own scheduler, has the app upload it, then restores it in a fresh browser, studies and uses two devices. It needs an account that has completed every lesson, as the source of item names |
| `srs7/diag_growth.py` | Diagnostic for a mature-history upload: compares the in-memory and stored pending sets and records storage errors |
| `srs7/oversize_row.py` | Checks whether a history row over the size limit blocks the learner's later saves |
| `srs7/authburst.py` | Bursts of size-limited login requests while a legitimate student carries on |
| `srs7/isolation.py` | 38 checks: authentication, CSRF, sessions, lockout, teacher authorisation, forged headers, account validation |
| `srs6-original/` | The SRS6 scripts as recovered, kept for reference. They use the SRS6 work-directory layout (`WORK/t`, `WORK/logs`) and the same `GLA_*` variables |
| `reports/` | Acceptance reports produced with these tests |

## The ledger

- `browser.py` appends one JSON line to `$WORK/ledger.jsonl` for every grade the driver
  actually clicked, and for every "Lesson complete" screen it actually saw.
- `growth.py`, `oversize_row.py` and `sync.py legacy` record the events they inject in
  `$WORK/seeded.json`.
- `reconcile.py` checks those counts against what `/api/sync` returns.
- The "Synced." probe samples the cloud status label and the stored pending set every
  100 ms. Any sample showing "Synced." while changes are pending counts as a violation.
