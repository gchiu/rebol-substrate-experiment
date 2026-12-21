# GL-SAFETY1 — Checked ordinary Glon arithmetic and block operations

**Date:** 2026-12-21
**Branch:** `fix/glon-checked-arithmetic-blocks`
**Authoritative runtime baseline:** W5.10 `origin/development/glon-worlds-w5.10` at
`f9a4bb10540de72dd5d847b0c30aa0ee4f8e0b26` (runtime source commit
`dd235b2b5811058b9660dcab3d4f23f0b56cf344`).
**Frozen S1:** unchanged, tag `s1-frozen-v1` (`f90496c26dc45c7a387d8fc8639cd2781507d3d2`);
`./check-frozen-s1.sh` passes.
**Companion reconnaissance:** GL-SAFETY0 report on `research/glon-runtime-safety`
at `de729ed3af39a16cbc7897ed6197b737aab868c0` (worktree `/var/tmp/glon-safety0`).

## 1. Scope and result

GL-SAFETY1 converts the ordinary-Glon arithmetic and block-helper defects
identified by GL-SAFETY0 into checked runtime behaviour:

- `+ - * /` trap division by zero, overflow/underflow at the tagged-integer
  boundary, minimum negation (`0 - min`) and `min / -1` with catchable
  structured `SIN!` values; valid arithmetic is unchanged and no implicit
  wrapping is introduced.
- `+ - * / < > <= >= print` validate operand tags before untagging; arguments
  are evaluated left-to-right first.
- `block-len` and `block-at` are checked runtime natives: operand type, block
  region/header/count bounds, and `block-at` index type/range are validated,
  returning structured `SIN!` values instead of crashes, out-of-bounds reads
  or type confusion.
- Raw S1 (`s1.c`/`s1.h`) arithmetic semantics and raw `masm`/`raw` memory
  access are untouched. No S1 primitive was added; no memory map, heap, stack
  or code capacity was changed.

No deployment, merge or push was performed for this branch.

## 2. Exact error semantics

All errors are ordinary first-class `SIN!` values with three fields
`[type, id, arg]`, catchable by `judge` in the same task (including M1 tasks);
a raising operation is abandoned before completing.

| Operation / condition | `SIN!` value |
|---|---|
| binary arithmetic/comparison non-INT operand | `[type <op> <first-invalid-operand>]`; `<op>` is `+ - * / < > <= >=` |
| `+ - * /` result outside tagged integer range (overflow, underflow, `0 - min`, `min / -1`) | `[math overflow <left-operand>]` |
| `/` by zero | `[math divide-by-zero <dividend>]` |
| `print` non-INT operand | `[type print <operand>]`, before any output |
| `block-len` non-block / corrupt block | `[type block-len <block-value>]` |
| `block-at` non-block / corrupt block | `[type block-at <block-value>]` |
| `block-at` non-INT index | `[type block-at <index-value>]` |
| `block-at` index `< 0` or `>= count` | `[range block-at <index-value>]` |

Ordering rules:

1. Native arguments are evaluated left-to-right; an argument that raises
   propagates before the outer operation validates anything.
2. Binary arithmetic/comparison validates both tags before untagging and
   reports the leftmost invalid operand.
3. `/` validates operand types before checking zero; range errors are checked
   after the operation/divisor check.
4. `block-at` validates the block first, then the index type, then the index
   range. `block-len` returns the tagged count; `block-at` returns the stored
   value.

Supported tagged-integer payload range: `[-2^(cell_bits-5),
2^(cell_bits-5)-1]` — `[-2^59, 2^59-1]` on native 64-bit cells and
`[-2^27, 2^27-1]` in the 32-bit WebAssembly cell model. Limits are defined in
`r0_s1.h` as `R0_INT_LIMIT`, `R0_INT_MAX`, `R0_INT_MIN`.

Valid block forms accepted by the validator:

- fixed G1 output buffers `G1_OUT`/`G1_VIS` at their exact pointers, with
  `0 <= count <= capacity`;
- managed heap blocks: payload pointer in the managed heap range, allocated
  `GC_KIND_BLOCK` header kind, count non-negative and within the allocation
  size (`count <= size - 18`);
- loader heap blocks: pointer in `[R0S1_LOAD_BASE, R0S1_HEAP_LIMIT)`, count
  non-negative and within the region end (`count <= HEAP_LIMIT - p - 2`).

Everything else with tag `T_BLOCK` is a corrupt-block error.

`=` is unchanged (type-safe identity). Ordinary division truncates toward
zero. There is no ordinary modulo native; raw S1 `MOD` is unchanged. Raw
`HOST` arithmetic retains its existing cell-domain wrapping/trapping behaviour.

## 3. Implementation

Changed files:

- `r0_s1.h` — `R0_INT_LIMIT/MAX/MIN`; native ids `RN_BLOCK_LEN = 112`,
  `RN_BLOCK_AT = 113`.
- `r0_s1_runtime.c` —
  - checked arithmetic/comparison/print dispatch: operand tag validation
    before untagging, checked add/sub range tests, checked division
    zero/min-`-1` tests, multiplication bound check using absolute values and
    division before forming the product (no overflowing intermediate);
  - shared operation-word table and two `math` error stubs;
  - block validator `BLOCK-CHECK` plus `block-len`/`block-at` native bodies
    and global bindings;
  - density changes needed to fit the unchanged 64 KB code map: shared
    `ARG-EVAL` expansion (SUBEXPR then tail-jump REDUCE, replacing duplicate
    inline calls at 22 sites), seven GC trace tails branch instead of
    CALL+EXIT, pop-to is a direct STORE, peek uses DUP, and known-tag pointer
    untagging uses constant subtraction.
- `jupyter/prelude.glon`, `demo/shop/common.glon`,
  `demo/shop/demos/linda.glon`, `demos/kaka/prelude.glon`,
  `experiments/glon-parse-web/prelude.glon`,
  `experiments/glon-inflate-web/prelude.glon` — removed the unchecked raw
  `block-len`/`block-at` definitions; the checked natives apply instead.
- `demo/shop/bootstrap.glon`, `demo/shop/app.html`,
  `demo/shop/primer.html` — regenerated from those sources.
- `GLON-ALPHA-LAWS.md`, `docs/language/spec.md`,
  `docs/language/implementer-guide.md`, `docs/language/ai-authoring.md` —
  exact error contracts, checked block/arithmetic semantics, provenance and
  compatibility notes.
- `GLON-ARCHITECTURE-MEMORY.md`, `MEMORY.md` — dated decision/measurements and
  milestone.
- Tests: new `r0_s1_safety1_tests.c` (wired into `s1`/`main.c`/`Makefile`);
  `r0_s1_masm_tests.c` fingerprint updates for the four libraries whose raw
  helpers were removed; `r0_s1_string_ext_tests.c` D4 constructs the integer
  extremes from literals instead of an intermediate overflowing multiply.

## 4. Capacity and compatibility

The baseline 64 KB constrained map was already near its code limit: the G1E
tuple-space workload ended at cell 16,126 of `R0S1_CODE_LIMIT = 16,128` (2 free
cells), and the mem/ workload left 145. The implementation therefore had to
keep total emitted code flat while adding checks.

Measured with the constrained profile (`make glon MODULES=`, default):

| item | baseline | GL-SAFETY1 |
|---|---:|---:|
| runtime emitted code | 12,926 cells | 13,000 cells (+74) |
| runtime end address (`256 + code`) | 13,182 | 13,256 |
| `jupyter/prelude.glon` code | 416 | 342 (-74) |
| `demo/shop/bootstrap.glon` code | 802 | 728 (-74) |
| `demo/shop/common.glon` code | 802 | 728 (-74) |
| `demo/shop/demos/linda.glon` code | 1,969 | 1,895 (-74) |
| G1E tuple-space load end / free | 16,126 / 2 | 16,126 / 2 |
| mem/ workload load end / free | 15,983 / 145 | 15,983 / 145 |
| debugger layout `256+code+1024 <= 14500` | 14,206 | 14,280 (pass) |

No capacity, profile or 65,536-cell memory map changed.

Compatibility implications:

- Programs relying on silent wrapping (including constructing integer
  extremes through an overflowing intermediate product such as `* 2^30 2^29`)
  now receive `SIN! [math overflow <left>]`; use literals or valid
  intermediate arithmetic (D4 in the string-ext tests was updated this way).
- Programs relying on `block-len` accepting strings/ints, `block-at` reading
  out of range or returning 0 past the end, or `print` writing payload-derived
  values for non-integers now receive the structured `SIN!` errors above.
- Valid arithmetic, comparison, printing of integers and in-range block access
  are value-for-value unchanged; the shipped G1E tuple-space, models, JSON,
  vocabulary, issue-10, string and profile tests pass.
- Callers that define their own `block-len:`/`block-at:` words (some test
  fixtures) still shadow the native in their own session as before.

## 5. Verification

Environment: native Linux 64-bit, frozen S1 verified unchanged.

- **New regression suite:** `r0_s1_safety1_tests.c` — arithmetic values and
  extremes, overflow/underflow/min/div-zero, malformed operands for every op
  plus print, evaluation-order and abort semantics, error continuation,
  uncaught structured fields, valid loader/managed/G1 blocks, wrong index and
  block types, negative/high/extreme indexes, forged low/managed/above-loader
  blocks, corrupt managed count, corrupt G1 count. All cases pass natively and
  under AddressSanitizer + UndefinedBehaviorSanitizer (no sanitizer reports).
- **Existing runtime suites:** `./s1` progressed through every group before
  the traffic-simulator group with no failures (all R0-S1, debugger, M1, M2,
  M3/M3B/M3C/M3D, nested closure, P4/P5, lambda, MASM, GC safepoint, invoke,
  reduce, parse, equality, bound, CASE, escape law, SIN!, primer, parse
  hardening, context capacity, GC worklist/interior, masm-bound, session,
  string ops/ext groups pass). `./s1` then hits the pre-existing
  traffic-simulator timeout (`timeout` at test 8; the baseline `s1` binary
  stops at the same place in this environment). Newell, OVM, NaSch and the
  new safety suite were run separately; all pass (NaSch was given a longer
  timeout because the unoptimised interpreter is slow on its 600-tick runs).
- **Frozen guard:** `./check-frozen-s1.sh` passes.
- **GL-SAFETY0 reproductions:** constrained `glon` gives `22 PASS/MITIGATED,
  0 DEFECT, 13 RAW-OBSERVED, 1 SKIP`; raw/stack/OOM cases remain as recorded
  in GL-SAFETY0. ASan+UBSan `glon` gives the same summary with no sanitizer
  report on non-raw cases.
- **Task build:** `make glon MODULES=task MEM_PROFILE=server-https`; the
  GL-SAFETY0 `task_stack_judge` case passes (`1`), and task-side judged
  arithmetic/block traps were verified with spawned tasks. The full repro
  script under the larger server-https profile reports expected profile
  differences for constrained-heap OOM probes (not applicable to that profile),
  while all arithmetic/block/task checks pass.
- **Application/regression checks run sequentially:**
  `make gc-worklist-overflow-test` PASS; `make global-ctx-hash-constrained`
  PASS; `python3 demo/shop/build-primer.py --check` PASS (after regenerating
  `primer.html`); `make test-vocab1` PASS; `make issue10-test` core 10/10 and
  task 4/4 PASS; `make profile-common-test` PASS; `make literal-store-check`
  PASS; `make json-test`, `make json-j1-test`, `make json-j2-test` PASS.
- **Not run / not claimed:** no fresh WebAssembly build or browser WASM test
  was run in this worktree. The integer limit macros are expressed in
  `sizeof(cell)` for the 32-bit WASM model, but WASM verification remains
  pending.

## 6. Residual defects and future contracts

Not resolved by GL-SAFETY1 (documented for follow-up, not silently claimed):

1. **Raw S1/masm hazards remain** (GL-SAFETY0): raw `masm` memory reads/writes,
   raw `MOD`/division by zero, raw stack loops and unchecked `HOST_ALLOC` are
   the trusted unsafe trapdoor; raw `HOST` arithmetic still wraps/traps at
   the S1 cell level. Frozen S1 was not changed.
2. **Machine fail-stops remain fatal in the main world:** stack/heap exhaustion,
   underflow, GC-worklist exhaustion and context-full are still non-`SIN!`
   machine failures as documented; task stack exhaustion remains catchable.
3. **Reader literal overflow:** `parse_int` still has no overflow check for
   integer literals outside the tagged-integer domain; this is a reader-level
   hazard separate from checked arithmetic operations and needs a defined
   parse-error contract.
4. **Loader-block identity:** loader objects have no per-object header, so the
   block validator can enforce tag, region membership, count sign and region
   bound, but cannot distinguish a forged aligned pointer into the loader heap
   whose first cells happen to look like a count/site. Adding a loader block
   header/kind would be a future layout change, not part of this fix.
5. **No ordinary modulo / no comparison range error:** modulo exists only in
   raw S1; `+ - * /` range-check results, while `< > <= >=` validate types
   only (they cannot overflow).

## 7. Reproduce

```sh
cd /var/tmp/glon-safety1
./check-frozen-s1.sh
make s1 -j2 && timeout 30 ./s1    # stops at the pre-existing traffic timeout
# standalone new regression test:
cc -std=c17 -fwrapv -O0 -g -I. /tmp/opencode/run_safety1.c \
  r0_s1_safety1_tests.c r0_s1_runtime.c r0_s1_session.c r0_s1_show.c s1.c \
  -o /tmp/opencode/run_safety1 && /tmp/opencode/run_safety1
# GL-SAFETY0 repro suite (from /var/tmp/glon-safety0):
make glon MODULES=   # in /var/tmp/glon-safety1 first
python3 research/runtime-safety/repro/run_repros.py \
  --glon /var/tmp/glon-safety1/glon --observe
```


## 8. Closeout addendum (2026-12-21)

After provisional acceptance, the preservation/overhead-reduction record and
publication handoff were added in `research/runtime-safety/GL-SAFETY1-closeout.md`
(follow-up commit on this branch; implementation commit `50197f9` unchanged).
It records the measured reduction from the first prototype's +1,171 runtime
cells to +74 cells (baseline 12,926 -> final 13,000), the reusable emitter
mechanisms behind it, the preserved evidence, and the outstanding items:
fresh WASM verification and the pre-existing `./s1` traffic-simulator timeout.
No push, merge or deployment was performed.
