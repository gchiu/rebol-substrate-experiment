# The Lean 4 model of S1: which one, and what it does not cover

## Pinned

`MODEL-PIN` names the model that `lean_diff.py` uses; `lean-setup.sh` refuses any other.

| | |
|---|---|
| Branch, commit | `research/glon-formal-verification`, `c6ea67e59ba4bcb1fd4d7969ae5d9d1f56e441cf` (23 December 2026) |
| Model | `lean/S1/Model.lean`, blob `b7281327406eeb1c8e471e12add6dbe28d8104c0` |
| Toolchain | Lean 4.33.1 |
| Models | `s1.c` at `s1-frozen-v1`, `f90496c2` |

The comparison of 25 December with the fast interpreter used an unpacked copy without recording the
commit. That copy is byte for byte this one, so its results stand.

A second branch, `research/glon-formal-verification-review` (`11be58d9`), holds DeepSeek's
confirmation review. Its copy of the model is older, from before that review was answered. **Do not
use it**: its `badOpcode` keeps the wrong IP (finding F1, corrected in `287a9b3b`).

## What the earlier work reported, and where it stands here

"Compared" means tests against programs, never a proof. The proofs are about the model
(275 theorems, checked by Lean); none is about `s1.c`, the fast interpreter or translated code.

| Gap, as reported | Where | Here |
|---|---|---|
| Unknown HOST id: the model stops, C prints and goes on | FV1 section 3; review Q4, "documented divergence" | **Closed.** Tested: `ExtRunner.lean` goes on as C does. Proved: a block hands over before it |
| Overflow of + - * NEG and ALLOC: undefined in C | FV1 section 3 | **Closed.** Glon is built with `-fwrapv`, which defines it. One definition (`lean/Wrap.lean`) is used by the tests and by the proof |
| Division by 0, and the smallest number by -1 | FV1 section 3 | **Closed for translated code**: proved that the frozen text gets exactly the state before it. What the trap itself does is the processor's; same signal and same M in tests |
| Access outside M | FV1 section 3; fault contracts "[Open]" | **Closed for translated code**, in the same way. Tested with nothing mapped around M. What C does there stays undefined |
| Unsequenced: the stack or IP in its own cell | FV1 section 3; fault contracts "[Open]" | **Closed for translated code**, in the same way: the frozen text does it in all three backends, so the C compiler decides once |
| Unknown opcode: state after the fault | review F1, corrected in the model | Compared with the model |
| Generator: no overlapping layouts, no stack near the registers | review F11 | `diff_driver.c` makes both, and code that changes itself |
| Generator: 4 to 47 instructions, fixed registers | review F11 | Up to about 150 instructions, other registers. **Still short programs**; long ones are the regression suites and applications |
| The curated corpus lacked LIT with SP = 1 | review R3, added as 513 | In the pinned commit; run here |
| Only the 65,536-cell build | response, "Not covered" | **Closed.** The proof holds for any size. Tested with 262,144 and 1,048,576 cells |
| Only GCC on Linux | response, "Not covered" | GCC, Clang (Zig), and Windows programs, run by Wine |
| 32-bit cells (WebAssembly) | the model has the width as a parameter; never run | **Closed for 32-bit x86**: the proof holds for any width; the model and frozen S1 were run with 32 bits; Glon itself runs translated in 32 bits. WebAssembly itself was not run |
| `PRINT` where C's `long` is 32 bits (Windows) | review F6 | **Closed.** The runner converts to `long`'s width; compared with Windows programs |
| HOST services beyond S1's 16 | FV1 section 8, "not modelled" | **Open.** They are C outside S1, the same in every backend |
| Layout conditions of the contracts; `mul` by repeated addition | FV2 plan, 4a | **Open**, about proofs of words. Nothing here depends on them |
| No independent proof checker | `CHECKING-TERMS.md` | **Open**, unchanged |

## The comparisons with the model

`lean_diff.py`, 25 December 2026. "Compared" is with the two extensions; the rest have no meaning in
the model, or do not end. Frozen S1 went through the same and agrees as well.

| Build | Programs | Compared | Differ |
|---|---|---|---|
| 64-bit cells, Clang -O2 | 4,575 | 2,817 | 0 |
| 32-bit cells and `long`, GCC -O1 | 1,875 | 1,184 | 0 |
| Windows: 64-bit cells, 32-bit `long`, Clang -O1 | 1,575 | 996 | 0 |
| 262,144 cells, GCC -O1 | 375 | 259 | 0 |
| 1,048,576 cells, GCC -O0 | 150 | 120 | 0 |

## New here: gaps the earlier work could not have

- **The translator**: closed for every file that `prove-blocks.sh` has passed. See `FORMAL.md`, also for what
  is still trusted.
- **M between instructions.** The model has M[0] and M[1] right after every step, translated code only
  where something can read them. Proved for every way out of a block.
- **When a block may run, and whole runs.** Proved for the rules (`lean/RuntimeProof.lean`): choosing and dropping blocks,
  the interpreter, going from block to block, and later runs. That `s1_aot.c` follows these rules is tested turn by
  turn (`runtime_diff.py`), not proved.
