# Issue #10 — structured unbound-word errors and SIN!/judge propagation

Status: **implemented on the isolated issue #10 branch; final acceptance
recorded in `ISSUE-10-FINAL-ACCEPTANCE.md`.** Runtime commit `5d5890d`, tests
`6d0da3a`, docs `2d3ba90` (branch `investigation/issue10-unbound`).
Baseline: published W5.10 source, `ead5164b7b36857394f77cbb692f5149245b4636`.
Date: 2026-12-03.
Branch/worktree: `investigation/issue10-unbound` in `/var/tmp/glon-issue10`.

---

## 1. Executive summary

The reported failure is real and reproducible on the published baseline. An
executable word with no binding reaches `emit_subexpr`'s WORD path, where
`r_lookup` returns the raw cell `-1`, and the runtime immediately executes
`HOST_DUMP; HALT` (`r0_s1_runtime.c:4620-4623`). That is a machine fail-stop:
no `SIN!` is created, no judge is considered, and the host prints only a
register dump plus a generic halt.

The existing `SIN!/judge` machinery is otherwise healthy. Ordinary `raise`
propagates through nested calls, judges restore evaluator state, the nearest
judge wins, task bodies are judged by `task-run`, and work continues after a
catch. The unbound-word path simply bypasses that machinery.

A small, safe correction is feasible without changing frozen S1 or adding an
eighth primitive: preserve the unresolved word on the lookup-miss path, raise
`SIN! [unbound-word <word> none]` through the existing `RAISE-UNWIND` routine,
and make value-mode `LOOKUP` raise so WORD, GET-WORD and the prelude `get`
all share the check. SET's address-mode lookup keeps the internal `-1` sentinel.
No prelude copy change is needed.

This does change a documented Alpha error-model decision. `docs/language/spec.md`
currently labels unbound words as a machine fail-stop, while
`R0-ARCHITECTURE.md:275` already describes an unbound word as an R0 error. The
change therefore needs explicit semantic approval and documentation updates; it
must not be slipped in as an implementation detail.

---

## 2. Reproduction

All runs used the `ead5164` binary built from the published branch.

### 2.1 Shallow unbound word under `judge`

```glon
s/print "BEFORE"
r: judge [ mold 1 ]
either sin? r [ s/print "CAUGHT" ] [ s/print "NOT-SIN" ]
s/print "AFTER"
```

Observed:

```text
BEFORE
[dump] IP=11999 SP=20480 RP=24554 HP=34944 top=0
glon: .../shallow_judge.glon: ** halted (no SIN!: a machine-level fail-stop)
```

Exit status 1. `judge` never returns; `AFTER` never runs; the word name is not
reported.

### 2.2 Nested unbound word under `judge`

The same failure occurs after 20 nested calls:

```glon
deep: func [n] [ either <= n 0 [ mold 1 ] [ deep - n 1 ] ]
r: judge [ deep 20 ]
```

Observed fail-stop at the same WORD-path address (`IP=11999`). The failure is
therefore not specific to a shallow frame; the lookup path is reached in the
callee and unwinds nothing.

### 2.3 No surrounding `judge`

```glon
mold 1
```

Observed the same `[dump]` and `** halted (no SIN!...)`. There is no structured
`unbound-word` diagnostic to distinguish this from an invalid machine state.

### 2.4 A literal block is data until executed

```glon
b: [ mold 1 ]
s/print "LOADED"
r: judge [ do b ]
```

Observed `LOADED`, then the fail-stop. The loader accepts the unresolved word
inside a block; the failure happens only when the block is evaluated. This
confirms execution-time, not load-time, resolution for ordinary words.

### 2.5 GET-WORD and prelude `get` leak the raw sentinel

```glon
r: judge [ :mold ]
```

and

```glon
r: judge [ get 'mold ]
```

Both yield the raw lookup sentinel `-1`, not a SIN! or an error. `sin? r` is 0.
If that raw value is later stored and read as a word, the WORD path mistakes it
for an unbound lookup and fail-stops again:

```glon
x: :mold
print x          ;; prints 0 because print truncates raw -1 by /16
```

This is a second, related defect: an unresolved GET-WORD/`get` escapes as an
invalid raw value. The published documentation already says `get` on an
unbound word fail-stops (`docs/language/spec.md:1018`), so the implementation
does not match the documented intent.

A normal integer `-1` is unaffected:

```glon
x: -1
print x          ;; -1
r: judge [ x ]
print sin? r     ;; 0
print r          ;; -1
```

The raw sentinel `-1` is not the integer `mk_int(-1)` (`-16`). Only the leaked
raw sentinel collides with the lookup miss value.

### 2.6 Existing judge recovery works

```glon
deep: func [n] [ either <= n 0 [ raise create-sin 'demo 'deep 7 ] [ deep - n 1 ] ]
r: judge [ deep 40 ]
;; r is SIN! [demo deep 7]
f: func [x] [ + x 1 ]
print f 41       ;; 42
```

Observed `CAUGHT demo deep`, `42`, `AFTER`. Nested judges also work:

```glon
inner: func [] [ judge [ raise create-sin 'demo 'inner 1 ] ]
r: judge [ inner raise create-sin 'demo 'outer 2 ]
;; OUTER-CAUGHT; AFTER
```

A task body is judged by `task-run` (`modules/task.glon:213-218`); an ordinary
task SIN! is recorded in `tasks/error` and the main world continues. An
**unbound word in a task**, however, still fail-stops the whole process because
it never reaches `task-run`'s judge.

---

## 3. Source trace

### 3.1 Load-time resolution

- The reader interns word tokens and classifies plain WORD, SET-WORD, GET-WORD
  and LIT-WORD (`r0_s1_runtime.c:681-780`).
- `LOAD-LEX`-style lexical resolution only rewrites names that resolve to an
  enclosing parameter/local into `T_BOUND`; a plain unresolved name remains a
  `T_WORD` and is looked up dynamically at execution time.
- A block stores only `[count, site_id, elements...]`. It does not store source
  line/column metadata. An unresolved word in a block is therefore accepted at
  load time and fails only when the block is executed.
- `func` bodies are the same: an unknown global word remains a `T_WORD` inside
  the body and is resolved when the closure runs.

### 3.2 Execution-time WORD path

`emit_subexpr` (`r0_s1_runtime.c:4523-4660`) handles a plain WORD at
`4534-4626`:

```c
asm_call(r_lookup);                         /* 4620 */
asm_dup(); asm_lit(-1); asm_host(HOST_EQ);  /* 4621 */
cell j_err = asm_zbranch_fwd();
asm_drop(); asm_host(HOST_DUMP); asm_halt(); /* 4623 */
asm_patch_here(j_err);
```

`r_lookup` (`2984-3118`) walks the current context and parents. At the root
miss it drops the context and returns raw `-1` (`3024`):

```c
asm_drop(); asm_lit(-1); asm_exit();
```

At that point `RV_T1` still holds the original word cell; the WORD path discards
the returned `-1` and calls the S1 `HOST_DUMP` operation followed by `HALT`.
`HOST_DUMP` is the frozen seven-primitive substrate's diagnostic host operation
(`s1.c:155-159`); `HALT` is S1's machine halt. No R0 error object is built.

### 3.3 GET-WORD path

`emit_subexpr` handles GET-WORD at `4652-4659`:

```c
asm_drop(); asm_lit(2); asm_host(HOST_SUB);
asm_call(r_lookup);
asm_lit(16);
asm_exit();
```

There is no `-1` check. An unresolved `:word` returns the raw sentinel as an
ordinary value. This is the source of the sentinel leak.

### 3.4 Prelude `get`

`jupyter/prelude.glon:69` (and the copied shop/kaka/experiment preludes) define:

```glon
get: masm 1 [ CALL lookup ARITY 1 EXIT ]
```

The RAW `CALL lookup` returns the same raw `-1` sentinel. There is no check, so
`get 'mold` yields raw `-1`.

### 3.5 SIN! construction, raise and judge

The existing machinery is in `r0_s1_runtime.c:2659-2827`:

- `MKERROR` allocates the managed payload `[type, id, arg]` and tags it
  `T_ERROR` (`2704-2718`).
- `RAISE-UNWIND` walks the current world's `RV_FRAME` chain for the nearest
  judge frame. If found, it restores SP, RP, CTX, CUR, END, BLK and FRAME; it
  clears `RV_CHILD`/`RV_CLOSURE`; it jumps to the judge landing pad. With no
  judge it sets `RV_ERRUNC`, dumps and halts (`2742-2772`).
- `RAISE3` pops `type`, `id`, `arg` into `RV_ERRT`, `RV_ERRI`, `RV_ERRA` and
  branches to `RAISE-UNWIND` (`2774-2780`). No allocation happens before the
  judge frame is restored, so the unwinding operation is abandoned cleanly.
- The landing pad builds the SIN! only after state restoration
  (`2719-2739`).
- `raise` sets `RV_ERRV` for an existing SIN!; a non-SIN! raises
  `'type 'raise` (`4007-4015`).
- `judge` installs a transparent frame copying the enclosing site/bias, runs
  the block in place, and returns the SIN! on a raise (`4018-4059`).

### 3.6 Host reporting

`glon.c:240-256` distinguishes:

- `R0S1_OUT_UNCAUGHT_SIN`: prints `** uncaught #[SIN! type id arg]`;
- `R0S1_OUT_HALT`: prints `** halted (no SIN!: a machine-level fail-stop)`.

An uncaught ordinary `raise` currently prints both the raw `[dump]` line (the
unwind still dumps before halting) and the structured uncaught SIN! line. It
is therefore already distinguishable from an invalid-word fail-stop by the
second line. A catchable unbound-word SIN! would use the same path.

### 3.7 Normative inconsistency

- `docs/language/spec.md:407-409` says an unbound WORD is a machine fail-stop
  and cannot be caught.
- `docs/language/spec.md:825-828` repeats the two failure classes.
- `docs/language/evaluation.md:371-398` documents judge propagation but does
  not mention unbound words.
- `R0-ARCHITECTURE.md:275` says an unbound word is an R0 **error** (a THROW of a
  diagnostic), not a value.
- `GLON-ALPHA-LAWS.md:153-184` defines SIN!/raise/judge and lists machine
  integrity failures separately; unbound lookup is not listed there as an
  unjudgeable machine failure.

The implementation followed the old spec, but the architecture document
already described the intended model. The error-model decision was subsequently
approved and implemented on this branch; the current normative documents now
describe the unbound-word SIN! rule.

---

## 4. Existing judge semantics (verified)

| Property | Verified behaviour |
|---|---|
| `judge block` | Runs in the current activation/context; returns block result set |
| Raise | Unwinds to nearest judge in the same task |
| Nested judges | Nearest catches; outer judge remains |
| Return in judge | Unwinds through the judge to the enclosing function |
| Restored state | SP, RP, CTX, CUR, END, BLK, FRAME; child/closure roots cleared |
| SIN! allocation | At landing, after state restoration; ordinary GC safepoint |
| Uncaught raise | `RV_ERRUNC`, halt, host prints uncaught SIN! |
| Machine failures | Not SIN!s; no judge; `RV_HALTWHY` reason |
| Tasks | Each task has its own frame chain; `task-run` judges the body and stores failures in `tasks/error` |
| Cross-task | A main-world judge does not catch a task's raise; a request task's judge does not protect a later main-world callback |
| Callback boundary | A later callback needs its own judge or host wrapper; the prior request task's frame is gone |

Relevant tests already cover the ordinary path:
`tests/glon-worlds-m10/depth-recover.glon`,
`tests/glon-worlds-m7/depth-introspect.glon`,
`tests/core-c3/task_tests.c:344-355` and `:798-807`.

---

## 5. Implemented smallest safe correction

### Phase 1 — WORD and GET-WORD (runtime, no new primitive)

1. In `r_lookup`'s miss path, preserve the word and branch on lookup mode:

   ```c
   asm_drop();
   e_cell(RV_T1); e_setc(RV_WORD);  /* only on miss; hit path unchanged */
   e_cell(RV_FINDMODE); asm_lit(0); asm_host(HOST_EQ);
   cell j_addr = asm_zbranch_fwd();
   asm_branch(r_raise_unbound);     /* value mode: WORD/GET/get */
   asm_patch_here(j_addr);
   asm_lit(-1); asm_exit();         /* address mode: SET's FIND-ADDR */
   ```

   `RV_T1` is the input word at this point. Reusing `RV_WORD` adds no memory
   cell. It is safe for `SET` because `r_set`/`r_find_addr` is looking up the
   same target word, and SET's target is already saved on the return stack
   across RHS evaluation.

2. Emit one non-returning routine after the existing error core:

   ```c
   static cell r_raise_unbound;
   static void emit_raise_unbound_routine(void) {
       r_raise_unbound = asm_here();
       emit_word_lit("unbound-word"); e_setc(RV_ERRT);
       e_cell(RV_WORD);              e_setc(RV_ERRI);
       asm_lit(R0_NONE);             e_setc(RV_ERRA);
       asm_lit(R0_NONE);             e_setc(RV_ERRV);
       asm_branch(r_raise_unwind);
   }
   ```

   `unbound-word` is interned through the existing `word_refs` mechanism,
   whose table has room.

3. The WORD path now just calls value-mode `LOOKUP`; a miss raises before the
   call returns:

   ```c
   asm_call(r_lookup);
   fw_disp_word = asm_branch_fwd();   /* hit: dispatch the value */
   ```

4. GET-WORD likewise needs no separate check:

   ```c
   asm_call(r_lookup);
   asm_lit(16);
   asm_exit();
   ```

The result is `SIN! [unbound-word mold none]` (`sin-type` = `unbound-word`,
`sin-id` = `mold`). With a judge, execution continues after the judge. Without
one, the existing uncaught-SIN path reports `** uncaught #[SIN! unbound-word
mold none]` (the raw `[dump]` line remains, because that is existing uncaught
raise behaviour).

### Phase 1b — prelude `get` (no library change)

No prelude copy change was required. `get` keeps its existing
`CALL lookup`; value-mode `LOOKUP` now raises on a miss. Address mode is used
only by SET's `FIND-ADDR`, which still receives `-1` and creates the binding.
This keeps every prelude copy byte-identical to the baseline and avoids a
library-wide change.

### Why this is safe

- The miss site is a normal evaluator subexpression with a valid frame chain,
  context and data stack. The existing raise path is already invoked from
  natives, escape checks and stack guards at comparable points.
- `type`, `id` and `arg` are valid tagged cells or `none`; no raw pointer is
  placed in the SIN. `RV_WORD` is a WORD value.
- No allocation happens before `RAISE-UNWIND`; the landing allocates the SIN
  only after the judge frame restores evaluator state.
- No S1 primitive, memory-map cell or frozen file changes. The seven S1
  operations remain exactly `LIT DUP DROP @ ! 0BRANCH HOST`.
- The normal word-lookup hit path is unchanged; only the miss path changes.
- Machine fail-stops remain fail-stops. The change does not make memory
  corruption or resource exhaustion catchable.

### Source location

The loader does not retain line/column data. Blocks store a site id, not a
source position. The smallest correction can name the word (`sin-id`) and leave
`arg` as `none`; the host already prints the source file path. A precise
line/column diagnostic would require a separate source-map design and is not
part of this correction.

### Semantic decision (approved)

This was a language error-model change, not just an implementation bug fix.
The approved change and its follow-through were:

1. Approve the new rule: unresolved ordinary word lookup raises
   `SIN! [unbound-word <word> <arg>]`; machine-integrity failures remain fatal
   except for the pre-existing M1 task stack-exhaustion rule.
2. Update `docs/language/spec.md` (the FROZEN section), the evaluation guide,
   the Alpha laws and the relevant README/architecture wording.
3. Update any tests that intentionally asserted the old `[dump]` behaviour.

---

## 6. Capacity, performance and code-size impact

Baseline measurement from a small harness linked against the published
`r0_s1_runtime.c` (default 64K map):

```text
emitted code:      12,891 cells
code limit:        16,128 cells
code headroom:      3,237 cells
global bindings:        22 / 256
binary size:       631,592 bytes (published W5.10 glon)
```

The implemented routine is one small code block plus two branch sites. It adds
no managed cells, no context binding and no new generated S1 memory cell. The
`unbound-word` symbol is one interned symbol; it is not a global binding.

Acceptance measurements:

| Area | Check |
|---|---|
| Code size | `r0_s1_code_size()` delta; expect well under 100 cells (≤3% of 3,237 headroom) |
| Binary size | Compare published and patched native builds |
| Hit-path performance | Lookup-heavy benchmark; no measurable regression (miss-only store) |
| Error path | SIN allocation on caught/uncaught lookup only; no per-hit allocation |
| Globals/symbols | Confirm no extra global binding; symbol count within profile cap |
| Constrained 64K | Build + `make test` + issue-10 suite |
| server-https | Worlds build + `scripts/worlds-test.sh` + issue-10 suite |
| WASM | Build + standalone/session tests; code region within limit |
| Frozen S1 | `./check-frozen-s1.sh` unchanged and passing |

The implemented patch was measured: default 64K runtime code grew
12,891 -> 12,926 cells (+35), free code 3,237 -> 3,202. The server-https Worlds
binary grew 699,008 -> 699,240 bytes (+232); the no-preview binary grew
631,592 -> 631,824 bytes (+232). Globals remained 22/256. See
`ISSUE-10-FINAL-ACCEPTANCE.md` for the final command log and test results.

---

## 7. Regression tests

Added under `tests/issue-10-unbound/`:

- `shallow_judge.glon`
- `nested_judge.glon`
- `inert_block.glon`
- `literal_block.glon`
- `no_judge.glon`
- `getword_judge.glon`
- `get_judge.glon`
- `recovery.glon`
- `nested_judge_sin.glon`
- `bound_minus_one.glon`
- `task_judge.glon`
- `task_no_judge.glon`
- `task_boundary.glon`
- `task_control.glon`
- `run.py` with `--expect current` and `--expect fixed`.

Baseline results:

```text
python3 tests/issue-10-unbound/run.py --glon ./glon --expect current
ISSUE10 CURRENT PASS: 14/14 scenarios passed
```

Before the fix, the `fixed` expectations on the unmodified baseline showed:

```text
python3 tests/issue-10-unbound/run.py --glon ./glon --expect fixed
ISSUE10 FIXED FAIL: 8/14 scenarios failed
```

The eight failures are the expected unbound-word cases. The six passes are the
inert-block load, ordinary-SIN recovery, nested-judge, bound-`-1`, task-control and
task-boundary regressions that must remain unchanged.

The `fixed` mode's `get_judge` case is covered by the same value-mode
`LOOKUP` change; no separate prelude wrapper is needed.

---

## 8. Non-goals and limitations

- The runtime change is limited to value-mode `LOOKUP` and the new
  `RAISE-UNBOUND` routine; no frozen S1 file was touched.
- No application, database or deployment change was made.
- No async callback or cross-task propagation guarantee is claimed. A request
  task's judge is gone when a later main-world callback runs; that callback
  needs its own judge.
- No source line/column map is proposed.
- No change to machine-integrity fail-stops was made. The pre-existing M1 task
  stack-exhaustion rule (catchable `SIN! [machine stack-exhausted 3|5]`) is
  unchanged; task data-stack underflow remains fatal.
- The prelude `get` copies are unchanged because value-mode `LOOKUP` now
  raises for them too.

---

## 9. Source references

| Reference | Relevance |
|---|---|
| `r0_s1_runtime.c:4523-4660` | `emit_subexpr` WORD/GET/BOUND dispatch |
| `r0_s1_runtime.c:4620-4623` | Baseline WORD miss: `-1` then `HOST_DUMP; HALT` |
| `r0_s1_runtime.c:4652-4659` | Baseline GET-WORD path; no miss check |
| `r0_s1_runtime.c:2984-3118` | Baseline `r_lookup`; miss returned raw `-1` at 3024 |
| `r0_s1_runtime.c:2659-2827` | SIN! payload, raise unwind, judge landing, raise3 |
| `r0_s1_runtime.c:3954-4059` | SIN! natives and `judge` frame |
| `r0_s1.h:28-38` | Value tags; integers, words and none |
| `r0_s1.h:189-205` | Machine fail-stop reasons; not SIN!s |
| `jupyter/prelude.glon:69` | `get` uses raw `CALL lookup` |
| `modules/task.glon:213-218` | Task body is run under `judge` |
| `glon.c:240-256` | Host reporting of uncaught SIN! vs halt |
| `s1.c:155-159` | Frozen `HOST_DUMP` diagnostic |
| `docs/language/spec.md:407-409`, `825-828` | Current documented fail-stop rule |
| `docs/language/evaluation.md:371-398` | Judge propagation and per-task semantics |
| `R0-ARCHITECTURE.md:275` | Architecture already calls unbound word an error |
| `GLON-ALPHA-LAWS.md:153-184` | SIN!/judge contract and machine-failure class |
| `tests/glon-worlds-m7/depth-introspect.glon` | The `mold` misdiagnosis evidence |
| `tests/glon-worlds-m10/depth-recover.glon` | Judge state restoration regression |
| `tests/core-c3/task_tests.c:344-355`, `798-807` | Task judge and `tasks/error` behaviour |

---

## 10. Conclusion

The unbound-word fail-stop was a deliberate implementation of the old spec, but
it bypassed an otherwise working recoverable-error system. The approved
correction raises an `unbound-word` SIN! at the existing WORD miss site,
preserves the word for the diagnostic, and makes value-mode `LOOKUP` raise
(covering WORD, GET-WORD and prelude `get`). It required no new S1 primitive,
no memory-layout change and no frozen-file change. The implementation and its
verification record are in `ISSUE-10-FINAL-ACCEPTANCE.md`.
