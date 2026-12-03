# Issue #10 — final acceptance record

- Branch: `investigation/issue10-unbound`
- Baseline before this follow-up: `1923aea4a56ddd154f44fc55cfdde72d79c21106`
- Follow-up corrections commit: `69c82469dc5599c15a9829d6836faf86be6b2ef7`
- Review source: `docs/design/GLON-ISSUE-10-INDEPENDENT-REVIEW.md`
- Date: 2026-12-03
- Runtime semantics: unchanged. The follow-up commit touches only documentation,
  tests, the Makefile and test harnesses. `git diff 1923aea..69c8246 --
  r0_s1_runtime.c r0_s1.h s1.c s1.h` is empty.
- No push, merge, deployment or change to the authoritative W5.10 branch.

## 1. Documentation corrections

The stack-exhaustion boundary is now stated consistently:

- `GLON-ALPHA-LAWS.md`: main-world data/return-stack exhaustion, data-stack
  underflow and stack-sentry failures are fatal; M1 task data/return-stack
  exhaustion is a catchable `SIN! [machine stack-exhausted 3|5]`; task
  data-stack underflow remains fatal.
- `docs/language/spec.md`: the general error list, the two-failure-class table
  and the resource-limit rows now distinguish main-world fatal exhaustion from
  M1 task exhaustion and task data-stack underflow.
- `docs/language/evaluation.md`: the judge section states the same exception.
- `GLON-ARCHITECTURE-MEMORY.md`: the structured unbound-word decision entry no
  longer claims all machine-integrity failures are fatal; it records the
  pre-existing M1 task rule.
- `MEMORY.md`: the milestone wording was aligned with the same rule.
- `docs/design/GLON-ISSUE-10-UNBOUND-WORD.md`: stale proposal language was
  removed, the design now describes the implemented correction, and the
  obsolete claim that prelude `get` needs a new wrapper was removed.
- `tests/issue-10-unbound/run.py` and its README no longer claim a prelude
  wrapper is required.

## 2. Test integration and configuration

`make issue10-test` is now part of the normal `make test` target. It uses two
configurations because the constrained 64K build cannot load `task.glon`:

```sh
make glon MODULES=
python3 tests/issue-10-unbound/run.py --glon ./glon --expect fixed --group core
make glon MODULES=task MEM_PROFILE=server-https
python3 tests/issue-10-unbound/run.py --glon ./glon --expect fixed --group task
```

The constrained task.glon failure is pre-existing: the unmodified W5.10
baseline also fails with `masm code space exhausted`. The README now documents
the required profiles. `run.py` gained `--group core|task`; the default remains
`all`.

The integrity target scripts are now invoked with `bash` because
`integrity/parity.sh` and `integrity/asan-probe.sh` are tracked as mode 100644.
This is a test-invocation fix only.

## 3. Commands and results

### Core, host and issue #10

| Command | Result |
|---|---|
| `make issue10-test` | PASS: 10/10 core scenarios on constrained; 4/4 task scenarios on server-https |
| `make test` | PASS (`rc=0`): full C suite, GC worklist, global-context hash, primer check, vocab-1 and issue10-test |
| `make host-test` | PASS: all host-protocol tests passed |
| `make kernel-test PYTHON=<venv>/bin/python` | PASS: all kernel protocol tests passed |
| `./check-frozen-s1.sh` | PASS: frozen S1 unchanged at `f90496c26dc45c7a387d8fc8639cd2781507d3d2` |

Kernel dependencies were installed from `jupyter/requirements-ci.txt` into
a local venv: Python 3.13.5, ipykernel 7.3.0,
jupyter_client 8.10.0, pyzmq 27.2.0.

The first kernel run exposed four stale `GlonHalt` expectations for a missing
word (`R4`, `SL2`, the `GlonHalt` notebook cell and `M`). They were corrected
to expect `SIN! unbound-word`; the rerun passes. No runtime behaviour changed.

### WASM

Emscripten SDK 3.1.69 was installed locally and used for the final runs:

| Command | Result |
|---|---|
| `make wasm-test` | PASS (counter 3; emitted 1000001/1000002/1000003) |
| `make wasm-standalone-test` | PASS (3 clicks -> counter 3) |
| `make machine-integrity-wasm EMSDK=$EMSDK` | PASS: native and WASM outputs match for all integrity cases |
| `make wasm-primer-test` | PASS: 30 primer examples through `glon_run`; isolation and byte-output checks pass |

Notes:

- Emscripten 7.0.1 could not link the standalone target (`--export=setThrew`
  not found). Emscripten 3.1.69 works. This is a toolchain constraint, not a
  Glon change.
- The first `wasm-primer-test` run used a stale isolation probe expecting the
  old halt for a missing word; the probe now expects
  `** uncaught #[SIN! unbound-word leak none]` and passes.
- The generated `standalone/glon.wasm`, `web/demo.js` and `web/demo.wasm` were
  restored to their tracked baseline after testing; test artifacts are not part
  of the follow-up commit.

### Glon Worlds regression

| Command | Result |
|---|---|
| `./scripts/worlds-test.sh` | PASS (`worlds-test: PASS`) |

This includes the W5.9 private-message suite, M11A pagination/limits, M11B UI
pagination, W5.8 UI tabs, W5.9 PM UI, W5.7 registration/groups, invitations,
UI, cache, phase B, schema and storage, and W5.6 PWA checks.

## 4. Remaining verification gaps and notes

- The WASM build used Emscripten 3.1.69 rather than the repository's unpinned
  `emcc`; the standalone target is incompatible with 7.0.1's export defaults.
- The kernel suite ran on Python 3.13.5 with the pinned CI package versions,
  not on CI's Python 3.10 runner.
- No Windows/macOS native matrix run was performed in this follow-up.
- The acceptance record and summary are committed on the issue branch.
- Generated WASM/Pages artifacts were not committed and nothing was deployed.

## 5. Acceptance recommendation

The follow-up requirements are complete. The runtime implementation is
unchanged from the reviewed `1923aea` patch; documentation, test integration
and platform coverage now match the accepted review. The branch is ready for
final review before any merge decision.
