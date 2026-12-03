# Issue #10 — independent implementation review

- Branch: `investigation/issue10-unbound`
- Commit reviewed: `1923aea4a56ddd154f44fc55cfdde72d79c21106`
- Baseline: `ead5164b7b36857394f77cbb692f5149245b4636` (W5.10)
- Review date: 2026-12-03
- Scope: independent review only; no source changes, merge, push or deployment.

## Recommendation

**The runtime change is sound, but do not merge yet.** No blocking runtime
defect was found. Integration should wait for WASM and kernel test evidence and
for two documentation/test-integration corrections.

## Verification performed

### 1. WORD, GET-WORD and prelude `get`

All three raise `SIN! [unbound-word <word> none]` on a missing lookup:

- plain `mold` raises `unbound-word` with id `mold` and arg `none`;
- `:mold` raises the same SIN! and no longer returns raw `-1`;
- `get 'mold` raises the same SIN! through the existing prelude `get`
  (`CALL lookup`), with no prelude source change.

Verified with `tests/issue-10-unbound/run.py --expect fixed`: **14/14 pass** on
the full server-https build, including `shallow_judge`, `getword_judge` and
`get_judge`.

### 2. SET address mode

SET's `FIND-ADDR` address-mode lookup still returns the internal `-1` miss
sentinel and creates missing bindings:

- a new global binding is created;
- a new function local is created, including in a context whose hash index has
  already been built;
- an existing global/hashed binding is updated in place;
- `x: missing-rhs` raises without creating `x`, and SET works normally after
  the judge recovers.

No regression found.

### 3. Nested judges and recovery

Recovery works after nested and deep failures:

- nearest-judge selection through nested calls;
- unbound lookup caught after 40 nested calls, followed by successful work;
- unbound lookup after pending function arguments are already on the data
  stack, followed by successful calls;
- repeated task stack-exhaustion catches, followed by a further unbound-word
  catch and continued task/main work.

A 50-deep main-world recursion reaches genuine return-stack exhaustion and is
fatal, as expected (see the stack-exhaustion note below).

### 4. Remaining lookup entry points and sentinel escape

All value-lookup entry points now use value-mode `LOOKUP`:

- WORD in `emit_subexpr`;
- GET-WORD in `emit_subexpr`;
- raw `CALL lookup`, used by every prelude `get` copy;
- the exported C test hook `r0_s1_lookup_addr()`.

Only `r_find_addr`, called solely from SET, keeps the internal `-1` protocol.
No user-visible path can now receive the raw lookup sentinel. The C hook now
raises on a miss instead of returning `-1`; its current callers only look up
bound words, so this is not a test regression.

### 5. Stack-exhaustion behaviour

The fatal/recoverable split is:

- **Main world:** data-stack exhaustion, return-stack exhaustion, data-stack
  underflow and stack-sentry failures remain fatal fail-stops.
- **M1 task:** data-stack or return-stack exhaustion raises
  `SIN! [machine stack-exhausted 3|5]`, which the task's judge (normally
  `task-run`) catches; the scheduler and other tasks continue.
- **M1 task:** data-stack **underflow** remains a fatal halt.

This was verified directly: a task catches `sin-id 'stack-exhausted` and then
catches a subsequent unbound-word SIN!.

### 6. LOOKUP value/address logic

The mode switch is correct:

- `r_lookup` sets `RV_FINDMODE = 0` on entry;
- only `r_find_addr` sets `RV_FINDMODE = 1` and branches past that store;
- the miss branch raises for mode 0 and returns `-1` only for mode 1;
- the `R0S1_SET_LINEAR` comparison build has no `FIND-ADDR` and always raises
  on a miss.

`RV_WORD = RV_T1` is safe: `RV_T1` is the unchanged input word on every miss
path, and words are immediate values. Address mode also overwrites `RV_WORD`
with the same target word, which SET already owns.

The set-linear build passes the full issue suite (14/14) when built with the
server-https code profile.

### 7. Code size and successful lookups

Measured with a small harness linked against the baseline and branch sources:

- baseline runtime code: **12,891 cells**
- corrected runtime code: **12,926 cells**
- delta: **+35 cells**, as reported.

The set-linear build is 12,925 -> 12,932 cells (+7).

`make test` completed with **rc=0**, including the 64K reference C suite,
G1E tuple-space checks, primer check and vocab-1. `make host-test` also passes.
The successful-lookup path lost its old post-lookup `-1` guard; no
successful-lookup regression was found.

### 8. Alpha specification consistency

The unbound-word changes themselves are consistent across the Alpha laws,
language spec, evaluation guide, host ABI, primer and architecture notes.

One factual inconsistency remains: the documents still describe stack
exhaustion as universally fatal, while M1 task stack exhaustion is a catchable
`SIN!`. This must be qualified as main-world fatal vs task-recoverable.

Minor stale text also remains:

- `docs/design/GLON-ISSUE-10-UNBOUND-WORD.md` is marked implemented but sections
  5-8 still use proposal language ("Recommended", "No runtime change was built
  or measured", "before implementation").
- `tests/issue-10-unbound/run.py` still says a prelude `get` wrapper is needed;
  it is not.

### 9. Missing tests before merge

The WASM and Jupyter-kernel paths were not run on this branch:

- **WASM: required.** The runtime compiles into every WASM target. Run at least
  `make wasm-test`, `make wasm-standalone-test` and
  `make machine-integrity-wasm`, preferably `wasm-primer-test` too. `emcc` was
  unavailable in this review environment.
- **Kernel: required.** The branch changes `jupyter/tests/test_host.py` and
  `test_kernel.py`. `make host-test` passes, but `make kernel-test` with the
  `jupyter_client`/`ipykernel` environment has not been run. The Jupyter CI
  workflow does not trigger on this branch.

The new `tests/issue-10-unbound` suite is also not referenced by `make test` or
any CI workflow. It should be wired into a test target.

The suite's task scenarios require a code profile with more space than the
constrained default. This is pre-existing: `task.glon` also fails to load in
the constrained non-task profile on the unmodified baseline. The README command
`--glon ./glon --expect fixed` should therefore say which build/profile is
required for the four task scenarios, or split them into a profile-gated suite.

## Required changes before merge

1. Run and record the WASM tests above.
2. Run and record `make kernel-test` (and confirm the modified host/kernel
   assertions).
3. Correct stack-exhaustion wording in `GLON-ALPHA-LAWS.md`,
   `docs/language/spec.md` and the new decision entry in
   `GLON-ARCHITECTURE-MEMORY.md`: main-world exhaustion/underflow is fatal; M1
   task exhaustion is a catchable `SIN! [machine stack-exhausted 3|5]`; task
   data-stack underflow remains fatal.
4. Wire the issue #10 regression suite into `make test` or CI, and document the
   profile needed for its task scenarios.
5. Optional cleanup: update the stale proposal language in the design note and
   the outdated `get` wrapper sentence in `run.py`.

## Integration status

**Conditionally ready.** The implementation itself is correct and
self-contained; merge after the required test evidence and stack-exhaustion
documentation correction. No runtime source change is needed.
