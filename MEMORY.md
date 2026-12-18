# GLON / S1 — Project Memory

Canonical transfer-memory document. Compact orientation for a new session; the
detailed documents remain authoritative for their own subjects and are linked
at the bottom. Do not treat this file as a substitute for the source or the
detailed reports.

- `docs/design/GL-LANGUAGES-TEACHER-UI-01.md` — 2026-12-17, branch
  `teacher-ui-01` from accepted Pilot-12 baseline `b27f422`: separate candidate
  overlay `docs/design/teacher-ui-01/candidate/` with a responsive four-section
  teacher UI (`teacher.html`: Overview, Students, Classes, Progress) for
  hundreds/thousands of students: server-side search/filters/sorting/pagination
  25/50/100, single Manage button, detail drawer for edit/password reset/
  disable-enable/primary class assign-end/supplementary grant-revoke with
  explicit confirmations, concise course names, and classic `progress.html`
  fallback retained. Additive, backward-compatible `GET /api/teacher/students`
  and `/api/teacher/progress` query parameters (`q`, `course_id`, `sort`,
  `order`, `page`, `per_page`) with matching additive response metadata, no
  schema migration and no bulk modification; per-row SQLite JSON + nested
  response body at 100/500/1000 synthetic students gives ~47–134 ms median
  endpoint calls and ~21.6–22.9 MiB server RSS. Tests: 170 API checks and
  desktop/mobile browser acceptance pass with 0 console/page errors; screenshots
  and raw metrics in `docs/design/teacher-ui-01/evidence/`; prepared additive
  root Caddy snippet/helper for `/experimental/teacher-ui-01/` pending operator
  SIGUSR1 activation. Isolated preview `/var/tmp/glon-teacher-ui-01-preview`
  (9501/9503, 1000 synthetic students; isolation 455 mutable/5109 shared,
  problems []); accepted Pilot-12 candidate SHA256SUMS and frozen S1 unchanged;
  no production or live-service change.
- `docs/design/GL-LANGUAGES-MANDARIN-RELEASE-01.md` — 2026-12-18, branch
  `mandarin-release-01` (`6994c1c`): production Mandarin edition confirmed
  beginner-only (4 lessons); prepared content-only release candidate
  (`docs/design/mandarin-release-01/candidate/`, build
  `20261218-mandarin-release-01`, root Pilot-12 unchanged) with all 48 lessons
  (4 preserved beginner + 44 FSI 25–30 intermediate), 1,862 cards, 404 targets,
  920 lexicon entries, 2,531 audio entries (1,196 shared Cantonese + 1,335
  Mandarin narration), 1,195 root hard-linked shared recordings, 173 reused
  beginner narration files, 1,162 new narration copies, and one verified
  existing shared clip copied into the edition audio only (English root audio
  unchanged). Only four edition-local build/cache metadata shell files change
  (build id bump); account/runtime/SQLite/teacher/English untouched. Added
  fail-closed deploy/rollback/recovery tooling and 42 static/rehearsal + 47
  browser/audio/SW checks on isolated copies; no production deployment/merge;
  independent acceptance, operator approval and native-speaker review remain.
  2026-12-19 targeted corrections after Claude's independent acceptance
  (content/browser upgrade ACCEPT, recovery 4/10): R-M1–R-M4 recovery/marker
  fixes (10/10 `mr_interrupt.py` kill points), edition `script-map.json` P1
  404 fix (no unexpected HTTP errors), immutable shared Cantonese audio N2
  enforcement, `DEPLOY_PORT` required for non-production roots; release test
  47/47 and browser 48/48 on isolated copies; pre-existing cross-course
  quarantine defect (P2) recorded separately in
  `GL-LANGUAGES-CROSS-COURSE-QUARANTINE-01.md` with shared sync code
  unchanged; awaiting targeted re-acceptance and operator approval.
- `docs/design/GL-LANGUAGES-TEACHER-UI-01.md` — 2026-12-18 corrections after Claude independent acceptance (`9869d40a`, ACCEPT): embedded NUL in `q` rejected 400; `q`/course/filter bound through existing `app/db-bind` SQLite parameters with literal `%`/`_`/`!` LIKE escaping and literal apostrophes; overflow-risk/invalid pagination (max 15 digits, page/per_page range) rejected 400; legacy invalid-class-id message restored; API-ADDITIONS corrected. Mobile CSS wraps long unbroken Unicode names and keeps the detail drawer on-screen; targeted 320px browser checks pass. Function-site and 511-element top-level block limits recorded in `GLON-ARCHITECTURE-MEMORY.md` for separate investigation; app literals reduced 560→557 (net −3) using existing `db-bind` without runtime/SQLite limit changes; corrected app loads under server profile. Targeted `corrections_test.py` 167 checks + updated browser suite pass (0 errors); minimal application-only deployment/recovery procedure at `docs/design/teacher-ui-01/DEPLOYMENT.md` (operator approval required; no deployment).
- `docs/design/GL-LANGUAGES-MANDARIN-INTERMEDIATE-02.md` — 2026-12-17, branch
  `mandarin-intermediate-02`: complete FSI 25–30 Mandarin-instruction
  intermediate course (44/44 lessons, 1,702 intermediate cards / 1,862 combined
  cards with four preserved beginner lessons; vocabulary-first 8 introduced
  words per new lesson; 3,977 narration segments, 1,335 unique Mandarin clips,
  1,196 shared unapproved Cantonese resources, 0 missing files; 1,103 TTS
  requests / 28,795 chars / $0.00 F0; +43.32 MiB independent preview storage;
  bilingual no-PII evaluation questionnaire at
  `/experimental/mandarin-01/evaluation/`; public
  `MANDARIN_INTERMEDIATE_COURSE_ACCEPT_OK`; Pilot-12 candidate/runtime
  unchanged; teacher review/approval and operator-approved deployment remain).
- `docs/design/GL-LANGUAGES-MANDARIN-INTERMEDIATE-01.md` — 2026-12-16, separate
  curriculum branch `mandarin-intermediate-01`: one FSI 25 vocabulary-first
  intermediate Mandarin lesson (61 cards, existing Cantonese audio/ids reused,
  81 Mandarin narration clips at accepted `zh-CN-XiaoxiaoNeural`/`-5%`,
  102 zh + 55 yue segments, 481-cell bundle, all missing/unapproved audio
  declared), added under `main-2` while preserving the four beginner lessons
  at `/experimental/mandarin-01/`; Pilot-12 candidate/acceptance environment
  unchanged; browser `MANDARIN_INTERMEDIATE_ACCEPT_OK`, 401/401 audio URLs
  HTTP 200, incremental speech $0.00/F0 3,463 chars, ~4.6 MiB audio source;
  native teacher review and student feedback outstanding before expansion.
- `docs/design/GL-LANGUAGES-MANDARIN-03.md` — 2026-12-16, Pilot-12 candidate
  `20261216-srs9-pilot-12`: integrated four-lesson Mandarin edition at
  `/courses/mandarin/` under the shared account/session/sync service with
  Simplified-Chinese account/cloud/student UI, shared-asset hardlink builder
  (`build_mandarin_edition.py`), path-scoped offline SW cache, teacher
  grant/revoke/regrant and revoked read/write 403, shared-device privacy across
  editions, password/temporary-password recovery, and rollback refusal/guards
  preventing revoked students regaining reads. Verified 69 static / 200 browser
  checks plus 124 parent acceptance, 72 supplementary API, 68 rollback
  rehearsal, 14 isolation, 49/31/26 browser/privacy and Pilot-11 regressions;
  no live deployment, DB/S1/runtime change or curriculum expansion.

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

**Cantonese preview — FSI 29 complete (2026-12-10).** Build
`20261210-fsi29-complete-03` adds `unit-fsi-original-29`, seven narrated
sessions and 149 cards to the port-9466 educational preview (63 lessons, 1,470
cards). Covers the full road-accident conversation, Notes 1–7, representative
items from Drills 1–16, listening vocabulary and Say It. Adds 172 lexicon
words, 41 character files, 320 audio clips (120 sentence WAV, 200 narration
MP3) and rebuilds the CantoFont subset for 968 characters. Validation against
the live release reports 0 errors and the same 37 pre-existing warnings as the
FSI 28 baseline. Rollback releases `20261210-fsi28-complete-01` and
`20261210-fsi29-complete-01/-02` are retained. Accounts staging 9456, SRS8, the
scheduler, production, the runtime and frozen S1 were not touched. See
`docs/design/GL-CANTONESE-FSI29-COVERAGE-01.md`,
`integrations/glon-languages-card-lessons/data/fsi29-corrections.json` and the
native-review register.

**Cantonese preview — FSI 30 complete (2026-12-10).** Build
`20261210-fsi30-complete-02` adds `unit-fsi-original-30`, seven narrated
sessions and 159 cards (70 lessons, 1,629 cards on port 9466). Covers the full
typhoon conversation, Notes 1–6, representative items from Drills 1–16,
listening vocabulary and Say It. Adds 195 lexicon words, 39 character files,
309 audio clips (128 sentence WAV, 181 narration MP3) and rebuilds the
CantoFont subset for 1,005 characters. Live validation reports 0 errors and 41
warnings: the 37 FSI 29 baseline warnings plus the two Unihan-only characters
冚 and 唥. Rollback releases `20261210-fsi29-complete-03`,
`20261210-fsi29-complete-01/-02` and `20261210-fsi28-complete-01` are retained.
No change to accounts staging 9456, SRS8, the scheduler, production, the
runtime or frozen S1. See `docs/design/GL-CANTONESE-FSI30-COVERAGE-01.md`,
`integrations/glon-languages-card-lessons/data/fsi30-corrections.json` and the
native-review register.

**SRS9 failure containment (2026-12-10).** The SRS8 acceptance report's crash
attribution is corrected: 23 `** halted` crashes were 21 from Claude's SRS5
hostile test and 2 from Claude's SRS8 oversized-history probes, none from
DeepSeek's SRS8 work; section D of the earlier SRS9 draft is withdrawn. SRS9
bounds history unions to 14,336 bytes, excludes oversized `__srs_h_*` rows from
every sync query (the known 63,624-byte row is skipped, not deleted), and routes
pre-SRS8 events into content-addressed shared buckets so one legacy event is no
longer re-uploaded once per device. `tests/srs9/repair_history.py` splits
oversized rows offline (400 events preserved in 190 rows on a database copy).
The oversized-response runtime defect itself remains a release blocker; the
canonical runtime, frozen S1, scheduler and account schema are unchanged. The
independent baseline is now `66ebe33e`; both suites are untouched and must be
rerun before a pilot. Candidate is tested on isolated 9458, not deployed to
9456. See `docs/design/GL-SRS9-FAILURE-CONTAINMENT-01.md`.

**Curriculum preview audio preferences (2026-12-10).** Build
`20261210-audio-prefs-01` replaces the single "Narrate cards" switch with three
independent preferences: English (instruction-language) narration,
target-language narration, and target-language answer autoplay. All default on,
persist in localStorage, take effect immediately (including pausing the
unwanted active segment), and keep manual replay, selective replay and
individual phrase playback. The logic classifies segments against
`lessonMeta.targetLanguage`, not against Cantonese by name. Deployed to port
9466 only; the FSI 30 build remains the rollback. See
`docs/design/GL-LANGUAGES-AUDIO-PREFERENCES-01.md`.

**Player UX refinement (2026-12-10).** Build `20261210-player-ux-01` on the
curriculum preview (port 9466) separates prompt instruction, English sentence
and encouragement using per-lesson `prompt-roles` sidecars, so the runtime does
no English string matching. Recall/build cards now show a muted semibold
instruction, a large sentence and a softer encouragement line (light-theme
contrast 5.33:1 and 14.67:1). Word details use a lateral panel on wide desktop,
a viewport-aware anchored panel on narrow desktop/tablet and a bottom sheet on
mobile/short viewports; every mode stays above the navigation bar, scrolls
internally, and has close-button and Escape dismissal. Character explorer is a
centred 448 px panel. 1,002 cards across 70 lessons have roles. Validated at
1440×900, 1280×800, 1024×768, 820×1180, 768×1024 and 390×844, plus
125/150/200% zoom-equivalent viewports, with zero navigation overlap. The
accepted 9456 pilot, accounts, scheduler and runtime are unchanged. See
`docs/design/GL-LANGUAGES-PLAYER-UX-REFINEMENT-01.md`.

**Pilot HTTPS operational (2026-12-11).** `learn.tungjung.nz` resolves to
`160.30.240.168` and now serves publicly trusted Let’s Encrypt HTTPS
(CN=learn.tungjung.nz, valid to 2027-03-11). Caddy 2.11.9 rewrote the upstream
Host, causing the initial student 401; the root edge now pins
`header_up Host learn.tungjung.nz`. The block still verifies the staging
upstream against `/etc/caddy/glon-staging-root-ca.crt` with
`tls_server_name learn.tungjung.nz`, not `tls_insecure_skip_verify`. All six
checks pass: student 200, teacher/teacher API 401 without auth and 200 with
teacher auth, student on teacher API 401. Existing canto and preview sites keep
their public certificates/redirects; apex and www remain on 35.185.44.232. The
public edge targets live classroom pilot-04; candidate pilot-06 remains
isolated on 9467 and unpromoted. See
`docs/design/GL-LANGUAGES-PILOT-HTTPS-01.md`.

**Pilot database cleanup (2026-12-11).** Before real enrolment, the live
accounts DB was reduced from 225 active/5 quarantined (230 total) to
**5 active genuine students** (`graham`, `pilot01`–`pilot04`), **224 archived**
historical test accounts and **`pilot05` quarantined**. Genuine IDs 247–250 and
254, credentials, roles and zero progress rows were preserved byte-for-byte;
224 test accounts were set to `archived` and all their sessions revoked (0
active sessions). Genuine logins/sync/logout 200 from both IP and
`learn.tungjung.nz`; pilot05 with its correct password and archived `editdemo2`
both 401. The teacher dashboard now defaults to the 5 active students with an
Active / Archived-disabled / All filter (5 / 225 / 230 rows) and teacher
enable-disable still works. Full pre-cleanup DB and complete 17,719-row
regression dataset archived at
`backups/regression-dataset-20261211T011458Z/accounts.db` (SHA-256 `a3b494d6…`,
integrity ok); no test rows were deleted. The dashboard filter was copied into
the pilot-06 candidate and its bundle regenerated. See
`docs/design/GL-LANGUAGES-PILOT-DATABASE-CLEANUP-01.md`.

**Pilot-06 classroom promotion (2026-12-11).** Build
`20261211-srs9-pilot-06` is live at `https://learn.tungjung.nz/student/` with
the corrected player-ux-02, Claude final tutorial `01d1f17a`/`tut-20261211b`,
70 prompt-role sidecars, active/archived teacher filter and the cleaned live
database. Preconditions confirmed 5 active genuine students, pilot05
quarantined, 224 archived, 0 active sessions. Pre-deploy backup
`backups/pilot06-pre-deploy-20261211T012724Z` (DB `6ade9c4b…`) preserves the
cleaned live DB; the candidate DB was not used. Six public HTTPS checks pass,
teacher dashboard defaults to 5 active with 5/225/230 filter counts, genuine
login/sync/logout 200, pilot05 and archived test login 401, tutorial tests
20/20, 0 5xx and `NRestarts=0`. Existing canto/preview/apex sites unaffected.
Candidate 9458/9467 services were stopped; candidate tree/bundle retained.
Claude independent post-deployment UX/persistence verification and G13 closure
are pending. See `docs/design/GL-LANGUAGES-PILOT06-PROMOTION-01.md`.

**Pilot-06 blockers and pilot-07 remediation (2026-12-11).** Claude's
independent acceptance FAILED pilot-06 on three blockers: the service worker
cached `/api/session` and `/api/sync`; teacher management spliced username/
salt/hash into SQL; and teacher POSTs accepted cross-site origins. Live
containment now returns 403 for all public teacher API POSTs while preserving
teacher GET/dashboard access; backup
`backups/Caddyfile.pre-pilot07-containment-20261211T035227Z`. Candidate
`20261211-srs9-pilot-07` (isolated 9458/9467) excludes every `/api/` from SW
caching, bumps cache to pilot-07, adds `Cache-Control: no-store` to JSON APIs,
parameterises status/reset/revoke, validates salt/hash in SQL, and requires
same-origin teacher POSTs. Tests: fresh/upgrade caches from pilot-04/06 purged,
account switch/logout no API cache, offline static reload, lesson/review
Synced., fresh restore, B2 injection/malformed inputs 400 with no changes, B3
missing/null/foreign/cross-site 403, same-origin management 200, tutorial
20/20. Candidate bundle SHA `c8f6e066…`; live remains pilot-06, not promoted.
Claude's literal 38-check scripts were unavailable locally; an equivalent
38-check suite and the reconstructed reproducers pass. See
`docs/design/GL-LANGUAGES-PILOT07-BLOCKER-REMEDIATION.md`.

**Pilot UX release 02 candidate (2026-12-11).** Claude independently approved
player-ux-02 for classroom promotion with conditions: new build id,
presentation-only diff, tutorial recaptured against the promoted build and
shipped together, obsolete tutorial checks updated, and a post-deploy
disposable-account check. Candidate `20261211-srs9-pilot-06` is built from
pilot-04 plus the corrected player and prompt roles, with unchanged
cloud/learner/scheduler, curriculum, app, Caddy and runtime. It is served
isolated on 9467 and published as a 96 KB presentation bundle at
`https://160.30.240.168:9466/candidate/pilot-06/pilot-06-presentation.tar.gz`
(SHA-256 `e8e37646…`). Candidate regression passed login/progression/reveal/
dictionary/audio/review/cloud, situational/build/genuine encouragement, 720×450
popup and stroke, and the new 20-check `tests/tutorial.js`. The live classroom
remains pilot-04; deployment waits for Claude's final tutorial capture against
pilot-06 so G13 can close with player and tutorial shipped together. See
`docs/design/GL-LANGUAGES-PILOT-UX-RELEASE-02.md`.

**Player UX corrections 02 (2026-12-10).** Claude's independent check found
seven situational cues rendered as sentences, unsolicited encouragement on
build cards, and 720×450 word-panel/stroke failures. Preview
`20261210-player-ux-02` adds a `kind: situational` role (`Respond in Cantonese`
plus a soft situation panel) on exactly seven cards; removes all 36
automatically inserted build-card encouragement lines while retaining 118
source-specified lines; reorders character mode before the mobile sheet so the
720×450 panel is 448×345 and Next stroke advances 4/11→5/11; and installs
Claude's `tut-20261211` tutorial (35 images, 77 s video, 23 cues, 12/12 check).
The in-page popup opens in 12–16 ms; the reported 3–4 s was Playwright locator
actionability and auto-scroll. A generator audit now rejects invented
encouragement, invalid situational shapes and missing sidecars. The classroom
was restored to `20261210-srs9-pilot-04` because the earlier pilot-05 promotion
must not remain while corrections await Claude's independent verification.
Policy commit `42d7b1c` remains local-only pending an operator GitHub push. See
`docs/design/GL-LANGUAGES-PLAYER-UX-CORRECTIONS-02.md`.

**Pilot UX promotion (2026-12-10).** Build `20261210-srs9-pilot-05` promotes the
verified `20261210-player-ux-01` presentation changes into the authenticated
SRS9 classroom by reviewed diff only: `host.js`, `style.css`, a 15-line
`student/app.js` prompt-role loader, 70 `prompt-roles` sidecars and version
bumps. `app9457.glon`, Caddy, cloud/learner/scheduler, curriculum, audio and the
runtime are unchanged. Focused browser regression passed login, lesson
progression, instruction/sentence/encouragement roles, answer reveal,
dictionary lateral/mobile sheet placement, audio (200/206), review grading
(history 0→1) and cloud saving (`Synced.`), with 0 page errors and 0 5xx in 480
requests. `pilot05` was used for the test, then returned to quarantine with its
8 rows and 6 sessions removed; totals returned to 230 students / 1,427 sessions
/ 17,719 rows, integrity ok. Services active, NRestarts 0. Rollback snapshot
`backups/pilot-ux-promotion-20261210T204634Z`. Tutorial regeneration against
pilot-05 remains open. Policy commit `42d7b1c` is local only because this host
has no GitHub credentials; the operator push is pending. See
`docs/design/GL-LANGUAGES-PILOT-UX-PROMOTION-01.md`.

**Release governance policy (2026-12-10).** `docs/GLON-LANGUAGES-RELEASE-POLICY.md`
is now the authoritative release policy, referenced from `AGENTS.md`. It
consolidates independent acceptance and immutable baselines (`66ebe33e` / tree
`7ad35789`), pilot versus public-production gates, preview/classroom separation,
release identities and reproducible runtime builds, database backup/migration/
rollback, authentication and credential handling, persistent services and
public TLS, mandatory log/restart inspection, curriculum coverage and native
review, tutorial verification, resource retention, and the responsibilities of
implementers, independent auditors and the operator. It records resolved
conflicts (SRS8 vs SRS9 pilot verdicts, `4d752d41` vs `66ebe33e`, `a4133ff6` vs
`df12b5f`, local-CA vs public TLS, transient vs persistent units,
`teacher:test`, preview promotion, the pilot-account prose error, and stale
tutorial claims) and separates mandatory gates from recommendations and
deferred work (D1, canonical merge, R1, N1).

**Cantonese curriculum audit (2026-12-10).** The 70-lesson release covers 6
complete FSI chapters (25–30), 5 partial/adapted chapters (1–4 as 24 foundation
lessons; 16 as one session) and 19 missing chapters (5–15, 17–24). The 1,575
lexicon entries comprise 1,569 surfaces, 629 sentences, 718 productive and 817
receptive entries, 40 inactive entries and 5 duplicate surfaces (郵局 has a
guk6/guk2 reading conflict). All 724 unique production targets have audio; 45
lack word-level lexicon records. The register holds 78 numbered items plus 5
unnumbered word entries, and 0 of 3,201 audio clips are approved. The audit
proposes 8 cumulative revision modules, 5 comprehensible-input passages,
independent construction tasks, a 40-item placement test and a roadmap that
completes FSI 5–15 before 17–24. See
`docs/design/GL-CANTONESE-CURRICULUM-AUDIT-01.md`.

**Runtime SQLite reply containment (2026-12-10).** On branch
`fix/runtime-http-failure-containment` (worktree
`/var/tmp/glon-runtime-http-containment`, commits `699961c`, `b91081f`,
`ee509a6`) the `sqlite/reply` halt is fixed at the request boundary. Root
cause: `mk-string` allocates one managed STRING! for a row field; the non-moving
heap can lack a contiguous extent, and `emit_alloc` takes the genuine-OOM
`HOST_DUMP; HALT` path with no SIN!. `encode_row` now caps a reply at
min(16,384 bytes, half the managed heap), returning `sqlite 'too-large` through
the normal failure callback. A constrained 8 KiB reproducer halts on the
baseline and returns 50 controlled errors plus a successful small query on the
fix; 50 oversized HTTP requests return 500 while `/ok` stays 200 and the
process survives. A 14,336-byte SRS9 row is still accepted. SRS9 client
segments 150 events into 4 rows (max 5,484 bytes); the repair tool preserves
400/400 events in 190 rows. Frozen S1 passes; not merged into the canonical
runtime; independent acceptance pending. See
`docs/design/GL-RUNTIME-HTTP-FAILURE-CONTAINMENT-01.md` on the branch.

**SRS9 pilot integrated on accounts staging (2026-12-10).** Build
`20261210-srs9-pilot-01` runs on the accepted server-profile runtime
`a0fd4e9c…` (`df12b5f`, baseline `66ebe33`) with the SRS9 app/cloud, the
70-lesson Cantonese curriculum and the three narration preferences. Live
history bound 14,336 B; 2,091-event sustained account segmented into 62 rows
(max 10,404 B), Synced with 0 quarantine and 100/100 successful syncs.
Oversized disposable histories were repaired after backup: s8pgrow 400/400
events in 190 rows, s8state 1,212 unique event ids/70 item rows preserved, s7stage 55
events in 46 rows. Genuine `carduser` data unchanged. Teacher hash/create/login
and `/classroom/` verified; `https://canto.tungjung.nz:9456` presents a
hostname-matching Caddy local-CA certificate. Final service `NRestarts=0`.
Production and the canonical runtime were not changed; Claude final acceptance
pending. See `docs/design/GL-SRS9-PILOT-INTEGRATION-01.md`; the constrained D1
correction is a separate task.

**Cantonese pilot release conditions (2026-12-10).** Accounts staging now
runs build `20261210-srs9-pilot-02` on the accepted runtime rebuilt at `-O2`
(`196288e4…`), under persistent enabled user units
`glon-accounts-staging.service` and `glon-accounts-caddy.service` (linger on,
NRestarts 0 after a controlled restart). Unit 1 is the default; Unit 2 is
selectable; review badges mark foundation (`NEEDS REVIEW`), FSI 16/25–30
(`TEACHER REVIEW`) and narration pilot (`DRAFT`). Five participating accounts (`pilot01`–`pilot04` and `graham`) are active
with zero lesson rows; `pilot05` is a quarantined spare. Credentials are in
mode-0600 files outside Git. The teacher administrator uses the separate Caddy
basic-auth boundary; Graham's password is in a mode-0600 private file and can
be changed with the private helper script. The dashboard can edit usernames and
display names, reset passwords, and disable/enable accounts while preserving
student ids and progress.
Pre-enrolment backup `pre-enrolment-final-20261210T184352Z.db` is verified.
Condition 1 (public 443 HTTPS for `learn.tungjung.nz`) is prepared
but blocked on an operator DNS A/AAAA record and a root edge Caddy site block;
the staging endpoint at `:9456` uses a local-CA certificate. R1 legacy id-less
duplication and N1 pre-Caddy request loss are recorded separately and not
fixed. Production, preview, canonical runtime and both suites unchanged.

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
- `docs/GLON-LANGUAGES-RELEASE-POLICY.md` — **authoritative** Glon Languages
  release policy: mandatory gates, independent acceptance and immutable
  baselines, pilot/public criteria, preview/classroom separation, release
  identity, backups/rollback, credentials, services/TLS, logs, curriculum/native
  review, tutorials, retention and role responsibilities.
- `docs/design/GL-LANGUAGES-PLAYER-UX-REFINEMENT-01.md` — 2026-12-10, build
  `20261210-player-ux-01`: structured prompt roles (instruction / sentence /
  encouragement) from sidecars, responsive lateral/anchored/bottom-sheet word
  details, viewport and zoom matrix, and preview deployment identity.
- `docs/design/GL-LANGUAGES-PILOT-UX-PROMOTION-01.md` — 2026-12-10, build
  `20261210-srs9-pilot-05`: diff-only promotion of the player UX into the
  authenticated classroom, rollback package, focused login/progression/reveal/
  dictionary/audio/review/cloud tests, preserved account totals, and the open
  tutorial-generation gate.
- `docs/design/GL-LANGUAGES-PLAYER-UX-CORRECTIONS-02.md` — 2026-12-10, preview
  build `20261210-player-ux-02`: situational response role (7 cards), removal
  of 36 invented build-card encouragements with 118 source lines retained,
  720×450 timing/stroke correction, prompt-role audit, and Claude tutorial
  `tut-20261211`; classroom restored to pilot-04 pending independent
  verification.
- `docs/design/GL-LANGUAGES-PILOT-UX-RELEASE-02.md` — 2026-12-11, candidate
  `20261211-srs9-pilot-06`: presentation-only classroom candidate, isolated
  candidate endpoint/bundle for Claude, new 20-check tutorial test, regression
  evidence, and the pending final tutorial/G13 deployment plan.
- `docs/design/GL-LANGUAGES-PILOT-HTTPS-01.md` — 2026-12-11, `learn.tungjung.nz`
  public HTTPS PASS on Let’s Encrypt; `header_up Host` correction for Caddy
  2.11.9, staging-CA upstream verification, six access checks, existing-site
  regression and rollback/reinstall commands.
- `docs/design/GL-LANGUAGES-PILOT-DATABASE-CLEANUP-01.md` — 2026-12-11, live DB
  cleanup: 5 genuine active, 224 archived test accounts, pilot05 quarantined,
  sessions revoked, teacher active/archived/all filter, full regression dataset
  archived and genuine credentials/progress preserved.
- `docs/design/GL-LANGUAGES-PILOT06-PROMOTION-01.md` — 2026-12-11, build
  `20261211-srs9-pilot-06` deployed with corrected player, Claude final
  tutorial and dashboard filter; live DB preserved, six HTTPS checks, tutorial
  20/20, candidate services stopped, Claude post-deploy verification pending.
- `docs/design/GL-LANGUAGES-PILOT07-BLOCKER-REMEDIATION.md` — 2026-12-11,
  pilot-06 containment and pilot-07 candidate: SW API exclusion/cache purge,
  no-store JSON, parameterised teacher management and same-origin CSRF,
  candidate bundle and 38-check equivalent evidence; live pilot-06 contained,
  pilot-07 not promoted.
- `docs/design/GL-LANGUAGES-PWA-01.md` — 2026-12-11, pilot-08 PWA candidate:
  student-only manifest, 粵 icon set (192/512 any+maskable, Apple, favicon),
  standalone and iOS metadata, tutorial install section (20/20), offline/update
  rehearsal, installability checks with zero errors; found and fixed PWA-A1
  account-profile inheritance; 58/58 PWA checks via both Caddy and the Glon
  host; not deployed, iOS/standalone device checks open.
- `docs/design/GL-LANGUAGES-SHARED-DEVICE-PRIVACY-01.md` — 2026-12-11,
  pilot-09 shared-device candidate: per-account local profiles and migration,
  signed-out lock that hides all progress, account-only profile UI, stale-tab
  session marker/focus/CSRF fence, pending-queue merge, PBKDF2 offline unlock,
  and shared-device tutorial guidance; 58/58 PWA, 20/20 tutorial, 8/8 update,
  two-tab A/B isolation and pending preservation pass; not deployed,
  independent acceptance required.
- `docs/design/GL-LANGUAGES-PILOT09-PROMOTION-01.md` — 2026-12-12, pilot-09
  deployed live with Claude's tutorial `f85c557c` (`tut-20261212a`): fresh
  DB/app backup, accepted web/app files, containment removed after same-origin
  teacher checks, live tutorial 20/20 and PWA 58/58, public TLS verified,
  genuine accounts unchanged; superseded candidates stopped and their copied
  genuine accounts disabled; G13/final live acceptance handed to Claude.
- `docs/design/GL-LANGUAGES-CLASS-ENROLMENT-01A.md` — 2026-12-16, branch `class-enrolment-01`, same isolated Pilot-12 candidate: additive `supplementary_course_access` table and teacher grant/revoke API; session `supplementaryCourses`; union authorization primary+active supplementary for sync/lesson with explicit-course writes and primary-only omitted reads; revoked supplementary 403 read/write preserving history/progress, regrant restores; primary class preserved; student panel lists primary + supplementary links only when >1 (simple experience for one course, no selector) with separate per-course pending/SRS/offline preservation across revoke/regrant; dashboard supplementary column and historical progress course column; rollback refuses supplementary/history/off-primary read-side exposure unless explicit `--allow-supplementary`, write guards admit active primary or supplementary; preview mutable-inode isolation rule/tool `scripts/glon_mutable_isolation.py` (418 mutable independent, 4030 immutable shared, 0 problems), deploy script ensure/check; tests 72 supplementary API + 31 supplementary browser + 124 parent + 62 rollback + 14 isolation + 49 parent browser + 26 privacy + 72/89/UI Pilot-11 all pass; preview `/var/tmp/glon-class-enrolment-01-preview` incremental ~13.1 MiB; no production/live/runtime/S1/curriculum expansion changes.
- `docs/design/GL-LANGUAGES-CLASS-ENROLMENT-01.md` — 2026-12-16, branch `class-enrolment-01`: isolated candidate implementation of teacher-controlled class/course-edition enrolment on the published Pilot-11 baseline (build `20261216-srs9-pilot-12`); additive `course_editions`/`classes`/`class_enrolments`/`app_meta` schema with FK enforcement, one-active-class partial unique index, one-time idempotent default-English migration, immutable class course, archive/reactivate, atomic assign/transfer/end and create-with-class, 403 course-access enforcement with explicit-course writes, session enrolment, teacher dashboard class controls/class filters/history, student client unassigned/edition-mismatch messages and preserved previous-course pending/offline progress; tests 124 acceptance + 48 rollback rehearsal + 49 browser + 26 P1–P7 privacy + 72/89/UI Pilot-11 regressions; isolated preview `/var/tmp/glon-class-enrolment-01-preview` (9498/9499) incremental ~2.95 MiB, live Pilot-11 staging/DB/runtime/S1 unchanged; no production/Mandarin integration deployed; guarded rollback refuses active non-default courses and installs DB write guards. Evidence under `docs/design/class-enrolment-01/`.
- `docs/design/GL-LANGUAGES-MANDARIN-02.md` — 2026-12-16, build `20261216-mandarin-02`: added lessons 2–4 to the Mandarin preview (`mandarin-02-day-01` 姓氏与住处, `mandarin-03-day-01` 称呼与道歉, `mandarin-04-day-01` 请求重复与表达能力), same course id `yue-for-mandarin-01`, same preview root `/var/tmp/glon-fsi-mandarin-01-preview` growing 3,392 KiB → 10,724 KiB (+7,332 KiB), trusted public URL active; 160 cards, 46 target expressions, 80 lexicon entries, 80 shared Cantonese audio resources reused read-only, 0 missing; 311 narration segments (228 Mandarin `zh` + 83 Cantonese `yue`), 173 Mandarin MP3 clips total (123 new: 5,012 chars / 123 requests / 158.2 s / 6,836,976 bytes; 50 reused; Azure F0 usage 2,995→8,007 of 500,000, $0); full desktop 4-lesson walk (lessons 2–4 40/40 cards, 4 build cards each) + mobile 390×844 + offline narration/target replay (`word-sing3.wav`) + 226 audio URLs HTTP 200 verified with zero errors; no runtime/S1/English/shared/vocabulary/production/DB changes, root Caddy PID/NRestarts unchanged. Teacher-controlled class edition assignment recorded as proposal only in `docs/design/GL-LANGUAGES-CLASS-ENROLMENT-01-PROPOSAL.md` (no schema/DB/production change).
- `docs/design/GL-LANGUAGES-MANDARIN-01.md` + `docs/design/GL-LANGUAGES-MANDARIN-01A.md` — 2026-12-15/16, builds `20261215-mandarin-01` and `20261216-mandarin-01a`: experimental Simplified-Chinese Mandarin edition of one Cantonese lesson (40 cards, 12 target expressions, 3 substitution variants, 42 shared Cantonese audio references, 0 missing) with spoken Mandarin instructional narration added in 01A (40/40 cards, 58 `zh` + 27 `yue` segments, 50 unique Mandarin MP3 clips, 50/50 clips loaded), isolated `/var/tmp/glon-fsi-mandarin-01-preview` growing 440 KiB → 3,392 KiB with read-only shared symlinks, distinct course `yue-for-mandarin-01`, path-scoped storage/SW and range-safe isolated audio cache, Simplified learner UI overlay, speed controls/independent Cantonese replay/pauses verified on public trusted URL desktop+mobile+offline, generation cost 2,102 unique chars / 50 requests / 74.8 s / 2.85 MB / $0 F0 quota, operator root route active 2026-12-16; no runtime/S1/shared/vocabulary/production/DB changes.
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
- `docs/design/FSI-01-PRESENTATION-FIX-2-REPORT.md` — 2026-12-07, staging
  ordered-card lesson presentation, second pass: repaired/subset CantoFont
  (79 px hanzi at the 88 px target), popup/stroke-panel/settings bounds,
  recall timer removal, completed-lesson restart, Start-again hover
  suppression, duplicate answer audio, de-duplicated goals and the chapter
  goals dialog, and Make Me a Hanzi/Unihan attribution. Staging only; no
  runtime, lesson content, SRS, account or production change.
- `docs/design/FSI-01-PRESENTATION-FIX-3-REPORT.md` — 2026-12-07, staging
  ordered-card presentation, third pass: desktop settings rows no longer
  overflow the panel (right-hand controls clickable, Auto-play no longer closes
  it) and mobile character-panel scrolling preserves its position. Build
  `20261207-presentation3`; external HTTPS verified. No lesson content,
  review authoring, runtime, SRS, account or production change.
- `docs/design/GL-LANGUAGES-PRODUCTION-DEPLOYMENT-20261207.md` — 2026-12-07,
  production deployment of `20261207-presentation3` at
  `https://canto.tungjung.nz/`: frozen player baseline, clean curriculum,
  accounts/SRS backend on loopback `8446` behind a supervised TLS proxy on
  `8443`, pre-deploy backup and rollback rehearsal. Student login, completion,
  audio, character exploration and cross-browser restore verified. Outstanding:
  production Caddy teacher API route and root-only teacher credential;
  accounts teacher-create fail-stop.
- `docs/design/GL-CANTONESE-CONTENT-02-REPORT.md` — 2026-12-07, staging
  content update: revised `fsi-01-day-01` (22 cards) and new
  `fsi-01-day-02` “My surname” (26 cards), clean curriculum now two lessons,
  per-character gloss corrections, 晨 reading `san4`, removal of unsupported
  早/再 historical explanations, and 我姓趙 audio aliases to the existing
  `fsi-01-02-p3` recording.  Published to production at
  `https://canto.tungjung.nz/student/` as build `20261207-content02` after
  removing the misplaced 再見 recall; live 37/37 checks passed, cloud row and
  stable lesson IDs preserved.  Application code unchanged.
- `docs/design/GL-CANTONESE-CONTENT-03-REPORT.md` — 2026-12-07, staging
  content update: Lessons 3–6 (27/27/21/27 cards), six-lesson curriculum,
  required title/surname readings, new 陳先生/黃先生/小姐/李/唔係 entries,
  per-character gloss policy, eight generated audio clips and target-audio
  aliases.  Published to production at `https://canto.tungjung.nz/student/`
  as build `20261207-content03`; live 28/28 checks.  Pronunciation ambiguity:
  太太 taai3 taai2 vs existing word-cm-119 recording may realise taai3 taai3.
- `docs/design/GL-CANTONESE-CONTENT-04-REPORT.md` — 2026-12-07, staging
  content update: Chapter 2 “Meeting people”, six lessons `fsi-02-day-01`–`06`
  (18/24/23/26/27/29 cards) with visible numbering 1–6, required readings,
  nine new lexical entries, 22 generated audio clips and aliases.  Character
  audit of the 12 active lessons imported nine missing MMAH files (姐姓對小惠李趙陳黃)
  and completed Unihan radical metadata for 佢/喺 (no stroke geometry exists in
  the source; explicit fallback retained); CantoFont regenerated.  Published to
  production at `https://canto.tungjung.nz/student/` as build
  `20261207-content04`; live 45/45 checks, 11/11 character-exploration checks
  and 12-lesson curriculum verified; cloud progress preserved.
- `docs/design/GL-CANTONESE-CONTENT-AUDIT-2026-12-07.md` — exhaustive audit of
  all 296 cards in the 12 live lessons.  Deployed resources are complete
  (82/82 audio playable and byte-identical, 43/43 character files, 41/41
  source-backed drawings, all URLs 200), but 122 sentence cards have no phrase
  lexicon entry (no Jyutping or character popup) and 72/110 recall cards play a
  shorter token or no answer audio.  Causes separated as missing source data /
  synthetic references / defective recall selection; full card and resource
  ledgers plus the reusable `tools/validate-content.py` publication gate added.
  No content or player fix applied.
- `docs/design/GL-CARD-RESOURCE-CORRECTION-REPORT.md` — 2026-12-07, build
  `20261207-content05` staging correction: recall answers render the card's
  own explicit/full-target audio (substring fallback removed); the 122
  sentence cards now resolve through 135 explicit `lexicon.lessons` word
  alignments instead of synthetic `w:<sentence>` references.  Validator exit
  0 (4 info: 佢/喺 no source geometry/decomposition); production browser audit
  296/296 cards, 257/257 Jyutping, 110/110 full recall audio, 41/41 character
  drawings, 0 browser errors.  Production not published; staged for review.
- `docs/design/GL-CARD-FINAL-CORRECTIONS-REPORT.md` — 2026-12-07, build
  `20261207-content06` staging: shared build cards now show the English prompt,
  use shuffled indexed word tiles with assembly/undo/clear, and reveal the
  complete answer with authoritative audio; Simplified is hidden while its data
  and conversion code remain.  The resource validator now runs automatically
  inside `sync_content` and blocks publication on error.  Full staging check:
  296/296 cards, 257/257 Jyutping, 110/110 recall audio, 13/13 build cards,
  41/41 source drawings, 0 browser errors.  Production not published.
- `docs/design/GL-CANTONESE-CONTENT-05-WEEK3-REPORT.md` — 2026-12-08,
  Chapter 3 “Speaking and understanding Cantonese” prepared separately from
  integrated staging: six lessons `fsi-03-day-01`–`06` (27/23/26/24/24/28
  cards), 18 required contextual readings (no disagreements), 14 new lexicon
  entries and 82 sentence alignments, 24 generated audio clips, and 13
  character files (56 active characters; 啲 remains metadata-only).  Validator
  0 errors / 6 informational findings, including loopback HTTP resource checks.
  Lesson files, curriculum, lexicon data and character files preserved in Git;
  not deployed and no production or integrated-staging change.
- `docs/design/GL-CANTONESE-CONTENT-06-WEEK4-REPORT.md` — 2026-12-08,
  Chapter 4 “Numbers, counting and quantities” prepared separately from
  integrated staging: six lessons `fsi-04-day-01`–`06` (26/28/30/31/28/29
  cards), 19 contextual readings (no disagreements), 21 new lexicon entries and
  19 phrase alignments, 20 TTS clips plus three digit-by-digit telephone
  sequences, 零/碼 character files (73 active characters) and a rebuilt
  337,672-byte CantoFont.  Validator 0 errors / 6 informational findings,
  including loopback HTTP checks; Lesson 23’s missing 唔 was corrected to
  `唔該講慢啲。` and flagged for teacher review.  Not deployed; no integrated
  staging or production change.
- `docs/design/GL-CANTONESE-FSI16-01-REPORT.md` — 2026-12-08, first
  intermediate chapter prepared separately from integrated staging: **FSI 16 —
  Talking about past activities**, adapted from original FSI Cantonese Basic
  Course Volume 2 Lesson 16.  FSI source number 16 is kept in the chapter title
  and metadata; daily chapter position is Chapter 5 and the lesson label is
  Session 1.  One lesson `fsi-original-16-day-01` (41 cards), 13 contextual
  readings (no disagreements), 11 new lexical entries, 22 alignments, 19 TTS
  clips, 10 new character files and a rebuilt 347,620-byte CantoFont.  All 93
  active character files are now versioned (35 active files had been missing
  from Git after Week 4).  Validator 0 errors / 8 informational findings,
  including loopback HTTP checks.  Only Session 1 was generated; not deployed
  and no production or integrated-staging change.
- `docs/design/GL-CANTONESE-INTERMEDIATE-01-REPORT.md` — 2026-12-08,
  separate upper-intermediate entry pathway for Mango Cantonese graduates:
  **FSI 25 — Complex conversational patterns** as `main-2` “Upper-Intermediate
  Cantonese”, with no prerequisites.  One lesson `fsi-original-25-day-01`
  (40 cards), 11 contextual readings (no disagreements), 13 new lexical
  entries, 28 alignments, 26 TTS clips, 12 new character files and a rebuilt
  359,588-byte CantoFont.  All 115 active character files are versioned.
  Validator 0 errors / 10 informational findings, including loopback HTTP
  checks.  Preview at `https://160.30.240.168:9466/student/` (`canto`/`test`)
  via `glon-fsi-preview.service`, defaulting to the new main unit; accounts
  staging 9456 untouched.  Only Session 1 generated; no production change.
- `docs/design/GL-LANGUAGES-SRS6-PERSISTENCE-CORRECTION.md` — 2026-12-08,
  build `20261208-srs6` (tag `gl-srs6`): restored SRS item states receive
  empty history arrays while history stays in bounded chunks; review events
  carry stable ids and legacy events merge as a multiset; save statements
  finalize on every error path; server validates UTF-8, JSON structure,
  record types and course/lesson identifiers and enforces an 8,192-byte
  state bound.  Tests: 100 stale + 100 invalid + 1,000 oversized saves then
  valid saves; browser lesson→sync→reload→review grade with 0 errors;
  pending recovery; 41-event 40+1 chunking; legacy migration.  Staging
  deployed and backed up; no production deployment pending Claude's
  independent acceptance.
- `docs/design/GL-OPS-HOUSEKEEPING-02.md` — 2026-12-10, `/tmp` tmpfs
  cleanup: all 1,260 entries/46,490 files under `/tmp/opencode` moved to
  `/var/tmp/opencode-archive-20261210` (736 MB disk) with original paths left
  as symlinks; Git worktrees glon-w56 (610 unpushed), m12-clean and m12-clean2
  (45 each) preserved and verified.  `/tmp` 899 MB/92% → 189 MB/20%; root
  12 GB free; memory used 1.5→1.3 GiB; swap 1.2 GiB→489 MiB.  Private
  disk-backed TMPDIR `/home/graham/.cache/agent-tmp` established via
  environment.d, user systemd and shell profiles.  No SRS8 change, no service
  restart; independent baseline and active sessions preserved.
- `docs/design/GL-OPS-HOUSEKEEPING-01.md` — 2026-12-10, development VPS
  housekeeping: 52 redundant `web.bak-*` directories and 20 obsolete FSI
  staging trees removed after SHA-256 recovery checks; 1,007 + 855 unique
  files (87 MB) archived with manifests; 63 backups reduced to 11 (three
  newest plus milestones); disk 6.4 GB → 14 GB available, `~/glon-languages`
  5.8 GB → 2.0 GB.  Active services, student databases, independent suite and
  engineering records preserved.  Retention/temp policy added to `AGENTS.md`.
- `docs/design/GL-SRS8-PERSISTENCE-ARCHITECTURE-01.md` — 2026-12-10, build
  `20261210-srs8-06` (commits `863c7da`/`33a9f63`, asset bump `bd06a29`): authoritative client state with an app
  refresh event after cloud merges; server-side history union and base
  `json_patch` so stale clients cannot delete accepted events; byte-bounded
  7,000-byte history chunks; scheduler WASM recycled every 3,000 pure calls
  after reproducing the runtime `glon_run` 64 KiB heap fail-stop at exactly
  4,083 calls; scheduler policy v2 with a 3,650-day cap; history-free fresh
  restore (1 request, 44 KB, ~4.3 s for 1k–50k events); per-IP failed-login
  limit; 256-byte login cap rejected because a legitimate encoded login is 595
  bytes.  SRS7 and SRS6 tests retained; immutable suite baseline 4d752d4 critical scenarios (stale, three, lostack, legacy, slide, clocks, offline, errorpath, isolation, authburst) pass; growth 2k/5k and oversize long-key pass; full run interrupted by host restart. Staging-only; no schema migration.
- `docs/design/GL-SRS7-SYNC-INTEGRITY-01.md` — 2026-12-10, build
  `20261210-srs7` (commit `ff7be5f`): cloud saves use per-row generations so
  changes made during an upload stay pending and trigger a second upload;
  409 conflicts fetch, merge events by id, rebuild item states through the
  scheduler and retry without reloading; lesson progress merges completion OR,
  maximum slide and earliest completion; every SQLite error path finalizes;
  auth bodies are capped at 1,024 bytes before decoding and usernames at 64
  bytes before SQL.  Deployed only to accounts staging 9456 on the -O2
  `a4133ff6` build with `--http-max-body 12288` and a 12 KB Caddy limit.
  Regression: 27/27 unique review events across race/retry/two devices, 0
  duplicates, completion conflict kept at slide 20, page-close + server
  restart recovered, 1,000 error requests followed by a 200 login, 1 KB login
  0.40 s.  SRS6 originals were unrecoverable; report and provenance preserved
  in `tests/independent/srs6-claude/`.  Production readiness not declared.
- `docs/design/GL-CANTONESE-INTERMEDIATE-02.md` — 2026-12-08, source-based
  revision of FSI 25 Sessions 2–6 (base `5a43da6`, tag
  `gl-cantonese-intermediate-01`; revision tag `gl-cantonese-intermediate-02`).
  Session 1 preserved; the five sessions follow the verified Volume 2 Lesson 25
  pages 219–238 objectives: 以為/仲以為 bedtime conversation, adjective
  reduplication with 哋 and food vocabulary, advice with 好…啦/唔好/精神/
  如果唔係/囉, the three indefinite question-word patterns, and integrated
  oral drills.  61 new lexicon entries, 158 alignments, 61 vocabulary and 44
  sentence audio clips, 191 active characters and a 444,372-byte CantoFont.
  Validator 31 lessons / 893 cards / 0 errors / 20 informational findings;
  preview at `https://160.30.240.168:9466/student/` (`canto`/`test`) with
  build `20261208-fsi25-source`.  Production and accounts staging 9456
  untouched.
- `docs/design/GL-CANTONESE-INTERMEDIATE-03.md` — 2026-12-08, FSI Lesson 26
  chapter **FSI 26 — Hiring a cook** (base `5d54fc7`, tag
  `gl-cantonese-intermediate-03`): six sessions, 253 cards across the Wong
  household cook interview, 緊/完/未, gam/ji ngoih/VO-ge, responsibility and
  waiting drills, Say it in Cantonese and integrated role-play.  102 new
  lexicon entries, 169 new audio clips, 279 active characters and a
  488,288-byte CantoFont.  Validator 37 lessons / 1,146 cards / 0 errors /
  26 informational findings; preview at `https://160.30.240.168:9466/student/`
  (`canto`/`test`) with build `20261208-fsi26-source`.  Production and
  accounts staging 9456 untouched.
- `docs/design/GL-CANTONESE-INTERMEDIATE-05.md` — 2026-12-08, FSI Lesson 28
  chapter **FSI 28 — The registered letter** (base `7a4458b`, tag
  `gl-cantonese-intermediate-05`): six sessions, 260 cards on the postman and
  amah dialogue, 只要/一……就/將, 除咗……之外, 除非, 不如 and practical
  letter/telegram/phone drills.  181 new lexicon entries, 160 new word clips,
  79 new sentence clips, 403 active characters and a 563,356-byte CantoFont.
  Validator 49 lessons / 1,651 cards / 0 errors / 34 informational findings;
  preview at `https://160.30.240.168:9466/student/` (`canto`/`test`) with build
  `20261208-fsi28-source`.  Production and accounts staging 9456 untouched.
- `docs/design/GL-CANTONESE-INTERMEDIATE-04.md` — 2026-12-08, FSI Lesson 27
  chapter **FSI 27 — Comparing languages** (base `bc68c32`, tag
  `gl-cantonese-intermediate-04`): six sessions, 245 cards on the consulate
  conversation, 似/有啲, duplicated measures/多數, 其實/囉噃/唔同 and
  comparison drills.  81 new lexicon entries, 151 new audio clips, 330 active
  characters and a 518,572-byte CantoFont.  Validator 43 lessons / 1,391 cards
  / 0 errors / 30 informational findings; preview at
  `https://160.30.240.168:9466/student/` (`canto`/`test`) with build
  `20261208-fsi27-source`.  Production and accounts staging 9456 untouched.
- `docs/design/GL-CANTONESE-FSI28-INTEGRITY-01.md` — 2026-12-10, audit of
  `20261210-fsi27-complete-01` → `20261210-fsi28-complete-01`: the card drop
  1,460 → 1,321 is exactly the old six-session FSI 28 draft (260 cards) being
  replaced by the completed seven-session chapter (121 cards); lessons 55 → 56
  because only `fsi-original-28-day-07` was added; release diff 0 removed,
  132 added, 15 changed (6 version-only); characters net −5 (8 left card use,
  3 entered) with 681 character files and the font unchanged; audio and lexicon
  are supersets; 76 of 79 old FSI 28 SRS identities match.  Three old FSI 28
  sentences are no longer taught (audio kept).  Live Jyutping is composed from
  lexicon word entries, so the plan-level gam2/man6/man2 corrections are not
  displayed; recorded with a 54-row native review register in
  `docs/design/GL-CANTONESE-NATIVE-REVIEW-REGISTER-01.md`.  No content change
  or deployment; 9456, production, runtime and S1 untouched.
- `docs/design/GL-CARD-SRS-AUDIT-2026-12-07.md` — 388 due reviews explained:
  194 lesson-specific identities × reading/listening; 42 unique words and 26
  expressions, with 58 synthetic expression identities and 94 duplicate word
  copies.  All due immediately; scheduler unchanged.
- `docs/design/GL-SRS-CORRECTION-REPORT.md` — 2026-12-08, build `20261208-srs5`
  integrated staging (9456): course-scoped SRS identities (42 words ×3
  modalities +25 expressions ×3 =201 due), versioned migration merging
  duplicate lesson states without summing mastery, 30-card/5-minute review cap,
  exact lesson audio resolution and missing-audio skip, lesson-style review
  presentation, cloud `__course__` sync row, and build activity feedback/attempt retention.  Integrated staging has cloud accounts, mobile-safe home cloud panel,
  teacher progress/backup, classroom/progress and a bridge-safe two-step
  teacher creator; the legacy one-call route remains disabled.  Validator 0 errors; cloud
  restore and external teacher boundary verified.
- `docs/design/GL-LANGUAGES-PERSISTENCE-CORRECTION.md` — 2026-12-08, build
  `20261208-srs5`: per-item SRS state rows plus bounded history chunks
  (`__srs_*`, 40 events/row; max tested 4.7 KB), persistent pending-save queue
  with retry and Synced-only-on-ack, same-day Again retries persisted, sentence
  production with English cue, body salt/hash account creation with validation,
  and `best`/`reviewEnrolled` cloud restoration.  Tested 1000-history storage,
  malformed requests, fresh-browser restore and controlled backend restart.
  Staging DB backed up; disposable accounts removed.
- `docs/design/GL-STAGING-RELIABILITY-20261208.md` — 2026-12-08, integrated
  staging 9456 recovery: Caddy 502 was caused by the Glon HTTPS listener
  aborting before bind, leaving no backend on 9455; backend and Caddy now run as
  linger-enabled user systemd units with failure restart, external HTTPS,
  learner login, teacher dashboard and build `20261208-srs5` verified.  The
  corrupted listener diagnostic is recorded as a separate runtime defect.
- `docs/design/GL-SRS5-RUNTIME-INTEGRATION.md` — 2026-12-08, build
  `20261208-srs5` moved onto clean runtime export `281a3d49` (verified runtime
  `0c7f0efe`; application retained at `b653e75`). Binary
  `4b6a250e…1eed3`; bridge test 45/0 **HTTPS_BRIDGE PASS** in an isolated
  network namespace; 9456 backend now runs the new binary, modules/web.glon and
  glon-lib under linger-enabled systemd with external HTTPS, learner login,
  teacher dashboard and a persisted ordinary progress save verified.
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
- `docs/glon-shop-product-spec.md` — Glon Shop (browser/shop application target).
- `docs/distributed-glon-agents.md` — distributed/federated agent architecture.
