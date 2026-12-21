# GLON-ARCHITECTURE-MEMORY.md — architectural decisions and their rationale

This is the **authoritative index of Glon's architectural decisions and the
reasons for them**. Read it before changing the runtime, the memory map,
resource limits or language semantics (see `AGENTS.md`).

It is **subordinate** to two things:

1. **`GLON-ALPHA-LAWS.md`**, the normative language contract. Where this
   document summarises a law, the laws win.
2. **The implementation**: `s1.c`/`s1.h` (frozen), `r0_s1.h`, `m1_layout.h`,
   `r0_s1_runtime.c`. Numbers quoted here are snapshots. The code is the ground
   truth for addresses and sizes.

`MEMORY.md` remains the **canonical project history** (milestones, benchmarks,
lessons). This document does not repeat it.

Every entry is one of four kinds, and is labelled so:

| Label | Meaning | May an agent change it? |
|---|---|---|
| **[DECISION]** | an established design decision, with its rationale | only by an explicit, approved proposal that cites the entry |
| **[MEASURED]** | a measured fact about the current implementation, dated, with its configuration | re-measure and update; never treat as a decision |
| **[FINDING]** | an experimental result from a scratch or experiment build, not a property of the shipped system | record it; do not act on it without a proposal |
| **[PROPOSAL]** | an idea that has **not** been authorised or implemented | needs explicit approval before any implementation |

Unless stated otherwise, every [MEASURED] figure is for the **64K reference
configuration** (65,536 cells), the only configuration that exists.

---

## 1. Objective

**[DECISION] Constrained computing is a design objective.** Glon investigates
how much useful computation can be accomplished with a **small, stable
substrate and constrained resources**. It builds high-level language machinery
above a tiny frozen machine, rather than by continually enlarging the machine.

- **The 65,536-cell machine is the reference machine.** Its size was
  deliberately inspired in part by the Commodore 64. It is **not** an attempt
  at C64 emulation (there is no 6502, no C64 memory map, no C64
  compatibility). The 64K bound is a chosen constraint under which Glon's
  capabilities are measured.
- **Consequence:** a resource limit met within 64K is first a *finding about
  constrained computing*, not automatically a defect to be fixed by adding
  memory (see §8).

Sources: the user's design direction (recorded 2026-11-06); `MEMORY.md` §1
("rather than by continually enlarging the machine"); the `m1_layout.h` layout
note ("a memory-limit tradeoff: 65536 cells total").

## 2. Layers and boundaries

```text
hosts             browser WASM + JS host, native CLI (glon), Jupyter kernel, desktop
   ↑ host ABI       (GLON-WASM-ABI.md, GLON-APP-MODEL.md, GLON-HOST-CAPABILITIES.md)
vocabularies      s/ strings, case, l/ LaTeX, p/ Pratt, app dialects: loadable Glon
   ↑
Glon language     words, blocks, contexts, closures, SIN!: GLON-ALPHA-LAWS.md
   ↑
R0 runtime        evaluator, GC, loader, tasks: S1 code EMITTED by r0_s1_runtime.c
   ↑ RAW / masm     the generic low-level trapdoor
S1 substrate      7 primitives, flat cell memory, memory-mapped registers: FROZEN
```

- **[DECISION] S1 is frozen.** It has exactly seven primitives (`LIT DUP DROP @
  ! 0BRANCH HOST`) and no eighth; calls, returns, jumps, loops and non-local
  control are derived. The frozen files are `s1.c`, `s1.h`, `tests.c`,
  `adversarial.c` and `claims.c`, at tag `s1-frozen-v1` (`f90496c…`).
  `./check-frozen-s1.sh` must pass, locally and in CI. Sources: `MEMORY.md` §2;
  `R0-ARCHITECTURE.md`; `CLAIMS.md`; `ADVERSARIAL.md`.
- **[DECISION] HOST is mundane.** It covers arithmetic, comparison, allocation,
  I/O and diagnostics, and never evaluator or control semantics. Source:
  `MEMORY.md` §2.
- **[DECISION] Abstractions are permeable (the Substrate Principle).** Every
  high-level layer keeps a defined trapdoor to the one below it (RAW/masm to S1;
  raw HTML/DOM to the browser). The shorthand is "stay in Glon unless you
  genuinely need to descend". Sources: `DESIGN.md`; `substrate-principle.md`.
- **[DECISION] Mechanisms in the kernel, meanings in loadable Glon.** Runtime
  natives provide small, general mechanisms (allocation, byte access, control,
  failure). Meanings (string operations, formatting, domain vocabularies) live
  in loadable Glon libraries. That keeps the emitted runtime small (code space
  is a measured constraint, §6), lets sessions load only what they use, and
  keeps semantics readable.
  - Applied as "candidate D" (commit `6a14fb3`): `s/+ s/= s/length s/print`
    are library code (`demo/shop/strings.glon`) over masm workers. As for any
    function, both arguments are evaluated before the type check.
  - Sources: `GLON-HANDOFF.md` (local, untracked, 2026-09-25) §"Principle" and
    §"Decision: candidate D"; `GLON-ALPHA-LAWS.md` §9a.
- **[DECISION] JavaScript is a host, not the application language.** A browser
  host moves text and bytes and presents output. Application semantics and
  vocabularies stay in Glon. Sources: `substrate-principle.md`;
  `GLON-APP-MODEL.md`; `GLON-ALPHA-LAWS.md` §13.
  - The v003 infix translator (`experiments/glon-latex/web/infix.js`) is an
    explicitly *front-end* notation layer that emits Glon source. It is not an
    exception to this rule.
- **[DECISION] `domain/operation` names are flat words for now.** `s/+` is one
  word, and a bare `/` is division. The spelling is deliberately path-like so
  these words can later become real path or context lookup without renaming.
  No path evaluation or namespaces exist. Sources: `GLON-ALPHA-LAWS.md` §2;
  `GLON-HANDOFF.md` §"Current language surface".

## 3. Iteration

**[DECISION] Recursion is the current iteration mechanism.** Glon has no loop
words (`while`, `repeat`, `foreach`, `each`, `loop`). Iteration is written as
recursion, and bulk work over bytes is done by library masm workers that loop
in S1 (for example `s/raw-cat`, `s/raw-span`).

This is **not a permanent prohibition.** Native looping constructs are
*deferred* pending evidence from real applications: "Post-Alpha language
changes require evidence from real machine-written applications or a
demonstrated correctness defect" (`GLON-ALPHA-LAWS.md` §14).

- **[MEASURED]** The cost of this choice: recursion depth is bounded by the
  return stack, at about 84 nested Glon calls (§6). That bound shapes
  libraries: the Pratt parser (§7) is shaped to stay within it.
- **[PROPOSAL]** Tail-call optimisation is a **separate proposal** (§9), not
  implied by this decision.

## 4. Binding, contexts and escape laws

These are summaries; **`GLON-ALPHA-LAWS.md` is normative.**

- **[DECISION] Words and contexts.**
  - A word is looked up dynamically through the lexical parent chain (§2).
  - `T_BOUND` is a pre-resolved `(depth, slot)` reference, valid only under an
    activation of the block's site: the Guard of Binding (§2–§4).
  - **Superseded by GLON-VOCAB-1 (2026-11-27, `GLON-VIEW-CORE-V1.md`):** a
    set-word in a function is decided by the loader from the source -- a
    parameter or local of this or an enclosing function; else, outside
    vocabularies, a global defined at the top level of the same source or a
    data global of an earlier source; else a new local (a decorated symbol).
    `set 'name`, `global/name` and `'local/name` are the explicit forms;
    `vocabulary NAME [ ]` is a loader scope whose members are stored as
    qualified globals. Normative text: `GLON-ALPHA-LAWS.md`; design and
    measurements: `GLON-VOCAB-1.md`.
  - (Before GLON-VOCAB-1: a set-word updated the nearest existing binding,
    else created a local of the current call, so library locals had to avoid
    global names; the Pratt parser uses a `pt-` prefix.)
- **[DECISION] Blocks are not portable executable objects; closures are.** A
  bare block that depends on an activation may not outlive it. The runtime
  refuses at the moment of escape, raising `SIN! 'escape` with the id of the
  boundary that detected it: `'return`, `'argument`, `'store`, `'capture` or
  `'transport` (§3, §4, §6a, §12).
- **[DECISION] Closure-origin binding.** A closure captures its actual lexical
  context. A captured stack-local context is promoted to the managed heap on
  escape (§4).
- **[DECISION] Failures.** A SIN! is a value; `raise` propagates; `judge`
  catches. **Machine-integrity failures** are fail-stops, not SIN!s, and cannot
  be judged: return-stack exhaustion, out of memory, `CONTEXT_FULL` (§6a, §11).
- **[DECISION] Capacities fail safely, and are not raised casually.** A
  resource limit must fail safely (a structured fail-stop or a clean parse
  failure, never silent corruption). **Raising a limit is a separate,
  deliberate milestone.** Sources: `GLON-HANDOFF.md` §"Invariants" (local,
  2026-09-25); `GLON-ALPHA-LAWS.md` §11.

Any change to the evaluator's call or return machinery must preserve these
laws. That includes TCO, stack relocation and segmentation, which interact with
escape law (1), definitional `return`, the Guard of Binding and stack-local
contexts (§9).

## 5. Memory map (64K reference configuration)

[MEASURED] As defined in `s1.c` (frozen), `r0_s1.h` and `m1_layout.h`, checked
2026-11-06. The headers are authoritative.

| Region | Cells | Size | Notes |
|---|---|---|---|
| registers, scratch | 0–255 | 256 | IP/SP/RP/HP memory-mapped (`s1.h`) |
| emitted runtime code | 256–12,593 | 12,337 | grows with every native |
| main data stack | 12,593–16,384 (grows down) | ~3,791 headroom | `DS_INIT` 16,384 |
| **main return stack** | 16,384–24,576 (grows down) | **8,192** | `RS_INIT` 24,576; frames, **stack-local contexts**, continuations |
| runtime state | 24,576–32,768 | 8,192 | datatype meta/builtins, `RV_*` registers (base 24,595), M1 scheduler (25,010…), GC state incl. **`GC_WORKLIST` 25,057–25,312 (256 entries)**, `GC_A1`/`GC_A2` 25,313/4, `G1_OUT` 25,344 (4,096), `G1_VIS` 29,456 (2,560), `SITE_PARENT_BASE` 32,024, `RV_ESC_*` 32,664… |
| **managed heap** | 32,768–40,000 | **7,232** | non-moving mark/sweep; seeded datatype objects at fixed addresses at its base |
| loader heap | 40,000–54,800 | 14,800 | permanent (source literals, symbols); never swept |
| M1 task arenas | 54,800–65,000 | 3 × 3,400 | each task: 400-cell data stack + 3,000-cell return stack |
| task table | 65,000–65,536 | 536 | |

The runtime's logic, not only its constants, assumes this **order**:
- "SP ≤ `DS_INIT` ⇒ main world, otherwise a task" (GC roots, return-stack
  guards, stack sentry, context promotion);
- the main return stack sits directly on top of the main data stack;
- stack-local contexts, managed objects and loader objects are classified by
  **address range**.

Any new layout must preserve the order, or rewrite that logic.

## 6. Resource limits and measured facts (64K)

[MEASURED] unless marked otherwise. Configuration: the native build from the
current sources, and the CI-built WASM, which behave identically. Dates in
brackets.

| Resource | Limit | Behaviour at the limit |
|---|---|---|
| activation size | ≤ 96 cells by construction: 16-cell frame + 64-cell context + padding + return address; **~97 measured** including continuations [2026-11-06] | — |
| nested Glon calls (main) | **~84** plain recursion; 42 with two functions per level; no tail calls [2026-11-06] | fail-stop (return-stack exhaustion, not judgeable) |
| managed heap | 7,232 cells; **one cell per string byte**; ~4.2K free after prelude + strings + the Pratt libraries [2026-11-06] | out-of-memory fail-stop; fragmentation can fail a large allocation with total space free |
| smallest managed object | **32 cells** (16-cell header + ≥16-cell payload, because payloads are 16-aligned) [2026-11-06] | — |
| global bindings | 256 per session | `CONTEXT_FULL` fail-stop before any write (§11) |
| bindings per function | 16 | `CONTEXT_FULL` |
| values per block / per string literal | 512 values (a quoted literal costs 2); 512 bytes per string literal | clean parse failure (`too_large`) |
| loader heap | ~14,800 cells, permanent | `loader_exhausted`. Large test suites must be split across sessions (`experiments/glon-latex`) |
| symbols, function sites | 512, 640 per session [handoff, 2026-09-25] | clean parse failure |
| masm code-space limit | `R0S1_CODE_LIMIT` = 16,128 (data stack keeps 256 cells) [2026-11-09] | a masm block that would end above it is refused before emitting (`too_large`); the stack sentry compares the deepest SP with the current code end |
| masm block | 511 tokens, 64 labels, 128 label references [2026-11-10] | refused at parse (`too_large`), nothing emitted; a source's blocks are emitted only once the whole source has parsed |
| data stack (guarded) | the evaluator fail-stops before SP passes the end of emitted code + `R0S1_DS_GUARD` (64), or a task slot's base + 64 [2026-11-10]. Deepest `+ 1` nesting: 2,080 with prelude + strings + strings-ext loaded, 192 with code full | `R0S1_HALT_DS_EXHAUSTED` / `R0S1_HALT_DS_UNDERFLOW` (outcome HALT / machine); masm words are not covered between steps (K1) |
| emitted code / data-stack headroom | 12,861 cells / ~3,267 cells, after the data-stack guard and the masm result check added 191 cells [2026-11-10]; 12,670 / ~3,458 after the GC object-start check added 216 cells [2026-11-09] (12,454 / ~3,674 after the GC worklist guard added 117, from 12,337 / ~3,791 [2026-11-06]) | each native costs far more than it looks (a CALL ≈ 21 cells, an EXIT ≈ 17 [handoff]) |
| masm library code | masm workers are assembled into the same code area, which grows towards the data stack: `prelude` 416 cells, `strings` 304, `strings-ext` 504. With `prelude` + `strings` loaded, code ends at 13,473, leaving 2,911 cells below the data-stack top (16,384); the data stack used ≤ 91 cells at maximum recursion depth [2026-11-07, `experiments/glon-iter`] | a third budget beside bindings and the loader heap, shared by every masm library in a session |

**[MEASURED] GC worklist (investigated and guarded 2026-11-06).** The mark
worklist has a fixed 256 entries (`GC_WORKLIST_CAP`, the cells before `GC_A1`).
- **It cannot overflow in the 64K configuration.** Each object is pushed at
  most once per collection (the mark bit is set first), only managed objects
  are pushed, and the smallest object is 32 cells (`GC_MIN_EXTENT`). So at
  most ⌊7,232 / 32⌋ = **226** objects can exist, below 256. The highest value
  observed in valid programs was 217.
- **[DECISION] Two safeguards** (implemented 2026-11-06, approved by the user):
  1. **Build-time:** `r0_s1.h` asserts `GC_WORKLIST_CAP ≥ (GC_HEAP_LIMIT −
     GC_HEAP_BASE) / GC_MIN_EXTENT`, and that the managed heap ends where the
     loader heap begins. A larger managed heap no longer builds until the
     worklist is enlarged.
  2. **Runtime:** every push is bounded. A full worklist is a machine resource
     fail-stop, like `CONTEXT_FULL`, not a SIN! (no `judge` catches it):
     - it first clears every mark bit, so the abandoned collection leaves the
       heap exactly as it was;
     - it then records `R0S1_HALT_GC_WORKLIST_FULL`;
     - the session reports `RESOURCE_ERROR` / `gc_worklist_full`, and a
       persistent session keeps working.
  Unreachable at 64K; it also covers RAW code that allocates payloads under
  16 cells.
- **[FINDING]** The separate enlarged-heap test build
  (`make gc-worklist-overflow-test`, the only build defining
  `R0S1_GC_OVERFLOW_TEST_BUILD`: an 11,232-cell heap with the build-time
  assertion skipped) exercises the runtime bound. Setting the heap boundary
  any other way is a compile error.
  - With the bound, every overflow case ends in a controlled `gc_worklist_full`
    with nothing written past the worklist, and the session recovers.
  - Against the previous runtime, the same test shows `GC_A1`/`GC_A2`
    overwritten, a spurious out-of-memory and a broken session afterwards.
- **Consequence:** a managed heap larger than **8,192 cells** still needs a
  worklist sized by memory profile (§9, item (c)), which is **not authorised
  or implemented**.

**[MEASURED] A local WASM artefact can be stale.** `demo/shop/glon.wasm` is a
*git-ignored local build output*, not a committed file. CI rebuilds it before
every publish. The local copy here (built 2026-10-07) predated the current
runtime and exhausted its heap after 6 operator terms in the Pratt parser,
where native and CI-built WASM handle 25. **Test WASM behaviour against a
build of the current sources.**

## 7. Vocabularies and experiments (status)

| Item | Status | Where |
|---|---|---|
| `s/` strings (`s/+ s/= s/length s/print`) | shipped library | `demo/shop/strings.glon`; laws §9a |
| `s/` string extension (`s/at s/slice s/span s/scan-set s/from-int`) | shipped **optional** library (API approved 2026-11-07); loaded after `strings.glon` only by sessions that need it | `demo/shop/strings-ext.glon`; laws §9a; tests `r0_s1_string_ext_tests.c` |
| `l/` LaTeX vocabulary v001–v002, `/latex/` page, v003 infix front end (JS) | **deployed** (milestone complete 2026-11-07: `3bfabe9`, `6cdae85`, `e5df1a0`); tested in CI on every publish | `experiments/glon-latex/` |
| `p/` Pratt parser v004, written in Glon, plus its own `s/at s/slice s/span s/from-int` (its `s/span` is the byte-set scanner) | **[FINDING] experiment, committed but not deployed; a subset of v003's grammar, not a replacement for it; frozen by checksum (`FROZEN.sha256`)** | `experiments/glon-pratt/GLON-PRATT-V004.md` |
| `it/` iterator vocabulary v001 and `lx/` lexer over it (after Chris Ross-Gill's iterator concept) | **[FINDING] experiment, not deployed, not yet used by a parser** | `experiments/glon-iter/GLON-ITER-V001.md` |
| `dom/walk` DOM-tree event iterator v001 and `it/close` (after Chris Ross-Gill's DOM iterator) | **[FINDING] experiment, not deployed, not used by an application** | `experiments/glon-dom/GLON-DOM-V001.md` |
| `lk/` link extractor over `dom/walk`, and `lb/` chain-to-block helper | **[FINDING] experiment, not deployed** | `experiments/glon-dom-links/README.md` |
| `hw/` host-backed DOM walker; browser host (`glon-live.wasm`) | **[FINDING] experiment, not deployed; one WASM failure unexplained** | `experiments/glon-dom-host/REPORT.md` |
| `glon-web`: a native host (libcurl, libxml2) running a Glon link-extraction program | **[FINDING] experimental milestone, not deployed; a separate executable (the `glon` CLI is unchanged)** | `experiments/glon-links-native/README.md` |
| `dz/` streaming DEFLATE decompressor (RFC 1951) in Glon, after Chris Ross-Gill's `deflate.reb` | **[FINDING] experiment, not deployed; found a collector defect, since repaired** | `experiments/glon-deflate/README.md` |
| Glon/Binary: an optional `bin/` binary-buffer library | **[PROPOSAL] investigated, not implemented** | `GLON-BINARY-FEASIBILITY.md` |
| `mem/` minimal addressable-memory vocabulary (Forth-style: alloc, release, byte, cell, move) over M3 USER objects | **[FINDING] prototype v002, not deployed and not adopted; native and WASM tested** | `experiments/glon-mem/README.md` |
| masm code density and composition (microbenchmarks, stack high-water marks) | **[FINDING] investigation** | `experiments/glon-masm/README.md` |

**[DECISION] The string extension API (approved by the user 2026-11-07).**
Five byte-level operations in a separate optional module,
`strings-ext.glon`. Indices are 0-based bytes; ranges are half-open as in
Python, but with no negative indices and no clamping:
- `s/slice s start n`: start and length;
- `s/span s start end`: start and exclusive end;
- `s/scan-set s i set`: the first index at or after `i` whose byte is not in
  `set`. Unlike extraction, it clamps `i` to [0, length], because scanning at
  or beyond exhaustion is a normal use case;
- `s/at s i` and `s/from-int n`.

The unchecked `s/raw-...` masm workers must be called only through the
validated public wrappers; the regression tests for invalid ranges
(`r0_s1_string_ext_tests.c` B5–B8, E6–E9) must be kept.

The extension stays optional: neither the 64K machine nor `strings.glon` is to
be changed to accommodate it.

v004 used the name `s/span` for the scanner. This API renames it
`s/scan-set` and gives `s/span` to range extraction. Frozen v004 keeps its own
copy under the old names, so the two files must not be loaded into one session.

The module is separate because `strings.glon` is loaded by every interactive
page. Folding the extension into `strings.glon` would need either Kaka to stop
loading `strings.glon` or a capacity change.

[MEASURED] (2026-11-07, 64K configuration)
- The module costs 10 global bindings and 1,212 loader-heap cells.
- Attack of the Mutant Kaka's browser session, which loads `strings.glon`, uses
  252 of 256 global bindings with 242 loader cells free. With the extension it
  fails to load.
- Other sessions with `strings.glon`, global bindings without → with the
  extension: Jupyter/CLI 40 → 50, primer 150 → 160, Patrol 120 → 130, LaTeX
  page 95 → 105.

**[FINDING] Pratt parser v004 (2026-11-06; re-verified 2026-11-07 against
the runtime of `96a0d13`).** A native Glon Pratt parser for a **subset** of the
v003 grammar: names, integers, decimals, parentheses, unary minus and
`+ - * / ^`. It is **not** a replacement for v003, which stays the deployed
translator: v004 lacks functions, relations, lists, implicit multiplication,
`[ ]` and symbols, so it parses none of Chris Ross-Gill's 17 figures. It is
exact against the v003 reference on its subset: 40/40 native fixtures and
1,500/1,500 WASM differential checks.

Names: v004 ships its own frozen `s-extra.glon`, in which `s/span s i set` is
the **byte-set scanner**. In the standard `strings-ext.glon` that operation is
`s/scan-set`, and `s/span s start end` extracts a half-open range. The two
files must not be loaded into one session. Its limits under the 64K configuration:
- 25-term operator chains;
- 15 levels of parentheses;
- 10 levels of nested products;
- a 160-byte input cap.

Two different resources bound it: the **return stack** for nesting, and the
**managed heap** (including fragmentation) for long chains. Three guards turn
both into catchable errors before a fail-stop.

**[FINDING] Iterator vocabulary v001 (2026-11-07, 64K configuration, native).**
An optional library, `iter.glon`, implements iterators in plain Glon:
- **Mechanism:** an iterator is a one-element block holding a closure that
  answers numbered messages. Its state lives in the constructor's parameters.
  It needs no ITERATOR! type, evaluator change or substrate change.
- **API:** `it/bytes frags` reads a block of strings as one byte stream, with
  `it/peek it/peek2 it/next it/pos it/skip it/take it/end it/end?`.
- **Lexer:** `lx/tokens` in `iter-lexer.glon` is itself an iterator. Its
  position-based tokens are identical to frozen v004's `p/token` on 1,200
  walks (400 inputs, each cut into fragments 3 ways).
- **Tests:** 77 + 28 native tests pass.

[MEASURED] costs:
- `iter.glon`: 19 bindings, 2,153 loader cells, 27 code cells;
- `iter-lexer.glon`: 15 bindings, 1,177 loader cells;
- managed heap kept alive: 144 cells per byte iterator, 288–320 per token
  iterator;
- byte `peek` and `next` allocate nothing; a token costs about 80 cells;
- the return stack per advance does not depend on input length; crossing
  fragments costs about log2(fragments) frames.

The bounded cross-fragment `it/take` uses balanced Glon recursion. A masm
scanner (`variants/iter-masm.glon`) was measured and not adopted:
- **Against:** it is equally bounded, but costs 586 code cells;
- **For:** it is 2.4× faster and allocates up to 14× less, but only on streams
  of hundreds of fragments.

Not yet run in WASM. Details are in `experiments/glon-iter/GLON-ITER-V001.md`.

**[FINDING] DOM-tree iterator v001 (2026-11-07, 64K configuration, native).**
The v001 iterator protocol generalises to hierarchical traversal with no
change to `iter.glon`:
- **Mechanism:** `dom.glon` walks a tree held as Glon data (text is a STRING!,
  an element is `[name attrs children]`). It produces `[kind node depth]`
  events, `open close empty text`, ending with `it/end`. The v001 words
  `it/peek it/next it/pos` work on it unchanged. One new word, `it/close`
  (message 6), skips a subtree.
- **State:** the closure's parameters hold the innermost level. Each open level
  is one 32-cell parent frame in managed data; no Glon activation is held
  between events.
- **Tests:** 87 native tests pass (67 + 8 + 7 + 5).

[MEASURED] costs:
- 6 bindings, 1,033 loader cells, 0 code cells;
- 176 managed cells per walker, plus 32 per open level;
- `next` allocates 32 cells (64 for open);
- the return stack per advance is **5 probe frames at depth 0 and at depth
  59**. A plain recursive walk uses about 2 frames per level and fails beyond
  about 42 levels.
- **Depth is bounded by the managed heap:** 150 levels walk; 160 exhaust it
  with the test fixtures loaded. At that limit the free cells are 32-cell holes,
  so an allocation larger than 32 cells (an 80-cell string) fails while ~600
  cells are free.

Known limitations:
- `it/close` on a v001 byte iterator raises a misleading `'type 's/scan-set`.
  v001 is deliberately not changed for this.
- A consumer that drains any iterator one recursive call per event exhausts the
  return stack after about 84 events, because Glon has no loop construct; the
  tests use balanced drivers.
- An explicit immutable-state alternative allocates about 2× per event but can
  be resumed more than once (fork); it was not adopted.

Details are in `experiments/glon-dom/GLON-DOM-V001.md`.

**[FINDING] Host-backed DOM traversal and native `glon-web` (2026-11-07, 64K
configuration).**

What was shown:
- **Real HTML from a native host.** `glon-web` retrieves real HTML with libcurl
  and parses it with libxml2's HTML parser. A Glon program performs the
  traversal and the hyperlink extraction: it decides which elements are links,
  joins their text across nested elements, and builds the results.
- **Exact results on real pages.** The links of iana.org (31), rebol.com (20) and
  Wikipedia "Rebol" (449) equal libxml2's own `[href, text content]` lists, byte
  for byte.
- **The same Glon code in the browser.** It runs in Chromium through
  `glon-live.wasm`, and matches a JavaScript reference on the test page and the
  100- and 1,000-node pages.
- **Glon never holds the document.** It holds:
  - a document handle;
  - the current batch (at most 120 bytes);
  - one view `[name attrs parent]` per open element.

  The host keeps the document and the cursor. `lk/event` (glon-dom-links) is
  reused unchanged.

**[DECISION] The host boundary is asynchronous; no new primitive.**
- Frozen S1 has no host operation that reads. A synchronous Glon → host call
  returning a value would need a new frozen-S1 primitive, so none was added.
- Host-backed traversal uses the existing `GLON_LIVE` asynchronous request/reply
  mechanism. Glon ends a dispatch with a request fragment
  (`dom-next "handle max close-depth attrs bytes"`). The host replies with
  `glon_event_bytes`; the dispatcher reclaims the loader heap its wrapper used.
- Within a batch, `it/peek`, `it/next`, `it/pos` and `it/close` keep their
  meaning. When the batch is used up, the walker answers a third sentinel,
  `hw/wait`, and the consumer resumes after the reply.
- Writing host replies into Glon's memory from inside `host_print` was rejected
  as an undocumented side channel.

**[DECISION] Glon owns the handle's lifetime.** In `glon-web`, a handle is valid
until Glon sends `dom-release`. The host then frees the document and changes the
slot's generation, so a stale or forged handle is refused, never dereferenced.
The browser host still releases at the end of a walk.

[MEASURED] (native, `-O1`):

| Measurement | gen-100 | gen-1,000 | gen-10,000 |
|---|---|---|---|
| Nodes | 144 | 1,048 | 10,048 |
| Glon peak above baseline, printing links as found | +1,728 | +1,344 | +1,424 |
| Return stack | 1,413 cells | 1,526 cells | 1,526 cells |

- **Constant Glon heap.** Glon's heap usage for the 10,048-node document is
  approximately the same as for the smaller pages. The return stack stays at
  1,413–1,526 cells, and loader growth is 0. The baseline before any page is
  2,992 of 7,232 cells.
- **Session cost:** 149 of 256 bindings; loader 11,119 used, 3,681 free; code
  ends at 14,371.
- **Host memory is outside Glon:** libxml2 holds the document (1.4 MB for 10,048
  nodes, 1.9 MB for the Wikipedia page).
- **Printing links as they are found avoids the result-retention limit.**
  Keeping links costs about 120 cells each during the walk (about 100 after), so
  about 50 fit. The Wikipedia page's 449 links print within +1,792 cells.
- **Copying the whole document into Glon** as `[name attrs children]` blocks costs
  about 70 managed and 37 loader cells per node. It fails at about 100 nodes, and
  a 1,250-child element exceeds a block's 512 values.
- **Performance** is approximately 1.1 ms per event (23 s for 10,048 nodes).
  Glon is the bottleneck, at about one collection per batch.
- **Smaller live baseline.** Loading `emit.glon` (four words copied from
  `common.glon`) instead of `common.glon` cuts the live baseline from 5,344 to
  2,368 cells.

**Outstanding limitations:**
- **The WASM sequential-session failure is unexplained.** In the browser, the
  10,000-node page exhausts the managed heap when it follows another page in the
  same session. It passes in a fresh session, and natively in repeated runs,
  with no leak.
- **Deep nesting and non-moving heap fragmentation remain limits.**
  - Each open element costs 64 cells in Glon.
  - A batch string needs one contiguous block: 240-byte batches fail beyond
    about 30 levels, and 120 bytes reaches 40–50.
- **The existing `glon` CLI is unchanged.** It has no host extension point and
  treats every argument as a file. `glon-web` is a separate executable, so
  `glon links.glon URL` would need an approved CLI change.
- **No scripts run.** libxml2 is not an HTML5 browser, and scripts do not run in
  either host, so links created by JavaScript are not seen.
- **Text tidying is shallow.** The readable output's whitespace tidying recurses
  once per word, so displayed text is cut at 80 bytes (`--raw` is exact).
- **Two earlier findings still apply:** Glon has no growable block (the link
  experiment adds a masm chain-to-block worker), and the extractor's state is
  global, so it is not re-entrant.

**[FINDING] Streaming DEFLATE decompressor (2026-11-09, 64K configuration,
native, `experiments/glon-deflate/`).**

What was shown:
- **Plain Glon decoder plus one experimental masm scratch helper.** F2 added
  `f2buf.glon`, a small fixed-capacity scratch helper for dynamic-header code
  lengths (commit `22c9c95`). The DEFLATE algorithm remains in
  `inflate.glon`; there is no new native, and no change to S1, the runtime or
  the ABI. Earlier F1 versions were pure Glon and had the fragmentation failure
  described below.
- **A resumable iterator.** `dz/feed`, `dz/read`, `dz/state` and `dz/finish`.
  Input arrives through the existing GLON_LIVE byte event, in any split down
  to 1 byte. Each unit runs under `judge`, and the bit reader rolls back to a
  checkpoint when input runs out mid-unit.
- **Conformance.** Of 480 differential runs against C zlib (164 fixtures, 7
  chunk/read schedules), **480 pass** after F2's bounded code-length buffer;
  the earlier F1 run was 479/480. Every malformed (222) and truncated (24) case
  matches zlib's class and its bytes before the error. F2 produced no wrong
  byte and no host allocation fail-stop.

[MEASURED] limits and costs:
- **No 32 KB window fits.** At one cell per byte, the managed heap cannot hold
  RFC 1951's window. `dz/new w` keeps w bytes, 768 in the host (covering zlib
  `windowBits` ≤ 10), and a longer distance raises `'window`.
- **Input and read sizes.** Input chunks are ≤ 128 bytes per feed; a read
  returns ≤ 256 bytes.
- **Memory.** Peak live is about 4,500–5,000 of 7,232 cells. The session's 64
  closures alone take 2,048 cells (32 per `func`).
- **Fragmentation (F1, corrected by F2).** The old dynamic-header path grew a
  code-length string to about 300 contiguous cells; one run in 480 fail-stopped
  with 2,944 cells free in 19 holes. F2 replaces that growth with a bounded
  per-header buffer and the full corpus now passes. The general non-moving-heap
  fragmentation limit remains; there is no GC or heap change.
- **Speed.** About 2.4 KB/s for text against about 840 MB/s for C zlib (about
  340,000× slower). One suspend/resume round trip costs about 2.8 ms. A
  dynamic header costs 0.5–0.9 s.
- **Accumulators in recursion are retained.** Glon has no tail calls, so an
  accumulator passed down a recursion is kept alive in every pending frame.
  Build by balanced halves, or update one variable in place.

**[FINDING] Collector defect (now repaired): the return-stack closure scan
accepted interior pointers into STRING!s** (found by the DEFLATE experiment,
2026-11-09).
- **The test.** `emit_mark_closure_inline` treats a 16-aligned heap value p
  as a closure if the cell at p − 15 has the closure kind.
- **The hole.** Inside a STRING! (one byte per cell), a byte of 8–11 passes
  that test. A stale integer n in an unbound stack-context slot is the
  aligned cell 16n.
- **The effect.** `mark_push` then writes the mark bit into a byte of a live
  immutable string. Its "fields" may also fail-stop the mark phase
  (out-of-range T_CONTEXT/T_USER/T_STRING/T_BLOCK).
- **Reproduction.** `experiments/glon-deflate/tests/gc-interior-repro.glon`, in
  plain Glon, prints `corrupted at 0 ...` and `11`.
- **Scope.** This is the only conservative identification in the collector.
  The other roots are exact: the global context, `RV_CTX`/`RV_CHILD`, the
  frame chain (`mark_frame`), stack contexts traced up to their bound count,
  and the data stack under the GC-safepoint invariant (tagged values only).
  Real closure payloads are always p − 16 = header, so the check rejects no
  genuine pointer. Stale integers that equal a real closure's payload can
  still retain that closure (conservative retention), which is harmless.

**[DECISION] Repaired (2026-11-09, approved as a correctness repair: "if the
fix is sound, implement it").**
- **The fix.** `emit_mark_closure_inline` accepts p only if a walk of object
  sizes from `GC_HEAP_BASE` up to `REG_HP` lands exactly on p − 16.
  - **Why the walk is exact:** every cell below the frontier belongs to one
    allocated or free block (alloc splits write remainder headers; sweep
    writes coalesced headers), and the mark phase changes only flags.
  - **What it changes:** no S1 file, no memory-map change, no language
    semantics.
- **Regression test:** `r0_s1_gc_interior_tests.c`, in the `s1` suite.
  - **Unchanged runtime:** 4 of 8 checks fail (byte 9 silently becomes 11,
    then a fail-stop).
  - **Fixed runtime:** 8 of 8 pass, including closures referenced only from
    the stack surviving collections (no premature collection).
- **All suites unchanged.** `make test` (985 checks), `glon-live-native-test`,
  `patrol-test`, the seven `kaka-*` tests and `glon-smoke` pass identically on
  both runtimes. Only code addresses in the dumps of deliberate fail-stop
  tests move.
- **[MEASURED] cost:**
  - **code:** +216 emitted cells (12,454 → 12,670), so data-stack headroom
    falls to ~3,458;
  - **collection time:** about +40–60% in a microbenchmark with 183 live
    objects and 10 closure frames (0.9–1.4 ms → 1.3–2.2 ms per collection);
  - **DEFLATE end to end:** 5–30% slower.
- **[PROPOSAL] A cheaper exact check.** An object-start bitmap (452 bits for
  the 64K heap, kept by alloc and sweep), or one sorted pass over all
  candidates per collection. Neither is authorised.

**[FINDING] Minimal memory vocabulary `mem/` (2026-11-09, 64K configuration,
`experiments/glon-mem/`).**
- **The vocabulary.** An optional library: `mem/alloc release released? size
  byte set-byte cell set-cell move`, plus two STRING! bridges.
  - A region is an M3 USER object with `count` 0, so the collector never
    traces its payload.
  - Bytes are packed 3 per cell, identical in 64-bit native and 32-bit WASM.
  - A cell is 4 bytes, little-endian, at any offset, with values limited to
    the portable range [−2^27, 2^27).
- **No change below the library.** No change to S1, the ABI or the runtime.
- **The collector repair (`e988c19`) is a prerequisite.** Packed contents can
  carry closure-kind bits, and the pre-repair runtime fail-stops on the tests.
- **Gap and limit.** What was missing was a *checked, owned, mutable* object
  at the language level (S1 `@ !` already address every cell). The 7,232-cell
  heap is a separate storage limit.
- **Tests:** 66/66 native; 64/64 in `glon.wasm` under node, with 2 cases not
  expressible in 32-bit integers reported as skipped.
- **The M3 datatype vocabulary** (`make`, `type?`) is not loaded in ordinary
  sessions. The library therefore identifies regions by descriptor identity.

[MEASURED] (native, `-O1`):
- **Library cost:** 28 bindings, 1,931 loader cells, 1,098 code cells (code
  then ends at 15,291 of 16,384), 608 managed cells.
- **Density:** a region holds about 3 bytes per cell (1,024 cells for 3,000
  bytes against a STRING!'s 3,024).
- **Speed:**
  - `move` costs 0.5–0.6 µs per byte;
  - checked byte access costs 94–118 µs, against 32 µs for `s/at`; the
    unchecked worker takes 3 µs, so the Glon checks dominate;
  - the string bridges, Glon recursions, cost 110–264 µs per byte.
- **A 32 KiB window does not fit:** one region needs 10,944 cells, more than
  the whole managed heap.

**[FINDING] Memory-library cost investigation, GLON-MEM v002 (2026-11-09,
64K configuration, native and WASM).**
- **Same contract, rebuilt.** The same API, contract and tests, rebuilt
  around three self-validating masm words that answer `none` on any failure.
  The public words raise the precise SIN! only on the failure path.
- **v001 safety defect fixed.** v001's unchecked workers were global words,
  so any program could write outside a region. v002 has no unchecked
  reachable word.

[MEASURED] (v001 → v002, one harness, `-O1`, median of 3):
- **Checked access:** byte read/write 101/129 → 31/26 µs; cell 159/308 →
  34/25 µs.
- **String bridges:** `to-string` 287 → 1.3 µs/byte, allocating 25,824 → 288
  cells per 256 bytes; `from-string` 118 → 0.31 µs/byte.
- **Library footprint:** bindings 28 → 17, managed cells 608 → 448.
- **Worse:**
  - code 1,098 → 1,577 cells, so data-stack room with prelude, strings and
    strings-ext falls 1,093 → 614;
  - large moves 0.58 → 2.1 µs/byte, through temporary strings.
- **Where checked access goes:** a Glon function call costs 4–8 µs, a
  balanced-loop iteration ~42 µs, a validated masm access 6.6 µs (2.3
  unchecked).

[MEASURED] **Constraints on masm libraries:**
- **Block size:** a masm block holds at most 510 tokens (`MASM_TOK_CAP`), and
  masm cannot `CALL` another masm word.
- **Control-flow cost:** S1 derives `BRANCH` (5 cells), `>R`/`R>` (14), `EXIT`
  (17) and `CALL` (21). So subroutines and multiple return points dominate
  code size, and code size is data-stack room.

**[PROPOSAL] (not adopted):** `mem/` is not yet ready for Glon/Core. Code
space or move speed must first be resolved: either a code/data-stack boundary
moved by an approved profile, or a validated masm move (≈400–450 more code
cells, estimated).

**[FINDING] masm code density and composition (2026-11-09, 64K
configuration, native and WASM, `experiments/glon-masm/`).**

[MEASURED] **Costs:**
- **Cell costs.** S1 has no call, return or jump. The frozen assembler derives
  `BRANCH` (5 cells), `>R`/`R>` (14), `EXIT` (17) and `CALL` (21) over the
  memory-mapped IP and RP. A masm word costs at least 19 cells (`ARITY n
  EXIT`).
- **Executed instructions:**

  | Operation | S1 instructions |
  |---|---|
  | a call/return pair | 24 |
  | a call of a masm word from Glon | ~227 |
  | a Glon function wrapper around it | ~1,400 more |
  | passing a get-word argument | ~408 |

- **Break-even.** A local subroutine saves space only when its body exceeds
  (21k + 17)/(k − 1) cells for k call sites: 34 cells at 4 sites, never under
  21.

[MEASURED] **Code space and stacks:**
- **The budget.** The runtime's code ends at 12,926, and every masm library
  shares the 3,458 cells up to the data-stack top (16,384). The assembler's
  cursor is a `static` of frozen `s1.c`, so code cannot be placed elsewhere.
- **Stack use.** The data stack never exceeded 87 cells in any workload
  measured. The return stack reached 7,783 of 8,192 cells at 80 nested calls.
- **Coexistence.** `mem/` v002 (1,577 cells) plus another ~1,200-cell masm
  library does not fit.

[FINDING] **Composition:**
- **What can be shared.** A masm word can call another, separately assembled
  word passed to it as a value: check the RAW record's arity, call its entry
  through a 3-cell trampoline, and drop the result count. It costs ~34
  instructions and 25 cells per site. That is safe only for callees that
  validate their own (tagged) arguments.
- **What cannot.** Internal raw-pointer helpers cannot be shared safely. masm
  cannot name a code address (`LIT label` is refused), and the loader links no
  names across blocks. These are assembler limits (`r0_s1_runtime.c`), as are
  the 510-token, 64-label and 128-reference block caps, not S1.

[FINDING] **Two safety gaps**, since repaired (see below):
1. The masm assembler emitted past `DS_INIT` without error: `mem/` + the
   variants reached 16,932, into the return stack.
2. The stack sentry checked SP against the runtime's own `code_end`, not the
   current end of library code, so a data stack growing over masm library
   code was not detected.

**[DECISION] Code/stack boundary repaired (2026-11-09, approved as a narrowly
scoped repair of these two defects).**
- **Assembler bound.**
  - **The limit.** Code-space limit `R0S1_CODE_LIMIT` = `R0S1_DS_INIT` −
    `R0S1_DS_RESERVE` (256) = 16,128 (`r0_s1.h`). The 256-cell reserve is
    about 3× the deepest data-stack use measured (87). No region moves.
  - **The check.** The parser computes a masm block's exact emitted size
    (`raw_size`, which mirrors the frozen expansions) and refuses, **before
    emitting anything**, a block that would end above the limit. The parse
    fails as `too_large`, with a message on stderr. No new error kind, so no
    ABI change.
  - **Defence.** After assembly, the emitted size must equal the computed
    size, or the runtime aborts as an internal error. The callable's
    loader-heap record is now allocated before assembly, so a full loader
    heap also fails without emitting code.
- **Sentry.** After each run, the final SP **and the deepest SP the run
  recorded** (`RV_SPMIN`, updated at every closure invocation) are compared
  with the current end of emitted code (`asm_here()`), not the runtime's
  `code_end`. There is no per-instruction cost.
- **Regression test:** `r0_s1_masm_bound_tests.c`, in the `s1` suite.
  - **Coverage:** exact fill to the limit, refusals, return stack and code
    untouched, cursor and bindings consistent, earlier words still running,
    detected data-stack growth into code, and the original `mem/` + variants
    sequence.
  - **Result:** 0 failures, against 14 on the runtime before the repair.
- **Native and WASM behave identically** (the same refusal: 126 cells needed,
  79 free).
- [MEASURED] **Cost:** no measurable change (library loading 2.6–2.7 ms per
  session before and after; short runs within build-layout noise).
- **Remaining limitations:**
  - Code emitted by *earlier* masm blocks of a source that is then refused
    stays in place, unreachable and without bindings, because the frozen
    assembler cursor cannot move back.
  - The sentry detects data-stack growth after the run, as before. Growth is
    sampled at closure invocations, so a masm word that pushes deep between
    invocations is seen only through the final SP.
  - The per-block label and reference arrays (64 and 128) are still not
    bounds-checked (out of scope).

**[FINDING] Machine-integrity audit (2026-11-09,
`MACHINE-INTEGRITY-AUDIT.md`; tests only, no runtime change).** New target
`make machine-integrity` (≈ 3 s), plus `make machine-integrity-wasm`. Known
defects are strict XFAILs: an XPASS fails the target until the check is
promoted.

The audit sharpens the limitations listed above:

- **Data-stack excursions also come from plain Glon, not only masm (K1, K2).**
  - **Mechanism.** Each pending native-operator argument holds one data-stack
    cell, and no closure is entered, so `RV_SPMIN` never sees the depth. One
    512-value block reaches 260 cells, which is already past the 256 reserve.
    Nesting through `either` blocks has no depth bound.
  - **Measured.** `+ 1` nested 3,600 deep (36 blocks × 100) overwrote the
    runtime's own code at 12,926 and was reported `OK`. With code full of
    masm libraries, 400 deep overwrote library code.
  - **Consequence.** The 256-cell reserve is a measured allowance for
    observed workloads, not an enforced bound.
- **The label/reference arrays overflow host memory (K5).** With 65 labels or
  129 references in one block, AddressSanitizer reports a
  `global-buffer-overflow` write into `raw_nlabels`/`raw_nrefs`. This is host
  C undefined behaviour reachable from any masm source; ordinary tests never
  execute it.
- **The refused-source code leak (K3) exhausts masm for the session.** Each
  refusal leaves 21 or more cells; 153 refusals exhaust a fresh code space.
  Bindings, the loader heap, the limit and plain Glon are unaffected.
- **masm in an unwrapped source fail-stops (K4).** The keyword is recognised
  only by `parse_block`, not by the unwrapped `parse_program` path that
  `./glon` uses. First recorded in `experiments/glon-latex`.
- [MEASURED] **Integrity that holds:**
  - **Determinism.** Identical sessions give identical 64K memory.
  - **Residue.** `r0_s1_init` is not a memory clear (dead cells keep residue),
    but sessions on poisoned or reused memory behave and end identically.
  - **Code.** Runtime code is never written by any failure kind.
  - **Recovery.** Nine failure kinds, each repeated 10 times, return code,
    globals and the live heap to the same state, and the loader heap grows by
    the same amount every round.
  - **GC.** Binary strings holding every byte value at every granule
    alignment survive 272 collections with interior stale integers, natively
    and in WASM, identically. The pre-repair collector fail-stops on the same
    test.
- **Repair priorities (not authorised at the time):**
  1. K5 bounds;
  2. data-stack depth (K2/K1), by a parse-time nesting bound and/or a
     code-end canary;
  3. size all masm blocks before emitting any (K3);
  4. K4.

**[DECISION] Machine-integrity repairs (2026-11-10, approved: "repair the
five documented machine-integrity defects in priority order").** Four
repairs of the original five, plus K6 and K7, each its own commit, with
regression tests. Frozen S1, the memory map and the host ABI are unchanged.
- **K5 (`4580c68`).** The parser counts a block's labels and references and
  refuses more than 64 or 128 as `too_large`, before emitting.
  `assemble_raw` also checks each index.
- **K2 (`9ec4872`). The data-stack guard.**
  - **Where.** `SUBEXPR`, which every evaluation step enters.
  - **Main world.** It fail-stops if SP < `RV_DSLIM` (end of emitted code +
    `R0S1_DS_GUARD` 64; set at initialisation, after each masm assembly,
    and at each run start).
  - **M1 task.** It fail-stops unless base + 64 <= SP <= base +
    `M1_DS_OFF`; any other SP is an underflow.
  - **masm results.** `r_invoke_raw` checks that a masm word's result set
    lies inside the stack it returned on.
  - **New halt reasons:** `R0S1_HALT_DS_EXHAUSTED` 3 and
    `R0S1_HALT_DS_UNDERFLOW` 4 (session outcome HALT / machine).
  - **New runtime cells:** `RV_DSLIM`, `RV_DSBASE`, in the existing RV area.
  - [MEASURED] **Basis for 64:** runtime routines and shipped masm
    libraries grow the data stack by at most 16 cells between two
    evaluation steps, over the `./s1` suite, glon-mem, glon-masm and
    `binary-strings.glon` (instrumented scratch S1).
  - [MEASURED] **Cost:** +3.1% S1 instructions on `fib 20`, +0.9–3.0%
    elsewhere.
  - **Also fixed:** M1 task stacks overflowed into the loader heap's top
    unreported.
  - **`examples/raw-memory.r0`** declared `ARITY 1` on `( v -- )` words, an
    underflow; it now says `ARITY 0`, with the same results.
- **K3 (`ef5f2a2`). Deferred emission.** A source's masm blocks are recorded
  by source position, size and predicted entry, and assembled only after the
  whole source has parsed. A failed parse emits no code. Blocks are kept by
  position because the WASM `malloc` never frees.
- **K4 (`e0b6692`).** `parse_masm`, shared by blocks and the unwrapped
  top-level path. masm test 13's fingerprint for the unwrapped
  `demo/shop/common.glon` had recorded the defect (147 cells). It now equals
  its wrapped bundle `bootstrap.glon` (802 cells).
- **K6 (`360e0a1`). Invalid masm refused at parse.** `raw_validate` rejects
  undefined or duplicate labels, unresolved operands, unknown mnemonics, an
  instruction without its operand, and HOST ids outside S1's closed set,
  before anything is emitted. Section V1–V16 and the `masm-invalid` parity
  file hold the repair.
- **K7 (`a9f3f8b`). Blocks that could enter or run past their end.** The same
  validator refuses an empty block, labels only, a final instruction that is
  not EXIT/BRANCH/`LIT REG_IP !`, and a label after the last instruction. A
  final CALL is refused because it returns to the end of the block. Section
  V17–V21 and the `masm-empty` parity file hold the repair.
- **K1 is not repaired.** Preventing a masm word from pushing into code
  between evaluation steps needs a bound inside S1, which executes pushes
  unchecked: see the [PROPOSAL] in §9. It is now the only strict expected
  failure.
- **Tests.** `make machine-integrity` (≈ 3 s: 201 checks; expected failure
  K1) and `make machine-integrity-wasm` (10 Glon-level files, native and
  WASM, against `integrity/expected/`).
  `MACHINE-INTEGRITY-AUDIT.md`, "Repairs (2026-11-10)".

[FINDING] **Found during the repairs (not repaired):**
- **Unwrapped sources.** A top-level `func` in an unwrapped source gets no
  func site of its own, unlike in a wrapped source (a semantics question).
- **`glon_load`.** It reports a halted run's garbage top-of-stack as success
  or failure (a host-ABI question).

[MEASURED] **Execution architecture (2026-11-10,
`GLON-EXECUTION-ARCHITECTURE.md`).** Instrumented S1 instructions and
emitter attribution, six workloads, native `-O1`; tools in
`experiments/glon-execution-architecture/`.
- **The evaluator dominates.** A naive Glon `fib 18` costs 3,697 instructions
  per activation; the equivalent Forth-style masm word on the same S1 costs
  40.0, a 92× gap.
- **The primitive set is a bounded constant factor.** CALL/EXIT/BRANCH/RS
  macros are 4,886 of the 12,861 runtime cells (38.0%) and 23.3–36.2% of
  executed instructions. Replacing every macro site with a 1–2-cell primitive
  would leave about 8,538 runtime cells; the overall instruction saving is
  below the macro share, so at most about 1.3–1.6×, not 2×.
- **GC is the other large component.** The collector is 27.5% of runtime
  code; GC is 25.8–93.0% of execution in the GC-bearing workloads. The
  conservative return-stack scan is 16.9–43.7%.
- **State in memory.** Runtime-state `LIT addr @`/`!` traffic is 23.2–41.7%
  of executed instructions across the workloads.
- **Corrections.** The draft's code-size categories overlapped; the report
  now partitions the 12,861 cells and reports the macro cells as a subset.
  Isolated `s/at`/`mem/byte`/raw-fetch figures from the draft are not used;
  they were not reproducible with the committed workload method.
- **Candidates, not decisions:** see
  `GLON-EXECUTION-ARCHITECTURE-PROPOSALS.md`. No implementation follows from
  this finding.

**[PROPOSAL]s (not authorised):**
- **(a)** a compact call through a per-block stub, about 14 cells instead of
  38 [E];
- **(b)** load-time cross-block linking of names;
- **(c)** the two bound checks above (since implemented, see the [DECISION]
  above);
- **(d)** larger or streamed assembler buffers.

All are assembler or runtime changes, not S1 changes. A larger memory profile
does not add code space unless it also moves `DS_INIT` (frozen).

### Optional I/O and MASM experiments (locally committed, not production)

**[FINDING]** A separate experimental track demonstrates optional asynchronous
file I/O and MASM vocabulary acceleration without changing frozen S1, the HOST
table, parser, evaluator, GC or M1 scheduler. Git remains authoritative; none of
these commits is merged, pushed, tagged or accepted for production.

| Track | Commit | Outcome |
|---|---|---|
| IO-1 | `7adf057` | Optional async file module, framed v1 protocol, POSIX worker. |
| IO-2 | `97b8d36` | Stabilisation: caps, status/protocol validation, C tests, sanitizers. |
| IO-3 | `72ff1ff` | Bounded-memory streaming replacement, 400-byte chunks, 4 MiB verified. |
| HOST investigation | `43600bb` | Keep the closed HOST table; external complexity is async completion, not the table. |
| MASM-1 | `fac9b57` | MASM `s/find` (renamed `s/index-of` in GLON-VIEW-CORE-V2); 221/221 differential; ~220–235× on a 400-byte no-match. |
| IO-4 | `24c10b2` | Callback/state ~77%, worker wait ~17%; textual build/parse <1%; loader-lifetime audit. |
| MASM-2 | `4a054ec` | MASM fused `io/u32`; fixed-size managed STRING!; 1 MiB no-match 78.98 s → 34.76 s. |
| MASM-3 | *(this experiment)* | `s/slice2` variable-length worker; matched/boundary streaming −8–10%; no-match neutral. |

**MASM-3 measurements (2026-11-19, 64K profile, WSL2, load-sensitive).**
- A 1 MiB MASM-2 no-match profile attributes ~72% of callback S1 opcodes to the
  GC region and ~4% to `alloc`; worker wait is ~5.85 s. The dominant remaining
  cost is collection, not a string primitive.
- GC cost depends on live roots: loading ten unused helper closures raised the
  same 64 KiB callback from 1.13 s to 1.34 s (+18%) and GC opcodes from
  191.5 M to 241.8 M (+26%) with identical allocations. New vocabulary has a
  per-collection live-root cost; ship deployment-minimal libraries.
- `s/slice2 a b start n` slices the virtual concatenation without materialising
  it. It is 2.9–3.2× faster than the ordinary reference standalone. With a
  zero-carry direct-write composition, 1 MiB match/boundary improve by 8–10% and
  4 MiB by 7–9%; 1 MiB no-match is neutral because the GC saving and the added
  copy/setup cost cancel.
- Variable-length construction is feasible with only the seven S1 instructions
  and the documented `alloc`/`GC_KIND_STRING` path. The worker roots sources on
  the data stack across the single allocation, makes no allocation after it, and
  uses an untraced 16-cell tail of the result allocation as local workspace.
  Measured limit in the test harness: 2,048 bytes succeeds, 2,500 fail-stops on
  heap exhaustion; the tail costs 16 cells of maximum size.
- Cooperative M1 `spawn`/`yield` use is tested with results surviving yields and
  allocation pressure. The worker does not yield; arbitrary preemption and
  reentrancy are not supported or claimed.
- Request-path allocation (~224 cells/request) and the 1 ms worker polling
  remain. Polling is IO-5; request-path allocation is a follow-up experiment.

Details: `docs/design/GLON-MASM-VOCABULARY-ACCELERATION-3.md`,
`experiments/masm3/`, and the earlier IO/MASM reports cited there.

### Cookbook 0004 original-path replacement (completed local integration)

**[FINDING]** The optional file service now supports safe replacement of an
original path without adding a frozen S1 primitive or host-side replacement
logic. Protocol v2 adds general `temp-open`, `commit` and `discard` operations;
the existing open/read/write/close operations and wire magic are unchanged.

- A unique temporary is created with `O_CREAT|O_EXCL|O_NOFOLLOW` in the source
  directory, mode 0600; source permission bits are applied only at commit.
- Commit requires the target in the same real directory, rejects symlink
  targets, checks device/inode/size/mtime/mode against the source captured at
  temp-open (`stale`), closes and renames. Any failure removes the temp and
  leaves the original path untouched.
- `rename` gives atomic process-level replacement, not power-loss durability:
  no file or directory fsync is performed. Ownership/ACL/xattr/timestamps are
  not preserved; hard links other than the replaced path keep old content;
  symlink final components are rejected.
- Reusable Glon vocabulary: `s/replace-first`, `stream/replace-first-to`,
  `file/replace-first`. The application-level Cookbook source is five lines.
- Integration uses MASM-1 search and MASM-2 u32; MASM-3 is not integrated
  (modest/neutral benefit for this completion). Profilers and benchmark-only C
  are not runtime dependencies.
- Measured 1 KiB–4 MiB in-place files: roughly 2.5–4.0k post-collection live
  cells, ~2.1–2.5 MiB peak RSS, GC collections scaling with size (1,311/MiB;
  5,243/4 MiB). No further optimisation was undertaken.
- Tests: host protocol tests, 36 in-place acceptance cases with Python-generated
  expected bytes, failure/capability/symlink/hard-link/stale-source/temp-cleanup
  cases, existing 30 whole-file and streaming acceptance, MASM-1/2/3 baselines,
  IO-4 loader lifetime, 948-check non-simulation runner, frozen S1. WASM not
  run (`emcc` unavailable). Full `./s1` still not claimed.

Details: `docs/design/GLON-COOKBOOK-FILE-REPLACEMENT.md`,
`modules/file-replace.glon`, `modules/file-atomic.glon` and the host module
sources.

### HTTPS server G1 (2026-11-20) — [IMPLEMENTED, LOCAL]

**[DECISION] Optional HTTP module, not a substrate change.** CivetWeb 1.16
(MIT, vendored unmodified in `third_party/civetweb/`) owns listening sockets,
TLS, HTTP parsing, request-size limits and connection cleanup. OpenSSL 3 is the
TLS implementation. No HTTP parser, TLS code or S1 primitive was written, and
the frozen HOST table is unchanged. Mongoose was rejected for its
GPLv2/commercial dual licence; libmicrohttpd for its LGPL relinking obligations
without a size advantage.

**[DECISION] Reuse the optional-module and session request/reply model.** Like
`MODULES=file`, the HTTP bridge runs transient source turns in the existing
persistent session and restores the loader-heap high-water mark after each
turn. The application handler is a persistent Glon closure; per-request blocks
are transient and rooted in the `http/` globals only for the duration of a
dispatch. The request id is an integer, never a native pointer; both the Glon
`http/respond` check and the C bridge reject an id other than the active one.

**[DECISION] One worker, no concurrent evaluator entry.** CivetWeb is
configured with `num_threads=1`. The main thread loads the application and then
only polls shutdown/counter state; the single worker owns the Glon session.
Network connection overlap is not Glon task concurrency. Response completion is
synchronous: dispatch, `http/take-response`, transport write. There is no
asynchronous continuation. A handler `SIN!` is caught by `judge` in
`http/dispatch` and becomes a 500; a machine fail-stop is not judgeable and
stops the listener rather than continuing with a possibly inconsistent runtime.

**[MEASURED]** Configuration: Linux/WSL2 x86_64, GCC 11.4, default
`-O0 -g` Glon flags, CivetWeb `-O2`, OpenSSL 3.0.2 dynamic, self-signed cert,
loopback. Executable sizes (unstripped / stripped): minimal 185,208 / 104,768 B;
`MODULES=file` 250,864 / 137,568 B; `MODULES=http` 372,976 / 260,416 B;
`MODULES=file,http` 436,944 / 293,216 B. HTTP adds 152 KiB stripped beyond the
minimal CLI. Peak RSS: minimal 1,796 KiB; HTTP server 7,668 KiB over 300
bounded requests; file+http acceptance 7,904 KiB. Managed heap after 300
requests: 512 live cells / 16 live objects / 6,720 free cells / 10 collections;
the 7,232-cell heap was not enlarged. Acceptance covered exact body/status/type,
30 sequential and 300 bounded requests, 8-way overlapping clients, client
disconnect, oversized request rejection, stale-handle rejection, handler SIN!,
missing-certificate startup failure, SIGTERM and `http/stop` shutdown, source
edit without recompilation, minimal build, `MODULES=file,http`, and frozen S1.
Full results: `docs/design/GLON-HTTPS-SERVER-G1.md`.

**[LIMITATION]** G1 exposes method, decoded path and id only; no headers,
query helper or request body. Responses are capped at 64 KiB; requests default
to 8 KiB and keep-alive is off. A slow client can delay later clients because
there is one worker. `MODULES=file,http` builds, but the asynchronous file
request queue is not drained from inside an HTTP handler in G1. DigitalOcean
deployment still needs a real certificate/renewal, explicit binding and
firewall rules, a non-root service unit and OpenSSL/CivetWeb maintenance.

### HTTPS server G2 (2026-11-20) — [IMPLEMENTED, LOCAL]

**[DECISION] Request inspection is host-parsed data, routing is Glon.** The
CivetWeb-derived method, decoded local path and raw query string are passed to
the persistent session as `[ http/dispatch id method path query ]`. The opaque
request block is `[id method path query]`. Ordinary Glon accessors
`http/method`, `http/path` and `http/query` validate the active id and raise the
existing `SIN! 'http 'stale-request` / `'no-request` on misuse. Routing uses
`either` and `str-eq`; `=` is identity for strings and is not used for paths.
No HTTP parsing, routing DSL or host route table was added.

**[DECISION] Response headers with a fixed contract.** `http/respond-with
request status content-type headers body` accepts `NONE` or an alternating
block of STRING! name/value pairs (maximum 8 pairs, 64-byte names, 256-byte
values). The host writes them but owns `Content-Type`, `Content-Length`,
`Connection` and `Cache-Control`, and filters those names. The existing
`http/respond` short form is unchanged for callers and passes `none` headers.
The response block is now `[id status content-type headers body]`.

**[DECISION] Reuse `strings-ext` for integer formatting.** The HTTP build loads
the shipped `strings-ext.glon` (staged for every build) so the G2 status JSON can
use `s/from-int`. The minimal CLI still does not load it. The JSON body is a
single application function, not a general JSON vocabulary.

**[MEASURED]** Configuration as G1 (Linux/WSL2 x86_64, GCC 11.4, OpenSSL 3.0.2
dynamic, self-signed loopback). Executable sizes (unstripped / stripped):
minimal 185,208 / 104,768 B; file 250,864 / 137,568 B; http 374,352 / 260,416 B;
file+http 438,304 / 293,216 B. G2 adds ~1.4 KiB unstripped over G1; stripped
sizes are page-aligned to the same values. G2 server peak RSS over 300 bounded
requests: 7,804 KiB. Post-collection managed heap after 352 requests: 1,584
live cells / 36 objects / 5,648 free under `MODULES=http`; 2,464 live cells /
63 objects / 4,768 free under `file,http`. The 7,232-cell heap was not enlarged.
Acceptance: `/`, `/about`, `/status`, 404, 405 + `Allow: GET`, valid JSON and
persistent counter, query-string routing, 40 overlapping requests, 300 bounded
repeated requests, stale accessor/handle rejection, source edit without
recompilation, retained G1 suite, minimal build, `file,http`, and frozen S1.
Full results: `docs/design/GLON-HTTPS-SERVER-G2.md`.

**[LIMITATION]** One worker still serializes Glon handlers. `http/query` is raw
(not URL-decoded) and no parameter parser is provided. There is still no request
body API, and asynchronous file I/O is not drained inside an HTTP handler in the
combined build. Deployment work from G1 (real certificate/renewal, explicit bind
and firewall, non-root service unit, dependency maintenance) remains.

### HTTPS server G3 (2026-11-20) — [IMPLEMENTED, LOCAL, OPT-IN BUILD]

**[DECISION] Bounded request body and headers, application decoding.** The host
reads at most `--http-max-body` bytes (default 2,048; hard 4,096) into a bounded
buffer and passes them to the persistent session as ordinary managed strings:
`[ http/dispatch id method path query body headers ]`. Request headers are a
bounded block of pairs (16 max, 64-byte names, 256-byte values). Glon accessors
`http/body`, `http/header` and `http/content-type` use the same active-id check
as G2; stale or foreign handles raise the existing `SIN! 'http 'stale-request`.
URL-encoded forms and a deliberately restricted flat JSON object of string
values are decoded in application Glon. Malformed input is a 400; missing or
invalid fields are 422; duplicates are 409; unsupported content types are 415;
oversized bodies are 413 before dispatch.

**[DECISION] Response bodies may be part blocks.** A response body is a
STRING! or a nested block of STRING!/BLOCK! parts. The host flattens it in
order into the existing bounded 64 KiB transport buffer. This is an extension
of `http/respond`/`http/respond-with`, not a new routing or template
vocabulary. It avoids repeated string concatenation on the non-moving managed
heap; the application composes pages from small parts.

**[DECISION] Fixed block register, not string replacement.** The synthetic
membership register is a global three-slot block of record strings. Add/update
parses and validates first, then performs one `block-set!` (a small local masm
primitive, as used by existing demos) only after duplicate/capacity checks.
Repeatedly replacing a whole register string caused managed-heap fragmentation;
the fixed block keeps the live state bounded. Capacity is three records
(one seeded plus two additions); a further add is 422.

**[DECISION, SUPERSEDED BY C2] G3 build reclaimed the unused M1 arena for
loader space.** The G3 source plus the transient dispatch expression
(especially request body/headers) exceeds the default 14,800-cell loader heap.
The HTTP server creates no M1 tasks, so this record used the
`R0S1_HEAP_LIMIT` override when `GLON_HTTP_RECLAIM_M1=1` was passed
(`-DR0S1_HEAP_LIMIT=65000`). C2 replaces that overlap with the declared
`constrained-notask` profile (no task arena or table; loader
`[40000,65536)`); `GLON_HTTP_RECLAIM_M1=1` remains only as a deprecated alias.
This changes no frozen S1 file and does not enlarge the 7,232-cell managed
heap.

**[MEASURED]** Linux/WSL2 x86_64, GCC 11.4, OpenSSL 3.0.2 dynamic. Stripped
executable: minimal 104,768 B; file 137,568 B; HTTP 264,512 B; file+http 297,312
B. HTTP adds 156 KiB stripped. G3 server peak RSS was 7.96–7.99 MiB. Managed
heap remained 7,232 cells. Workload A (fixed state, reads/updates/rejections):
300 requests ended at 4,288 live cells; 1,000 and 3,000 requests both ended at
3,280 live cells / 100 objects. Workload B baseline (seed only) 300 requests
ended at 3,680 live cells; grown (+2 records) 300 ended at 4,288; grown 1,000
converged to 3,280. GC ran roughly once per request (3,017 collections for
3,014 requests at 3,000). Median local end-to-end latency was ~88–148 ms with a
fresh TLS connection per request (Python/TLS included; not a Glon-only
measurement). Full results: `docs/design/GLON-HTTPS-SERVER-G3.md`.

**[LIMITATION]** G3 is HTTP-only for reliability: `MODULES=file,http` builds
and passes G1/G2, but the file libraries' persistent live set leaves too little
managed heap for the G3 app (a client-disconnect run failed). No file-backed
persistence is integrated; the file module's request pump is not drained inside
HTTP handlers. The register is capped at three records. The JSON decoder is
flat/string-only and supports only `\"`/`\\` escapes. Request bodies are
materialised as one managed string; there is no streaming. Loader-heap policy
and a larger register remain explicit follow-up decisions.

### HTTPS server G3A (2026-11-20) — [IMPLEMENTED, LOCAL, EXPERIMENTAL PROFILE]

**[DECISION] Generated large S1 profile; frozen files untouched.** The frozen
`MEM_CELLS 65536` array size is the only hard addressability limit. The build
generates `build/profile/s1_profile.h`/`.c` copies whose only differences are
`MEM_CELLS` (and the include name); `s1.c`, `s1.h` and the seven-instruction
semantics are unchanged, and `check-frozen-s1.sh` passes. `r0_s1.h` now makes
`R0S1_HEAP_BASE`, `R0S1_LOAD_BASE`, `GC_WORKLIST` and `GC_WORKLIST_CAP`
profile-configurable; the runtime loader checks use the independent loader base.
The M1 arena and task table are relocated above the loader, not removed.

**[DECISION, C2] Constrained profile remains the default and conformance
target.** `MEM_PROFILE=constrained` uses the original 64K map and frozen
`s1.c`. C2 declares every capacity together in `profiles/<name>.profile`;
`MEM_PROFILE=server` is the G3A configuration (1,048,576-cell managed heap,
40,000-entry GC worklist, 500,000-cell loader, 3 × 3,400 M1 arenas), while
`MEM_PROFILE=large` keeps a 200,000-cell loader. `MEM_MANAGED_CELLS`,
`MEM_WORKLIST_CELLS` and `MEM_LOADER_CELLS` are no longer one-at-a-time build
options; the worklist must be >= managed/32 (build-time assertion).
`GLON_HTTP_RECLAIM_M1` is superseded by `MEM_PROFILE=constrained-notask` for
HTTP/G3 builds without tasks. This is a build-time configuration; a
runtime-selectable heap was deliberately not introduced. See
`GLON-CORE-C2-RESULTS.md`.

**[MEASURED] Large-heap effect.** G3 acceptance on 7,232 cells: 327 requests,
254 GC collections, 4,240 post-collection live cells. The same suite on
1,048,576 cells: 327 requests, **0** GC collections. G3A endurance on 1M cells:
1,010 requests, 3 collections, 26,672 live cells, peak RSS 16,804 KiB. Large
memory removes allocation-pressure collections; it does not make an individual
collection cheaper or the heap moving. The stripped G3A binary is 297,312 B;
BSS is ~13.2 MB (the `M[]` array).

**[DECISION] Reusable JSON vocabulary.** `modules/json.glon` implements
objects, arrays, nested values, strings, integers, fraction/exponent/out-of-
range numbers as exact `[ 'json-number token ]`, booleans, null, escaped
characters, `\uXXXX`/surrogate pairs, UTF-8 validation, empty collections,
whitespace, duplicate-key rejection and stable `SIN! 'json` errors. Null is not
NONE. Limits are depth 16 and 32 items per container (explicit resource
boundaries; larger collections must be paginated or line-oriented). JSON is
ordinary Glon; `make json-test` passes independently of HTTP. Generic form
decoding/HTML escaping moved to `modules/web.glon`.

**[DECISION] Scaled register with NDJSON append persistence.** The G3A app uses
160 fixed hash groups × 64 slots (10,240 slots) plus an overflow cons list,
masm slot scans, and pagination by group (page 160 = overflow). JSON is the
HTTP representation. `members.ndjson` is an append-only log of compact JSON
objects; the file module gained `'append` mode, the HTTP host pumps file
requests after each dispatch and at shutdown. Startup replays complete lines
before `http/listen`; a malformed complete line aborts without overwriting, a
truncated tail is ignored with a warning. There is no fsync, compaction or
deletion. Capacity is 10,240 fixed slots plus overflow; the prior G3
three-record cap is gone.

**[MEASURED] Scale/persistence/endurance.** 200 records (add/edit/restart),
malformed/truncated log, pagination, escaping and stale-handle cases pass the
G3A acceptance suite. NDJSON restore (512-byte replay chunks at the time):
10 records 1.298 s; 100 18.438 s; 1,000 450.143 s. The one-chunk-per-file-worker
round trip dominates; the replay chunk was later raised to 2,048 bytes without
changing the JSON/item limits. 1,000-record replay completed in 450 s. The
10,000-record replay was attempted and failed with return-stack exhaustion
(`RP=16444`) before `http/listen`; the 160×64 table is also near full at 10k, so
overflow depth contributes. 100,000/1,000,000-request endurance was not
completed. These are measured limits, not claims. Completed endurance: 100 requests (34.04 s, 1 worker) and 1,000
requests (719.83 s, median 388 ms, p95 883 ms, peak RSS 16,804 KiB, live 26,672,
GC 3, FDs 5→4). The single CivetWeb worker serialises Glon handlers; keep-alive
concurrency can starve other connections and must not be fixed by raising the
worker count without an evaluator-ownership design.

**[LIMITATION]** The G3A app is for the large profile; the constrained profile
continues to run the G3-sized applications with identical semantics. The JSON
limits, no deletion/compaction/fsync, static slot capacity, non-moving
fragmentation, file-replay throughput, single-worker serialisation and lack of
100k endurance evidence remain. The generated large profile should be reviewed
as an experimental server configuration before it becomes a default.

### Glon Developer Preview 1 (2026-11-20) — [RELEASE PREPARATION]

**[DECISION] Publication snapshot, no execution-architecture change.** The
release branch `release/v0.1.0-alpha.1` is based on G3A `492f55f` / `546de49`
and preserves frozen S1 `f90496c`. The release adds host portability for native
Windows x86-64 (MSVC `/MT`, `GetModuleFileNameA`, Win32 mutex/signal/sleep shims
in `glon_http.c`, dynamic CivetWeb OpenSSL loading), release documentation, the
Shop HTTPS page and distribution packaging. It does not change Glon syntax,
evaluator/GC semantics or the constrained profile.

### W5 native Windows file I/O and HTTPS persistence (2026-11-21) — [IMPLEMENTED]

**[DECISION] The existing file vocabulary is implemented natively on Win32; no
new Glon word, dialect or execution semantic is introduced.** The public
`io/*`, `file/*` and `stream/*` APIs and the framed protocol are unchanged.
`glon_io_fd` is `intptr_t`, holding a POSIX fd or a Win32 HANDLE. The service
owns root confinement, generation-checked handles, byte caps, temp/commit slots
and cleanup; the backend owns canonicalisation and OS I/O.

**[SECURITY]** UTF-8 logical names use `/`; drive/UNC prefixes, backslashes,
ADS colons, `.`/`..`, empty components, trailing dots/spaces, control
characters and Windows device names are rejected. Parent directories are
canonicalised with `GetFinalPathNameByHandleW`; final reparse points
(symlinks/junctions) are rejected. Temp replacement uses source identity/size/
write-time checks and `MoveFileExW(REPLACE_EXISTING|WRITE_THROUGH)`. Windows
ACLs replace POSIX mode bits; this is a proof-of-concept policy with the same
TOCTOU caveat as the POSIX backend.

**[SHUTDOWN]** Windows accepts `--http-stop-event NAME`; tests signal a named
event so `mg_stop`, file cleanup and the HTTP report run normally. SIGTERM
still maps to process termination.

**[VERIFICATION]** MSVC 19.51 and MinGW-w64 GCC 16.2: file acceptance 38/38;
G1/G2/G3/G3A HTTPS acceptance PASS; G3A restart/malformed/truncated-tail PASS;
clean-directory runs with only the bundled DLLs PASS; Linux POSIX file and
HTTPS tests remain PASS. Packaging dependency check rejects a missing DLL.
Full Windows footprint 7,504,644 bytes (ZIP 2,993,053); MSVC file-only 287,232,
file+HTTPS/G3A 493,568; MinGW file-only 226,667, combined 409,147.

**[LIMITATION]** No fsync durability, no POSIX mode preservation, 4,096-byte
UTF-8 path cap, no static OpenSSL link, and per-chunk request overhead is
measurable (1 MiB streaming ~29 s Windows / ~61 s Linux).

### Local Windows portability verification (2026-11-21) — [HOST PORTABILITY]

**[MEASUREMENT]** Local native toolchain: MSVC 19.51.36256 x64 (VS 18
BuildTools, `vcvars64.bat`, `/std:c17 /MT /O2`), Windows OpenSSL 3.5.6 from
Git for Windows. The local binary sizes matched the released Windows PE sizes
(457,216 bytes for the constrained HTTPS build).

**[CONFIRMED DEFECTS AND FIXES]** (1) The parser stored numeric literals in
`long`; Windows is LLP64, so literals above 2^27 lost bits before tagging, and
the D4 edge case became `-1`. `parse_int` now uses `cell`. (2) `r0_s1_mold`
formatted integers through `long`; it now uses `long long`. (3) The local
certificate helper's `-subj /CN=...` was rewritten as a Windows path by Git
Bash/MSYS2, so HTTPS tests saw no certificate. The helper now uses a temporary
OpenSSL config file and verifies that `cert.pem` was written. (4) The C tests
captured stderr under `/tmp`, which the native CRT maps to the current drive;
CI creates `D:\tmp`. (5) `-fwrapv` makes the intended two's-complement wrap
explicit across compilers.

**[LOCAL RESULTS]** MSVC D4 passed; G1, G2 and the reclaim-enabled G3 HTTPS
acceptance passed natively on Windows. The same suite passed on Linux with the
released large/file+HTTPS binary. At that checkpoint Windows file I/O and G3A
persistence were unsupported; W5 later implements them natively. W5 also adds
`--http-stop-event`, so orderly Windows shutdown and the HTTP report are
verified rather than skipped.

### Cross-platform native CI matrix (2026-11-21) — [VERIFICATION INFRASTRUCTURE]

**[DECISION] The CI matrix verifies the same unmodified runtime on every
supported 64-bit host; it does not introduce platform dialects.** The workflow
targets `ubuntu-24.04`, `ubuntu-24.04-arm`, `windows-2025`, `macos-15` and
`macos-15-intel`; each job builds the minimal, constrained, file, HTTPS, combined
and large configurations that the host supports, then runs the frozen-S1 check,
the full native suite, JSON, iterator/lexer, M1 large, file I/O, HTTPS G1/G2/G3
and (where file I/O exists) G3A acceptance. `fail-fast` is disabled so one host
cannot hide another host's diagnosis. Endurance/scale remains a separate manual
workflow.

**[HOST PORTABILITY]** Native builds use `-fwrapv` so signed cell arithmetic
has the explicit two's-complement wrap the Glon integer range and conformance
tests require; without it, the extreme tagged value in the D4 test is
compiler-dependent (observed with MinGW-w64 GCC 16). This defines the existing
intended arithmetic; it does not add a dialect. macOS executable discovery now uses
`_NSGetExecutablePath` and `realpath` instead of Linux `/proc/self/exe`. This is
library discovery only; no Glon semantics, memory map or frozen file changed.
Windows CI uses native MinGW-w64 PE builds with the POSIX-oriented C test
harness adapted through CRT name mappings and `NUL`; the runtime itself is
unchanged.

**[HISTORICAL BLOCKER, SUPERSEDED BY W5]** The file module's path-confinement
backend was POSIX-only; W5 implements the native Win32 backend and verifies
Windows file I/O, combined file+HTTPS and G3A persistence. Windows SIGTERM is translated by Python into process termination; the
HTTPS acceptance harness therefore verifies TLS/request behavior but records
graceful-signal shutdown as unverified on Windows. Neither is a Glon dialect or
a silent semantic change.

### Glon Developer Preview 1 correction (2026-11-20) — [RELEASE CORRECTION]

**[DECISION] Alpha.2 corrects a Shop-only tagged-source test regression without
moving the alpha.1 tag.** The alpha.1 tag remains at `7207c70`. Adding the HTTPS
Shop link to the constrained landing page exhausted the 64K loader heap in the
G1E tuple-space test. Commit `5b4dee9` shortens the landing copy and regenerates
`bootstrap.glon`, `app.html` and `primer.html`; `make test` passes. No runtime,
frozen S1, memory map, binary size or package capability changes. The corrected
release is `v0.1.0-alpha.2`, with the same verified binaries.

**[INCLUDED]** Linux x86-64 minimal (stripped 104,768 B), constrained HTTPS
(264,512 B), and large HTTPS+file (297,312 B); native Windows x86-64 minimal
(245,248 B), constrained HTTPS (457,216 B), and large HTTPS+JSON (457,216 B).
Windows executables use the static MSVC CRT (`/MT`) and dynamically load the
shipped OpenSSL 3 DLLs. The Windows **file-enabled membership** build is not
included: `glon_io_file_posix.c`/the file module are POSIX-only and have no
Win32 backend in alpha.2. W5 adds `glon_io_file_windows.c`; alpha.2 remains
unchanged. Windows HTML, JSON, Hello World and routes examples were tested
natively; Windows file persistence and the G3A membership app were not.

**[VERIFIED]** G1/G2/G3/G3A suites, frozen S1, JSON tests, file C tests, M1
large-profile tests, all four HTTPS examples on Linux and Windows. G3A
membership acceptance passed 200-record restart; 1,000-record restore took
450.143 s; 10,000-record restore failed with return-stack exhaustion;
100,000-request endurance was not completed. No production or long-term
reliability claim.

**[PUBLICATION BLOCKER]** The local environment has no `gh`, no `GITHUB_TOKEN`
and no non-interactive git credential; `git push`/tag/GitHub release creation
could not be performed. The release branch, annotated tag, Shop page, archives
and checksums are prepared locally. Do not treat the public release as
published until the prepared branch/tag is pushed and the GitHub pre-release
and Pages deployment are verified.

## 8. Why more memory is a separate scaling experiment

**[DECISION]** A larger memory configuration is **a separate scaling
experiment, not a correction** to the 64K design.

- It changes the reference machine itself. `MEM_CELLS 65536` is defined in
  the **frozen** `s1.h`, with no override, so any other size is a deliberate
  departure from the frozen baseline, whatever else it preserves.
- The 64K configuration must remain buildable and tested as the
  constrained-computing reference. A larger profile is measured *against* it
  and does not replace it.
- More memory raises limits linearly but does not change the design's costs.
  At about 97 cells per call, depth costs memory: memory alone suits parsing
  depth, not large iteration counts (§9).
- This follows the existing rule that capacities are not raised casually (§4).

## 9. Proposals (not authorised, not implemented)

All of these are **[PROPOSAL]**s from investigations on 2026-11-06 and
2026-11-10. None has been approved or built, except the two GC worklist
safeguards now recorded in §6.

| Proposal | Summary | Key conditions and risks |
|---|---|---|
| **GC worklist sized by memory profile** | (c) a worklist sized by memory profile (for example 2,048 entries for a 65,536-cell heap), in a region of its own. Items (a), the build-time assertion, and (b), the bounded push, are **implemented** (§6) | must land with, or before, any heap enlargement; the build-time assertion enforces this |
| **256K memory profile** | (re-examined 2026-11-09 in `GLON-MEMORY-PROFILES.md`: still not configuration-only; it would hold a 32 KiB DEFLATE window, about 11K cells as a `mem/` region; it should come with an object-start bitmap, because the repaired return-stack scan walks O(objects) per candidate) a separate worktree or build. Only frozen change: `MEM_CELLS` → 262,144. Order-preserving map: main return stack ~65,536, managed heap ~65,536, loader ~49K, 8 tasks. Estimated ~675-deep recursion and ~15× usable heap | needs the worklist sized by profile first (the build-time assertion will refuse it otherwise); every fixed address in `r0_s1.h`/`m1_layout.h` and the seeded datatype addresses must move together; tests with literal addresses; slower GC sweeps; 4× WASM memory. The 64K reference stays the baseline |
| **Tail-call optimisation** | reuse the caller's frame for calls in tail position, including inside `either` and a final `do`; in an experimental build flag only | must not eliminate a frame an argument depends on (escape law (1), `return`, Guard of Binding, stack-local contexts); runaway loops would no longer halt, so it needs a fuel limit; diagnostics and benchmarks change. About 2× parser nesting; unbounded tail loops in general |
| **Segmented return stack** | switch to a new segment at closure invocation; frames already save absolute RP, so returns restore the old segment | pointers stay stable, but it gives no capacity gain without more total memory |
| **`mem/` as the Glon/Core memory facility** | adopt the `experiments/glon-mem/` vocabulary as the optional standard memory library, the lower-level alternative to a `binary!`-style `bin/` library. Before adoption: masm bulk string bridges, and a decision on an unchecked fast path for trusted libraries | code space (1,098 cells) is shared with every masm library; checked single-byte access is about 3× slower than `s/at` |
| **Glon/Binary (`bin/`)** | an optional binary-buffer library behind an implementation-neutral contract (`GLON-BINARY-FEASIBILITY.md`). Recommended first backing: heap-backed masm over M3 USER objects (packed bytes after `count`, untraced), which needs no ABI or frozen change | capacity bounded by the 7,232-cell heap: ≈ 12–16 KiB at 4 bytes per cell [E]. A 32 KiB DEFLATE window does not fit any in-heap representation on 64K. The routes that fit (the M1 arena region, the 256K profile, a synchronous host `HOST_CAP` op) are each a memory-map, frozen-S1 or [DECISION]-reversing change. Asynchronous host buffers via GLON_LIVE need no change but cannot offer synchronous reads |
| **Smaller activations** | size contexts to their actual bindings instead of 16 slots (64 cells) | changes when `CONTEXT_FULL` fires; touches the context, hash and promotion code |
| **Compile-once function bodies** (2026-11-10) | prepare a function body for execution instead of re-interpreting its source block with dynamic lookup on every call; keep the current language and binding/escape laws | evaluator and loader change; the largest measured gap is here (3,697 vs 40 instructions per fib activation). Details: `GLON-EXECUTION-ARCHITECTURE-PROPOSALS.md` |
| **Exact activation roots** (2026-11-10) | stack maps, or a separate activation stack, so the collector does not scan the return stack conservatively | GC roots and context promotion must remain exact; removes the O(objects) object-start walk (16.9–43.7% of GC-heavy execution). Not authorised |
| **Object-start bitmap** (2026-11-10) | a bitmap of allocated object starts, so the conservative scan tests a candidate in constant time | must stay consistent with allocation, free and coalescing; already named as a companion to the 256K profile |
| **B-arm S1 primitives** (2026-11-10) | an experimental S1 with CALL/EXIT/BRANCH/`>R`/`R>`; the main build stays frozen | measured macros are 38.0% of runtime code and 23.3–36.2% of execution; the overall instruction saving is at most about 1.3–1.6×, so this needs a safety/code-size case, not speed alone. Not authorised |
| **Stack-shuffle primitives** (2026-11-10) | SWAP/OVER/ROT or equivalent, to reduce runtime-state memory traffic (23.2–41.7% of executed instructions) | adds machine surface and needs a frozen change; measure against the memory-variable cost before proposing |
| **S1 data-stack limit (K1)** (2026-11-10) | a memory-mapped limit register in S1 (e.g. `REG_SPLIM`); `push` fail-stops when `SP - 1 < M[REG_SPLIM]`, optionally `pop` against a top register. The only way to stop a masm word pushing into code between evaluation steps | a **frozen S1** change (`s1.c`, `s1.h`, the machine contract). Every masm stack switcher (the M1 scheduler library, the debugger fixture) must set the register when it switches SP. Could replace the runtime guard and its ~3% cost |
| **Wrapped/unwrapped equivalence** (2026-11-10) | parse an unwrapped source exactly as `[ source ]`, so that top-level `func`s get their own site and lexical scope | language semantics for about 40 unwrapped files in the repository; needs a behaviour comparison across them |
| **`glon_load` outcome** (2026-11-10) | return the session outcome status instead of a count derived from the top data-stack cell | host-ABI change for WASM hosts |

A dynamically growing *contiguous* return stack was investigated and **not
recommended**. It would relocate frames and stack-local contexts that are
referenced by absolute address, and it would require changing the frozen `s1.c`.

### PARKED — M1 cooperative multitasking and GLON_LIVE integration

**Status:** deferred (recorded 2026-11-08). The working DOM demonstrations
(`experiments/glon-dom-host/`, `glon-links-native/`, `glon-links-multi/`) do
not need it.

**Established capabilities**
- **[FINDING]** M1 cooperative multitasking works: independent task stacks,
  lexical closures and shared garbage-collected memory. It needs no new S1
  primitive (`M1-MULTITASKING-RESULTS.md`).
- **[FINDING]** `GLON_LIVE` supports an asynchronous host request/reply. Glon
  ends a dispatch with a host-call request fragment; the host answers with a new
  dispatch (`glon_event_bytes`). See §7, host-backed DOM traversal.
- **[FINDING]** (2026-11-07, `experiments/glon-links-multi/`, uncommitted when
  this was written.) Two independent DOM link extractors process different
  documents through manually interleaved batches (A, B, A, B, ...).
  - They share vocabulary definitions but keep separate closure state.
  - All five tests give exact results in document order, including the same
    document as both instances, with collection during both walks.

**Current limitation** ([FINDING], from the code, 2026-11-07)
- **M1 has no `WAITING` task state.** A task is `TASK_RUNNABLE`,
  `TASK_FINISHED` or `TASK_EMPTY` (`m1_layout.h`).
- **A task awaiting a host reply can only keep yielding.** It stays runnable,
  and `run-tasks` returns only when no task is runnable. So the scheduler never
  returns control to the host, and the reply, which can arrive only as a new
  dispatch after the run ends, is never delivered.
- **`GLON_LIVE` supports one outstanding host request per run.** The request is
  the dispatch's single result fragment.

**Future investigation** ([PROPOSAL]: not authorised, not implemented)
- Add task suspension and selective resumption.
- Associate host replies with the correct waiting task.
- Allow the scheduler to return control to the host when no runnable tasks
  remain.
- Investigate supporting multiple outstanding host requests.
- Preserve frozen S1 if feasible. The M1 scheduler is assembled from the frozen
  primitives as masm library code, so a waiting state may not need an S1 change.
  This is unverified.

**Acceptance test:** two Glon tasks request different host resources, suspend
independently, and resume correctly when the replies arrive in reverse order.

**Priority:** parked until an application requires independently scheduled
asynchronous operations.

### Task stack-exhaustion recovery (2026-12-02) — [DECISION: no runtime change]

**[FINDING]** A cooperative M1 task that exhausts its data or return stack is
already terminated safely by the existing judge landing; no trampoline or
reserved headroom is needed.

- The stack guard converts a task exhaustion into
  `SIN! [machine stack-exhausted <reason>]` (reason 3 = data stack, 5 = return
  stack). `RAISE-UNWIND` restores `SP`, `RP`, context, block and frame pointers
  to the nearest judge frame **before** the SIN is allocated and delivered, so
  no Glon expression runs on the exhausted stack. The task module always
  installs an outermost `judge` (`task-run`), and `http/task-run` installs an
  inner one; the HTTP owner answers 500, releases the request and the
  scheduler continues.
- **The M7/M8 claim that post-SIN introspection fail-stops was a test defect.**
  `tests/glon-worlds-m7/depth-introspect.glon` used `mold`, which is not a Glon
  word. The same word-lookup fail-stop occurs in a shallow (non-exhausted)
  task. (Issue #10, 2026-12-03, now makes that lookup a catchable
  `SIN! [unbound-word mold none]`; see the structured unbound-word entry below.)
  Replacing it with real vocabulary shows 20 repeated exhaustions,
  1,000 iterations of work after the catch, an ordinary `SIN!`, and a second
  task all completing normally.
- **[MEASURED]** HTTP acceptance (server-https, task mode, 3 slots):
  300 sequential `/deep` exhaustions (0 bad; p50 6.5 ms, p95 77.3 ms; RSS
  17.4 -> 20.1 MiB), and 120 mixed concurrent requests (40 exhausting, 40
  normal, 40 SQLite) with 0 errors. First response is kept (`/partial` -> 200),
  two exhaustions in one request recover (`/twice` -> 200), 5 client aborts
  leave the worker serving (`write_failures=5`), and the report line closes at
  `requests=completed`, `errors=0`, `rejected=0`.
- Capacity is unchanged from M9: full W5.7 load `globals=486/512`,
  `sites=981/1024`, `code_free=1312`, `loader=99953`, `rs_peak=770`; preview
  binary 699,024 B `64b8e697…`, media binary 631,608 B `f589886a…`. Task memory
  is unchanged: 3 x 3,400 cells, 400-cell data stack (guard 64) and 3,000-cell
  return stack (guard 112).

**[DECISION]** Do **not** add a task-level stack-exhausted trampoline, and do
not enlarge the stack guards. The judge landing already restores both stacks;
a trampoline that skips user judges would change `judge` semantics (a stack
SIN could no longer be caught) and would require a new host/task response
contract without any additional safety. Several shallow post-catch
expressions, loops and allocations were verified on the restored stack.

**Known boundary:** main-world exhaustion remains the documented fatal
fail-stop. Service callbacks (for example a SQLite `sqlite/reply` success
closure) run on the main stack, not on the requesting task's stack; an
unbounded recursion inside such a callback is therefore a main-world fail-stop
(verified). Containing that would require callback/task affinity, a separate
design, and is not part of task recovery. (Internal engineering note `k2-m10-stack`; not part of this repository.)

### W5.7 JSON list limits in main-world callbacks (2026-12-02) — [IMPLEMENTED, LOCAL]

**[FINDING]** The M11 read-only audit found four W5.7 routes whose SQLite
callbacks build or decode JSON arrays in the main world without a judge:
groups (`gw/groups-loop`), group members (`gw/members-loop`), admin users
(`gw/admin-users-list`) and invitations (`gw/invites-list`). With
`json/max-items = 32`, the 33rd item raised `SIN! [json too-many-items 32]`
and halted the process. The SQL limits (50/200) also exceeded the JSON limit.

**[FIX, application-level]** Keep `json/max-items = 32`. Each route now returns
a conventional bounded page of at most 32 rows, ordered by the existing query
order:

- `offset` query parameter, page-aligned to a multiple of 32; `offset=0` is the
  first page, `offset=32` the second, and so on;
- the SQL reads at most 33 rows (`LIMIT 33 OFFSET ?`) so the 33rd row is an
  overflow marker, never encoded;
- every page is HTTP 200 and includes a small `has_more` boolean; a page with
  32 rows and more records sets `has_more: true`, and no 413 is used merely
  because another page exists;
- `judge` protects every callback `json/decode`/`json/encode`, so a residual
  JSON error becomes a controlled 500 instead of a machine halt;
- empty decoded arrays (`[]` -> `none`) are normalised to `json/array none`, so
  empty user/invitation pages return `[]` rather than raising a type error.

Measured with the full W5.7 app (`server-https`): `globals=486/512`,
`sites=993/1024` (+12 sites from M10), `code_free=1312` (unchanged),
`loader=102,033` (+2,080), `rs_peak=770`. The M11A coverage run seeds 0, 1, 32,
33 and 64 distinct records for each route, checks `offset=0/32/64`, and peaks
at **41,180 KiB RSS**; the union of pages covers every record with no duplicates
and no omissions. C sources are unchanged, so the preview/media binaries
remain `64b8e697...` / `f589886a...`.

**Decision:** conventional 32-row pages plus `has_more` are the smallest fix
that preserves both the generic JSON capacity and access to all records; do not
raise `json/max-items`, change stack limits, or redesign callback/task affinity
for this finding. The web UI does not yet consume `has_more`; it renders the
first page, and a UI paging follow-up would be presentation-only.
(Internal engineering note `k2-m11a-list-limits`; not part of this repository.)

### W5.7 UI pagination (2026-12-02) — [IMPLEMENTED, LOCAL]

**[IMPLEMENTED]** The M11B UI consumes the M11A 32-row pages for all four
lists: groups, group members, registered users and invitations. Because
`index.html` is compared byte-for-byte with the deployed PWA shell copy, the
pagination lives in the shared `app-admin.js` asset (loaded by both shells):
it redefines `loadGroups`/`loadMembers` and adds offset-aware pagers to the
existing DOM lists.

Each list has Previous/Next controls. Previous is disabled at `offset=0`; Next
is disabled when `has_more` is false. Page changes request only the displayed
page, and the existing `offset` and `has_more` fields are used. The admin user
search is preserved and resets to page 0; selected groups are preserved while
paging the group panel; admin entries remain behind the existing admin panel
and server-side permissions. Empty pages show the existing empty text; API
errors show the existing `adminHint`/status message without throwing.

**Verified** by `tests/glon-worlds-m11b/ui_pagination.js`
(`make w57-m11b-test`, 138 checks): 0/1/32/33/64 records for each list,
forward/back, offset=32/64 requests, selected-group preservation, user search,
error display and pager recovery. W5.7 UI/registration/invitations/compat,
M11A and M10 suites pass.

`index.html` is unchanged (65,424 B, identical to the PWA shell copy);
`app-admin.js` grows 12,934 -> 19,853 B and `app.css` 15,892 -> 15,954 B.
No Glon capacity change: globals 486/512, sites 993/1024, `code_free=1312`,
loader 102,033, `rs_peak=770`. C binaries unchanged.
(Internal engineering note `k2-m11b-ui`; not part of this repository.)

### M12 release-candidate assessment (2026-12-02) — [ASSESSMENT]

Clean checkout `1146d55` passes the 35-step native CI suite and the K2/W5.7
application suites (M1-M11B, registration/invitations/UI/cache/phase B/schema/
storage/PWA). Two test-facing corrections were required: G3A builds now include
`loop` because K2 `web.glon` uses `loop/while` (the K3 recursive web module did
not), and the JSON J2 F5 depth guard moves from 16 to 32 cells for the accepted
M9 scalar fast path (136 measured vs the old 128; no per-string recursion).

Representative 1,000-request mixed endurance: sequential 7.4 req/s, p50
102.3 ms, peak RSS 38,292 KiB; four-worker 8.4 req/s, p50 421.7 ms, peak
40,408 KiB; zero errors, DB integrity and no orphan. M7 baseline was 6.4/6.9
req/s. Full-app capacity remains 486/512 globals, **993/1024 sites (31 free)**,
1,312 free code cells, 102,033 loader and `rs_peak=770`.

**Verdict: CONDITIONAL** for public release. The application is suitable for a
controlled local/pilot RC. Material blockers are real-browser/PWA verification
(the available UI evidence is Node DOM-harness/static), K3 client compatibility
with the paginated list API and the un-updated K3 PWA `app-admin.js` deployment
copy, and the still-missing 10k restore/100k endurance and remaining 31-site
headroom review. (Internal engineering note `k2-m12-rc`; not part of this repository.)

### Structured unbound-word errors (2026-12-03) — [DECISION: approved]

**[DECISION]** An unresolved ordinary WORD or GET-WORD is an ordinary `SIN!`,
not a machine fail-stop: `SIN! [unbound-word <word> none]`. It propagates to
the nearest `judge` in the same task through the existing RAISE-UNWIND path.
The prelude `get` uses the same value-mode lookup, so no raw `-1` sentinel can
escape as a Glon value. SET's address-mode `FIND-ADDR` still receives `-1` so
it can create the missing binding. Other machine-integrity failures remain
fatal and unjudgeable; no S1 primitive, memory-map cell or frozen file changed.
The pre-existing M1 task rule is unchanged: task data-stack or return-stack
exhaustion raises a catchable `SIN! [machine stack-exhausted 3|5]`, while task
data-stack underflow remains fatal. Main-world stack exhaustion and underflow
remain fatal.

- **Implementation:** `LOOKUP` preserves the unresolved word in `RV_WORD` on a
  miss and, in value mode, branches to a new `RAISE-UNBOUND` routine built on
  `RAISE3`/`RAISE-UNWIND`. Address mode keeps its internal sentinel. WORD and
  GET-WORD call value-mode `LOOKUP` directly; the prelude is unchanged.
- **Semantics:** `docs/language/spec.md`, `docs/language/evaluation.md`,
  `docs/language/primer.md`, `GLON-ALPHA-LAWS.md`, `R0-ARCHITECTURE.md` and the
  primer source were updated. `docs/design/GLON-ISSUE-10-UNBOUND-WORD.md`
  records the investigation and final design.
- **Tests:** `tests/issue-10-unbound/run.py --expect fixed` passes all 14
  scenarios (shallow/nested/literal/no-judge, GET-WORD/get, task judge and
  task boundary, recovery, ordinary SIN!, bound integer `-1`). `make
  issue10-test` is integrated into `make test`: 10 core scenarios on the
  constrained reference and 4 task scenarios on `server-https`. `make test`,
  `make host-test`, `make kernel-test`, `make wasm-test`,
  `make wasm-standalone-test`, `make machine-integrity-wasm`,
  `make wasm-primer-test` and `scripts/worlds-test.sh` pass.
  `./check-frozen-s1.sh` passes. The exact commands, results and remaining
  gaps are in `ISSUE-10-FINAL-ACCEPTANCE.md`.
- **[MEASURED]** Default 64K runtime code: 12,891 -> 12,926 cells (+35), free
  code 3,237 -> 3,202 cells. Server-https full Worlds binary: 699,008 -> 699,240 bytes (+232);
  the no-preview build has the same delta, 631,592 -> 631,824. Globals remain 22/256; the error path allocates only the SIN
  at the judge landing. The final +35-cell design keeps the G1E tuple-space
  demo inside the 64K code budget; the first +98-cell implementation did not.
  Clean fib 20 (20 reps, median of three alternating runs, no concurrent
  build): 1.627 s baseline -> 1.604 s corrected (~1.4% faster, within noise;
  the successful path lost its old post-lookup `-1` guard).
- **Non-goal:** asynchronous callback redesign. A request task's judge is gone
  when a later main-world callback runs; that callback still needs its own
  judge.

### GL-SAFETY1 checked arithmetic and block primitives (2026-12-21) — [DECISION]

**[DECISION]** Ordinary Glon arithmetic is checked and never silently wraps;
`+ - * / < > <= >=` validate operand types before untagging, `/` traps zero,
and range errors (including `0 - min` and `min / -1`) raise structured,
catchable SIN! values. `print` accepts INT only. `block-len`/`block-at` are
checked runtime natives (not optional library words) validating block tag,
memory region/header/count bounds, index type and range. Raw S1 `HOST`
arithmetic and memory semantics remain unchanged and unchecked; there is no
ordinary modulo native and no new S1 primitive. Exact forms are in
`GLON-ALPHA-LAWS.md` §6b and `docs/language/spec.md` §4.1/§6.5; the full
investigation/test record is `research/runtime-safety/GL-SAFETY1-report.md`.

- **Implementation:** `r0_s1.h` (`R0_INT_LIMIT/MAX/MIN`, `RN_BLOCK_LEN/AT`),
  `r0_s1_runtime.c` (checked arithmetic/print dispatch, block validator and
  natives, shared arithmetic error stubs). Removed the unchecked raw
  `block-len`/`block-at` definitions from `jupyter/prelude.glon`,
  `demo/shop/common.glon`, `demo/shop/demos/linda.glon`, the Kaka/parse/inflate
  preludes and regenerated `bootstrap.glon`, `app.html` and `primer.html`.
- **No capacity/map change.** The 64K map, code limit and all profiles are
  unchanged. To offset the checks inside the already-tight code budget, the
  emitter was made denser without changing evaluator semantics: one shared
  ARG-EVAL=SUBEXPR+REDUCE expansion replaces 22 inline double calls; seven
  GC trace tails branch instead of CALL+EXIT; stack pop-to becomes STORE;
  stack peeks use DUP; known-tag untagging uses constant subtraction.
- **[MEASURED] Default constrained runtime code:** 12,926 -> 13,000 cells
  (+74), end 13,182 -> 13,256. Shipped prelude 416 -> 342 cells (-74);
  bootstrap/common 802 -> 728 (-74); linda 1,969 -> 1,895 (-74). The G1E
  tuple-space workload still loads exactly: end 16,126, free 2 cells
  (identical to baseline); the mem/ workload still ends at 15,983, free 145
  (identical to baseline); debugger layout check `256 + 13,000 + 1,024 =
  14,280 <= 14,500` passes.
- **Verification:** frozen S1 unchanged; new `r0_s1_safety1_tests.c` passes
  natively and under ASan+UBSan; GL-SAFETY0 reproductions give 22 PASS, 0
  DEFECT, 13 RAW-OBSERVED on the constrained build and the task build passes
  `task_stack_judge` plus task arithmetic/block judge checks; core tests,
  G1E, vocab1, issue10 (core 10/10, task 4/4), profile-common, literal-store,
  JSON suites and G1E/Newell/OVM/NaSch model tests pass. `./s1` stops at the
  pre-existing traffic-simulator hang (baseline also times out there).
- **Remaining limits:** out-of-domain integer *literals* are still not
  validated by the C reader; raw `masm` memory/stack/modulo hazards and
  main-world stack/heap fail-stops remain as recorded in GL-SAFETY0; loader
  blocks have no per-block header, so the validator enforces region/count
  bounds rather than allocation identity for forged loader-heap pointers; a
  fresh WASM build was not run for this report.
- **Post-acceptance closeout (2026-12-21):** overhead reduction from the
  first prototype (+1,171 cells) to final (+74 cells) is documented with
  measured checkpoints and reusable emitter mechanisms in
  `research/runtime-safety/GL-SAFETY1-closeout.md`; it records fresh WASM
  verification and the pre-existing `./s1` traffic-simulator timeout as
  outstanding. Publication from PowerShell requires preflight commit checks
  because the Windows repository is not accessible from this Linux VM.

## 10. Before changing the runtime

1. Read this document and the authoritative sources it cites for the area you
   are changing.
2. Classify the change. Does it alter a **[DECISION]**? Then write an explicit
   proposal citing the entry, and wait for approval.
3. Frozen S1 files do not change; `./check-frozen-s1.sh` passes.
4. The binding and escape laws hold (`GLON-ALPHA-LAWS.md`); resource failures
   stay safe, structured fail-stops.
5. The 64K configuration keeps working; any other memory profile is separate.
6. Test natively, and in WASM built from the **current** sources.
7. Record new measurements (dated) and decisions here. Record milestones in
   `MEMORY.md`.

## Sources

**Normative and ground truth**
- `GLON-ALPHA-LAWS.md`
- `s1.c`, `s1.h` (frozen)
- `r0_s1.h`, `m1_layout.h`, `r0_s1_runtime.c`

**History and design**
- `MEMORY.md`
- `DESIGN.md`, `substrate-principle.md`
- `R0-ARCHITECTURE.md`, `architecture-s1.md`, `CLAIMS.md`, `ADVERSARIAL.md`
- `M1-MULTITASKING-RESULTS.md`, `M2-GC-DESIGN.md`, `M3-DATATYPE-DESIGN.md`,
  `M3D-MANAGED-BLOCK-DESIGN.md`
- `GLON-WASM-ABI.md`, `GLON-APP-MODEL.md`, `GLON-HOST-CAPABILITIES.md`

**Experiments**
- `experiments/glon-latex/GLON-LATEX-V001.md`, `GLON-LATEX-V002.md`,
  `GLON-LATEX-V003.md`, `GLON-LATEX-PAGE.md`
- `experiments/glon-pratt/GLON-PRATT-V004.md`

**Not in the repository**
- `GLON-HANDOFF.md`: a local, untracked checkpoint dated 2026-09-25. Its
  still-valid decisions are consolidated above, and it is not needed to read
  this document.
