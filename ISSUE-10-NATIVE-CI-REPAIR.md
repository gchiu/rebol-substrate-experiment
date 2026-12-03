# Issue #10 — native CI repair

## State

- Branch: `fix/issue10-native-ci`
- Base: `d34adf147fb06bb251b5aab8606dbb2806d5fbac`
  (`development/glon-worlds-w5.10`, merge of PR #14)
- Correction commits:
  - `0088a2b1c48e5fc356ba308199d8c8eaeae8493e` — smoke-test expectations
  - `6564027c7a4e7f06b6039f73c28e9701ecd93e0e` — Windows HTTP sync and
    issue10 executable lookup
- Report commit: the commit containing this file.
- Frozen S1: unchanged (`f90496c26dc45c7a387d8fc8639cd2781507d3d2`).
- No push, merge, deployment or GPK-2 change.

## Failure 1 — Linux/macOS smoke

`glon-smoke.sh` used `undefined-word` as the machine-halt probe and grepped
for `halted`. After Issue #10, that input is an uncaught
`SIN! [unbound-word undefined-word none]`.

### Fix

`glon-smoke.sh` now:

- runs `undefined-word` and requires non-zero exit;
- requires `uncaught` and `SIN! unbound-word undefined-word none` on stderr;
- requires that the same output does not contain `halted`;
- keeps a separate genuine fail-stop probe: main-world return-stack
  exhaustion through recursion with no judge, documented in
  `docs/language/spec.md` §7.3;
- requires the fail-stop output to contain `halted (no SIN!`.

## Failure 2 — Windows build/test

The Windows failures split into two root causes.

### 2a. Pre-existing W5.10 Windows HTTP portability defect

`glon_http.c` uses POSIX condition variables and a statically initialized
mutex, but `glon_win_compat.h` only mapped mutexes to `CRITICAL_SECTION`.
The missing symbols were:

- `pthread_cond_t`;
- `PTHREAD_MUTEX_INITIALIZER`;
- `pthread_cond_init`, `pthread_cond_destroy`, `pthread_cond_broadcast`,
  `pthread_cond_timedwait`.

This was reproduced with the local MinGW cross compiler against both the
pre-Issue #10 W5.10 baseline `ead5164` and the merged tip `d34adf1`:

```sh
x86_64-w64-mingw32-gcc -std=c17 -D_WIN32 -DR0S1_HOST_VALUES \
  -DGLON_MODULE_HTTP -I. -Ithird_party/civetweb -c glon_http.c
```

Both revisions failed identically. `glon_http.c` and `glon_win_compat.h` are
identical between `ead5164` and `d34adf1`, so this is a pre-existing W5.10
baseline defect, not a regression from Issue #10. The pre-W5.10 `aaf2bf8`
source had no `pthread_cond_*` use, and its Windows CI run succeeded.

This is the primary cause of the downstream Windows failures in HTTPS,
configuration-rebuild, host-bridge and size-check steps: each of those steps
builds the HTTP configuration before doing its own work.

### 2b. Issue10 test runner did not find `glon.exe`

The Issue #10 follow-up added `issue10-test` to `make test` with
`--glon ./glon`. MinGW/MSYS2 produces `glon.exe`, but the Python runner checked
`Path("./glon").is_file()` first, so it exited before execution. This is the
likely cause of the Windows `core` step failure; the fix is independently
covered by a local `.exe`-name lookup test.

### Fix

- `glon_win_compat.h` now maps `pthread_cond_t` to `CONDITION_VARIABLE` and
  implements the condition-variable calls with the existing Win32
  `CRITICAL_SECTION` mapping. `pthread_cond_timedwait` converts the caller's
  absolute Unix-epoch deadline to the relative timeout used by
  `SleepConditionVariableCS`.
- `PTHREAD_MUTEX_INITIALIZER` is a zero initializer on Windows;
  `glon_http_run` explicitly initialises the static `http_log_lock` before any
  request callback runs. No HTTP architecture change and no new threading
  abstraction were introduced.
- `tests/issue-10-unbound/run.py` falls back to `<name>.exe` when the requested
  executable path does not exist.

After the fix, the same MinGW command compiles `glon_http.c` successfully,
including with `GLON_MODULE_PREVIEW` and `GLON_MODULE_FILE`. The minimal
Windows `glon` target also cross-compiles successfully.

## Search for other stale unbound-word assumptions

Searched CI and test scripts for `undefined-word`, `unset`, `unbound`, and
`halted` assumptions.

- `glon-smoke.sh` was the only stale CI script that used an unbound word as a
  machine halt.
- The `CURRENT` table in `tests/issue-10-unbound/run.py` intentionally records
  the pre-fix baseline; CI runs with `--expect fixed`.
- Remaining `halted` checks are genuine fatal cases: main-world stack
  exhaustion, context/resource failures, or task stack outcomes.
- No other CI script needed a change.

## Local regression results

| Command | Result |
|---|---|
| `make test` | PASS |
| `make issue10-test` | PASS: 10/10 core, 4/4 task |
| `make host-test` | PASS |
| `./scripts/worlds-test.sh` | PASS (`worlds-test: PASS`) |
| `./check-frozen-s1.sh` | PASS |
| `bash glon-smoke.sh` | PASS |
| MinGW cross-compile `glon.c` (minimal) | PASS |
| MinGW cross-compile `glon_http.c` (HTTP) | PASS |
| MinGW cross-compile `glon_http.c` (HTTP+preview+file) | PASS |

Windows runtime execution is not available locally (no Wine/MSYS2 runtime), so
the final Windows execution result must come from GitHub Actions.

## Verification limitation

The GitHub Actions job-log and artifact download endpoints require
repository-admin authentication in this environment, so the full uploaded logs
could not be opened locally. Root-cause classification uses the reported
failing step list, comparison against the pre-Issue #10 baseline, and local
MinGW cross-compilation of the same sources. The final Windows runtime result
must still come from GitHub Actions.

## Acceptance status

- Linux/macOS smoke failure: fixed locally and in the smoke script.
- Windows HTTP compile failure: fixed and cross-compiled locally.
- Windows `issue10-test` path failure: fixed and checked locally with a
  `.exe`-named executable.
- Full five-platform acceptance: **pending a GitHub Actions run on this PR**.
  The Windows job cannot be claimed green from local cross-compilation alone.

## Proposed PR (not executed)

```sh
git push origin fix/issue10-native-ci:fix/issue10-native-ci
gh pr create \
  --repo gchiu/rebol-substrate-experiment \
  --base development/glon-worlds-w5.10 \
  --head fix/issue10-native-ci \
  --title "CI: repair Issue #10 native matrix" \
  --body-file ISSUE-10-NATIVE-CI-REPAIR.md
```

If `gh` is unavailable, open the PR from `fix/issue10-native-ci` to
`development/glon-worlds-w5.10` and use this report as the body.

Expected CI: the Linux/macOS smoke steps should pass; Windows should build and
run the HTTP, configuration-rebuild, host-bridge and size steps. Do not claim
full acceptance until the five-platform run is green.
