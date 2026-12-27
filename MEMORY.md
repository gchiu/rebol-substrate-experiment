# GLON / S1 — Project Memory

Canonical transfer-memory document. Compact orientation for a new session; the
detailed documents remain authoritative for their own subjects and are linked
at the bottom. Do not treat this file as a substitute for the source or the
detailed reports.

## 1. What this project is

GLON is a tiny embeddable REBOL-family runtime built as an experiment in how
much high-level language machinery can be constructed above a very small,
stable execution substrate, rather than by continually enlarging the machine.

```text
hardware / WASM / host
        ↓
frozen S1 machine
        ↓
R0 evaluator + RAW trapdoor
        ↓
GLON
        ↓
libraries / applications / dialects
```

Central principle: **Forth optimises transparency of execution; Glon optimises
transparency of intention.** RAW remains the generic low-level trapdoor; the
shorthand is "stay in GLON unless you genuinely need to descend".

Design decision: **Glon abstractions are permeable.** High-level language and
GUI dialects must retain a defined trap door to the underlying host substrate
(raw HTML/CSS/DOM/browser APIs, and the RAW/S1/HOST runtime substrate). This is
formalised as the **Substrate Principle** in `DESIGN.md`.

## 2. Frozen invariants

- **S1 has exactly seven irreducible primitives** and no eighth:
  `LIT DUP DROP @ ! 0BRANCH HOST`. IP/SP/RP/HP are memory-mapped; calls,
  returns, jumps, loops and non-local control are all derived.
- **S1 is frozen** at tag `s1-frozen-v1` (`f90496c…`); `./check-frozen-s1.sh`
  must keep passing. There is a WASM target (`glon-w2-standalone-v1`).
- **HOST is mundane**: arithmetic, comparison, allocation, I/O, diagnostics.
  It must never acquire evaluator or control semantics.
- **RAW** is the generic first-class low-level trapdoor, with a symbolic ABI;
  the loader/preprocessor is legitimate tooling (there is no pretence of "no
  preprocessing").

## 3. Already demonstrated (not future work)

Above the frozen substrate, without adding an S1 primitive, the project has
already built and tested:

- a genuine R0 evaluator running as S1 machine code;
- words, blocks, contexts, functions and lexical closures;
- lexical capture and captured mutation;
- recursion;
- zero/one/multiple result arity;
- definitional non-local `RETURN` through unaware callers;
- user-defined first-class escape;
- first-class `RAW` with a symbolic ABI;
- a user-space cooperative debugger (suspend/inspect/resume);
- cooperative green threads with suspend/resume and task-local execution state;
- a shared-heap exact, non-moving, cycle-safe mark/sweep GC;
- user-defined structured datatypes (`datatype!`, `person!`, `graph-node!`, …);
- a managed immutable `STRING!`;
- a managed runtime `BLOCK!`;
- task return-stack overflow protection;
- a standalone WebAssembly build with a tiny handwritten JS host.

## 4. Current benchmark baseline (P5)

P5 (`fib-opt-p5`) is the current optimisation baseline. Naive recursive
Fibonacci (`fib: func [n] [ either <= n 1 [ n ] [ + fib - n 1 fib - n 2 ] ]`):

| metric | P3 | P4 | P5 |
|---|---|---|---|
| fib 25 result / calls | 75025 / 242785 | 75025 / 242785 | 75025 / 242785 |
| logical lookups | 1 699 493 | 1 092 531 | 1 092 531 |
| direct lexical-slot accesses | — | 606 962 | 606 962 |
| slots examined (linear) | 11 653 672 | 11 046 710 | **0** |
| hash probes | — | — | 2 185 061 |
| parent hops | 1 092 530 | 1 092 530 | 1 092 530 |
| managed allocs / GC cycles | 1 / 0 | 1 / 0 | 1 / 0 |
| fib 25 wall-clock (median) | ~10.2 s | ~10.0 s | ~8.0 s |
| fib 20 wall-clock (median) | ~0.91 s | ~0.82 s | ~0.71 s |

P4 removed static lexical scanning (`T_BOUND` depth/slot). P5 removed dynamic
name scanning: profiling showed every remaining `fib 25` dynamic lookup was a
global (`either`, `<=`, `+`, `-`, `fib`), and the ~11M slot examinations were
entirely linear scans of the global context plus the child-context miss. Each
context now carries a fixed hash index over the interned word id (word id →
slot; open addressing, linear probing, no tombstones); `r_lookup` probes it when
`count < cap` and falls back to the ordered scan when the index is full. The
ordered `(word,value)` pairs remain authoritative for storage, rebinding,
introspection, the debugger and RAW; the hash is only an index. Dynamic
rebinding, closures, promotion, multitasking, RAW and the debugger are all
unchanged. 326 regressions pass and the frozen-S1 guard passes; P5 is retained.
Name resolution is no longer the dominant cost — the leading candidates are now
evaluator dispatch, argument/subexpression evaluation and native/HOST
arithmetic.

### Rebol3 comparison (measured, same PC)

On the same PC, using the same naïve recursive Fibonacci workload, local
**Rebol3** (Oldes' `Rebol/Bulk 3.22.1`, Windows-native) measured `fib 20`
~0.0089 s and `fib 25` ~0.099 s, while **Glon P5** measured ~0.806 s and ~9.01 s
— about **~90× faster** on fib 20/25. This is one workload/one PC/one timing
method, not a general claim. Full method and caveats (cross-environment
Windows-vs-WSL2, ms timer resolution): `R3-FIB-COMPARISON.md`.

### P6 diagnostic conclusion (where the ~9 s goes)

P6 (`fib-profile-p6`) counted the interpreter's work for `fib 25`: **1.1 billion
S1 opcode dispatches** — ~4560 per fib call, and **169 million HOST calls**
(~698 per call, ~279× the fib's own 606 961 arithmetic natives). The opcode mix
is dominated by the memory-mapped register-access idiom: LIT 43.8%, `@` 19.3%,
`!` 12.8% (76% total), HOST 15.3%, `0BRANCH` 4.6%. At the `-O0` baseline that is
~8.8 s ≈ ~24 CPU cycles per opcode.

Conclusion: the cost is **instruction amplification** (the Glon evaluator
expressed in S1 expands each fib call into thousands of LIT/`@`/`!`/HOST cells,
because IP/SP/RP/HP are memory-mapped), compounded by an **unoptimised `switch`
dispatch** (`-O0`). Hash lookup is now immaterial (0.2% of opcodes). Leading P7
candidates, in order: (1) reduce emitted S1 instruction count; (2) cheaper
dispatch (`-O2` / computed goto) — a separate experiment. Full detail:
`FIB-OPT-P6-PROFILE.md`.

### P6B compiler control (how much is the unoptimised C build?)

P6B (`fib-profile-p6b-compiler`) changed only the C optimisation level, not the
S1/Glon source. `fib 25` (1.1071B opcodes fixed): `-O0` 8.54 s → `-O1` 4.99 s
(1.71×) → `-O2` 4.00 s (2.13×) → `-O3` 4.05 s (2.11×, tied with `-O2`). The
opcode switch was already a jump table even at `-O0`; the `-O2` win is register
promotion + HOST inlining, not a dispatch change. Normal compilation removes
~half the time, cutting the R3 gap from ~86× to ~40× — a modest speedup
(Outcome B). Instruction amplification remains dominant; P7 stays justified,
now measured from a ~4.0 s `-O2` baseline. Full detail:
`FIB-OPT-P6B-COMPILER.md`.

### P7 evaluator density (say the same thing in fewer S1 words)

P7 (`fib-opt-p7-density`) is the first emitted-evaluator-code density pass: no
S1 change, no opcode change, no HOST semantics. It found the hot path dominated
by call/return overhead + `reduce` round-trips (the `subexpr` value-dispatch
tail, `reduce` after every argument) and removed them: tail-call elimination
(`CALL X; EXIT` → `BRANCH X`), a dense `reduce` with an `N == 1` fast path,
`discard` inlined into `block_eval`, and `BOUND`/arithmetic-native dispatch
reorders. Result: `fib 25` S1 instructions **1,107,100,190 → 1,023,582,152
(−7.54%)**; amplification 4560 → 4216 ops/call, 414.6 → 383.3 ops/subexpr,
698 → 656 HOST/call; every evaluator event counter unchanged (same work, denser).
Wall-clock `-O2` ≈ 4.9 s → 3.6 s (~1.37×), cutting the R3 gap to ~36×. 326/326
tests pass; frozen-S1 guard passes. Next target is the activation/binding path
(`invoke_closure` + `mkctx` + `append` ≈ 28%). Full detail:
`FIB-OPT-P7-DENSITY.md`, `FIB-OPT-P7-RESULTS.md`.

### P8 lazy context hash (activations don't need a full hash index)

P8 (`fib-opt-p8-lazy-ctx`) targets the activation path. It found that every one
of fib's 242,785 arity-1 activations eagerly zeroed a 16-slot P5 hash index and
`hash_insert`ed its parameter, yet the child-context hash was **never hit** —
all ~1.09M probes were misses for global words, and parameters resolve via P4
`T_BOUND`/`load_lex`. P8 makes the hash threshold-lazy (`HASH_MIN = 4`): `mkctx`
no longer zeroes it, `append`/`set` materialise it (via a new `build_hash`) only
when count reaches `HASH_MIN`, and `lookup` uses the linear scan below that.
Result: `fib 25` **1,023,582,152 → 925,982,568 (−9.5%)**; amplification
4216 → 3814 ops/call, 383.3 → 346.7 ops/subexpr, 656 → 588.5 HOST/call;
hash-probes halved (2.19M → 1.09M, all global hits). Wall-clock `-O2` ≈ 3.7 s
→ 3.2 s (~1.16×), R3 gap ~32×. 326/326 tests pass; frozen-S1 guard passes.
Remaining activation cost is the 9-field frame save/restore + parameter `append`.
Full detail: `FIB-OPT-P8-LAZY-HASH.md`, `FIB-OPT-P8-RESULTS.md`.

### P9 dense frame (allocate once, store at fixed offsets)

P9 (`fib-opt-p9-frames`) tested whether the activation frame could be densified
by reserving the frame base once and storing the 9 fields at fixed symbolic
`FRAME_*` offsets instead of nine derived `>R` pushes (each re-reads/rewrites the
memory-mapped RP). Result: **essentially a negative result** — `fib 25`
instructions fell only **−0.94%** (925,982,568 → 917,242,308; 3814 → 3778
ops/call), and wall-clock is a wash (~3.2 s), because the `>R` RP traffic is
cheap LIT/`@`/`!` while the fixed-offset stores add `HOST ADD` address
arithmetic. Layout, RAW ABI, alignment and semantics are unchanged; 326/326
tests pass; frozen-S1 guard passes. P9 is retained (small, correct) but the
finding is that **no further interpreter-density pass is likely to change the
performance class** — the remaining ~917M ops are fundamental interpretation
overhead (tagged dispatch, memory-mapped registers, call convention). Next
experiment should **compile the frozen S1 stream** instead of interpreting it.
Full detail: `FIB-OPT-P9-FRAMES.md`, `FIB-OPT-P9-RESULTS.md`.

### P10A compiled-S1 baseline (what does interpretation itself cost?)

P10A (`fib-opt-p10a-compiled-s1`) answered the controlled question by
mechanically compiling the frozen S1 stream: a driver emits a literal
computed-goto C transcription of `M[256..asm_here())` (one label per
instruction, operands as constants, a verbatim copy of the frozen `host()`
switch, `goto *table[IP-256]` dispatch), compiles it `-O2 -shared -fPIC`, and
runs it through a new `r0_s1_run_compiled` (same setup, different executor).
`IP/SP/RP/HP` stay memory-mapped; HOST unchanged. **Result: the interpreted
layer (opcode fetch + decode + switch dispatch) costs ~2.4×.** `fib 25` fell
from ~4.3 s (interpreted, same session) to ~1.8 s; compiled is ~18× slower than
R3 (was ~32×). Correctness: fib/tree/raw all MATCH; 326/326 interpreted tests
pass; frozen-S1 guard passes. The remaining ~18× is the memory-mapped-register
access + HOST dispatch + the ~3.8k-op/activation S1 stream itself — the P10B
targets. Next experiment: **P10B register promotion / HOST intrinsic expansion**.
Full detail: `FIB-OPT-P10A-COMPILED-S1.md`, `FIB-OPT-P10A-RESULTS.md`.

### P10B register promotion (what does memory-mapped register traffic cost?)

P10B (`fib-opt-p10b-registers`) held `IP`/`SP`/`RP` in C locals during
compiled-S1 execution (HP stays memory-mapped), lowering the frozen `LIT 0/1/2
@`/`!` idiom to direct local access and passing `sp` by value through HOST, with
explicit synchronisation only at entry/`HALT`/`HOST_DUMP`. **Result: ~5× faster
than P10A.** `fib 25` ≈ 0.43 s (was ~2.0 s P10A, ~4.3 s interpreted); the R3 gap
falls to **~4.3×**. Static register-cell accesses drop from ~17,000 to ~160.
HOST calls are unchanged (142.9M) and now dominate. Correctness: 5 workloads
(fib/tree/raw/non-local-return/closure) MATCH; 326/326 interpreted tests pass;
frozen-S1 guard passes. Next target: **P10C HOST intrinsic expansion**.
Full detail: `FIB-OPT-P10B-REGISTERS.md`, `FIB-OPT-P10B-RESULTS.md`.

### P10C HOST intrinsic expansion (is HOST dispatch the remaining cost?)

P10C (`fib-opt-p10c-host`) lowered the 12 pure arithmetic/comparison HOST
operations inline into the compiled-S1 path (the S1 stream still says `HOST`;
`ALLOC`/`PUTCHAR`/`PRINT`/`DUMP` stay generic). Result: **no speedup (~1.0×)** —
`fib 25` ≈ 0.38 s (P10B ≈ 0.38 s), ~3.8× R3. The generic HOST dispatcher was not
the bottleneck: the remaining cost is the data/return-stack cell memory traffic
(`M[sp]`/`M[rp]`) and the per-instruction computed-goto, not the HOST switch.
Correctness: 7 workloads (incl. arithmetic edge cases) MATCH; 326/326 tests
pass; frozen-S1 guard passes. Next target: **P10D data/return-stack cell traffic
or computed-goto elimination**.
Full detail: `FIB-OPT-P10C-HOST.md`, `FIB-OPT-P10C-RESULTS.md`.

### P10D single TOS cache (is the top stack cell traffic the cost?)

P10D (`fib-opt-p10d-tos`) cached the top data-stack element in a C local `tos`
(`sp` shifts to point at the second-from-top; flush `M[--sp]=tos`, reload
`tos=M[sp++]`; the SP register idiom is virtualised). Result: **modest positive
~1.32×** over P10C — `fib 25` ≈ 0.31 s, ≈ **3.1× R3**; ~28% fewer `M[sp]`
references. The remaining cost is the second-from-top cell, the return stack,
and the per-instruction computed-goto (~917M indirect jumps). Correctness: 8
workloads MATCH; 326/326 tests pass; frozen-S1 guard passes. Next candidates:
**P10E two-cell TOS/NOS caching** and/or **computed-goto elimination**.
Full detail: `FIB-OPT-P10D-TOS.md`, `FIB-OPT-P10D-RESULTS.md`.

### P10E two-cell (TOS + NOS) caching

P10E (`fib-opt-p10e-nos`) cached the second stack item (`nos`) too, with `sp`
pointing at the third (`sp-2` = top slot). Result: **small gain ~1.08×** over
P10D — `fib 25` ≈ 0.29 s, ≈ **2.9× R3**. Memory-reference count is unchanged;
the win is latency hiding (the refill `nos=M[sp++]` is off the arithmetic's
critical path). Deeper stack caching is not worth pursuing. The remaining ~2.9×
is dominated by the per-instruction **computed-goto dispatch** (~917M indirect
jumps). Correctness: 8 workloads MATCH; 326/326 tests pass; frozen-S1 guard
passes. Next experiment: **computed-goto dispatch elimination** (direct
fall-through for sequential S1).
Full detail: `FIB-OPT-P10E-NOS.md`, `FIB-OPT-P10E-RESULTS.md`.

### P10F sequential fall-through / dispatch elimination

P10F (`fib-opt-p10f-fallthrough`) removed the per-instruction `goto *T[ip-256]`
for sequential S1 flow (fall-through in generated C; only `0BRANCH`, the
`LIT 0 !` branch idiom, `HALT` and error paths dispatch). Result: **near-negative
~1.05×** over P10E — `fib 25` ≈ 0.29 s, ≈ **2.9× R3**. Static dispatch sites
collapse 4,519 → 354 (~92%), but the CPU branch predictor was already absorbing
the indirect jumps for sequential flow, so runtime barely moves. The remaining
~2.9× is the work inside the operations and the remaining `M[sp]`/`M[rp]`
memory traffic — no single dominant lever remains. Correctness: 8 workloads
MATCH; 326/326 tests pass; frozen-S1 guard passes. Next: measured re-profiling
rather than another micro-optimisation.
Full detail: `FIB-OPT-P10F-FALLTHROUGH.md`, `FIB-OPT-P10F-RESULTS.md`.

### Closure-origin binding law + CASE (post-Alpha)

A review for "can CASE be ordinary Glon?" found CASE-as-Glon impossible on the
old runtime: turning a caller's block into a closure hit five general bugs
(shadowed params parsed as outer `T_BOUND`; literal func re-evaluated under
its own live activation mis-captured; closures in escaped closures and
dead-origin blocks read stale slots; factory promotion gave a snapshot copy and
clobbered the factory's `RV_CTX`; a fresh closure was swept by a GC triggered
by its own promotion). Fixed in the func/mkclosure/parser path only (fib hot
path untouched, +224 code cells); the law is in `GLON-ALPHA-LAWS.md` §4.
`case` is now pure Glon in `demo/shop/case.glon` (block conditions; RETURN in
an action returns from the action). It is not in `common.glon`: the shipped
bundles have no headroom (traffic.html is 506/511 forms per block; the G1E
image fills the loader heap). Tests: `r0_s1_case_tests.c`.

## 5. Milestones (branch / tag → commit)

In order:

| milestone | tag | commit |
|---|---|---|
| S1 substrate | `s1-frozen-v1` | `f90496c` |
| R0 evaluator + trapdoor | `r0-trapdoor-v2` | `9ce3d82` |
| debugger | `debugger-d1-frozen-v1` | `6d6c50c` |
| standalone WASM | `glon-w2-standalone-v1` | `0329df2` |
| M1 multitasking | `glon-m1-multitasking-v1` | `7e81134` |
| M2 GC | `glon-m2-gc-v1` | `f58870b` |
| M3A datatypes | `glon-m3a-datatypes-v1` | `48c7d81` |
| M3B genealogy | `glon-m3b-genealogy-v1` | `a04822f` |
| M3C STRING! | `glon-m3c-string-v1` | `393c0e2` |
| M3D BLOCK! | *(untagged)* | `f221b84` |
| P1 profiling | `fib-profile-p1` | `cb8f8c0` |
| P2 frames | `fib-opt-p2` | `6861194` |
| P3 contexts | `fib-opt-p3` | `67bb997` |
| P4 lexical | `fib-opt-p4` | `d8161b0` |
| P5 hash lookup | `fib-opt-p5` | `6a41848` |
| P6 profile | `fib-profile-p6` | `3219e42` |
| P6B compiler control | `fib-p6b-compiler-results` | `81b7d6d` |
| P7 density | `fib-p7-density-results` | `79a1be6` |
| P8 lazy hash | `fib-p8-lazy-hash-results` | `d40e6c8` |
| P9 dense frame | `fib-p9-frame-results` | `1282f0b` |
| P10A compiled S1 | `fib-p10a-compiled-s1-results` | `bf1edeb` |
| P10B registers | `fib-p10b-register-results` | `0ac3c46` |
| P10C HOST intrinsics | `fib-p10c-host-results` | `d1d0921` |
| P10D TOS cache | `fib-p10d-tos-results` | `c93e5db` |
| P10E TOS+NOS cache | `fib-p10e-nos-results` | `7bd42cb` |
| P10F fall-through | `fib-p10f-fallthrough-results` | *(this phase)* |
| Glon LaTeX v001–v003 (**deployed**: `/latex/` page) | *(untagged)* | `3bfabe9`, `6cdae85`, `e5df1a0` |
| GC worklist bound + fail-stop | *(untagged)* | `a1d0f8a` |
| `strings-ext.glon` optional string API | *(untagged)* | `96a0d13` |
| Pratt parser v004 (**experiment, not deployed**) | *(untagged)* | *(the commit adding `experiments/glon-pratt/`)* |
| Iterator vocabulary v001 (**experiment, not deployed**) | *(untagged)* | *(the commit adding `experiments/glon-iter/`)* |
| DOM-tree iterator v001 (**experiment, not deployed**) | *(untagged)* | `369a3f0` |
| Host-backed DOM and native `glon-web` link extraction (**experimental milestone, not deployed**) | *(untagged)* | *(the commit adding `experiments/glon-dom-links/`, `glon-dom-host/`, `glon-links-native/`)* |
| Optional async file I/O + bounded streaming (**experimental, not production**) | *(untagged)* | IO-1 `7adf057`, IO-2 `97b8d36`, IO-3 `72ff1ff` |
| HOST-boundary investigation (**design only**) | *(untagged)* | `43600bb` |
| MASM `s/find` (now `s/index-of`, GLON-VIEW-CORE-V2) + fused `io/u32` (**experimental, not production**) | *(untagged)* | MASM-1 `fac9b57`, IO-4 `24c10b2`, MASM-2 `4a054ec` |
| MASM `s/slice2` variable-length worker (**experimental, not production**) | *(untagged)* | `87a5ca7` |
| Cookbook 0004 original-path file replacement (**completed local integration, not deployed**) | *(untagged)* | *(this integration commit)* |
| HTTPS G1/G2/G3/G3A (**local experiments, not pushed**) | *(untagged)* | `d01dab5`, `c955523`, `9d943c7`, `546de49` |
| Glon Developer Preview 1 (**public alpha release preparation**) | `v0.1.0-alpha.1` | *(this release commit)* |
| Glon Developer Preview 1 correction (**public alpha.2 pre-release**) | `v0.1.0-alpha.2` | `5b4dee9` |
| Cross-platform native CI matrix (**verification infrastructure**) | *(CI branch)* | *(this commit)* |
| Windows LLC/LLP64 portability fixes (**verified locally with MSVC**) | *(CI branch)* | *(this commit)* |
| W5 native Windows file I/O and G3A persistence (**verified MSVC/MinGW**) | *(W5 branch)* | *(this commit)* |
| Glon Worlds K2 integration — M1 SQLite (**experimental, not deployed**) | *(untagged)* | inventory `ba328f8`, M1 `f33391a` |
| Glon Worlds K2 integration — M2 security (**experimental, not deployed**) | *(untagged)* | M2 `1acd99b` |
| Glon Worlds K2 integration — M3 HTTP/W5.7 app (**experimental, not deployed**) | *(untagged)* | M3 `d286727` |
| Glon Worlds K2 integration — M4 task-mode HTTP (**experimental, not deployed**) | *(untagged)* | M4 `8c39cab` |
| Glon Worlds K2 integration — M5 media/preview (**experimental, not deployed**) | *(untagged)* | M5 `3a3ec52` |
| Glon Worlds K2 integration — M6 bounded/VOCAB-1 (**experimental, not deployed**) | *(untagged)* | M6 `9f1c3cb` |
| Glon Worlds K2 integration — M7 qualification (**experimental, not deployed**) | *(untagged)* | M7 `c46ce31` |
| Glon Worlds K2 integration — M8 performance/recovery (**experimental, not deployed**) | *(untagged)* | M8 `70f1760` |
| Glon Worlds K2 integration — M9 JSON fast paths (**experimental, not deployed**) | *(untagged)* | M9 `8f79d3f` |
| Glon Worlds K2 integration — M10 stack recovery (**experimental, not deployed**) | *(untagged)* | M10 `a8bf386` |
| Glon Worlds K2 integration — M11A list limits (**experimental, not deployed**) | *(untagged)* | M11A `84a45e1` |
| Glon Worlds K2 integration — M11B UI pagination (**experimental, not deployed**) | *(untagged)* | M11B `de6d1ff` |
| Glon Worlds K2 integration — M12 release-candidate assessment (**experimental, not deployed**) | *(untagged)* | M12 `1146d55` |
| Glon Worlds W5.8 — four-tab administration UI (**experimental, not deployed**) | *(untagged)* | W5.8 `7ceac84` |
| Glon Worlds W5.9 — private one-to-one messages (**experimental, not deployed**) | *(untagged)* | W5.9 `538eb55` |
| GL-SAFETY1 checked arithmetic and block primitives (**research branch, not deployed**) | *(untagged)* | *(this commit)* |

**Glon Worlds K2 integration (2026-12-01, experimental).** The W5.7 K3
application is being moved onto the K2 common runtime one capability at a time
on `development/glon-worlds-k2-integration`, without replacing K2's HTTP
implementation or touching frozen S1 or production W5.7.3-hotfix.1. M1 adds
the optional SQLite host and vocabulary: `glon_sqlite.c/h` (bounded service,
opaque generation-checked handles, file-backend path confinement), a
`loop`-based `modules/sqlite.glon` (no per-element helper recursion),
`MODULES=sqlite` with automatic `loop`/`strings-ext` dependencies, and the
native take/reply driver and pump in `glon.c`. Verified on `server-https`:
C service tests and Glon acceptance pass, `MODULES=sqlite` and
`MODULES=file,sqlite` build warning-free, a disposable W5.7 `users.db` copy
reads and accepts a `messages` write, path escape is rejected, `verify-base`
and `check-frozen-s1` pass. Remaining code space at full K2 module load is
1,464 cells; SQLite-only is 4,954. M1 is complete and stopped for review
before M2. Report: internal engineering note `k2-m1-sqlite` (not part of this repository).

M2 adds the optional security host and vocabulary: `glon_sec.c/h`
(CSPRNG, SHA-256, scrypt, ct-eq, epoch seconds; bounded fields/outputs and a
64 MiB scrypt ceiling), a `loop`-based `modules/sec.glon` with no per-byte
recursion, `MODULES=sec` with automatic `loop`/`strings-ext` dependencies,
and the native/source take/reply driver plus a combined `drain_pre` that
polls security and SQLite until both queues are empty. Verified on
`server-https`: C primitive tests and the Glon acceptance (standard
SHA-256/scrypt vectors, randomness, ct-eq, time, `'busy`/`'stale-reply`) pass;
a W5.7-shaped auth chain (random salt -> scrypt 16384/8/1/32 -> ct-eq login ->
token SHA-256) passes; `MODULES=sec`, `MODULES=sqlite,sec` and
`MODULES=file,http,task,loop,sqlite,sec` build warning-free; SQLite M1 still
passes; one program uses sec and SQLite together; `verify-base` and
`check-frozen-s1` pass. Security adds 17 globals and ~898 loader cells but no
S1 code cells, so full-set code space is unchanged at 1,464 free. M2 is
complete and stopped for review before M3; the HTTP pre-response pump and
task-service draining remain M3/M4 work. Report:
internal engineering note `k2-m2-sec` (not part of this repository).

M3 makes the K2 synchronous HTTPS path run the W5.7 application: a seventh
`peer` dispatch field and `http/peer`, an optional pre-response service pump,
`http/current` kept alive through async callbacks and cleared by the host,
and `drain_runtime`, which alternates file, SQLite and security work until
none remains (the startup chain interleaves them). Verified on `server-https`:
the existing G1 HTTPS suite passes; a focused M3 suite proves async security
and SQLite callback completion, service error callbacks, handler SIN! -> 500,
`http/peer`, stale-request rejection and clean shutdown; the real W5.7 app
runs on a disposable database with homepage delivery, first registration,
both schema migrations, login, session, CSRF, authenticated post and
retrieval by two users, preserving IDs, URLs, schema and cookies. Security and
SQLite add 2 globals/sites and ~48 loader cells to the HTTP module load;
`file,http,task,loop,sqlite,sec` leaves 2,678 code cells, and the full load
set leaves 1,464. M3 is complete and stopped for review before M4; task-mode
HTTP, media and previews remain. Report:
internal engineering note `k2-m3-http` (not part of this repository).

M4 adds cooperative task-mode HTTP (H2A/H2B/H3E): a bounded bridge request
table, worker enqueue/wait, an interpreter-owner loop that spawns one task per
request, drains file/security/SQLite work and collects per-id responses, plus
`http/task-mode`, `http/task-run`, `http/take-response-for` and
`http/close-request`. The task-mode list walks use `loop/while`, and the M3
synchronous path remains the default. Verified on `server-https`: H3C and H3E
pass (method propagation, SQLite effects, overlap, failures, 3-slot capacity,
disconnects, after-response, bookkeeping); the real W5.7 app serves concurrent
registration, login, session refresh, posting, reads, CSRF/unauth failures,
disconnect and revocation on a disposable database (71 requests, 0 errors,
~41 MiB peak RSS). M1/M2/M3 acceptance, HTTPS G1 and `verify-base` still pass;
frozen S1 is unchanged. Task-mode vocabulary adds 10 globals, 7 sites and
~1,056 loader cells but no S1 code cells; the full load set leaves 1,464 code
cells. W5.7's single-flight security 503 is preserved and retried by clients.
M4 is complete and stopped for review before M5; media and previews remain.
Report: internal engineering note `k2-m4-tasks` (not part of this repository).

M5 adds bounded media and link previews: `glon_media.c/h` (2 MiB uploads,
1 GiB quota, per-user pending/active/rate limits, one-time tokens, image
validation, atomic storage, streaming delivery, no managed-heap body) and
`glon_preview.c/h` (http/https only, public-address checks, DNS pinned with
CURLOPT_RESOLVE, revalidated redirects, 256 KiB page/2 MiB image caps, 5 s
timeout, OG image stored via media). The HTTP host gains the upload route,
X-Glon-Media*/X-Glon-Preview response hooks, media/preview init/shutdown and a
token-redacting access log; the CLI gains --media-quota, --http-log* and the
test-only preview loopback switch. Verified on disposable fixtures:
W5.4A_MEDIA PASS (valid/invalid uploads, size/chunked limits, single-use
tokens, interrupted uploads, per-user and quota limits, CSRF/auth, concurrent
uploads, two-client delivery, access-log redaction, restart persistence);
W5.4B_PREVIEW PASS (metadata, OG image, bounding, caching, redirects,
SSRF/private/loopback/protocol/credential/timeout, slow-preview isolation,
concurrency, restart); W5.4_HOST_LIMIT PASS. M1-M4 regressions, verify-base
and frozen S1 pass. Media/preview are native C and add no Globals/sites/code
words; the full load set remains 1,464 code cells and ~25,706 loader cells.
Peak RSS is ~42-43 MiB. Report:
internal engineering note `k2-m5-media-preview` (not part of this repository).

M6 forks the W5.7 app into `examples/glon-worlds-g3b` and removes the
synchronous per-element/per-byte recursion: parse-id, page-reverse,
lines-json, scan-lines, excerpt-lead, auth-blank?, blank?, parse-int and
digits-end now use loop/while; the SQLite list walks and asset reader remain
async-tail recursions with constant stack. `modules/web.glon` takes K3's
bounded form decoder and loops find-byte-slow, ci-loop, form-check-loop and
form-scan, fixing the 1000-byte query crash and malformed `%zz`. A static
VOCAB-1 audit finds no cross-source set-word writes. All remaining W5.7
suites pass: registration/groups, invitations, UI, cache, phase B, schema,
storage and PWA. M6 boundary tests pass (1024/1025-byte messages, 1000-byte
and 200-separator queries, task depth vs loop/repeat 5000). M1-M5 regressions,
verify-base and frozen S1 pass. The full W5.7 load is globals=482/512,
sites=978/1024, code_free=1312, loader=99,297/500,000, rs_peak=770; peak RSS
~35-43 MiB. M6 is complete and stopped for review before M7; capacity is the
main remaining risk. Report:
internal engineering note `k2-m6-vocab1-bounded` (not part of this repository).

M7 adds reliability qualification and a verified transport fix: CivetWeb
`tcp_nodelay` (a tiny HTTPS app drops from 46 ms to 0.9 ms/request; the app
remains host-service bound). The M7 harness runs bounded sequential and
concurrent W5.7 workloads with auth, groups, messages, media and preview.
Measured: 10,000 mixed sequential items (10,760 HTTP, 10,510 completed,
0 errors) in 1,561.8 s, ~6.4/s; 1,000 concurrent (4 workers, 0 errors,
~6.9/s); 2,000 light auth reads at 20.7/s. DB integrity, no orphan listener,
no task-slot leak; peak RSS 40.1/36.5/36.4 MiB. Capacity is unchanged
(globals 482/512, sites 978/1024, code_free 1312, loader 99,297). Task-depth
classification: the simple recovery is 10/10 SIN!, but post-SIN introspection
is 10/10 machine fail-stop and is not counted as recovery. A 100k run was
considered and deferred (projected ~80 min light, ~4.3 h mixed). Qualification:
conditionally verified for bounded development use, **not production-ready**
(throughput ~7/s mixed, unproven RSS plateau, no 100k evidence, 30/46 cells of
headroom). Report:
internal engineering note `k2-m7-qualification` (not part of this repository).

M8 profiles the W5.7 request path with minimal handlers on the same transport:
HTTP/task floor 2.9 ms, SQLite SELECT 1 4.8 ms, sec SHA-256 3.0 ms,
sec+hex 14.8 ms, JSON decode 84.3 ms for a 30-byte document, JSON encode
4.0 ms, file 1 B 12.5 ms and a 64 KiB 4 KiB-chunk `s/+` fold 493 ms.  JSON
decode is the principal per-request cost; reads/posts dominate the mixed
workload.  A verified fix replaces the O(n^2) static-file `s/+` fold with a
chunk list flattened once by the host: controlled 1k mixed 5.5 -> 6.5 req/s,
homepage p50 578 -> 204 ms, p95 524 -> 405 ms; capacity stays
globals 482/512, sites 978/1024, code_free 1312 (loader 99,313).  The
sec/hex pair-table experiment (16.5 -> 13.5 ms) was reverted because it cost
three of the 30 free globals.  Task-depth recovery: simple catch is 10/10
SIN!, post-catch introspection is 10/10 machine fail-stop (a second
exhaustion with no judge left); the verified mitigation is to end/unwind,
and a task-level stack-exhausted trampoline or reserved guard headroom is
proposed but not implemented.  All M1-M7 suites, verify-base and frozen S1
pass; binaries are unchanged (preview `64b8e697...`).  Report:
internal engineering note `k2-m8-performance` (not part of this repository).

M9 profiles JSON decoding by document shape and adds safe generic scalar fast
paths inside the existing J2 state machine: escape-free strings are one span,
and positive integers of at most nine digits followed by a JSON delimiter are
converted directly; every other shape falls back to the reference
`parse-string-loop`/`parse-number-generic`, preserving error ids and limits.
Controlled before/after: exact 30-byte 82.7 -> 76.8 ms; flat objects
15.7 -> 12.2 ms; login/post 18.2/12.7 -> 15.7/10.8; array 99.8 -> 82.0;
HTTP decode 84.3 -> 76.5 ms.  The exact document remains container-bound.
Capacity: globals 486/512, sites 981/1024, code_free 1312 (unchanged), loader
99,953.  json-test and all M1-M8 suites pass; frozen S1 unchanged.  A local
j/while loop (~10%, ~778 code cells) and a strict flat-object fast path were
considered but not committed.  Report:
internal engineering note `k2-m9-json` (not part of this repository).

M10 investigated task stack-exhaustion recovery and made **no runtime change**.
The M7/M8 "post-SIN introspection fail-stop" was a test defect: `mold` is not a
Glon word, and the same word-lookup fail-stop occurs in a shallow task.  The
existing guard -> `SIN! [machine stack-exhausted reason]` ->
RAISE-UNWIND-to-nearest-judge path restores both stacks before landing; the
task module and HTTP owner then answer 500 and continue.  Verified 20 repeated
exhaustions per task, 300 sequential and 120 concurrent HTTP exhaustions
(40 each exhausting/normal/SQLite, 0 errors), first-response ownership, 5
client aborts, and SQLite use after exhaustion.  Capacity unchanged: globals
486/512, sites 981/1024, code_free 1312, loader 99,953; binaries byte-identical
(preview 699,024 B `64b8e697...`, media 631,608 B `f589886a...`).  A task
trampoline and larger guards were rejected; main-world service-callback
exhaustion remains a fail-stop and needs a separate callback/task-affinity
design.  Report: internal engineering note `k2-m10-stack` (not part of this repository).

M11A fixed the list-limit risk found by the M11 read-only audit.  Four W5.7
main-world callbacks (groups, group members, admin users, invitations) could
raise an uncaught `SIN! [json too-many-items 32]` at the 33rd row.  They now
serve conventional 32-row pages via a page-aligned `offset`, detect a 33rd SQL
row with `LIMIT 33 OFFSET ?`, return HTTP 200 with a bounded `has_more` boolean
(no 413 merely because more pages exist), and wrap callback
`json/decode`/`json/encode` in `judge`; empty decoded arrays are normalised to
`json/array none`.  The generic `json/max-items = 32` is unchanged.  Verified
with 0, 1, 32, 33 and 64 distinct records for each route, `offset=0/32/64`,
admin and member routes, complete coverage with no duplicates or omissions,
user search narrowing, W5.7 registration/invitations/compat, and the M1-M10
regressions.  Capacity: globals 486/512, sites 993/1024 (+12), code_free 1312
(unchanged), loader 102,033 (+2,080), rs_peak 770; M11A peak RSS 41,180 KiB; C
binaries unchanged.  Report:
internal engineering note `k2-m11a-list-limits` (not part of this repository).

M11B makes the shared W5.7 web UI consume the 32-row pages.  `index.html` stays
byte-identical to the PWA shell copy; pagination lives in `app-admin.js`
(loaded by both shells) and pages groups, members, registered users and
invitations with Previous/Next, using `offset` and `has_more`.  Previous is
disabled at page 0, Next when `has_more=false`; search terms and selected groups
are preserved; empty/error states use the existing UI messages.  Verified with
0/1/32/33/64 records per list, forward/back, search, selected-group
preservation and error recovery (138 UI checks), plus W5.7 UI/registration/
invitations/compat, M11A and M10.  Assets: index 65,424 B unchanged;
app-admin.js 12,934 -> 19,853 B; app.css 15,892 -> 15,954 B.  No Glon capacity
change.  Report: internal engineering note `k2-m11b-ui` (not part of this repository).

M12 is the release-candidate assessment.  The clean checkout at `1146d55`
passes the full 35-step native CI suite, the K2/W5.7 application suites
(registration, invitations, UI, cache, phase B, schema, storage, PWA, M1-M11B),
and 1,000-request mixed endurance.  Two test-facing corrections were needed:
the G3A targets now include `loop` (K2 `web.glon` requires it), and the JSON J2
F5 depth guard was widened from 16 to 32 cells for the accepted M9 fast path
(measured 136 vs 128; no per-string recursion).  Endurance: 1000 sequential
7.4 req/s p50 102.3 ms peak RSS 38.3 MiB; 1000 concurrent/4 8.4 req/s p50
421.7 ms peak 40.4 MiB; zero errors, DB integrity and no orphan.  Clean full-app
load: globals 486/512 (26 free), sites 993/1024 (31 free), code_free 1312,
loader 102,033, rs_peak 770.  Verdict: **CONDITIONAL** for public release;
material blockers are real-browser/PWA verification, K3 client compatibility
with the paginated list API, and remaining endurance/headroom review.
Report: internal engineering note `k2-m12-rc` (not part of this repository).

W5.8 replaced the long administration scroll with compact Groups, Members,
Users and Invitations tabs in the shared `app-admin.js`; `index.html` and the
PWA shell copy stay byte-identical.  Create Group and Create Invitation forms
are collapsed behind buttons, the admin Groups tab has its own paged group
list and selection, and the existing M11A/M11B pagers, search, permissions and
error messages are retained.  Verified by the real-script DOM harness (157
checks, including tab visibility/forms/group selection) and W5.7 UI/
registration/invitations/compat, M11A and M11B.  Assets: app-admin.js
19,853 -> 27,315 B; app.css 15,954 -> 17,610 B; Glon capacity unchanged
(486/512 globals, 993/1024 sites, code_free 1312, loader 102,033).  No real
browser or screenshots were available; visual verification remains pending.
W5.9 adds application-level one-to-one private messages without a second
message engine.  A conversation is a reserved two-member group
(`@pm-<low-id>-<high-id>`); the existing message, reply and media paths keep
their membership checks, so only the two participants can list, read, post or
fetch attachments.  `GET /api/groups?pm=1` lists conversations by the other
participant's display name, `POST /api/groups {"action":"pm","username":...}`
opens/creates the deterministic pair, and a startup trigger adds exactly the
two members.  Normal/admin group lists, admin user lists and member listings
hide or refuse `@pm-` groups; administrators get no automatic access.  The
shared `app-admin.js` injects the sidebar PRIVATE MESSAGES section, New form
and `@pm username` navigation command, reusing the existing rendering,
Markdown, replies, images and polling; `index.html` and the PWA shell copy stay
byte-identical.  Verified by the new three-user W5.9 suite (privacy, reversed
order, duplicate prevention, replies, attachments, malformed input, CSRF,
restart, logout/login, admin non-access), the 177-check DOM harness, W5.7
UI/registration/invitations/compat, M11A/M11B and W5.8; frozen S1 unchanged.
Capacity: 486/512 globals, 1,016/1,024 sites (8 free), code_free 1312,
loader 105,697, rs_peak 770; app-admin.js 27,315 -> 38,331 B, app.css
17,610 -> 19,063 B, server.glon 180,637 -> 188,574 B.  No real browser or
screenshots were available; visual verification remains pending.  No live
deployment.

**Structured unbound-word errors (2026-12-03, issue #10).** On the isolated
`investigation/issue10-unbound` branch (runtime `5d5890d`, tests `6d0da3a`,
docs `2d3ba90`), value-mode `LOOKUP` raises
`SIN! [unbound-word <word> none]` through the existing `RAISE-UNWIND` path;
WORD, GET-WORD and the prelude `get` share it, while SET's address-mode
lookup keeps the internal `-1` sentinel. Other machine-integrity failures
remain fatal; the pre-existing M1 task stack-exhaustion rule is unchanged
(catchable for the task, while task data-stack underflow remains fatal). The
issue #10 suite is integrated as `make issue10-test` (10 constrained core +
4 server-https task scenarios); `make test`, `make host-test`,
`make kernel-test`, the WASM suites and `scripts/worlds-test.sh` pass; frozen
S1 is unchanged.
Generated code grows 12,891 -> 12,926 cells (+35), free 64K code 3,237 ->
3,202; server-https full Worlds binary 699,008 -> 699,240 B (+232; no-preview 631,592 -> 631,824); globals stay 22/256.
No push, merge or deployment.

**Optional I/O and MASM track (experiments, not deployed).** IO-1 through
MASM-3 are local branches/worktrees. Frozen S1, the HOST table, parser,
evaluator, GC, M1 and IO-3 are unchanged. MASM-3 found that ~72% of the
remaining 1 MiB no-match callback opcodes are in the GC region, and that adding
ten unused helper closures raises GC work by 26% with identical allocations.
`s/slice2` is 2.9–3.2× faster than its ordinary reference standalone and,
with a zero-carry direct-write composition, improves matched/boundary streaming
by 8–10% at 1 MiB; no-match is neutral. Worker polling (IO-5) and request-path
allocation remain. See `docs/design/GLON-MASM-VOCABULARY-ACCELERATION-3.md` and
`experiments/masm3/`.

**Cookbook 0004 completed (local integration).** The optional file service now
supports safe original-path replacement through general `temp-open`/`commit`/
`discard` host operations and reusable `s/replace-first`,
`stream/replace-first-to` and `file/replace-first` vocabulary. It creates an
exclusive same-directory temp, preserves source permission bits at commit,
detects stale sources, and atomically renames only after successful read/write/
close. It is not power-loss durable (no fsync) and does not preserve ownership/
ACLs/timestamps; hard links other than the replaced path keep old content.
MASM-1 search and MASM-2 u32 are integrated; MASM-3 is not. See
`docs/design/GLON-COOKBOOK-FILE-REPLACEMENT.md`.

**Glon LaTeX milestone (2026-11-06/07).** What is deployed and what is
experimental are different things:
- **Deployed** (GitHub Pages `/latex/`): the `l/` LaTeX vocabulary in Glon
  (v001), Chris Ross-Gill's `math.test.reb` figures rendered through KaTeX
  (v002), and the infix-to-Glon translator **written in JavaScript**
  (`web/infix.js`, v003). The page runs Glon in WASM; CI tests it on every
  publish.
- **Experimental, not deployed:** Pratt v004 (`experiments/glon-pratt/`), an
  infix parser written in Glon itself. It handles only a **subset** of v003's
  grammar (names, numbers, parentheses, unary minus, `+ - * / ^`), matches
  `infix.js` exactly on that subset (40 fixtures, 1,500 WASM differential
  checks), and is **not** a replacement for v003: it parses none of Chris's 17
  figures, and its limits under the 64K map are small (25-term chains, 15
  parenthesis levels, a 160-byte input cap). Its files are frozen by
  `FROZEN.sha256`. Its `s/span` is a byte-set scanner, which the standard
  `strings-ext.glon` calls `s/scan-set`; the standard `s/span` extracts a
  range.

## 6. Lessons learned

- The frozen substrate keeps proving sufficient: every milestone (debugger,
  tasks, GC, datatypes, four optimisation phases) landed with **zero** new S1
  primitives.
- Allocation/GC was removable from Fibonacci first (P2/P3); name resolution was
  next — lexical (P4, `T_BOUND`) and dynamic (P5, per-context hash index) are now
  both gone from the hot path.
- Fib is a microscope, not a specification: tiny one-binding contexts hide the
  win from lexical-slot access; a fixed cap-sized hash index is O(1) for the
  global scan but costs 33–43% more context memory.
- Stack sizing is real infrastructure: P3's context-on-return-stack forced the
  M1 task arena to be enlarged (see `FIB-OPT-P3-CONTEXTS.md`); P5's 64-cell
  context still fits the 30-deep multitasking regression.

## 7. Roadmap

```text
P5 complete
    ↓
profile current runtime
    ↓
choose next optimisation from evidence
    ↓
broader benchmark suite
    ↓
minimal browser/runtime surface
    ↓
Glon Shop
    ↓
programming-model experiments
       ├─ objects
       ├─ reactive/dataflow
       ├─ FBP
       ├─ actors
       └─ tuple-space / distributed Glon
```

- P4 and P5 are complete and retained; `fib-opt-p5` is the current optimisation
  baseline. P6 (`fib-profile-p6`) is a completed diagnostic phase; P6B
  (`fib-profile-p6b-compiler`) is a completed compiler-control phase; P7
  (`fib-opt-p7-density`) and P8 (`fib-opt-p8-lazy-ctx`) are completed evaluator-
  density phases.
- P6 profiled the remaining cost: 1.1B S1 opcode dispatches / 4560 per fib call,
  dominated by the memory-mapped register-access idiom (LIT/`@`/`!` = 76%) and
  HOST arithmetic (15%). P6B then measured the C-compiler factor alone: normal
  `-O2` removes ~2.1× (8.54 s → 4.00 s) — the opcode switch was already a jump
  table at `-O0`, so the win is register promotion + HOST inlining. P7 then
  densified the evaluator itself (tail-calls, dense `reduce`, dispatch
  reordering): −7.5% instructions (1.107B → 1.024B, 4560 → 4216 ops/call) and
  ~1.37× faster at `-O2`, with no S1 change. P8 then made the activation hash
  index threshold-lazy (`HASH_MIN = 4`): −9.5% instructions (1.024B → 926M,
  4216 → 3814 ops/call) by eliminating per-activation hash zeroing/insert for
  small contexts. P9 then densified the frame save/restore (fixed-offset field
  stores + one RP adjustment): −0.94% instructions (926M → 917M, 3814 → 3778
  ops/call) with no timing change — a negative result showing the `>R` RP
  traffic was not the bottleneck. **Conclusion: further interpreter-density
  passes will not change the performance class; the next experiment should
  compile the frozen S1 stream** (eliminate the `s1_run` switch dispatch and
  lower the memory-mapped registers to native code).
- P10A (`fib-opt-p10a-compiled-s1`) then measured that exact cost: a mechanical
  computed-goto compilation of the frozen S1 stream (memory-mapped registers
  and HOST untouched) is **~2.4× faster** — the interpreted layer (opcode fetch
  + decode + switch) costs ~2.4×. Compiled `fib 25` ≈ 1.8 s ≈ 18× R3. The
  remaining ~18× is the memory-mapped-register access + HOST dispatch +
  evaluator amplification, so the next experiment is **P10B register promotion
  + HOST intrinsic expansion** on top of the compiled-S1 baseline.
- P10B (`fib-opt-p10b-registers`) then promoted `IP`/`SP`/`RP` to C locals in
  the compiled path: **~5× faster than P10A**, `fib 25` ≈ 0.43 s ≈ **4.3× R3**.
  The memory-mapped register traffic was the dominant remaining cost after
  dispatch removal.   HOST (142.9M dispatches, unchanged) now dominates — the
  next experiment is **P10C HOST intrinsic expansion**.
- P10C (`fib-opt-p10c-host`) then lowered the pure arithmetic HOST ops inline:
  **no speedup (~1.0×)** — HOST dispatch was not the bottleneck; the remaining
  ~3.8× R3 gap is the data/return-stack cell memory traffic and the
  per-instruction computed-goto. P10D (`fib-opt-p10d-tos`) then cached the top
  data-stack cell: **~1.32×** (0.31 s, ~3.1× R3), a modest win. Next experiment:
  **P10E two-cell TOS/NOS caching** and/or **computed-goto elimination**.
- Continue the rule: **one architectural performance hypothesis per phase.**
- Compiled-S1 performance path: interpreted ~4.3 s → P10A ~2.0 s (dispatch
  removal 2.4×) → P10B ~0.43 s (register promotion ~5×) → P10C ~0.41 s
  (HOST inlining ~1.0×, negative) → P10D ~0.31 s (TOS cache 1.32×) → P10E
  ~0.29 s (TOS+NOS 1.08×) → P10F ~0.29 s (fall-through 1.05×, near-negative).
  Remaining ~2.9× R3 is spread across the operations themselves and the
  remaining `M[sp]`/`M[rp]` memory traffic — no single dominant lever; the
  compiled-S1 backend has reached diminishing returns on each isolated axis.
- The broader benchmark suite is: Fibonacci (recursion/call overhead), tight
  loop (evaluator/branch overhead), counter closure (captured mutation),
  block/list traversal (managed data), parser workload
  (parsing/backtracking/lookup), task ping-pong (context-switch cost).
- Distributed Glon is an architectural/research target, not a replacement for
  the nearer Glon Shop work.

## 8. Architectural headroom — multiple computational models

Glon need not commit to a single programming model. Different models may suit
different classes of problem and should be constructible **above the same frozen
substrate**.

Candidate models: ordinary procedural/functional Glon; objects/prototypes/
structured data; reactive programming; dataflow; flow-based programming (FBP);
actors/message passing; CSP/channel-style systems; tuple-space/blackboard
coordination; distributed agent systems; domain-specific dialects. These are not
mutually exclusive and may coexist in one application.

Likely fits: ordinary Glon for algorithms/glue; objects for domain state;
reactive/dataflow for GUI state; FBP for pipelines; green tasks for local
asynchronous work; the tuple space for distributed coordination; contracts for
subsystem boundaries; HOST for external machinery.

Principle: **choose the computational model to fit the problem, not one model
imposed by the language designer.** An open research goal is to test how many
such models express cleanly without modifying S1.

Related principles (see `docs/distributed-glon-agents.md`):

- **A shared space without contracts permits coordination but not reliable
  governance. Contracts define what may be exchanged, who may act, what
  completion means, and what authority is granted.**
- **Distributed Glon separates computational semantics from transport topology:
  a Glon program expresses the work and its contract; HOST determines whether
  the participant is local, remote, CPU, GPU, Jetson or another machine.**
- **The BBS was the naturally evolved prototype; structured tuple-space
  coordination is the deliberate design.**

## 9. Distributed Glon (design direction)

The same philosophy that permits several computational models above one frozen
local substrate can permit many Glon instances to cooperate above an abstract
distributed coordination space. The minimal shared-space operations are
`put`/`take`/`read`/`watch` (publish, atomically claim, observe, react), with
claim/lease semantics for failure recovery, capability-limited federation rather
than unrestricted trust, and contracts (data/behavioural/security) as the
mandatory boundary between otherwise-independent computational models. Not yet
implemented — see `docs/distributed-glon-agents.md` for the full design.

## 10. Glon Shop application target

Post-optimisation application target: **Glon Shop**, a small browser shop
demonstrating a persistent Glon/S1 WASM interpreter.

```text
browser
    ↓
persistent Glon/S1 WASM
    ↓
Glon shop logic / small web dialect
    ↓
thin HOST/JavaScript bridge
    ↓
DOM / fetch / history / browser events
    ↓
small HTTP API
    ↓
optional DynamoDB / backend database
```

Primary demonstrations: instantiate Glon/S1 WASM once; fetch/display a product
catalogue; product detail; cart; cart persists in Glon state while navigating;
partial-page navigation; browser events invoke Glon behaviour; async fetch can
suspend/resume Glon execution; simple order submission; JavaScript restricted
to thin HOST bridging.

Browser machinery stays in the browser — do not implement in Glon unless
justified: DOM engine, HTML parser, virtual DOM, HTTP stack, TLS, a JavaScript
clone, or a database engine. Likely missing application-facing facilities:
richer UTF-8/string ops, binary values later, collection conveniences, JSON,
URL handling, a fetch bridge, a small DOM bridge, an event bridge,
history/navigation.

Principle: **let the shop reveal what Glon actually needs rather than adding
language facilities speculatively.** Full specification: `docs/glon-shop-product-spec.md`.

## 11. Detailed documents

- `README.md` — project intro.
- `DESIGN.md` — normative design principles (the Substrate Principle; the
  persistent interpreter/application model).
- `R0-S1-PHASE1.md`, `R0-S1-RESULTS.md`, `R0-ARCHITECTURE.md` — R0-on-S1.
- `M1-MULTITASKING-RESULTS.md`, `M2-GC-DESIGN.md`, `M3-DATATYPE-DESIGN.md`,
  `M3D-MANAGED-BLOCK-DESIGN.md`, `DEBUGGER-D1-*.md`, `W2-STANDALONE-WASM-RESULTS.md`
  — milestone design/results.
- `FIB-PROFILE-P1.md`, `FIB-OPT-P2-FRAMES.md`, `FIB-OPT-P3-CONTEXTS.md` —
  optimisation phases.
- `FIB-OPT-P4-LEX.md`, `FIB-OPT-P4-RESULTS.md` — P4.
- `FIB-OPT-P5-HASH-LOOKUP.md`, `FIB-OPT-P5-RESULTS.md` — P5 (current baseline).
- `FIB-OPT-P6-PROFILE.md` — P6 diagnostic profile (where the ~9 s goes).
- `FIB-OPT-P6B-COMPILER.md` — P6B compiler-optimisation control (the `-O` factor).
- `FIB-OPT-P7-DENSITY.md`, `FIB-OPT-P7-RESULTS.md` — P7 evaluator-density pass.
- `FIB-OPT-P8-LAZY-HASH.md`, `FIB-OPT-P8-RESULTS.md` — P8 lazy activation hash.
- `FIB-OPT-P9-FRAMES.md`, `FIB-OPT-P9-RESULTS.md` — P9 dense activation frame.
- `FIB-OPT-P10A-COMPILED-S1.md`, `FIB-OPT-P10A-RESULTS.md` — P10A compiled-S1 baseline.
- `FIB-OPT-P10B-REGISTERS.md`, `FIB-OPT-P10B-RESULTS.md` — P10B register promotion.
- `FIB-OPT-P10C-HOST.md`, `FIB-OPT-P10C-RESULTS.md` — P10C HOST intrinsic expansion.
- `FIB-OPT-P10D-TOS.md`, `FIB-OPT-P10D-RESULTS.md` — P10D single TOS cache.
- `FIB-OPT-P10E-NOS.md`, `FIB-OPT-P10E-RESULTS.md` — P10E two-cell TOS+NOS cache.
- `FIB-OPT-P10F-FALLTHROUGH.md`, `FIB-OPT-P10F-RESULTS.md` — P10F sequential fall-through.
- `R3-FIB-COMPARISON.md` — local Rebol3 vs Glon P5 Fibonacci benchmark.
- `GLON-ARCHITECTURE-MEMORY.md` — architectural decisions, measurements and
  proposals (the memory map, capacities, vocabularies and experiments).
- `docs/design/GLON-MASM-VOCABULARY-ACCELERATION-3.md` — MASM-3 profile,
  `s/slice2` variable-length worker, allocation/GC findings and streaming
  benchmarks; implementation and tests in `experiments/masm3/`.
- `GLON-VIEW-CORE-CODECAP.md` — 2026-11-28: desktop-256k/1m/4m `CODE_CAP`
  16,384 -> 17,408 (code 16,896 cells, main return stack 7,168, recursion
  limit 84 -> 73); Intent stack with the checked `block-set!` 10 -> 1,034 code
  cells free; `make code-capacity-check`; range 16,384-20,480 measured.
- `research/runtime-safety/GL-SAFETY1-report.md` — 2026-12-21: checked
  ordinary Glon arithmetic/block primitives on `fix/glon-checked-arithmetic-blocks`
  (from W5.10 `f9a4bb1`); structured SIN! semantics, compatibility/capacity
  measurements (runtime 12,926 -> 13,000 cells, libraries -74 cells, tuple-space
  workload unchanged), tests and residual limits.
- `GLON-VIEW-CORE-V5.md` — 2026-11-28: cross-platform verification at
  ff39c17b. WASM 11/11 (standalone rule links r0_s1_g1a.c); HTTPS G1-G3A
  pass on the integrated core with libssl-dev (server SYM_CAP 512 -> 1,024:
  decorated locals, G3A needs 638 symbols); vocabulary forward references and
  deep adoption fixed; CI native suite 22/22 on Linux; test-c1-accept 25/25
  from a clean worktree. Windows/macOS/ARM64 CI not run (needs a push).
- `GLON-VIEW-CORE-V4.md` — 2026-11-28: unified core acceptance at 97b0fcd0.
  make -C view test-c1-accept PASS 25/25; root, View, ASan, Kaka, patrol,
  JSON / file modules pass; WASM 10/11 as on C2 (after the no-libc shim);
  Glon Worlds GlonBot 51/51 on the integrated core. HTTPS, Windows and
  Android are blocked here (no OpenSSL headers / MinGW / NDK). Stopped
  for review.
- `GLON-VIEW-CORE-V3.md` — 2026-11-28: View, VID, Intent, components,
  layouts and native windows on C2 (staged commits 02f008b2..5e664e30), with
  the checked `block-set!` and the internal `block-set-raw!`; after the
  desktop `CODE_CAP` change (`GLON-VIEW-CORE-CODECAP.md`) and the `r0_s1.h` M
  declaration fix. `make -C view test-c1-accept`: PASS, 22/22. Code headroom
  1,034 cells; return-stack peak 4,124 / 7,168. SDL dummy only; no WSLg run.
- `GLON-VIEW-CORE-V2.md` — 2026-11-27, `integration/c2-view`: C2's
  two-argument search is `s/index-of` (the shared `s/find s i p` unchanged);
  `modules/strings.glon` and `file-replace.glon` as `s` members
  (`io-file-inplace-test` 36/36); static lexical-binding and duplicate audit
  (`make library-audit`); the shared `block-set!` refuses a managed value
  stored into a literal block (`make literal-store-check`), `list.glon` uses
  `block-set-raw!`. No runtime change.
- `GLON-VIEW-CORE-V1.md` — 2026-11-27, branch `integration/c2-view` from C2
  `4dcae2aa`: SITE-1 (a declared `SITES`/`SITE_CAP` profile region), the
  MEM-2/3/5 allocator and collector optimisations, INTENT-7's hashed
  set-word search on C2's fixed-radix hash, the parser block-capacity fix
  and GLON-VOCAB-1 (`GLON-VOCAB-1.md`: lexical set-words, loader-level
  vocabularies, the `s/` and `n/` vocabularies), ported from `glon-gui-f2`;
  tests and measurements in 64K/1M/4M. Open: C2 `s/` code outside the `s`
  vocabulary (`io-file-inplace-test`), the literal-block GC hazard
  (`make literal-block-gc-check`).
- `docs/design/GLON-COOKBOOK-FILE-REPLACEMENT.md` — completed Cookbook 0004
  original-path replacement, protocol v2, reusable vocabulary, tests and
  performance; sources in `modules/file-replace.glon`,
  `modules/file-atomic.glon` and `tests/io-file/inplace_replacement.py`.
- `GLON-EXECUTION-ARCHITECTURE.md` — 2026-11-10 investigation of where
  execution complexity resides (evaluator, GC, primitive set, assembler and
  host integration), with its measurement tools in
  `experiments/glon-execution-architecture/`. Candidate changes are kept
  separate in `GLON-EXECUTION-ARCHITECTURE-PROPOSALS.md`.
- `experiments/glon-latex/` — the deployed LaTeX vocabulary and `/latex/` page.
- `experiments/glon-pratt/GLON-PRATT-V004.md` — the Pratt parser experiment.
- `experiments/glon-iter/GLON-ITER-V001.md` — the iterator vocabulary
  experiment (`it/`, and an `lx/` lexer that matches v004's tokens).
- `experiments/glon-dom/GLON-DOM-V001.md` — the DOM-tree event iterator
  experiment (`dom/walk`, `it/close`), on the `it/` protocol.
- `experiments/glon-dom-links/README.md` — link extraction over `dom/walk`
  (`lk/`, `lb/`).
- `experiments/glon-dom-host/REPORT.md` — the host-backed DOM walker (`hw/`) and
  the browser host.
- `experiments/glon-links-native/README.md` — `glon-web`: a native Glon program
  prints a real page's hyperlinks (libcurl, libxml2).
- `experiments/selfhost/README.md` — everything that belongs to building Glon, made
  without Python and from a source archive without Git history (S1 of the self-hosting
  work; experimental, December 2026). Python stays for tests, studies and packaging.
- `docs/glon-shop-product-spec.md` — Glon Shop (browser/shop application target).
- `docs/distributed-glon-agents.md` — distributed/federated agent architecture.
