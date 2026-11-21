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
  - A set-word updates the nearest existing binding, else it creates a local of
    the current call. Library code must therefore choose local names that no
    global uses (the Pratt parser uses a `pt-` prefix).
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
| emitted code / data-stack headroom | 12,454 cells / ~3,674 cells, after the GC worklist guard added 117 cells (from 12,337 / ~3,791) [2026-11-06] | each native costs far more than it looks (a CALL ≈ 21 cells, an EXIT ≈ 17 [handoff]) |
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

**[MEASURED] AvP G5y renderer-only room detail (2026-11-15, 64K configuration, WSLg D3D12).**
A visual-only change in `experiments/glon-doom` added a room-specific OpenGL
ceiling layer and cabinet hardware. It does not touch S1, parser semantics,
collision, navigation or the G5x2 door. The final executable is 6,146,536
bytes (+25,080 from G5x2); GL texture memory rises by 16,384 bytes to
9,894,784 for one 64x64 RGBA texture. Loader/heap are unchanged. Interleaved
old/new medians: standard 960x600 object benchmark 52.7 -> 54.2 FPS; room-detail
960x600 209.4 -> 218.5 FPS; room-detail 1920x1080 122.8 -> 120.4 FPS (-1.9%,
within the observed spread). Full report:
`experiments/glon-doom/G5Y-ENGINEERING-DETAIL-REPORT.md`.

**[MEASURED] AvP G5z renderer-only GLON industrial pass (2026-11-15, 64K
configuration, WSLg D3D12).**
A visual-only change in `experiments/glon-doom` rebuilt the fixed corridor
drums/crates and the north-wall engineering control bank. `objects.glon`,
`doom.glon`, collision extents, movement, AI, the G5x2 door and frozen S1 are
unchanged. All labels and instrument panels use one generated 512x256 RGBA
atlas, adding **524,288 bytes** of GL texture memory to **10,419,072 bytes**.
The final executable is **6,172,112 bytes** (+25,576 from clean G5y; +21,120
from the diagnostic baseline). Loader/heap are unchanged at 54,601/33,600 in
the matching corridor captures. Same-session five-run medians: standard
960x600 object benchmark 42.1 -> 45.8 FPS; control-bank pose 116.3 -> 115.8;
container-only pose 115.6 -> 102.2 at 960x600 and 84.5 -> 73.4 at 1920x1080.
The localized container-view cost is textured-surface fill; it stays above
65 FPS. Full report: `experiments/glon-doom/G5Z-GLON-CORPORATION-REPORT.md`;
matched evidence under `experiments/glon-doom/evidence/g5z/`.

**[MEASURED] AvP G6a continuous ambient audio (2026-11-15, 64K
configuration, WSLg D3D12 + PulseAudio).**
A host-only audio change in `experiments/glon-doom` adds two continuous ambient
layers from the supplied `g5y.zip` pack. No Glon, parser, collision, AI, visual
or frozen-S1 semantics changed. The 44.1 kHz mono s16le sources are converted
to S16, crossfaded at the loop boundary (1.0 s ship, 0.5 s ventilation) and
mixed on SDL's audio thread at 44.1 kHz stereo, 1024 frames. Default volume is
60%; `M` mutes and `[`/`]` adjust by 5. Decoded loop memory is 3,042,900 bytes;
the two source WAVs are 3,175,288 bytes on disk. The final executable is
6,181,624 bytes (+9,512). No new direct library dependency was added (SDL2 was
already linked; PulseAudio/ALSA remain transitive). The mixer costs about
0.003-0.005 ms per 23.22 ms block. Ten 360-frame interactive smoke medians were
82.1 FPS with audio and 86.1 FPS without (-4.6%, ranges overlap); the device
test opened PulseAudio and shut down cleanly, and an unavailable driver fell
back gracefully. Playback was not judged by listening. Full report:
`experiments/glon-doom/G6A-AMBIENT-AUDIO-REPORT.md`; evidence under
`experiments/glon-doom/evidence/g6a/`.

**[MEASURED] AvP G6a Freesound 873687 ambience replacement (2026-11-15, 64K
configuration, WSLg D3D12 + PulseAudio).**
The two synthetic G5y ambience loops were removed and replaced by one converted
Freesound recording: Tommaso Motteran, sound 873687, CC BY 4.0. The source is
24-bit stereo 44.1 kHz, 34.000068 s; the runtime asset is 16-bit mono 44.1 kHz,
1,499,403 frames / 2,998,920 bytes. The existing 1.0 s crossfade loop engine
plays 1,455,303 frames (33.000068 s), consuming 2,910,606 bytes. The mixer,
volume/mute, device fallback, Glon semantics and frozen S1 are unchanged. The
final executable is 6,181,632 bytes. Six 360-frame interactive smoke medians
were 110.8 FPS with audio and 124.0 FPS without (-10.6%, ranges overlap); mixer
cost is about 0.004 ms per 23.22 ms block. Real PulseAudio, dummy and unavailable
drivers all opened/continued and shut down as designed. Playback was not judged
by listening. Full report: `experiments/glon-doom/G6A-AMBIENT-AUDIO-REPORT.md`;
evidence under `experiments/glon-doom/evidence/g6a/`.

**[MEASURED] AvP G6b event-driven sound effects (2026-11-15, 64K configuration,
WSLg D3D12 + PulseAudio).**
A host-only audio change in `experiments/glon-doom` retains the G6a 873687
ambient loop and adds six converted event clips to one SDL2 mixer: door
open/close, Alien shriek, rifle shot, wall thud and cargo impact. The mixer has
8 voices; door/Alien voices are exclusive with a 125 ms replacement fade;
door/Alien use distance attenuation; wall/cargo use blocked-position resolution
plus existing object extents, a 350 ms cooldown and no gameplay physics. The
G5r weapon is static, so the rifle effect has an explicitly presentation-only
F/LMB preview and does not change ammo, damage, AI, collision or Glon
semantics.

Assets are 3,821,200 bytes on disk; decoded runtime audio is 3,732,340 bytes
(ambient loop 2,910,606 + SFX 821,734). The executable is 6,190,464 bytes
(+8,832 from G6a). Six 360-frame graphical smoke medians were 172.1 FPS with
audio and 180.9 without (-4.9%, ranges overlap); the ambient-plus-8-voice mixer
cost is about 0.007-0.009 ms per 23.22 ms block. Real PulseAudio, dummy and
unavailable driver paths all behaved; playback was not judged by listening.
Full report: `experiments/glon-doom/G6B-SOUND-EFFECTS-REPORT.md`; evidence under
`experiments/glon-doom/evidence/g6b/`.

**[MEASURED] AvP G6b.1 interactive sound fixes (2026-11-15, 64K configuration,
WSLg D3D12 + PulseAudio).**
The G6b playtest exposed a zero-valued door-open enum being discarded by
`if (ev)`, wall collisions requiring both axes to be stationary, and quiet /
leading-silent effect clips. G6b.1 adds an explicit `SFX_NONE=0` sentinel, a
report-only `doom/player-hit` flag from the existing movement resolver,
trims Alien/cargo leading silence (64/79 ms -> about 14 ms), rebalances gains,
uses a 256-frame callback buffer and requests `PULSE_LATENCY_MSEC=25` when
unset. No movement, collision, AI, rendering or Glon semantics changed.

The executable is 6,198,952 bytes (+8,488 from G6b); assets are 3,811,498 bytes
on disk and 3,722,638 bytes decoded. Six 360-frame graphical smoke medians were
132.0 FPS with audio and 139.2 without (-5.2%, overlapping ranges); the
ambient-plus-8-voice mixer costs about 0.002 ms per 5.80 ms block. A graphical
F/E/W smoke produced door-open, door-close, wall and cargo requests and
callbacks; E2E tests produced nonzero PCM. The software request-to-callback
path was 0.1-19 ms before and 0.07-8.37 ms after; speaker/server output latency
was not reliably measured and needs a user playtest. Full report:
`experiments/glon-doom/G6B1-SOUND-FIX-REPORT.md`; evidence under
`experiments/glon-doom/evidence/g6b1/`.

**[MEASURED] AvP G6c portal animation and WSLg audio transport (2026-11-15,
64K configuration, WSLg D3D12 + PulseAudio).**
The engineering-room turbine's inner face now uses a procedural additive
energy surface at the existing rotor coordinates; all layers stay inside 0.52
of the 54-unit face and the outer machinery is unchanged. A deterministic GL
test reports 7,018 changed pixels in a central 960x600 mask; portal-only
180-frame runs measured 171-216 FPS at 960x600 and 109-134 FPS at 1920x1080.

Audio source onsets are immediate; the game request-to-callback path is under
9 ms. The dominant remaining latency is the WSLg PulseAudio **RDPSink**:
`pa_sinks` reports 1209.40 ms sink latency (configured 6.26 ms), and the stream
probe reports 20.32 ms buffer + 628.42 ms sink = 648.74 ms. This is outside
the game process and cannot be removed without changing the WSLg/Windows
transport. No artificial offset was added. The door-close source was re-cut
from 3.15-4.35 s to remove the 1.7 s quiet pre-slam section. Full report:
`experiments/glon-doom/G6C-PORTAL-AUDIO-REPORT.md`; evidence under
`experiments/glon-doom/evidence/g6c/`.

**[MEASURED] AvP G6d native Windows x86-64 port (2026-11-15, Windows host via
WSL interop).**
The unchanged G6c host/game logic was cross-compiled with Zig 0.13.0 and SDL2
2.30.9 for `x86_64-windows-gnu`. Platform differences are isolated in
`platform_win.h` plus conditional host includes/root/capture code; timestamp
variables were widened to 64 bits because MinGW `long` is 32-bit. The
distribution uses native Windows OpenGL and **WASAPI**. The PE is 6,546,432
bytes; the distribution is 22,075,065 bytes. Native Windows self-test, input,
audio, SFX, E2E, portal-test, portal shots and graphical smoke passed. WASAPI
reported a 10 ms default period, 3 ms minimum, 1056-frame buffer (~22 ms at
48 kHz) and 0 ms stream latency; request-to-callback traces were 0.66-9.29 ms,
versus the WSLg RDPSink 632-649 ms reported in G6c. Acoustic/physical-input
playtest remains for the user. Linux full `make test` still passes and frozen
S1 is unchanged. Full report:
`experiments/glon-doom/G6D-WINDOWS-PORT-REPORT.md`; evidence under
`experiments/glon-doom/evidence/g6d-win/`.

**[MEASURED] AvP G6d A-3 side-entrance visual regression (2026-11-15).**
The side-corridor opening at `x=1152..1280, y=384` was crossed by decorative
south-wall panel geometry drawn at `y≈374..383` for `x=780..1260`. The panels
were non-collidable, so the opening was traversable while visually obstructed.
They were introduced by G5p (`a3886fc`); G5o (`98e96ad`) had no such panel.
Fix `7121aab` clips only south-wall decorations at the opening, leaves
north-wall geometry and collision untouched, and adds `--entrance-test`
(panel-span plus traversal checks) to `make test`. Linux full tests and frozen
S1 pass; the Windows distribution was rebuilt and native Windows
self/entrance/WASAPI tests pass. Evidence:
`experiments/glon-doom/evidence/g6d-entrance/`.

**[MEASURED] AvP G6e first combat loop (2026-11-15).**
The rifle combat rules live in `doom.glon`; the host only supplies a fire tick,
presents hit/death states and plays rifle SFX when authoritative ammo
decreases. A shot spends ammo and requires depth, 640-unit range, an aim-ray
circle test and clear `doom/los`; damage is 25. Hit state `3` expires after two
updates to living state `1`/`0`; dead state `4` is terminal and skips the Alien
update until reset. `doom/reset` restores 100 health and 24 ammo. The old host
rifle cadence was removed. Loader headroom was handled by host-side normalized
movement masks and minimal render blocks in non-rendering tests; no capacity or
frozen S1 change. Full Linux tests, native Windows self/combat/WASAPI tests
pass. Report: `experiments/glon-doom/G6E-COMBAT-REPORT.md`.

**[MEASURED] AvP G6f death collapse and corpse (2026-11-15).**
Glon owns states 3 (four-tick hit reaction), 4 (18-tick collapse) and 5
(terminal corpse); the host receives `state` plus the reused `e2dep` phase and
only renders an existing-sprite billboard rotation, flash and dim. A shallow
circular corpse collision (`radius2 144` plus player radius) prevents walking
through while leaving room around it. Shots cannot damage state 4/5; reset
restores health/ammo/state. Full Linux tests and native Windows
self/combat/WASAPI tests pass. The collapse is a rigid sprite tip, not an
articulated animation; frames were inspected but physical playtest is pending.
Report: `experiments/glon-doom/G6F-DEATH-COLLAPSE-REPORT.md`.

**[MEASURED] AvP G6f.1 corpse stability and muzzle flash (2026-11-15).**
The apparent corpse movement was renderer-side: state 5 fell through living
Alien frame selection, and the corpse billboard was rolled around camera-right;
world coordinates, collision centre and door state were invariant. State 5 now
uses idle art and low fixed world-axis planes (GL) or a centered flattened
sprite (CPU), with no camera-facing corpse rotation. A 600-frame stationary
test verifies state/phase/coordinates and corpse-region pixel hashes. Accepted
Glon shots (ammo decrease) drive an 80 ms GL muzzle flash/recoil; rejected shots
do not. Generic collision audio is the metallic source: `cargo_impact` near the
crate, otherwise `wall_thud`; no audio was removed. Full Linux and native
Windows tests pass. Report:
`experiments/glon-doom/G6F1-CORPSE-STABILITY-REPORT.md`.

**[MEASURED] AvP G6f.2 door aperture and audio sync (2026-11-15).**
The CPU door renderer used the binary collision threshold (`door_open<32`) as a
full-door visibility switch, hiding the corridor while a physical aperture
remained. It now renders door columns only outside `320±door_open`; GL already
used geometric leaves. Door close/open events were already at transition start;
the close asset's impact onset (~680 ms) was late relative to the 267 ms
animation, so close playback starts at a measured 410 ms offset (impact ~270 ms),
while opening starts at 0. Events fire once. Unused runtime `doom/lines` data was
removed for loader headroom; actual level geometry is hard-coded. Full Linux and
native Windows tests pass. Report:
`experiments/glon-doom/G6F2-DOOR-SYNC-REPORT.md`.

## 7. Vocabularies and experiments (status)

| Item | Status | Where |
|---|---|---|
| `s/` strings (`s/+ s/= s/length s/print`) | shipped library | `demo/shop/strings.glon`; laws §9a |
| `s/` string extension (`s/at s/slice s/span s/scan-set s/from-int`) | shipped **optional** library (API approved 2026-11-07); loaded after `strings.glon` only by sessions that need it | `demo/shop/strings-ext.glon`; laws §9a; tests `r0_s1_string_ext_tests.c` |
| `l/` LaTeX vocabulary v001–v002, `/latex/` page, v003 infix front end (JS) | **deployed** (milestone complete 2026-11-07: `3bfabe9`, `6cdae85`, `e5df1a0`); tested in CI on every publish | `experiments/glon-latex/` |
| `p/` Pratt parser v004, written in Glon, plus its own `s/at s/slice s/span s/from-int` (its `s/span` is the byte-set scanner) | **[FINDING] experiment, committed but not deployed; a subset of v003's grammar, not a replacement for it; frozen by checksum (`FROZEN.sha256`)** | `experiments/glon-pratt/GLON-PRATT-V004.md` |
| `it/` iterator vocabulary v001 and `lx/` lexer over it (after Chris Ross-Gill's iterator concept) | **[FINDING] experiment, not deployed, not yet used by a parser** | `experiments/glon-iter/GLON-ITER-V001.md` |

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

### G5g AvP execution-cost investigation [FINDING]

[MEASURED 2026-11-14, `experiments/glon-avp-g5g`, native 64K, GCC 11.4.0
`-O2`, WSL2 AMD Ryzen 5 7535U]

- **G5f wall regression is a host-build effect, not a wall/row algorithm
  effect.** The G5f game under a host without the G5f projection diagnostic code
  measured 103.65 ms wall; the G5f host measured 136.62 ms. Wall-stage S1
  operation count was identical: 33,377,988 per textured frame (160 rays,
  1,600 candidates; 208,612 ops/ray, 20,861/candidate). The exact
  microarchitectural cause is undetermined; function/loop alignment flags did
  not help. Host diagnostics must be isolated from production measurements.
- **G5f rows work.** Row-stage operations fell from 16,622,624 (G5e) to
  5,188,130 (G5f), 68.8%; row time fell from ~51.8 ms to ~18.5 ms under the
  same host. Wall is ~84% of the remaining textured render instruction count.
- **Primitive cost is small; macro cost is large.** Assembled S1 loops cost
  roughly 1.6–3.1 ns per additional primitive; normal Glon recursion measured
  22–33 µs per 60-level workload (add 22.6, divide 26.9, branch 30.2, memory
  33.5 µs/level). An isolated 160-ray/10-wall Glon workload measured a median
  112.4 ms versus 0.00126 ms native C (identical checksum, ~89,000×).
- **Loader frontier.** `GC_LOADER_HP` is a permanent bump pointer into
  `[40000,54800)` (14,800 cells), not managed heap or code. After prelude + game
  + host blocks it used 14,162 cells (638 free); the game contains no masm and
  adds 0 code cells (runtime code 12,454). A 128-integer table cost 144 loader
  cells (~1.125/int); 320 integers were refused with 222 cells free. A compact
  per-ray wall table therefore does not fit as ordinary loader data.
- **Stationary view cache.** A reversible last-scene cache (camera + player +
  door + Alien/tracker + render mode signature) had 99.4% hits in a static
  corridor state. Frame production fell from ~168 ms to ~6.7–7.5 ms, but
  input-to-visible-update remained ~168–179 ms because a turn invalidated the
  cache. At 60 Hz CPU use was ~41% (busy loop ~84%). This is an idle
  optimisation, not a responsiveness improvement.
- **Diagnostic safety.** Opcode/HOST/branch counts came from the separate
  `s1_prof.c` build; production still links frozen `s1.c`. Instrumented and
  ordinary fixed-frame hashes matched, and all existing tests and the frozen-S1
  check passed. No primitive, memory-map, resolution, artwork or gameplay
  change was made.
- **G5h direction.** Isolate production and diagnostic host code, keep the
  64K map, and measure a compact prepared-wall representation against the
  638-cell loader margin before attempting another renderer rewrite. The
  current macro cost is evaluator/activation dominated, not primitive
  arithmetic dominated.

### G5h AvP prepared wall execution [MEASURED]

[MEASURED 2026-11-14, `experiments/glon-avp-g5h`, native 64K, GCC 11.4.0
`-O2`, WSL2 AMD Ryzen 5 7535U]

- **Prepared execution works within the frozen substrate.** The existing
  `masm`/RAW lowerer compiles the 10-wall calculation once into S1; no primitive
  or memory-map change. Integrated under `--raw-wall`, the wall stage falls from
  33,377,988 to 4,555,404 S1 operations/frame (86.4%) and from 6,014,444 to
  846,833 HOST calls/frame (85.9%). Per candidate: 20,861 → 2,847 operations;
  3,759 → 529 HOST calls.
- **Measured game effect, same host binary:** textured 6.2 → 19.5–20.3 FPS
  (wall 129.34 → 18.53 ms; total 160.53 → 51.23 ms); simple 6.7 → ~30.4 FPS.
  The raw path passes the complete default self-test, including deterministic
  framebuffer, floor/wall/ceiling alignment, materials, door, Alien, occlusion
  and repeated-session loader stability.
- **Memory:** raw mode adds ~170 loader cells (14,162 → 14,322 used; 478 free)
  and ~1,702 code cells (`asm_here` 13,126 → 14,828; limit 16,128). There is no
  data table or managed allocation in the raw workers; managed frontier is
  33,472 and GC is 0. The raw file is loaded only in the experimental mode.
- **Preparation:** isolated load 0.39 ms; 10/10 edge/camera cases and full
  160-ray checksum 112,340 match native C. The main remaining costs are the
  Glon wrapper/output and texture rows, not wall arithmetic.
- **Reserve primitives:** not justified. The 86% reduction came from removing
  repeated evaluator lookup/traversal, not from a missing instruction.

### G5i AvP Alien sprites and visual diagnosis [MEASURED]

[MEASURED 2026-11-14, `experiments/glon-avp-g5i`, native 64K, GCC 11.4.0
`-O2`, WSL2 AMD Ryzen 5 7535U]

- **Alien assets:** the requested `sprites/sprites.png` is absent; the only
  supplied sheet is the G5d environment contact sheet, which has no Alien art.
  G5i therefore uses five original 64×128 transparent pixel-art frames
  (`idle`, `walk1`, `walk2`, `attack`, `side`) generated by
  `tools/gen_alien_sprites.py`, with no contaminated crops. PNG total 49,111
  bytes; compiled arrays 163,840 bytes, outside Glon memory.
- **Rendering:** native alpha sampling/blending, nearest filtering, distance
  shading and simulation-tick animation. Glon still owns position, state,
  door/LOS occlusion and the projected rectangle. Sprite cost is 0.10–0.11 ms
  when visible and close; no green placeholder/rectangle remains.
- **Performance:** raw-wall textured median 21.8 FPS, wall 15.54 ms, texrow
  20.24 ms, total 45.78 ms; visible close Alien 21.1 FPS, sprite 0.10 ms,
  total 47.30 ms. Wall S1/HOST counts are unchanged (4,555,404/846,833);
  managed frontier 33,472, GC 0; loader 14,322 used / 478 free; code 14,828 of
  16,128. Absolute wall time varies with documented host layout.
- **Wall diagnosis:** a checker texture on the existing geometry/materials
  showed no hidden strip gaps; blockiness is dominated by 320×200 internal
  resolution, 3× nearest scaling, 2-pixel projection columns, repeated 64×64
  tiles and four shading levels. Bilinear final-framebuffer scaling softens
  edges but blurs texels; it is optional (`--filter linear`), not default.
  Environmental resolution/tiling is deferred to G5j; G5d artwork unchanged.

### G5j AvP wall tiling diagnosis [MEASURED]

[MEASURED 2026-11-14, `experiments/glon-avp-g5j`, native 64K, GCC 11.4.0
`-O2`, WSL2 AMD Ryzen 5 7535U]

- **Root cause of the Tetris walls:** the G5d wall textures are non-tileable
  contact-sheet crops. Opposite-edge RGB differences are 160–414 for old wall
  assets versus 0.4–7.7 for two new original seamless 64×64 textures. The UV
  checker found no hidden wall-strip gaps; repeated 64×64 tiling creates hard
  seams. Low 320×200 resolution, 2-pixel rays and four shade levels amplify the
  pattern but are secondary.
- **Configuration A** (320×200, 160 rays) remains the supported practical
  configuration. 320 rays are blocked by the loader cost of four hosted
  ray-block sources (478 cells free); 640×400 requires parallel Glon
  projection/texrow work because the wall U formula, horizon and 200-row
  texrow data are hardcoded. No ray/block duplication was used.
- **New textures:** `panel_v2` and `service_v2`, original seamless assets;
  32,768 compiled bytes, no Glon loader/managed allocation. New textures
  visually restore continuous panels. Median performance: new textures 19.6
  FPS (wall 17.73 ms), smooth shading 21.4 FPS, new+smooth 21.6 FPS vs 21.7
  baseline; all above 15 FPS. Smooth shading is host-only and leaves Glon
  S1/HOST counts unchanged.
- **Preserved:** G5h raw wall (4,555,404 S1 ops, 846,833 HOST/frame), G5i Alien
  sprites, 64K map, loader 14,322/478 free, code 14,828/16,128, managed 33,472,
  GC 0.

### G5k AvP flat surfaces, clutter and cover [MEASURED]

[MEASURED 2026-11-14, `experiments/glon-avp-g5k`, native 64K, GCC 11.4.0
`-O2`, WSL2 AMD Ryzen 5 7535U]

- **Flat surfaces** remove the Glon texrow pass (`0 S1 ops/0 HOST` in the
  opcode profile) and replace it with a native gradient. Raw-wall medians:
  A textured 20.6 FPS / floor 21.4 ms / total 48.6 ms; B flat 33.2 FPS /
  floor 2.35 ms / total 30.1 ms. About 19 ms is removed.
- **Six compact objects** (`objects.glon`, loaded only with `--objects`) add
  shared Glon projection/collision and four original 64×96 prop sprites.
  C flat+objects: 27.5 FPS / floor 5.3 ms / total 36.4 ms. D cover:
  26.7 FPS. Object cost is ~6.3 ms, leaving a net floor saving.
- **Occlusion:** objects and Alien are depth-sorted with alpha compositing;
  object-vs-wall is screen/door-state based, not per-pixel. This limitation is
  explicit. Object collision is shared by Marine and Alien; no pathfinding.
- **Memory:** object sprites 98,304 compiled bytes; object mode loader
  14,210 used / 590 free (raw), managed 33,632, GC 0, code 14,828/16,128.
  Default mode remains compact and does not load `objects.glon`. No frozen
  capacity changed.

### G5l AvP OpenGL renderer [MEASURED]

[MEASURED 2026-11-14, `experiments/glon-avp-g5l`, WSLg, AMD Ryzen 5 7535U,
AMD Radeon integrated, Mesa OpenGL 4.2 compatibility, GCC 11.4.0 `-O2`]

- **Hardware verified:** `D3D12 (AMD Radeon(TM) Graphics)`, vendor Microsoft,
  Mesa 23.2.1-1ubuntu3.1~22.04.4. OpenGL 2.1 compatibility fixed-function
  backend in the SDL host.
- **Benchmarks (120 frames, objects/Alien):** CPU G5k 320×200 27.5 FPS;
  GL 320×200 60.0 FPS; GL 640×400 62.4 FPS; GL 960×600 57.7 FPS. GL sim
  11.9–12.6 ms, submit+glFinish 2.05–2.34 ms. GPU is not resolution-bound at
  these sizes; object/status/Glon work dominates.
- **ABI:** static walls/door/floor/ceiling are a one-time renderer ABI copy;
  dynamic camera, door, object records, Alien status and Glon `light-phase`
  are supplied per frame. No wall/texrow S1 work in GL mode. CPU renderer
  remains the default/fallback.
- **Visual:** illuminated ceiling panels, subtle localized pulse from Glon
  light phase, depth-tested objects/Alien, door occlusion, transparent sprite
  edges. G5h raw wall and G5i Alien remain intact; no primitive/memory-map
  change.
- **Memory:** loader 14,082 used / 718 free; heap 33,600; GC 0; executable
  596,696 bytes. Static geometry should move into a compact Glon scene block
  in G5m; sound remains a proposed event ABI.

### G5m Playable OpenGL AvP and creature replacement [MEASURED]

[MEASURED 2026-11-14, `experiments/glon-avp-g5m`, WSLg, AMD Ryzen 5 7535U,
AMD Radeon, Mesa OpenGL 4.2 compatibility, GCC 11.4.0 `-O2`]

- **Playable GL loop:** normal `./build/doom` now runs the same fixed-timestep
  Glon input/simulation loop through `interactive_gl`, with W/S/A/D, arrows, E
  and Esc. CPU remains `--renderer cpu`; GL failures fall back with a diagnostic.
  Real WSLg key events verified W movement, one-shot E door opening, Right turn
  and D strafe on both GL and CPU. E was double-triggered and GL masked off turn
  bits 16/32; both are fixed and regression-tested via `--input-test`.
- **GL performance** with objects/128x192 Alien: 320x200 60.0 FPS, 640x400
  66.0–67.4 FPS (sim 9.9–10.2 ms, submit+finish 2.4–2.7 ms), 960x600 57.7 FPS;
  CPU reference 27.5 FPS. Larger creature assets and host changes correlate with
  a lower range than G5l's ~60 FPS; still responsive and faster than CPU.
- **Resize fix:** GL windows are resizable; viewport/projection/HUD use the
  actual drawable size every frame, with vertical FOV preserved, full-window
  aspect-fill, HUD circularity and a scale cap. Maximized and non-16:10 windows
  were verified; `--resize-test` covers 640x400–1600x900.
- **HUD fix:** GL initially omitted the CPU motion tracker. The shared
  `tracker_blip()` mapping now drives both CPU and GL from the same Glon
  `detected/tside/tdepth/state/door_blocked` state; a depth-disabled
  screen-space GL overlay restores the ring, bar and blip. `--tracker-test`
  covers ahead/right/left/behind/near/out-of-range.
- **Orientation fix:** GL texture upload now reverses source rows; the previous
  upside-down Alien was the GL texture-origin mismatch. New 128x192 creature
  frames are upright, transparent and depth-tested.
- **Artwork:** original procedural biomechanical creature, 6 states (idle,
  walk1/2, attack, side, death), near-black/eyeless/ribbed/clawed. Death asset
  not wired (no death state). No copyrighted art.
- **Limits:** static wall geometry remains a renderer-side ABI copy. Manual
  physical-keyboard verification remains recommended. Loader 14,185 used/615 free; heap 33,600; code 13,126/16,128;
  executable 924,496 bytes; no frozen-memory or primitive change.

### G5n AvP industrial corridor greybox [MEASURED]

[MEASURED 2026-11-14, `experiments/glon-avp-g5n`, WSLg D3D12 AMD Radeon,
Mesa OpenGL 4.2 compatibility, GCC 11.4.0 `-O2`]

- **Implemented:** real 3D corridor architecture in the existing GL backend:
  bulkhead walls, recessed wall panels/trim, projecting wall/ceiling/floor ribs,
  lower service housings, pipes/conduits, recessed ceiling fixtures, floor
  plates/grates/drains, framed near/far bulkheads and 3D object masses.
- **Artwork gate open:** all materials are temporary flat solids. The approved
  reference at `/mnt/c/users/anon_/downloads/corridor.png` was used only as art
  direction; no crops or new low-quality procedural textures are claimed as
  final. `G5N-ASSETS.md` specifies required final assets. Alien remains pending
  separate artwork.
- **Performance:** 640x400 measured 31–46 FPS (simulation 19–20 ms); 960x600
  36.2 FPS. Immediate-mode geometry adds draw cost; still interactive but below
  G5m. Loader 14,082 used/718 free; heap 33,600; GC 0; executable 1,035,848.
- **Preserved:** GL default and CPU fallback, resize drawable viewport, controls,
  doors/collision/Alien state, tracker/HUD, ceiling pulse, frozen S1/64K.

### G5o AvP corridor artwork pipeline [FINDING]

[FINDING 2026-11-14, `experiments/glon-avp-g5n`, WSLg D3D12 AMD Radeon]

- Supplied prototype art pack installed under `assets/corridor/`; replacement
  manifest installed, original G5n manifest preserved in Git history.
  `tools/gen_corridor_textures.py` generates 512² runtime arrays from the
  1024/512 source PNGs, bounding executable growth.
- Only the first three materials were integrated: recess panel (per panel),
  bulkhead steel (far door, U corrected so A-3 is upright), floor plate (per
  deck section). The other eleven materials remain pending.
- Recess panels and bulkhead materially improve the corridor. Floor material is
  low-contrast, stretched over 36×100 plates and repeats; source edge metrics
  (floor 44.9/104.8, panel 67.6/142.6, bulkhead 61.4/471.0 RGB units) confirm
  the supplied images are not seamless. The visual-quality gate remains open.
- Performance with art: 640×400 37.6–59.4 FPS; 960×600 51.1 FPS. Loader/heap
  unchanged (14,185/615, 33,600); executable 4,181,800 bytes. Frozen S1 and
  all controls/gameplay unchanged.

### G5p AvP corridor composition [FINDING]

[FINDING 2026-11-14, `experiments/glon-avp-g5p`, WSLg D3D12 AMD Radeon]

- Replaced flat ceiling panels with framed recessed fixtures, warm lenses and
  grille geometry; retained the Glon light pulse.
- Replaced the art-mode black floor grid with a world-scaled deck-texture surface
  (128-unit plate UVs), plate seams, central drain and narrow edge grilles.
- Reduced prop records and kept them wall-mounted. Records remain the sole
  visual/collision source; no separate object state.
- Measured 960×600 32.2 FPS / 31.01 ms and 640×400 32.8 FPS. This is below the
  G5o ~51 FPS baseline; immediate-mode geometry submission is the main cost.
- Loader 14,082 used / 718 free; heap 33,600; executable 4,185,600 bytes.
- Floor/ceiling/prop artwork remains prototype/placeholder; final seamless deck,
  light insert and prop materials are explicit dependencies.

### G5p corrective: material coverage and performance [FINDING]

[FINDING 2026-11-14, `experiments/glon-avp-g5p`, WSLg D3D12 AMD Radeon]

- Blank spawn/door surfaces were missing material assignments: base floor,
  ceiling and all `gl_walls` used flat-colour helpers, and the near door had no
  texture. Existing `gl_wall`/`gl_plane` helpers now cover all room/corridor
  walls and floor; both door faces use `GT_DOOR`; lower housings use tinted
  service material. Deliberate dark recesses/ribs/fixtures stay dark.
- Corridor CPU submission is only 0.5–0.9 ms; static geometry rebuild is not the
  bottleneck. A display-list cache was rejected because WSLg D3D12 fell below
  1 FPS. Forced `glFinish` cost 2.3–6 ms and is now opt-in (`GLON_FINISH=1`).
- Matched clean runs: G5o 53.7 FPS at 960×600 and 34.0 FPS at 2080×1300; G5p
  corrective 51–62 FPS and 40.7–44.5 FPS respectively. Remaining frame time is
  Glon tick (~6–9 ms) plus state extraction (~5–6 ms).

### G5q Alien reference conversion [FINDING]

[FINDING 2026-11-14, `experiments/glon-avp-g5p`, WSLg D3D12 AMD Radeon]

- The supplied 1536×1024 concept sheet has a real alpha channel but is not a
  validated fixed-grid atlas: labels, an info box, variable spacing and merged
  silhouettes are present. Five isolated poses were cropped, excluding labels,
  and converted to 192×144 RGBA frames with one common scale, foot baseline and
  foot pivot. No procedural creature was generated.
- The five replacement textures preserve the existing idle/walk1/walk2/attack/
  side frame selection and timing. Billboard width changed 1.0→1.8 to preserve
  the new 4:3 silhouette; AI, collision and detection are unchanged.
- Full idle/walk/turn/hit/death sequences and per-frame pivot metadata remain
  missing artwork. The sheet must not be described as a validated sprite atlas.
- 960×600 measured 51.6 FPS (sim 13.33 ms, submit 0.76 ms); executable
  4,251,192 bytes; loader/heap unchanged. Frozen S1 and all regression tests pass.

### G5r pulse-rifle reference integration [FINDING]

[FINDING 2026-11-14, `experiments/glon-avp-g5r`, WSLg D3D12 AMD Radeon]

- The four supplied weapon references are 1672×941 opaque corridor illustrations,
  not transparent sprites. The pulse rifle/hand was hand-masked to a 768×406 RGBA
  asset; corridor background and the baked display digits were removed. The
  carry-handle opening required a separate silhouette hole.
- Glon now owns `doom/ammo` (initial 24). OpenGL draws the live value with
  seven-segment quads in the blanked display; no firing/reload/consumption
  mechanics were invented.
- The overlay is static, bottom-right, 60% of drawable width, and independently
  resizes. Software fallback has no first-person weapon.
- 960×600 measured 66.0 FPS (sim 7.15 ms, submit 0.77 ms); `make test` and frozen
  S1 pass. Corridor, floor, Alien AI, controls and tracker are unchanged.

### G5s Directional Alien sprites [FINDING]

[FINDING 2026-11-14, `experiments/glon-avp-g5s`, WSLg D3D12 AMD Radeon]

- G5s combines the G5q Alien baseline (`a131440`) with the G5r pulse-rifle work
  (`7183ae6`) and the G5p orientation report (cherry-picked, not merged). The G5r
  rifle and live 24-round display remain visible.
- Seven isolated poses were extracted at native source resolution from two
  1536×1024 reference sheets: frontal idle, two frontal approach frames,
  three-quarter, side, rear and frontal attack. Poses are 188–268 source pixels
  tall; no upscaling or generative detail was used. Component masks prevent
  adjacent tails from entering a crop.
- Selection uses the actual Alien movement for approach/retreat plus the
  camera-relative screen angle for front/three-quarter/side. Frontal approach now
  alternates the two genuine frontal poses. Attack is always frontal. The side
  pose is horizontally mirrored only for the opposite crossing direction.
- Directional acceptance passes in-game: the Alien approaches head-on with a
  frontal silhouette. Close-up resolution fails: a 188–268 px source is displayed
  at roughly 600–740 px near attack range. The supplied art is not sufficient for
  a sharp close-up.
- 960×600 measured 95.3 FPS (sim 4.56 ms, submit 0.63 ms) without object mode and
  54.9 FPS (sim 11.61 ms, submit 0.83 ms) with objects; the same G5r baseline
  measured 93.7/48.5 FPS. Loader 53,337 (54,201 with objects); heap 33,440
  (33,600 with objects); executable 6,074,896 bytes. `make test` and frozen S1
  pass.



### G5t engineering room geometry [FINDING]

[FINDING 2026-11-14, `experiments/glon-avp-g5t`, WSLg D3D12 AMD Radeon]

- The spawn room is converted into one distinct engineering compartment from
  the two supplied concept references. The corridor, deck material, Alien AI,
  rifle/ammo, tracker, doors and controls are unchanged. No map, collision,
  frozen S1, memory-layout or language-semantics change was made.
- **[DECISION]** The room upgrade is renderer-side geometry placed around the
  perimeter; Glon collision remains unchanged. A central door-to-spawn lane
  (roughly `y=256..384`) is kept clear. This preserves the current world and
  mechanics for this pass; adding machinery collision would be a separate
  gameplay/navmesh change.
- Reusable components: `eng_rail_x/y`, `eng_hazard_x`, `eng_pipe_x/z`,
  `eng_tray_x`, `eng_fixture`, `eng_wall_bay_x/y`, `eng_grille_y`,
  `eng_cabinet_x/y`, plus `eng_generator`, `eng_coolant`, `eng_walls` and
  `eng_overhead`. The turbine adds `gl_cyl_y`, `gl_disc_x/y`,
  `gl_cyl_z_lit/y_lit` and `gl_turbine_face`.
- Geometry: front-facing turbine drum/rotor, two coolant vessels with valve
  wheels and manifold, service cabinets, control bank, recessed wall bays,
  ventilation grilles, structural posts/ceiling beams, four overhead pipe runs,
  four cable trays, five recessed ceiling fixtures and restrained indicator
  lights. Existing `GT_SERVICE` panels are tinted for room use; no new bitmap
  material was added. The art floor remains the existing deck material.
- Navigation: the player starts at `(320,320)`; the door lane and spawn are
  clear, and the trace reaches the corridor normally. Large equipment is outside
  the central lane. Equipment has no new collision, so the player can walk
  through it if deliberately walked into; this is recorded as a limitation, not
  a hidden gameplay change.
- 960×600, 180-frame matched medians: no objects 97.1 FPS (sim 4.56 ms, submit
  1.06 ms, total 10.30 ms) versus G5s 117.5 FPS (8.51 ms). With objects: 63.1
  FPS (sim 10.68 ms, submit 1.11 ms, total 15.85 ms) versus G5s 65.7 FPS
  (15.23 ms). That is about 17% lower without objects and 4% lower with objects;
  the room remains above 60 FPS at 960×600. Loader 53,337/54,201; heap
  33,440/33,600; executable 6,092,080 bytes.
- Directional Alien captures and room captures show depth-tested occlusion
  around the new geometry. `make test` and frozen S1 pass.



### G5u Alien obstacle navigation and room accessibility [FINDING]

[FINDING 2026-11-14, `experiments/glon-avp-g5u`, WSLg D3D12 AMD Radeon]

- The G5t engineering room is the actual spawn room (`x=128..768, y=128..640`),
  not a second room. The normal player state is `(320,320)`, Alien
  `(1120,320)`, door closed. The normal GL launch now applies a one-time
  `doom/angle: 240` orientation so the initial view includes both the door and
  engineering machinery; `doom/start-angle` remains `0`, preserving tests,
  trace and scripted-capture expectations.
- Confirmed failure: with the player at `(760,350)`, Alien at `(970,368)` and
  the `(940,370)` barrel present, the Alien attempts x but is rejected by the
  barrel; y reaches the target alignment and stops. It remains at `(968,352)`
  for at least 240 ticks. This is a real AI limitation, not a rendering freeze
  or a player misunderstanding.
- Fix: `doom/update-alien` performs the original direct x/y pursuit first. If
  no position change occurs and the target is beyond attack range, it sets a
  signed 14-tick sidestep on the perpendicular axis. The side is chosen from
  the corridor side (`y>320` or `x>768`), and every step still calls
  `doom/check-all` (walls, doors and objects). The primary axis is retried each
  avoid tick; once it moves, direct pursuit resumes. No teleport, pathfinding,
  new collision primitive or frozen-S1 change was made.
- `doom-host.c` also has `--g5u-nav DIR W H [legacy]` for deterministic
  before/after movement traces and GL screenshots. `legacy` suppresses the
  sidestep. The ordinary interactive executable was launched at 640x400 and
  logged the new spawn orientation and unchanged Alien/rifle state.
- Performance at 960×600, 180-frame matched medians: no-object 86.5 FPS
  (sim 5.51 ms, submit 1.10 ms, total 11.56 ms) versus G5t 104.3 FPS (9.59 ms);
  with objects 51.4 FPS (sim 13.24 ms, submit 1.20 ms, total 19.46 ms) versus
  G5t 60.2 FPS (16.62 ms). The added Glon avoidance checks cost about 17% in
  no-object mode and 15% with objects; the game remains above 50 FPS with
  objects. Loader after host blocks: 174 cells free; table probe largest 128,
  so the compact fix is near the 64K loader limit. Executable 6,100,344 bytes.
- `make test`, G5s directional capture and frozen S1 pass. Room/machinery
  collision remains visual-only from G5t; the player can walk through equipment,
  and the local sidestep is a bounded corridor/obstacle heuristic, not a general
  navmesh.



### G5v engineering-room materials [FINDING]

[FINDING 2026-11-14, `experiments/glon-avp-g5v`, WSLg D3D12 AMD Radeon]

- The corridor's richer look comes from three existing 512×512 art textures
  (`GT_ART_WALL` bulkhead/A-3, `GT_ART_PANEL` recessed vent panel,
  `GT_ART_FLOOR` plate), uploaded with linear filtering and repeat, plus
  per-face tinted immediate-mode shading. There are no GL lights or dynamic
  shadows; brightness is baked into face colours and additive `gl_light_panel`
  quads.
- Room walls/cabinets previously passed material **enums** to
  `gl_tex_quad_tint`, which takes a GL texture name. The resulting numeric
  texture names happened to sample other textures, contributing to the flat
  room palette. G5v uses `gl_tex[...]` consistently and applies the existing
  panel texture to room bays/cabinets.
- Room panel faces use fixed-function `GL_ADD` texture-environment mode to
  re-expose their dark albedo while retaining texture detail. No second texture
  pipeline, new texture asset or per-frame upload was added. Large casing
  surfaces reuse a crop of the bulkhead steel above the A-3 plate; flat-lit
  cylinders (drum/tanks/pipes) avoid the braided look produced by wrapping the
  plate texture around small radii.
- Lighting is baked/emissive: cool overhead rails/lenses and panel washes, warm
  turbine core/floor glow, darker pipe/casing undersides, soot/oil decals and
  restrained indicator lights. The A-3 corridor is pixel-identical before/after.
- Matched 960×600, 180-frame medians: no objects 91.2 FPS (10.97 ms total)
  versus G5u 84.5 FPS (11.83 ms); with objects 60.1 FPS (16.63 ms) versus G5u
  54.9 FPS (18.22 ms). Executable 6,113,024 bytes (G5u 6,100,344); loader
  high-water unchanged at 53,705/54,569 cells; additional texture memory 0.
- `make test`, frozen S1, normal interactive launch, G5u navigation, directional
  Alien captures and rifle/ammo checks pass. Room machinery still has no
  collision (existing G5t limitation), the room remains darker than the
  corridor, and the improvement uses opaque albedo/additive shading rather than
  true local illumination.



### G5w machinery texture mapping [FINDING]

[FINDING 2026-11-14, `experiments/glon-avp-g5w`, WSLg D3D12 AMD Radeon]

- Root cause of the flat machinery: the `gl_cyl_x/y/z`, `gl_disc_x/y`,
  `gl_turbine_face`, `eng_pipe_x` and `eng_pipe_z` helpers all disabled
  `GL_TEXTURE_2D`, called `gl_rgb` and emitted no `glTexCoord`. G5v's textured
  cabinet/panel boxes did not touch those paths. G5v's material-enum vs
  `gl_tex[...]` bug was already fixed for panels; G5w makes the same binding
  rule explicit for machinery.
- G5w adds smooth cylindrical helpers (`gl_cyl_x_tex_smooth`,
  `gl_cyl_y_tex_smooth`, `gl_cyl_z_tex_rot`), annular turbine mapping
  (`gl_ring_y_tex`), planar cap/valve mapping (`gl_disc_*_tex`), and static UVs
  generated per vertex. Each helper binds one existing texture, emits UVs and
  disables texturing afterwards. Shading is smooth per-vertex `cos(angle)`,
  avoiding the faceted/dark-band look.
- Safe crops from the existing 512×512 corridor art avoid the A-3 sign:
  bulkhead top (`v 0.02–0.38`) and bottom (`v 0.64–0.98`) strips, and the
  clean upper floor-plate field (`u 0.18–0.82`, `v 0.05–0.42`). No texture
  uploads, new assets or per-frame image work were added.
- Surfaces now genuinely textured: turbine drum and front ring, both coolant
  vessel bodies and caps, both red valve wheels, overhead and wall pipe bodies,
  plus the G5v cabinet/casing boxes. Small pipe flanges/couplings retain flat
  steel: texturing 16 tiny flange surfaces added roughly 20% to the matched
  frame cost, so that cosmetic gain was rejected.
- Matched 960×600, 180-frame medians: G5v 88.7/59.6 FPS (recorded report
  91.2/60.1) versus G5w 91.1/60.4 FPS; no measurable regression. Executable
  6,117,184 bytes (G5v 6,113,024; +4,160). Loader high-water unchanged at
  53,705/54,569 cells. Texture memory 0 bytes.
- The existing plate/panel art is not a seamless cylinder material. Reusing it
  makes pipes read as fine ribbing/knurling at close range rather than a smooth
  brushed tube; the A-3 wall and floor textures also carry rivet/seam structure
  that had to be cropped around. A dedicated seamless weathered-steel/pipe
  texture would improve close-ups, but no new asset/pipeline was introduced.

### G5x high-resolution sliding blast door [MEASURED]

[MEASURED 2026-11-14, `experiments/glon-avp-g5x`, WSLg D3D12 AMD Radeon]

- The supplied G5x concept sheet was cropped to two native-resolution leaves:
  450×785 (left) and 410×785 (right), about 7 texels per world unit. The old
  OpenGL path used one embedded 64×64 `tex_door` across the whole 128-unit
  face. No upscaling or procedural replacement is used.
- The OpenGL door is now two 64×112 leaf slabs, 8 units thick, inside a
  24-unit-deep casing with side receiving pockets. Its leaf travel is computed
  directly from Glon's existing `door_open` (0..64): 0 closed, 32 clears the
  unchanged collision threshold, 64 parks both leaves in the pockets. There is
  no renderer-side door state machine and no gameplay/VM/frozen-S1 change.
- The leaves are runtime raw-RGB assets (`assets/doors/*.rgb`), loaded once by
  `gl_upload_rgb_file()`. A missing asset fails loudly rather than silently
  reverting to the old 64×64 door. Texture memory adds 2,700,400 bytes.
- Matched 960×600, 180-frame runs: G5w 81.9/54.0 FPS versus G5x 82.1/53.4 FPS
  (no objects/objects). Executable 6,121,456 bytes (G5w 6,117,184); loader
  high-water unchanged at 53,705/54,569 cells; heap 33,440/33,600.
- [FINDING] Embedding the two leaves as C arrays added 2.7 MB to `.rodata`,
  shifted `.bss` by 2.7 MB, and consistently slowed the same benchmark
  (object GL run about 48 FPS versus 57 FPS) with no rendering-code change.
  Runtime asset loading restored the original layout and performance. Large
  static art arrays should therefore be treated as a measurable layout risk,
  not merely as binary size.
- Native-source limitation: 450/410 pixels per leaf is far better than 64×64
  but not the 1024×2048-per-leaf ideal; the extreme 24-unit route close-up
  still shows source softness. Full report:
  `experiments/glon-doom/G5X-BLAST-DOOR-REPORT.md`.

### G5x2 native-resolution blast-door leaves [MEASURED]

[MEASURED 2026-11-15, `experiments/glon-avp-g5x2`,
WSLg D3D12 AMD Radeon(TM) Graphics]

- The supplied G5x2 artwork is two independent 1070×1470 front views. The
  64×112 leaf face cannot use that aspect without stretching, so the converter
  keeps the full height and trims 230 pixels from each **outer** edge: two
  840×1470 leaves (13.125 texels per world unit, versus about 7.0 in G5x).
  The inner seam edges are retained; no upscaling, mirroring or procedural
  reconstruction is used. Source checksums and the crop are enforced by
  `tests/check_g5x2_door.py`.
- Geometry, casing, side pockets, leaf travel, `door_open` thresholds,
  collision, Alien navigation and frozen S1 are unchanged. The executable is
  still 6,121,456 bytes; loader high-water/heap stay 53,705/54,569 and
  33,440/33,600. GPU texture memory rises from 2,700,400 to 9,878,400 bytes
  (+7,178,000).
- Sampling stays on the renderer's `GL_LINEAR` path, with `GL_CLAMP_TO_EDGE`
  for the leaf quads (they span exactly 0..1, so repeat filtering could blend
  the seam edge with the opposite edge).
- [FINDING] Mipmapping these textures is a measurable loss on this driver.
  Both `GL_LINEAR_MIPMAP_LINEAR` and `GL_LINEAR_MIPMAP_NEAREST` raised
  object-mode tick time from about 8.9 to 11.5 ms and reduced median FPS to
  about 55–59. The GL_LINEAR no-mipmap path keeps tick time level (median
  8.86 → 9.04 ms) and object-mode median 67.0 → 65.2 FPS (-2.7%, within run
  spread); no-object mode was 98.2 → 106.9 FPS in the same randomized session.
  Mipmapping large leaf textures should not be re-enabled without a fresh
  driver measurement.
- Native-source limitation: at 1920 the 24-unit close-up still shows some
  source softness because 840 source pixels cover roughly 1500 screen pixels.
  The outer-edge crop also removes the left vent and the right baked control
  strip (the latter is not functional). Full report:
  `experiments/glon-doom/G5X2-DOOR-TEXTURE-REPORT.md`.

### G6M AvP forward-section construction kit [MEASURED]

[MEASURED 2026-11-17, `experiments/glon-avp-g6m-forward`, WSLg D3D12 AMD
Radeon(TM) Graphics]

- G6M extends the vessel forward from the accepted G6L east-corridor end. The
  deck is oriented with `+X` as bow, `+Y` starboard, `-Y` port. World bounds
  expand from `x=128..1280, y=128..1024` to `x=128..2784, y=-192..1024`.
  New spaces: central access corridor `x=1280..2144, y=224..416`;
  communications `x=1376..1760, y=-192..224`; crew quarters
  `x=1760..2144, y=-192..224`; medical `x=1376..1760, y=416..832`;
  engineering control `x=1760..2144, y=416..832`; bridge
  `x=2144..2784, y=64..576`. The accepted G6k/G6L spawn, door, rooms, cocoon
  and alien behaviour are retained.
- **[DECISION]** Forward rooms are assembled from a reusable construction kit
  (`g6m_room_shell`, `g6m_corridor`, `gl_portal_x/y`,
  `gl_observation_window_x/y`, `g6m_screen_x/y`, `g6m_console_x/y`,
  `g6m_ceiling_light`, `g6m_bunk`, `g6m_locker`, `g6m_med_bed`,
  `g6m_med_cabinet`) rather than per-room bespoke geometry. Standard clear
  room span is `384×416`, central corridor `864×192`, portal `160` wide and
  `116` high, window glazing `z=32..112`. The kit is documented in
  `experiments/glon-doom/G6M-CONSTRUCTION-RECIPES.md`.
- **[DECISION]** The renderer, collision and LOS tables are kept in lockstep:
  20 G6M wall segments in `gl_walls[]` (materials 4/5), `doom/check-forward`
  and `doom/los-forward`. `tests/check_g6m_layout.py` parses all three and
  fails on any difference. Collision/LOS use shared ordered axis-aligned
  segment primitives (`doom/seg`, `doom/los-seg`).
- **[FINDING]** The evaluator's 512-form block limit was the binding source
  limit, not the 25,000-cell loader. Adding the G6M tables directly to
  `doom/check-all` or `doom/los` failed with `parse error (too_large)`.
  Splitting them into `doom/check-forward` and `doom/los-forward` fixed the
  function bodies. The top-level block was also at the limit: adding one
  top-level form failed until the existing scalar setup block was wrapped in
  a `do [ ... ]`, freeing top-level form slots. Future forward-section work
  must budget search forms as well as cells.
- Loader after game load: `used=20831 free=4169`; after host blocks:
  `used=22146 free=2854`. These are the same 65,536-cell/25,000-loader
  reference profile; no memory-map or frozen-S1 change.
- `make test` passed (exit 0) on the final Linux build, including
  `--g6m-station-test`, `--g6m-traversal-test`, retained G6L tests, full
  gameplay/audio suite and the frozen-S1 check. `--g6m-traversal-test` walks
  from the original spawn `(320,320)` through the central spine, bridge and
  all five rooms and returns to `(320,320)` using normal movement/collision.
- 28 Linux OpenGL/D3D12 captures at 960×600 were inspected against the
  supplied references. Evidence is under
  `experiments/glon-doom/evidence/g6m/`; the deck plan is
  `evidence/g6m/layout.png`. The rooms are stylised industrial
  texture-composed interpretations, not photoreal reproductions.
- Windows cross-build: `dist/g6m/windows/doom.exe`, 8,275,968 bytes,
  SHA-256 `eb1039bd...`. Native Windows visual/gameplay acceptance remains
  pending; this is not declared complete.

### G6N AvP automatic doors and signage [MEASURED]

[MEASURED 2026-11-18, `glon-avp-g6m-forward`, WSLg D3D12 AMD Radeon(TM)
Graphics]

- G6N adds **seven** automatic blast doors using one component: the retained
  engineering entrance `x=768 y=256..384` (128 wide), main access
  `x=1280 y=256..384` (128), bridge `x=2144 y=224..416` (192), and the four
  G6M room doors `y=224/416, x=1488..1648/1872..2032` (160 each). The G6M
  rooms, layout and portals are otherwise unchanged.
- **[DECISION]** Door configuration is canonical in `doom-host.c`
  (`g6n_doors[]`) and is injected into Glon at load as one **flat** config
  block plus a mutable `open,target,timer` state block. The automatic
  controller lives in `g6n-auto.glon` and is loaded only when automatic doors
  are enabled. This is the same mechanism for every door; door 0 keeps the
  accepted `door-open`/`door-target` compatibility aliases for legacy tests.
- **[DECISION]** Collision/LOS use the two actual leaf spans:
  `start..mid-travel` and `mid+travel..end`, with
  `travel=width*open/128`. Visual panels, movement collision and LOS therefore
  derive from the same `open` value. Closed leaves cover the full portal; fully
  open leaves leave no collision segment.
- **[FINDING]** The G6M mirrored wall lettering was caused by one U direction
  being used for a wall viewed from both sides. G6M wall skins (materials 4/5)
  now draw both faces with opposite U order and let depth select the near face.
  Door signs use the same four-direction screen-right mapping
  (`g6n_sign_axis`). The bridge north/south wall captures show A-3 readable on
  both sides.
- Loader after game load (automatic doors off): `used=22121 free=2879`; after
  host blocks `used=23442 free=1558`; loader table probe largest 384. With
  automatic doors on, after host blocks `used=23974 free=1026`. The optional
  controller costs about 532 cells when loaded.
- **[FINDING]** The 512-form limit was not the G6N binding limit. Moving the
  controller into the base file and adding nested door config rows caused
  loader-table/cumulative test-parse exhaustion in the long navigation test.
  Fixes: flat door config, optional `g6n-auto.glon`, compact two-call
  `multi_scene` test helpers, and per-hatchling confinement flags so the
  existing AI test scenes are not forced into engineering-room bounds.
- Hatchlings now carry a confinement flag set by cocoon hatching; player and
  main-Alien proximity triggers doors, scuttlers do not. The engineering
  doorway remains a hard room-local boundary for newly hatched scuttlers.
- Full `make test` passed, including `--g6n-door-test`,
  `--g6n-orientation-test`, 17 G6N captures, retained G6L/G6M tests, audio,
  gameplay and frozen-S1. Windows cross-build: `dist/g6n/windows/doom.exe`,
  8,293,888 bytes, SHA-256 `668c2525...`. Native Windows acceptance remains
  pending.

### G6N.1 directional door proximity and audio [MEASURED]

[MEASURED 2026-11-18, `glon-avp-g6m-forward`, WSLg D3D12 AMD Radeon(TM)
Graphics]

- **[DECISION]** Side-room door activation is directional, not a single circle
  centred on the door. Axis-1 doors use a configurable rectangle:
  `side=±1`, `corridor_depth=72`, `room_depth=420`, `edge=8`. The 192-wide
  corridor's centre lane (`y≈296..344`) is outside the 72-unit approach
  depths, so pass-by no longer opens all four side doors. Intentional approach,
  room-side activation, main-Alien activation, obstruction reversal and
  independent state are preserved. Axis-0 corridor doors keep their circular
  `proximity` radius. No room geometry moved.
- **[DECISION]** Opening and closing sounds use distinct per-door voice tags
  (`100+i` open, `200+i` close), not one shared tag. Starting a closing sound
  now leaves the opening hiss alive instead of stopping it. Voice capacity is
  16, enough for seven independent doors. Door-open gain is 1.35. The
  transition helper emits exactly one event per CLOSED/OPENING/OPEN/CLOSING
  change; `OPEN`/`CLOSED` emit none. Reversal stops the pending close tag
  before the new open sound.
- The opening asset was already loaded (`door_open.wav`, 97,020 mono frames,
  2.2 s); the defect was event/tag interaction, not a missing asset.
- Loader with auto doors off: after game `22121/25000` (`2879` free); after
  host blocks `23442/25000` (`1558` free). Auto doors on: after host blocks
  `23974/25000` (`1026` free); the optional controller costs about 532 cells.
  No new 512-form failure.
- Full `make test` passed including `--g6n-door-test`,
  `--g6n-orientation-test`, `--g6n-audio-test`, 17 G6N captures, retained
  G6L/G6M/gameplay/audio tests and frozen-S1. Windows cross-build:
  `dist/g6n1/windows/doom.exe`, 8,303,616 bytes, SHA-256 `6e60d282...`.
  Native Windows acceptance remains pending.

### G6M vs G6N door performance decomposition [MEASURED]

[MEASURED 2026-11-18, `glon-avp-g6m-forward`, Linux WSLg D3D12 AMD Radeon(TM)
Graphics, 960×600/180-frame GL bench plus headless corridor-walk probes; native
Windows G6M/G6N comparison remains authoritative]

- G6M-equivalent (G6N controller, door collision/LOS, door rendering, new-door
  audio and two-sided G6M walls disabled): GL total **63.80 ms/frame**,
  **15.7 FPS**; headless tick **9.995 ms**, corridor throughput **454.2
  units/s**, 100-tick distance **800**.
- G6N full: GL total **119.87 ms/frame**, **8.3 FPS**; headless tick **22.451
  ms**, corridor throughput **219.2 units/s**, distance still **800**.
- Disabling door collision+the LOS checks: GL **71.12 ms/frame**, **14.1 FPS**;
  disabling collision alone: **91.87 ms/10.9 FPS**; disabling LOS alone:
  **94.69 ms/10.6 FPS**. The door collision/LOS path is therefore the dominant
  regression, together worth about **49 ms/frame**.
- Controller: about **4.05 ms** per forced update; disabling it in the rendered
  bench recovered only about **6 ms/frame** (8.3→8.8 FPS) because it is not
  active near every queried door each tick. Audio dispatch: **0.0001 ms**;
  no new-door audio changed GL by under 3 ms in the run. Door render submit
  was ~3.1 ms and disabling it changed the average by ~0.3 ms; two-sided walls
  also secondary.
- Per-tick movement speed is unchanged: 100 forward ticks always move exactly
  **800 units**. The loss is simulation throughput/frame time; the fixed-step
  interactive loop consequently processes fewer ticks per real second.
- No fix was applied. Normal G6N.1 defaults remain active; the perf flags and
  a default-off broadphase candidate are instrumentation only. Reference
  binaries under `dist/g6m`, `dist/g6n`, `dist/g6n1` were not overwritten.
  Report: `experiments/glon-doom/G6M-G6N-PERFORMANCE-INVESTIGATION.md`.

### G6N.2 door collision/LOS broadphase [MEASURED]

[MEASURED 2026-11-18, `glon-avp-g6m-forward`, Linux WSLg D3D12 AMD Radeon(TM)
Graphics, 960×600/180-frame GL bench plus headless corridor-walk probes; native
Windows remains authoritative]

- G6N.2 adds a **static union AABB** over the seven door portals, expanded by a
  32-unit radius pad: `x=736..2176, y=192..448`. `doom/check-forward` rejects
  the door list when the collision point is outside it; `doom/los-forward`
  rejects when the LOS segment AABB is outside it.
- The exact leaf narrowphase is unchanged: `door-leaf` plus the two leaf `seg`
  tests for collision and the two `los-seg` tests for LOS. Closed, partially
  open and fully open leaves remain governed by the same leaf spans.
- Broadphase is enabled by default (`g6n_door_broadphase`); the comparison flag
  is `--g6n-no-door-broadphase`. The older controller-only broadphase remains
  default-off and separate.
- Deterministic G6N door probes are **byte-identical** with broadphase on/off
  across closed/partial/open leaves, centre/edge collision, centre/leaf LOS,
  player/Alien triggers and side-door independence.
- Headless corridor walk from `(1300,320)`: broadphase on **22.522 ms/tick,
  216.4 units/s**; off **22.269 ms/tick, 219.0 units/s**. The walk is inside
  the union, so the coarse broadphase cannot reject the side doors; distance
  remains exactly **800**.
- GL 180-frame bench: broadphase on **90.73 ms/frame, 11.0 FPS**; off
  **104.92 ms/frame, 9.5 FPS** (**13.5%** lower frame time); G6M-equivalent
  **59.14 ms/frame, 16.9 FPS**. The union helps queries outside the door field
  but does not reach the G6M baseline.
- **[FINDING]** The remaining measured bottleneck is the exact per-door leaf
  narrowphase in the central corridor, which lies inside the union. A
  per-door/group index is the next step; it was not implemented because the
  task required reporting the remaining bottleneck before further changes.
- Full `make test`, G6N/G6N.1, G6M/G6L and frozen-S1 passed. Windows G6N.2:
  `dist/g6n2/windows/doom.exe`, 8,309,248 bytes, SHA-256
  `e81ed0a7c8f2631eeee2605a0ae53ed21c1306e1c8df36b6bd956dca165dd664`.
  Reference G6M/G6N/G6N.1 binaries were not overwritten.
- Report: `experiments/glon-doom/G6N2-BROADPHASE-REPORT.md`; evidence:
  `experiments/glon-doom/evidence/g6n2/`.

### G6N.3 stopped; move to a library-backed host [DECISION]

[DECISION 2026-11-18] Stop bespoke 3D-engine development. Glon should use
established rendering, collision, audio and asset-loading libraries through a
small, stable host interface. Evaluate the library and interface separately.

- **Implemented:** G6L, G6M, G6N, G6N.1 and G6N.2. G6N.2 is a conservative
  global union AABB over all seven portals before the exact door narrowphase.
  It is exact-equivalent on the deterministic door probe set and reduces GL
  frame time from **104.92 ms to 90.73 ms**, but the central corridor remains
  inside the union and the exact per-door leaf narrowphase remains the
  bottleneck.
- **Not implemented:** the G6N.3 expanded layout, per-door AABB rejection,
  broadphase/narrowphase counters, 95th-percentile benchmark reporting, and
  the G6N.3 Windows build. The layout/room requirements are preserved in
  `experiments/glon-doom/G6N3-EXPANDED-SHIP-DESIGN.md`; the checkpoint and
  findings are in `G6N3-STATUS.md`.
- **[FINDING]** Per-door/group broadphase prototypes inside the recursive
  Glon `check-door`/`los-door` path hit the current loader/VM limits
  (`loader_exhausted` or machine HALT) and were not retained. Hot-loop spatial
  indexing belongs in the host/library collision layer, not the 64K Glon
  recursion path.
- **Preserved:** movement speed, frozen S1, the 64K memory map, audio, door
  state and all reference binaries. No reference binary was overwritten.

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

All of these are **[PROPOSAL]**s from investigations on 2026-11-06. None has
been approved or built, except the two GC worklist safeguards now recorded in
§6.

| Proposal | Summary | Key conditions and risks |
|---|---|---|
| **GC worklist sized by memory profile** | (c) a worklist sized by memory profile (for example 2,048 entries for a 65,536-cell heap), in a region of its own. Items (a), the build-time assertion, and (b), the bounded push, are **implemented** (§6) | must land with, or before, any heap enlargement; the build-time assertion enforces this |
| **256K memory profile** | a separate worktree or build. Only frozen change: `MEM_CELLS` → 262,144. Order-preserving map: main return stack ~65,536, managed heap ~65,536, loader ~49K, 8 tasks. Estimated ~675-deep recursion and ~15× usable heap | needs the worklist sized by profile first (the build-time assertion will refuse it otherwise); every fixed address in `r0_s1.h`/`m1_layout.h` and the seeded datatype addresses must move together; tests with literal addresses; slower GC sweeps; 4× WASM memory. The 64K reference stays the baseline |
| **Tail-call optimisation** | reuse the caller's frame for calls in tail position, including inside `either` and a final `do`; in an experimental build flag only | must not eliminate a frame an argument depends on (escape law (1), `return`, Guard of Binding, stack-local contexts); runaway loops would no longer halt, so it needs a fuel limit; diagnostics and benchmarks change. About 2× parser nesting; unbounded tail loops in general |
| **Segmented return stack** | switch to a new segment at closure invocation; frames already save absolute RP, so returns restore the old segment | pointers stay stable, but it gives no capacity gain without more total memory |
| **Smaller activations** | size contexts to their actual bindings instead of 16 slots (64 cells) | changes when `CONTEXT_FULL` fires; touches the context, hash and promotion code |

A dynamically growing *contiguous* return stack was investigated and **not
recommended**. It would relocate frames and stack-local contexts that are
referenced by absolute address, and it would require changing the frozen `s1.c`.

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

## 11. Raylib host POC and structured component ABI [MEASURED]

[MEASURED 2026-11-18, branch `glon-raylib-host-poc`, base `ee106b7`,
Linux WSLg D3D12 AMD Radeon, raylib 5.5.0 static built in /tmp, GLFW/X11,
OpenGL 4.2, 1280×720]

- **POC commit `75ffd6fcd19314b9c7bf32b68ca6e4971028e064`** demonstrated a
  Glon-controlled automatic door in a procedural 3D medical bay. raylib owns
  camera, input, rendering, native distance (`Vector2Distance`) and collision
  (`CheckCollisionCircleRec`); Glon owns open/target/timer, proximity timing,
  closing and obstruction reversal. The POC used 28 pre-parsed input blocks
  and stdout integer capture for state.
- **Component ABI commit `4f85a0543166bc840f46d268020c3cb319b0b78e`**
  replaced that with existing public runtime facilities:
  - edge-triggered `r0_s1_g1a_live_event("in<id>-<mask>")` for host→Glon
    input;
  - pre-parsed tick blocks and a pre-parsed `values` block read through
    `r0_s1_run_persistent` / `r0_s1_result` for Glon→host state.
  No interpreter, parser, frozen-S1 or language-syntax change. No stdout
  application-state protocol and no per-frame source parsing.
- One reusable `host-component.glon` definition drives seven independent door
  IDs. Input bits are `near`/`blocked`; state is `open`, `target`, `timer`.
  Event ordering is deterministic: input events → tick → state read. Capacity
  is fixed at seven; unknown IDs/masks are ignored; execution failures stop
  without a C fallback.
- Verification: deterministic tests pass for independent instances, event
  ordering, native distance/collision, closed-door blocking, open passage,
  delayed close, obstruction reversal, invalid IDs/masks, 1,000 repeated
  updates, loader stability (**42,708** cells, no HALT) and no C state machine.
  Evidence: `experiments/glon-raylib-host/evidence/` and
  `COMPONENT-ABI.md`/`HOST-ABI.md`.
- POC vs component ABI, five alternating runs, same scene and raylib build:
  - one door: POC median **10.907 ms avg / 16.842 ms p95 / 0.193 ms Glon**;
    ABI **10.222 / 15.998 / 0.235 ms**.
  - seven doors: POC **12.161 / 17.847 / 1.127 ms**; ABI
    **11.993 / 17.766 / 1.310 ms**.
  - frame differences are within host-load noise; **the ABI is not
    demonstrably faster**. Event communication is edge-triggered and small
    (median 0.0018 ms one, 0.0102 ms seven); tick dominates. Loader is +273
    cells over POC.
  These numbers are not comparable with G6N.2: different renderer, scene,
  workload and method.
- **[DECISION]** Glon remains the execution/behaviour substrate. Established
  libraries handle graphics, physics/collision, navigation and audio where
  appropriate. The Game Construction Set composes reusable components rather
  than recreating engines. Host interfaces stay small, explicit, bounded and
  deterministic. Frozen S1 and Glon syntax stay unchanged.
- **Deferred:** lights, switches, elevators and actors; dynamic component
  creation; a batched command API; typed state schemas; audio; Windows build.
  G6N.3 remains documented but unimplemented.

## 12. GCS-1 component composition [MEASURED]

[MEASURED 2026-11-18, branch `glon-gcs1-composition`, base `71d2013`,
raylib 5.5.0, WSLg D3D12, 1280×720]

- **Commit `f8dbeef3cc25612a7ba2b6f39fd2659b0b6b00fa`** demonstrates three
  reusable Glon component types in one raylib medical bay: seven doors, two
  switches and two lights.
- Behavioural ownership stays in Glon: door open/target/timer and obstruction,
  switch state, light state and the switch→light connection. The host owns
  input, native distance/collision, camera, rendering and object handles.
- The switch→light connection is data in `scene.gcs`:
  `link switch 0 light 0`. Switch 1 and light 1 are unlinked, proving that the
  connection is not a hardcoded C rule.
- The fixed-capacity component description (`scene.gcs`) records type, stable
  per-type ID, host object, initial state, and switch→light links. Host C
  validates the description, saves it, and reloads it into a fresh session.
- Existing structured ABI is preserved: G1A live events for `in<door>-<mask>`
  and `use-s<switch>`; pre-parsed tick and `values` blocks; state read through
  `r0_s1_run_persistent`/`r0_s1_result`. No stdout state, no per-frame source
  parsing, no interpreter/frozen-S1/language change, no C fallback state
  machine.
- Deterministic tests pass: door closed/open collision, proximity, obstruction,
  seven independent doors; switch on/off; linked light follows; unlinked light
  independent; switch/door independence; multiple events before one tick;
  invalid door/switch IDs and masks; save/reload and malformed config rejection;
  1,000 updates with loader stable at **43,252** cells and no HALT.
- Performance vs archived structured ABI `4f85a05` (medians, same environment;
  five 7-door runs, three 1-door runs):
  - 1 door: ABI **9.826 ms avg / 15.449 p95 / 0.285 ms Glon**; GCS
    **10.095 / 15.493 / 0.482 ms**; GCS draw 9.611 ms.
  - 7 doors: ABI **11.896 / 17.672 / 1.628 ms**; GCS
    **11.921 / 17.441 / 1.468 ms**; GCS draw 10.451 ms.
  - Frame differences are within host-load noise; **no speed improvement is
    claimed**. GCS event processing is ~0.0015 ms (one) / ~0.0098 ms (seven);
    tick ~0.373 / ~1.362 ms. Loader is +544 cells over the ABI.
- Evidence: `experiments/glon-gcs1-composition/evidence/`; screenshots show
  light off/on, door open with light off, and the reloaded configuration.
- **Proposed/deferred:** dynamic instance registration within a fixed arena,
  a typed/batched command and state schema, general connection graphs, audio,
  Windows raylib build, production collision/navigation. G6N.3 remains
  documented but unimplemented.

## 13. GCS-2 data-driven scene assembly [MEASURED]

[MEASURED 2026-11-18, branch `glon-gcs2-scene-assembly`, base `39b45b5`,
raylib 5.5.0, WSLg D3D12, 1280×720]

- **Commit `268df19b77f41a4df261be56dbfd82292df4cde2`** makes the GCS-1
  medical bay a scene instance rather than a host special case. The same
  executable and `host-components.glon` source load three scenes.
- Capability baseline before GCS-2: room dimensions, wall/door opening,
  corridor, switch/light positions, beds, collision and render geometry were
  hardcoded in C. GCS-1 made component IDs/initial state/links configurable but
  not the room or placements. Configuration-only construction of a second room
  was therefore not possible.
- Added host-side scene format `scene.gcs`: `scene`, `room`, `spawn`,
  `corridor`, `component`, `place`, `prop bed`, `link`. Fixed capacity 7 doors,
  2 switches, 2 lights, 6 beds. No expressions/scripts. Host validates types,
  IDs, host associations, placements, orientation limits, duplicates, links,
  room bounds, corridor/door relationship and saves/reloads the format.
- Coordinates: metres, room centred at origin, +z toward spawn, door 0 on the
  back wall at `z=-depth/2`; corridor directly behind it. Door rotations other
  than 0, general multi-room topology and arbitrary primitives are deferred.
- Host derives room walls/ceiling/floor, door gap, corridor, switch/light/bed
  meshes and collision from data. Glon receives only component counts, initial
  states and switch→light links; it still owns all behaviour.
- Scenes: medical bay (7 logical doors, 2 switches, 2 lights, 6 beds); control
  room (1 door, 2 switches, 2 lights, independent links); third scene (1/1/1).
  Selection uses `GCS_CONFIG=<file>` at startup; no recompile.
- **No-code acceptance:** frozen executable
  `dfbdfcdb13b191b962dbd07e4134b05738652654b52e90b0eb2767b1da629f12`,
  frozen `host-components.glon`
  `7f9c5db28ae868be273ccd5095ac5ce055bacdf1b3aa41ec1bc27a7f90c00030`,
  frozen host C `16ae51aa22d2c156f16dd187d89b0c81f997f9a7f40f4c659b36c2eeaaed6005`.
  `scene-third-acceptance.gcs` was written after freeze and passed scene tests;
  all hashes remained identical. This is the completion criterion.
- Tests: medical, control and third scene load; controls/links independent;
  door proximity/open; save/reload; invalid IDs/masks; duplicate/invalid
  link/out-of-range/unsupported/malformed configs; 1,000 updates; loader stable
  at **43,316** cells; no HALT; frozen S1 passes.
- Performance medians, same environment: medical GCS-1 **11.895 ms avg /
  19.773 p95 / 1.516 ms Glon**; medical GCS-2 **12.138 / 18.609 / 1.899 ms**
  (scene load 25.621 ms); control **10.009 / 16.589 / 0.599 ms** (load 22.475
  ms); third **9.329 / 13.625 / 0.594 ms** (load 21.369 ms). Differences are
  geometry/load-sensitive; **no performance improvement claimed**. SceneConfig
  static 1348 bytes; loader +64 cells over GCS-1.
- Evidence: `experiments/glon-gcs2-scene-assembly/evidence/` and
  `SCENE-FORMAT.md`, `ASSESSMENT.md`.
- **Deferred:** general entity/component system, dynamic registration, doors on
  other walls/multi-room graph, arbitrary geometric primitives, production
  collision/navigation, audio, Windows raylib host, physical acceptance.

## 14. GCS-3 multi-room spatial composition [MEASURED]

[MEASURED 2026-11-18, branch `glon-gcs3-multiroom`, base `bfa56c7`,
raylib 5.5.0, WSLg D3D12, 1280×720]

- **Commit `2cd372771774716977c482a4c73b628ac8d407d3`** adds a bounded
  room-and-connection graph while preserving the GCS-2 parser/scenes.
- Legacy GCS-2 single-room files are detected by their `room width=...` form and
  still load. New files use `room <id> x= z= width= depth= height=` and
  `connect room=A wall=... to=B wall=... door=N width=...`.
- Coordinates: metres; room `x,z` are world centres; `place`/`prop`/`spawn`
  coordinates are room-local. Walls are back/front/left/right. Connections
  require facing parallel walls with aligned perpendicular centres; one doorway
  per wall; corridor derived from the gap; door at corridor midpoint (or shared
  wall if gap 0). Up to 4 rooms/6 connections; fixed 7 doors/2 switches/2 lights/
  6 beds.
- The host validates room overlap, wall validity, door uniqueness, corridor
  overlap, out-of-bounds/orphan rooms, graph reachability from spawn, component
  IDs/links and malformed records. It derives wall openings, corridor geometry,
  collision union and multiple door planes; Glon still owns all component
  behaviour and links.
- Two-room demo: Room A medical (beds, switch0→light0), Room B control
  (switch1→light1), one door/corridor. Player walks between rooms; closed door
  blocks and open door passes. Two- and three-room layouts use the same
  executable and `host-components.glon`.
- **No-code acceptance:** frozen executable
  `6e721a178a24ff68e723502b6dce229fa2d8813538d624be00258fa5350bc805`,
  frozen `host-components.glon`
  `7f9c5db28ae868be273ccd5095ac5ce055bacdf1b3aa41ec1bc27a7f90c00030`,
  frozen host C `9425ecfeb960cd3ce7cf8c9e57ac88f9dd5cb4c77f2b7f18524277d6778926f1`.
  After freeze, `scene-multiroom-3-accept.gcs` (three-room L, different
  dimensions/positions) loaded and passed door/switch/light/loader tests with
  all hashes unchanged.
- Tests: medical/control/third legacy scenes, two/three-room multi scenes,
  valid/invalid room graphs, invalid walls/overlaps/disconnection, door passage,
  obstruction inheritance, independent switches/lights, save/reload, 1,000
  updates. Loader stable at **43,316** cells; no HALT; frozen S1 passes.
- Performance medians: GCS-2 medical **13.527 ms avg / 20.596 p95 / 1.856 ms
  Glon**; GCS-3 medical legacy **13.301 / 19.892 / 1.499**; two-room
  **12.047 / 19.180 / 0.479 ms** (scene load 18.079 ms); three-room
  **12.878 / 19.752 / 1.467 ms** (load 16.986 ms); acceptance three-room
  **14.65 / 20.66 / 1.95 ms** (load 24.19 ms). Collision microbench ~15–26
  ns/query. Static MultiScene 1888 bytes; loader 43,316. Differences are
  geometry/workload-sensitive; **no performance improvement claimed**.
- Windows: Zig 0.13.0 is present, but no x86_64-windows-gnu raylib/OpenGL/GLFW
  library set; only the Linux static raylib exists. No Windows build attempted.
- Evidence: `experiments/glon-gcs3-multiroom/evidence/`,
  `SCENE-FORMAT.md`, `ASSESSMENT.md`.
- **Deferred:** general portal graphs/non-facing walls, dynamic rooms,
  elevators/actors/audio, production collision/navigation, Windows host,
  physical acceptance.

## 15. GCS-4 deterministic procedural materials [MEASURED]

[MEASURED 2026-11-18, branch `glon-gcs4-procedural-materials`, base `0a7597b`,
raylib 5.5.0, WSLg D3D12, 1280×720]

- **Commit `df7f762839e9048491010f4b06e1e53845c1dd42`** adds host-generated
  procedural materials to the existing GCS-2/GCS-3 scenes without changing Glon
  component behaviour, collision or scene semantics.
- Implemented families: brushed metal, industrial floor plate, illuminated
  control panel. Recipes are single-line `material` records plus `surface`
  assignments in `scene.gcs`; see `MATERIAL-FORMAT.md`.
- Generation is host-only C/raylib: 256×256 RGBA images, integer hash/noise
  seed, generated once at scene load, uploaded once after the raylib context,
  bound through `GenMeshCube`/`DrawMesh`. No per-frame generation, shader or
  new graphics framework. Images are cached by recipe identity (max 8); duplicate
  recipes share a texture. Materials do not affect Glon updates or collision.
- Test/memory: `--material-test` materials=4/cache=3/hits=1/misses=3; pixel
  hashes `a3031153`, `d6cd7614`, `1ab09b52`; 3×262,144 CPU bytes and estimated
  GPU; prepare ~3.4 ms, generation ~2.5 ms. Different seed/parameters produce
  different hashes. Invalid refs/duplicate IDs/out-of-range/unsupported/malformed
  records rejected. Scene reload/cleanup unloads images/textures/mesh.
- No-code acceptance: frozen executable
  `665ef1448192c0bdfeb8717342ebc1e4220af40ed77762003057fd2761c9ea67`,
  host C `11b835ce336a61f856309567d354de61f4e249210d15c26528db5b84399f725b`,
  Glon source `7f9c5db28ae868be273ccd5095ac5ce055bacdf1b3aa41ec1bc27a7f90c00030`.
  Post-freeze `scene-material-accept.gcs` warm industrial room loaded with
  hashes `efca6272`, `eecd68f8`, `0a0b7fc4`; all hashes unchanged.
- Performance (same geometry, medians): GCS-3 medical flat **12.929 ms avg /
  18.477 p95 / 1.536 ms Glon / 11.391 draw / 17.451 load**; GCS-4 medical
  **13.641 / 19.804 / 1.863 / 11.752 / 21.939**; GCS-4 multi-room
  **11.624 / 17.504 / 0.607 / 11.021 / 23.726**. Loader 43,316; no HALT.
  Executable 1,745,880 vs GCS-3 1,736,600 (+9,280 B, 0.54%). No performance
  improvement claimed; generation is startup-only.
- Visual weaknesses recorded: visible repetition/noise, stretched wall UVs,
  flat lighting/emissive approximation, no normal/parallax maps or repeat-aware
  UVs. Materials are demonstrated, not declared photorealistic.
- Windows: generator uses portable C/raylib CPU image/texture APIs, but no
  x86_64-windows-gnu raylib/DLL or Windows OpenGL/GLFW set exists; no Windows
  build attempted. No cross-platform pixel identity claimed.
- Evidence: `experiments/glon-gcs4-procedural-materials/evidence/`,
  `MATERIAL-FORMAT.md`, `ASSESSMENT.md`.

## 16. GCS-5 composable procedural texture graphs [MEASURED]

[MEASURED 2026-11-18, branch `glon-gcs5-texture-graphs`, base `2503bf0`,
raylib 5.5.0, WSLg D3D12, 1280×720]

- **Commit `b934952`** adds host-side composable texture graphs to the existing
  GCS-2/GCS-3 scenes and GCS-4 material mapping without changing Glon component
  behaviour, collision, room graph or frozen S1.
- A texture graph is a bounded ordered DAG: `texture <id> size=...`, `node
  <id> op=...`, `output node=...`. Nine operations: solid, noise, gradient,
  glyph, transform, tile, blend, colourise, emboss. Node inputs must reference
  earlier IDs; one output per graph. See `TEXTURE-GRAPH-OPS.md` and
  `texture-ops.json`.
- Glyph sources are an embedded 8×8 project-authored bitmap subset (`g`, `R`);
  16 bytes, no external font/bitmap/licence dependency. Graph material is
  `material <id> type=graph texture=<id> repeat=<0.05..16>`; repeat changes UV
  extent only. Fixed GCS-4 families remain valid with unchanged pixel hashes.
- Limits: 4 graphs/scene, 16 nodes/graph, size 64..256, 8 cached graph
  recipes. Generation is bounded CPU/RGBA, startup-only; cache identity includes
  graph size/recipe/glyph; duplicate definitions share a texture. Glon never
  evaluates graphs and collision is unchanged.
- Determinism: `scene-texture-graph.gcs` graph hashes **`414a5e18`,
  `f1264c25`, `86d9fec5`**; prepare 19.645 ms / generation 18.480 ms; 3×262,144
  CPU bytes. Stage hashes: glyph **`0cb83fc5`**, transform **`23f71f1d`**, tile
  **`3f092045`**, final **`a89a7b8e`**. `scene-graph-cache.gcs` demonstrates a
  duplicate graph cache hit (`graph_hits=1`). Fixed GCS-4 hashes remain
  `a3031153`, `d6cd7614`, `1ab09b52`.
- No-code acceptance: frozen executable
  `2aec51888bf505b6f314f75afa2f338d570d51a07d10fcd1860f15454d97353c`,
  host C `2caa35e28220aef9b5783c268ffb98b1619c85ffec6554fe57ee2e83674b9dc4`,
  Glon source `7f9c5db28ae868be273ccd5095ac5ce055bacdf1b3aa41ec1bc27a7f90c00030`.
  Post-freeze `scene-graph-accept.gcs` combined a transformed R glyph, an
  independent noise branch, a shared tiled intermediate, repeat and colour/
  emboss; graph hash **`f0757881`**, material/scene tests passed, loader
  43,316→43,316, frozen hashes rechecked unchanged.
- Performance (5-run draw/scene-load medians): GCS-4 fixed material room
  **12.188 / 29.348 ms**; GCS-5 3-graph room **12.163 / 50.791 ms**; GCS-5
  2-room/3-graph **12.228 / 42.168 ms**; post-freeze graph room
  **11.739 / 28.763 ms**. Steady-state draw is essentially unchanged; graph
  generation is startup-only and no frame-rate improvement is claimed.
  Executable 1,759,112 B vs GCS-4 1,745,880 B (+13,232 B, +0.76%); loader
  43,316. Peak graph evaluation workspace is bounded by 16 nodes × 262,144 B
  ≈ 4 MiB; cache image 262,144 B per 256² RGBA.
- Visual/technical weaknesses: obvious tiling/repetition, nearest-neighbour
  aliasing, stretched wall UVs, flat lighting, baked emboss rather than normal
  mapping. `repeat` adds partial UV extent control but does not fix seams or
  material variation.
- Windows: no x86_64-windows-gnu raylib/DLL or OpenGL/GLFW dependency set; no
  Windows build/graphical run. No cross-platform pixel identity claimed.
- Evidence: `experiments/glon-gcs5-texture-graphs/evidence/`,
  `NO-CODE-FREEZE.txt`, `TEXTURE-GRAPH-OPS.md`, `ASSESSMENT.md`.

## 17. GCS-6 bounded OpenKTG integration [MEASURED]

[MEASURED 2026-11-18, branch `glon-gcs6-openktg`, base `476163f`, raylib 5.5.0,
WSLg D3D12, 1280×720]

- **Commit `e4041ce`** vendors Farbrausch OpenKTG (`fr_public` revision
  `8c8f82c2ae01133370e649bbc05916e7aceecadd`, path `ktg/`) as the C++ procedural
  texture backend, behind a thin C adapter. Files are byte-for-byte upstream
  copies; public-domain licence. W3TEXLIB, Werkkzeug3 and its authoring
  environment were not imported.
- The existing GCS-5 graph/fixed material paths remain. Materials select
  `type=openktg graph=<name> [normal=<name>] repeat=...` (or `backend=openktg`).
  Glon still owns component state/events/timing/links; the host owns backend
  selection, validation, budgets, OpenKTG evaluation, pixel conversion, caching,
  upload, UV/repeat and cleanup. OpenKTG never runs in the per-frame interpreter.
- Adapter operations: flat/gradient/glyph sources (adapter-owned), OpenKTG Noise,
  Cells, CoordMatrixTransform transform/tile, Paste blend, Blur, CoordRemap
  distort, DeriveNormals, Bump, ColorMatrix colourise, and a GlowRect grid
  wrapper. Semantics/bounds: `OPENKTG-OPS.md`, `openktg-ops.json`.
- Pixel conversion: OpenKTG RGBA16 (`Pixel`), 8-bit source `v*257`; adapter
  converts with `channel >> 8`, no gamma. Normal maps are data (R=X,G=Y,B=Z),
  not rendered by a normal-mapped shader; display relief uses baked Bump.
- Budgets: 256², max 8 graphs, 32 nodes, 8 MiB live intermediate, 2 MiB retained
  RGBA8, 8 materials. Liveness/known scratch checked with overflow-safe
  arithmetic. Main scene measured final 1,572,864 B, peak intermediate
  2,101,248 B, scratch 4,096 B; 6 cache misses / 0 hits. Duplicate-definition
  test: 3 definitions, 2 cache entries, 1 hit. No cross-backend sharing.
- No-code freeze: executable `d0c02a0f6e60478089fdf703b0bf7729962e661c5ce6e49839f2c36181de805d`,
  host `44ecc63ceb95788dad61855a11aa8edddffcf8f9b871560531a480525593e295`,
  adapter `abe7840dc438e11a38a074782a3076e91c30c08344a103ac87c1b96ea7f3027f`,
  Glon `7f9c5db28ae868be273ccd5095ac5ce055bacdf1b3aa41ec1bc27a7f90c00030`;
  freeze file hash `d16402455716d05aaa71ad26df7e67e492f85980ebf786d33b2233b1bb89aee8`.
  Post-freeze `scene-openktg-accept.gcs` wall hash `16779fc2`, normal
  `d1d587ef`, `OKTG PASSED`, scene/save-reload passed, loader 43316→43316,
  frozen hashes unchanged.
- Visual materials: vent grille (transformed glyph/noise/bump), weathered metal
  (noise/cells/distort/colour), bulkhead (GlowRect panels + glyph + bump),
  industrial floor (beveled GlowRect plates + noise), illuminated control
  surface (amber cells/GlowRect). Stage hashes: glyph `81a55545`, transform
  `d5ac0c05`, tile `b49fe605`, relief `e5c06c89`. Main hashes: vent `66a8305e`,
  normal `ee294f9f`, weathered `680ec827`, bulkhead `8ff54004`, floor `1b4539f3`,
  control `a0baeda8`.
- Performance (600 frames, matched final batch, 5-run medians): GCS-3 flat
  10.755/17.006/10.236 draw/13.673 load; GCS-4 fixed 11.207/17.616/10.570/25.135;
  GCS-5 graphs 11.002/16.911/10.483/38.689; GCS-6 room
  11.219/17.001/10.697/99.867; GCS-6 multi-room 11.644/17.600/11.112/36.064.
  No frame-rate improvement claimed; generation is startup-only (~112 ms for six
  graphs). Executable 1,817,880 B vs GCS-5 1,759,112 (+58,768 B, 3.34%); OpenKTG
  object 38,752 B, adapter 24,600 B, upstream static lib 39,664 B; C++ runtime
  added.
- UV: world-scale box UVs divided by material repeat are retained; same material
  tested across 12×9 and 10×8 rooms. Mipmaps + trilinear filtering reduce
  distance aliasing but not all moiré/seams. Actual normal-map shader lighting
  not implemented; baked Bump is used. Visual comparison separates richer
  content from mathematical correctness; no claim OpenKTG is inherently better.
- Windows: portable C++11/C and no OpenKTG OS dependency, but no MSVC/MinGW/Zig
  raylib toolchain or Windows execution; not verified. No push/merge/tag/release.
- Evidence: `experiments/glon-gcs6-openktg/evidence/`, `README.md`,
  `OPENKTG-OPS.md`, `RESOURCE-BUDGETS.md`, `ASSESSMENT.md`.

## 18. GCS-7 acquired procedural material library [MEASURED]

[MEASURED 2026-11-18, branch `glon-gcs7-material-library`, base `92eaf84`,
frozen GCS-6 executable `d0c02a0f...de805d`, raylib 5.5/WSLg]

- **Commit `e816d1a`** adds eight provenance-backed material recipes, translations,
  catalogue, reference source graphs and three demonstration scenes. The GCS-6
  engine, OpenKTG source, adapter, Glon source and frozen S1 were not modified;
  `tests/test_library.py` rechecks their hashes.
- Sources actually acquired: Freeman's Library Material Maker `.ptex`
  (Steel_01/Rust_01/Paint_01/Iron_01 plus rejected non-targets; CC0), Material
  Maker example `.ptex` (metal_pattern*, floor2; MIT at revision
  `7d6daae3...`), Tuxalin procedural tileable shader math (MIT at
  `3b867954...`), and Farbrausch OpenKTG demo (public domain). W3TEXLIB/
  Werkkzeug3 `.k` data was not extractable without its runtime and is documented
  as a limitation. No bitmap source is a runtime texture.
- Approved IDs: `steel-brushed`, `aluminium-machined`, `steel-corroded`,
  `paint-worn`, `floor-industrial`, `bulkhead-recessed`, `door-armoured`,
  `vent-grille`. They use 7–11 nodes each and 1,562–2,256-byte recipes; every
  recipe has a display graph and auxiliary normal graph. Translation classes are
  partial or approximation, not exact source equivalence.
- Fidelity/quality: steel-brushed, aluminium-machined, steel-corroded and
  vent-grille have clear surface identities; floor/bulkhead/door/paint are
  retained with major limitations (soft rounded plate bevels, no hard chipped
  paint/step masks, reduced color ramps). Concrete/Copper/Plastic/Wood source
  materials were rejected as non-target. No blanket “visual equivalence” claim.
- Resource: all three demonstration scenes use exactly 8 graphs and 2,097,152
  retained RGBA8 bytes (2 MiB); peak intermediate 1,576,960–2,101,248 B; graph
  generation 18.5–52.1 ms per material; scenes 8 misses/0 hits. All below the
  GCS-6 8 MiB live/2 MiB retained bounds. Tileability edge checks are edge-close
  but not a guarantee of perfect seams.
- Material hashes: steel-brushed `1bc34c4a`, aluminium `0c3d0e12`, corroded
  `c4c1c3cc`, paint `4ef9a5b1`, floor `5196768c`, bulkhead `9c928645`, door
  `3c6247ca`, vent `a9d4f75e`; normal hashes are in the catalogue.
- Scenes/evidence: `scenes/clean.gcs`, `scenes/worn.gcs`, `scenes/ai-authored.gcs`,
  `scenes/ai-session.gcs`; GCS-6 baseline comparison, source-vs-translated
  contact sheets, close-ups and rejected-source sheet. Independent authoring
  task selected 5 IDs, used 8 graphs, omitted two auxiliary normals, and passed
  with the unchanged executable. It had repository access, so isolation was
  instruction-level, not a security boundary.
- Missing/ranked operators for future work: threshold/step/curve, multi-stop
  gradients, controlled domain warp, richer fBm/anisotropic noise,
  pattern/brick/bevel, normal blending and PBR channel separation. Detailed
  rationale in `experiments/glon-gcs7-material-library/MISSING-OPERATORS.md`.
- Windows execution and physical acceptance remain unavailable. No push/merge/
  tag/release.
- Evidence: `experiments/glon-gcs7-material-library/{README,ASSESSMENT,
  ACQUISITION,TRANSLATIONS,MISSING-OPERATORS}.md`, `materials/catalogue.json`,
  `evidence/`, `references/`.

## 19. GCS-9 Phase A procedural world descriptor [MEASURED]

[MEASURED 2026-11-19, branch `glon-gcs9-procedural`, base `4f656ed`,
Linux/WSL, 64K reference map, default managed heap `[32768,40000)`, loader heap
`[40000,54800)`, `-O2`]

- **Commit `ecd4c06`** adds `experiments/glon-gcs9-procedural/`: a loadable
  Glon `world.glon` vocabulary, one high-level command
  `world/build-grid rows cols seed`, a generic flat descriptor and a C
  verifier. No host ingestion, renderer change, dynamic component scaling,
  Android work, frozen S1 change or memory-map change is included.
- **Descriptor schema:** header `[magic,version,units,nrooms,nconn,ncomp,
  spawn_room,spawn_x,spawn_y,spawn_z,spawn_yaw]`; room records
  `[id,x,z,width,depth,height,palette]`; connection records
  `[id,room_a,room_b,wall_a,wall_b,width,kind]`; component records
  `[id,type,room,x,y,z,rotation,width,init]`. Coordinates are millimetres.
  Records are flat, fixed-size and counted by the header; the grid is only the
  current recipe.
- **Runtime construction:** Glon chooses room count/layout, dimensions,
  adjacency, deterministic variation, palette and component placements. The
  bounded NaSch LCG (A=101, C=12345, M=2^20) is reused; multiplication stays
  below the tagged-integer ceiling. One managed `GC_KIND_BLOCK` is allocated and
  filled by existing MASM `alloc`/block helpers.
- **Verified cases:** 1x1 -> 1 room, 0 connections, 27 cells; 2x5 -> 10 rooms,
  13 connections, 262 cells; 10x10 -> 100 rooms, 180 open-portal connections,
  100 light placement records, 2,871 cells. Counts, sequential IDs, references,
  reachability, widths and component room references pass. Same-seed hashes are
  stable and seed+1 differs:
  `effa201b2a8c37e1`/`d86a413d29503a41`,
  `43a5e94c10692c3b`/`e26dd321eba1d88b`,
  `250146968fdd80f1`/`0774e29757b74121`.
- **Measured resources:** `world.glon` is 7,581 bytes. Loader after prelude is
  41,228 cells, after `world.glon` 42,482, after the largest command block
  42,598; construction does not grow it. 100-room heap high is 37,312 cells
  (2,688 below the managed-heap limit); GC count 2. Recorded 100-room build:
  120.219 ms; repeats 123.126–125.258 ms, median 124.677 ms.
- **Reclamation finding:** `world/build-grid` clears its internal global before
  returning. After the verifier hashes/copies the descriptor, explicit
  collection reclaims 3,904 cells for the 100-room case. Construction-time
  descriptor storage is therefore reclaimable after host ingestion without
  retaining a Glon object; authority remains with the Glon-generated records.
- **Return-stack finding:** the first implementation used one recursive frame
  per room and exhausted the return stack at 100 rooms (`RP` guard observed at
  16,412; required floor `DS_INIT=16,384`). The fix batches ten rooms per frame
  and separates east/south connection iteration into row/column recursion.
  This is generator code only; no S1/runtime/parser/GC change.
- **Preservation:** `./check-frozen-s1.sh` passes at
  `f90496c26dc45c7a387d8fc8639cd2781507d3d2`; the GCS-7 material-library test
  passes all eight material hashes and all four scenes. No GCS-7 source,
  asset or behaviour file differs from `4f656ed`; only `MEMORY.md`, this
  architecture record and the new experiment changed.
- **Not implemented:** host descriptor ingestion, native dynamic structures,
  actual world rendering/navigation, 180 dynamic doors, component state
  scaling, renderer culling/optimisation. Connections are open portals in
  Phase A.
- Evidence: `experiments/glon-gcs9-procedural/{README.md,WORLD-FORMAT.md}`,
  `evidence/phase-a-test.txt`, `evidence/phase-a-check.txt`.

## 20. GCS-9 Phase B generic descriptor host [MEASURED]

[MEASURED 2026-11-19, branch `glon-gcs9-procedural`, base `4f656ed`,
raylib 5.5, 1280×720; Linux/WSLg and x86_64 Windows; 64K reference map]

- **Commit `d055e24`** adds a copied GCS-6 raylib/OpenKTG host under
  `experiments/glon-gcs9-procedural/host/`. Existing GCS-7 scene loading remains
  available. A new `--grid` mode loads `jupyter/prelude.glon` and `world.glon`,
  runs the Phase A command, ingests the flat descriptor and renders/navigates
  the result. The host contains no grid construction algorithm.
- **Dynamic ingestion:** descriptor records are copied into malloc-backed
  `WorldRoom`, `WorldConn` and `WorldComp` arrays. The host validates IDs,
  references, dimensions, palette range, component placement, spawn, wall pairs,
  corridor width/geometry and graph reachability before swapping the new world
  into place. Invalid ingestion leaves the previous world untouched.
- **Rendering:** the host derives corridor axes/openings from the records and
  draws room shells, split walls, floors, ceilings and corridor shells using
  the existing GCS-7 material recipes. Palette IDs select existing material
  slots; no new texture is generated per room. Phase B uses open portals;
  `door_count`, `switch_count` and `light_count` are zero in this mode.
- **Verified 1/10/100:** exact 1/0/1, 10/13/10 and 100/180/100 room/connection/
  component records ingest. Collision samples pass in every room and at every
  portal midpoint. A stepped `try_move` route from spawn reaches the furthest
  room for all three sizes. Six malformed mutations are rejected: counts, spawn,
  room width, palette, connection reference and component room.
- **Reclamation and repeat:** `world_build` copies the descriptor then runs
  `world/collect`; the test observed 3,232 cells reclaimed after copy. Ten
  repeated 100-room constructions kept host allocations at 15,104 bytes and the
  managed heap at 36,640 cells (GC count 14 across the soak), with no growth.
- **Windows measurement (600 frames, 1280×720):**
  1 room stationary/traversal: 1.278/1.091 ms, 782.2/916.5 FPS, 6 box
  submissions and 72 triangles per frame. 10 rooms: 1.100/1.279 ms,
  908.8/782.0 FPS, 138 boxes and 1,656 triangles. 100 rooms: 2.849/3.196 ms,
  351.0/312.9 FPS, 1,680 boxes and 20,160 triangles. Box submissions are not
  exact GL draw calls (raylib batches by texture); actual GL counts were not
  instrumented.
- **Startup/resources (Windows 100-room run):** Glon build 114.431 ms,
  ingestion 0.021 ms, geometry 0.016 ms, material preparation 84.514 ms,
  total startup 482.115 ms; host arrays 15,104 bytes; retained texture memory
  2,097,152 bytes; loader 42,518 cells; managed heap 36,304 cells; GC 1.
  Collision measured 199.5–295.7 ns/query. Linux/WSLg at 120 frames measured
  90.6 FPS stationary and 88.0 FPS traversal for 100 rooms.
- **Windows packaging:** `host/build-windows.sh` cross-builds with Zig
  `x86_64-windows-gnu` against the raylib 5.5 MinGW static library and packages
  `dist/windows/{glon-gcs9.exe,run-gcs9.bat,glon-root,...}`. The packaged exe
  ran through Windows interop for `--grid-test` and both benchmark modes. No
  physical Windows playtest, culling, renderer optimisation or dynamic
  component scaling is claimed.
- **Preservation:** GCS-7 material-library tests pass all eight material hashes
  and four scenes; the GCS-7 ai-session scene passes through the GCS-9 host;
  frozen S1 passes. No frozen core, parser, evaluator, GC or memory-map file
  changed.
- Evidence: `experiments/glon-gcs9-procedural/{README.md,dist/windows/}`,
  `evidence/phase-b-*`.

## 21. GCS-10 user-defined architecture [MEASURED]

[MEASURED 2026-11-19, branch `glon-gcs10-architecture`, base `d168312`,
raylib 5.5, 1280×720, Linux/WSLg and x86_64 Windows; 64K reference map]

- **Commit `4d7fb5b`** adds `experiments/glon-gcs10-architecture/`: loadable
  `arch.glon`, explicit specs, a mixed explicit+procedural recipe and a Windows
  demo. The GCS-9 host was copied and extended with `--arch`, `--arch-test` and
  `--arch-bench`; the grid modes are retained. No frozen core, parser, evaluator,
  GC or memory-map file changed.
- **Architecture vocabulary:** explicit `arch/rooms` records carry name,
  purpose, world-centre `x,z`, width/depth/height and palette; `arch/conns`
  carry room references, facing wall IDs, width and kind; `arch/comps` carry
  component placement records; `arch/spawn` carries room/local spawn. The host
  is unaware of the spec format: it runs `[ arch/build-current ]` and ingests
  the resulting generic descriptor.
- **Descriptor limitation:** descriptor v1 has no room-name/purpose string
  table. Names and purpose codes remain authoring data in the Glon spec; the
  host displays/uses only numeric IDs, geometry, palette and component records.
  The geometry/connection portion supports irregular non-grid layouts, verified
  below. A future name/purpose host interface would need a descriptor v2 or
  sidecar.
- **Spaceship section:** seven rooms—bridge, medical, storage, laboratory,
  engineering, cargo, crew—with different dimensions/heights, explicit irregular
  centres, six corridors/portals, spawn and light placement records. Hash
  `db807714427f60a9`; repeat identical; collision/navigation PASS. The alternate
  spec changes dimensions, positions, palettes, light heights and spawn
  (`d7ee669ae9c59759`) without a C rebuild.
- **Mixed recipe:** `spaceship-mixed.glon` combines the seven explicit rooms with
  a generated 2×2 grid annex (11 rooms, 11 connections, 11 components) joined by
  one explicit portal. Hash `082fa02e0c2d1bb3`; repeat identical; collision/
  navigation PASS. `world/build-grid` remains functional: 100/180/100 records
  still pass.
- **Materials:** no new recipes generated. The eight existing GCS-7 recipes are
  suitable for spacecraft/industrial surfaces: brushed steel/aluminium for
  bridge/medical/lab, corroded steel for engineering/cargo/storage, paint-worn
  for crew/storage, floor-industrial for floors, bulkhead-recessed for clean
  walls, door-armoured for portal frames/future doors and vent-grille for
  engineering ceilings. Palettes select existing ai-session materials; textures
  remain shared at 2,097,152 B.
- **Windows measurements, 600 frames, spaceship:** stationary 0.799 ms avg /
  1.572 p95 / 1252.0 FPS; traversal 0.844 ms / 1.600 / 1184.6 FPS; 78 box
  submissions and 936 triangles per frame. Startup 321.569 ms: Glon build
  3.951 ms, ingest 0.013 ms, geometry 0.003 ms, material 79.013 ms. Host arrays
  800 B; loader 44,787 cells; managed heap 34,208; GC 1.
  Alternate 300-frame stationary: 0.967 ms / 1034.3 FPS. Mixed 300-frame
  stationary: 0.875 ms / 1142.7 FPS, 132 boxes / 1,584 triangles.
- **Limits:** rooms are axis-aligned rectangles; connections require parallel
  facing walls with aligned centres. No rotated/curved rooms, multi-floor,
  polygons, CSG, arbitrary portals or general overlap solver. Components are
  descriptor records only; open portals, no dynamic component scaling. No editor,
  renderer optimisation or physical Windows playtest. The mixed recipe joins a
  grid annex through one portal, not arbitrary graph stitching.
- **Preservation/evidence:** GCS-7 material hashes and scenes pass; GCS-7
  ai-session passes through the GCS-10 host; frozen S1 passes. Evidence:
  `experiments/glon-gcs10-architecture/{README.md,specs,evidence,dist/windows}`.

## 22. GCS-11 Phase A spacecraft surfaces [MEASURED]

[MEASURED 2026-11-19, branch `glon-gcs11-materials`, base `25b38e2`,
raylib 5.5, 1280×720, Linux/WSLg and x86_64 Windows interop; 64K reference map]

- **Scope:** Phase A only. `experiments/glon-gcs11-materials/` copies the
  accepted GCS-10 host and adds a clean spacecraft surface treatment for the
  existing seven-room section. Phase B objects and Phase C room recipes are not
  implemented. No frozen S1, parser, evaluator, GC, memory-map, GCS-7 or GCS-10
  file changed.
- **Material decision:** preserve the GCS-7 library unchanged and add six
  original display graphs in `scenes/spacecraft.gcs`:
  `panel-offwhite` (`3ad81d72`), `panel-lightgrey` (`52728818`),
  `panel-coolgrey` (`1c589ab4`), `floor-nonslip` (`aedb5797`),
  `ceiling-diffuser` (`1e3a9dc5`) and `trim-metal` (`dc4ce183`). The reused
  `vent-grille` (`a9d4f75e`) and `door-armoured` (`3c6247ca`) keep their GCS-7
  display hashes. Only adapter-exposed operators are used; no new OpenKTG
  operator was added.
- **Resource decision:** the scene uses exactly 8 graphs × 256×256 RGBA =
  2,097,152 retained bytes, the existing 2 MiB final limit. Peak intermediate
  allocation is 2,101,248 B (`floor-nonslip`), below the 8 MiB live limit. No
  capacity or memory-map change.
- **Surface geometry:** walls are dark backing slabs with proud 1.75 m panel
  modules; 28 mm gaps expose the backing as thin recessed seams. Access panels
  are recessed with a trim border and four fasteners. Floor, ceiling and portal
  trims are separate `trim-metal` boxes. Portal openings are framed with posts
  and a lintel at 2.80 m, with a panelised header above and a matching
  corridor-side header. Corridors receive floors, panelled side walls, ceiling
  panels and a centre light strip. Vent placement is deterministic and
  occasional. No room furniture is placed.
- **Lighting decision:** textures contain material colour and micro-detail only;
  no illumination is baked. The host applies deterministic per-vertex ambient,
  point and ceiling-bounce shading from room/corridor fixture positions, and
  draws unshaded emissive diffuser strips. Material generation and lighting can
  change independently. This is deliberately not a PBR/normal-mapped shader.
- **Glon ownership:** Glon still owns rooms, connections, palette and spawn.
  Palette 0/1/2 selects off-white/light-grey/cool-grey wall and panel finishes;
  floor, ceiling, trim, vent and door assignments are shared. If an older
  GCS-9/GCS-10 material scene is supplied through `GCS9_MATERIALS`, the host
  falls back to the accepted GCS-10 palette mapping.
- **Determinism/regression:** spaceship hash `db807714427f60a9`, alternate
  `d7ee669ae9c59759`, mixed `082fa02e0c2d1bb3`, all repeat-identical and PASS
  collision/navigation. Grid 100-room regression remains 100/180/100 PASS.
  Frozen S1 PASS; 8-graph OpenKTG hashes repeat identically.
- **Windows measurements, 600 frames:** stationary 2.241 ms avg / 2.623 p95 /
  446.1 FPS; traversal 2.081 ms / 2.724 / 480.5 FPS; 1,002 box submissions and
  12,024 triangles per frame. Startup 320–408 ms; Glon build 4.0–4.2 ms;
  ingest 0.006–0.010 ms; geometry 0.001–0.003 ms; material 70–79 ms. Host
  arrays 800 B; loader 44,787 cells; managed heap 34,208; GC 1.
- **Linux/WSLg measurements:** stationary 9.130 ms / 10.898 p95 / 109.5 FPS;
  traversal 9.515 ms / 11.404 / 105.1 FPS. The larger box count (1,002 vs 78 in
  GCS-10) is real panel/trim/access/vent geometry, not draw-call equivalence;
  raylib batches submissions.
- **Limits:** no Phase B objects, no normal-mapped shading, no editable
  per-room surface records (palette only), no editor. Access/vent placement is
  deterministic from room ID/palette. No physical Windows playtest, push,
  merge, tag or deployment. Evidence:
  `experiments/glon-gcs11-materials/{README.md,materials,evidence,dist/windows}`.

## 23. GCS-11 Phase B reusable spatial objects [MEASURED]

[MEASURED 2026-11-19, branch `glon-gcs11-materials`, base `25b38e2`,
implementation `5f14e52`, evidence finalization `670c0e4`, raylib 5.5, 1280×720, Linux/WSLg and x86_64 Windows
interop; 64K reference map]

- **Scope:** Phase B only. `experiments/glon-gcs11-materials/` adds a reusable
  object catalogue on the approved Phase A surface baseline. Phase C room
  recipes are not implemented. No frozen S1, parser, evaluator, GC, memory-map,
  GCS-7 or GCS-10 file changed.
- **Architecture preservation:** the approved descriptor v1 is untouched.
  Objects are emitted by a separate Glon command `arch/build-objects` as a
  second block. `arch/objs` is authoring data; the host ingests and validates
  the object block independently. Descriptor header/room/connection/component
  layouts and hashes are unchanged.
- **Record decision:** object record is `type room x y z rotation scale
  material flags` (9 authoring fields; 10 descriptor cells including the
  auto-assigned id). `rotation` is 0/90/180/270; `scale` is percent 50–200;
  `material` selects one of six finish sets; flags are bit0 no-collision and
  bit1 screen power. `x,y,z` are local millimetres from the room centre; `y` is
  the base height.
- **Catalogue decision:** ten procedural definitions — console, display screen,
  chair, desk, bed, storage locker, cargo crate, medical table, equipment
  cabinet and machinery unit. Definitions are shared static builders (9–15
  primitive parts each) and reuse the eight existing material graphs plus
  flat-colour pad/dark/screen roles. No new texture recipe was generated and no
  imported mesh was needed. Screens are emissive geometry with dark UI bars.
- **Placement/collision:** Glon places 43 instances across all seven rooms in
  `specs/spaceship.glon`; the alternate spec uses a different 13-instance
  layout. `spaceship-mixed.glon` keeps an empty object list. Collision is a 2D
  scaled/rotated AABB from the definition; wall screens disable collision.
  Player movement and the collision/navigation test use the same boundaries.
  Room centres and portal lines remain clear.
- **Determinism:** object block hashes `969002eb66d1a36b` (spaceship) and
  `52a8e15fcab6a7eb` (alternate), repeat-identical. `--object-test` rejects
  malformed id, type, room, local position, rotation, scale, material and
  flags. Architecture hashes remain `db807714427f60a9`,
  `d7ee669ae9c59759`, `082fa02e0c2d1bb3`; collision/navigation PASS.
- **Preservation:** with `GCS11_OBJECTS=0`, the ten Phase A evidence views are
  byte-identical to the approved `evidence/phase-a/` PNGs. Grid 100-room
  regression remains 100/180/100 PASS; frozen S1 PASS; OpenKTG hashes unchanged.
- **Windows measurements, 600 frames:** with 43 objects, stationary
  3.676–4.811 ms avg / 207.9–272.0 FPS; traversal 3.810–4.595 ms /
  217.6–262.4 FPS; 1,404 box submissions, 16,848 triangles and 419 object parts
  per frame. Baseline without objects: 2.713–4.204 ms / 237.9–368.6 FPS,
  1,002 boxes / 12,024 triangles. Object rendering cost is about 0.6–1.3 ms.
  Windows interop timing is noisy; ranges cover repeated runs of the final
  packaged binary.
- **Linux/WSLg measurements:** with objects 15.551 ms / 22.054 p95 / 64.3 FPS;
  baseline 13.361 ms / 19.528 / 74.8 FPS. WSLg is software-rendering-bound.
- **Construction/memory:** 10 definitions, 43 instances, all 10 types used,
  419 parts/frame (9.7 parts/instance). Glon object build 6.8–12.4 ms; host
  ingest 0.001–0.002 ms. Host object records 1,720 B; total host arrays 2,528 B
  vs 808 B without objects. Loader 45,811 vs 45,795; heap 34,768 vs 34,304;
  GC 2 vs 1. Retained textures unchanged at 2,097,152 B.
- **Windows launcher:** the packaged launcher path was corrected from
  `glon-gcs11-architecture` to `glon-gcs11-materials`; the no-argument
  `run-gcs11.bat` was executed through Windows interop and loaded the correct
  spec, material scene and 43 objects. Windows `--arch-test` and
  `--object-test` PASS; stationary/traversal benchmarks complete.
- **Limits:** uniform scale only; no independent width/depth/height overrides or
  non-uniform scaling; rotation limited to 0/90/180/270; 2D AABB collision, no
  per-part or vertical-stack collision; procedural parts only; no PBR. Phase C
  room recipes are not implemented. No editor, Android, combat, further
  material refinement, push, merge, tag or deployment. Evidence:
  `experiments/glon-gcs11-materials/{README.md,OBJECT-CATALOGUE.md,specs,evidence,dist/windows}`.

## 24. GCS-11 Phase B rendering correction and imported model [MEASURED]

[MEASURED 2026-11-19, branch `glon-gcs11-materials`, base `25b38e2`,
correction `5adb72f`, raylib 5.5, Linux/WSLg and x86_64 Windows interop; 64K
reference map]

- **Trigger:** manual Windows playtest found objects largely untextured/flat,
  overly primitive and showing visible glitches. Diagnostics were added before
  fixes: `--render-diagnostic` (surface texture IDs/sizes/repeats, finish
  mappings, GL info, near/far, depth query, dry coplanar audit, stationary/
  moved views) and `--object-test` (audit plus malformed-record rejection).
- **Texture binding:** confirmed correct. Object body/trim/accent surfaces were
  bound to OpenKTG textures (IDs 3,4,6,8,9,10; 256×256); the bed slot is
  intentionally unused. The flat look came from a 2.2–3.0 m surface UV repeat
  on small object parts and low-contrast panel textures. Object parts now use
  an explicit 0.45 m repeat and per-role tints; world surfaces retain their
  approved repeats and white tint. A correction-path tint bug that darkened
  world floors was caught and fixed by restricting tints to explicit object UV
  calls.
- **Coplanar/z-fighting:** the dry AABB face audit found 23 coplanar pairs.
  Fixes covered screen UI bars and bottom mount, desk modesty panel, bed
  footboard, locker/cabinet body-plinth-top caps and doors, crate rails,
  machinery housing/vents, console conduit and chair casters. Audit now reports
  0 pairs for procedural types 0–8; the five type-9 hits are an AABB false
  positive between the cylindrical tank and spherical cap.
- **Depth/projection:** raylib defaults are near 0.01 / far 1000. The host now
  applies near 0.05 / far 300 for the 3D scene. `glGetIntegerv(GL_DEPTH_BITS)`
  returns 0 on both WSLg/D3D12 and native Windows/AMD (core-profile default
  framebuffer query quirk); GLFW's default depth buffer is 24-bit. No normal
  near-plane clipping (player radius 0.35 m) or far-plane clipping occurs.
- **Object detail:** console gained a screen hood, side supports, vent slats
  and cable conduit; desk gained a return shelf/supports and grommet; chair
  gained a four-arm base with casters. All changes are procedural geometry; no
  new material graph was created.
- **Imported model decision:** one CC0 Kenney Space Station
  `computer-system.glb` was added under `assets/kenney-space-station/`
  (source `shorepine/kenney` commit `3694c6879e487c108f55677be7dd2ca75b07cc3b`;
  17,552 B; 306 vertices / 176 triangles; 512×512 colormap PNG 7,440 B). Object
  type 10 is loaded once as a raylib `Model`; Glon still controls its record,
  room, placement, rotation, scale, finish tint and collision. It is a reusable
  comparison resource, not a hardcoded room furnishing or a model library.
- **Comparison:** visual — the Kenney console has a more organic textured shape
  but a saturated palette and raylib's default unlit shader, so it does not share
  the room vertex lighting; procedural objects keep the approved clean style
  and runtime lighting. Memory — imported texture adds 1,048,580 B uploaded;
  procedural objects reuse the existing eight OpenKTG textures. Runtime —
  Windows `--model-bench 60` with 100 instances/frame: imported 1.025 ms
  (10.25 µs/instance), procedural 6.292 ms (62.92 µs/instance); Linux/WSLg
  8.527 ms vs 13.955 ms. Composition — both use the same `arch/objs` record;
  imported requires an asset/provenance bundle and loader.
- **Corrected measurements (Windows, 600 frames):** no objects 2.136 ms /
  468.1 FPS; corrected objects stationary 4.739 ms / 5.523 p95 / 211.0 FPS;
  traversal 4.749 ms / 5.635 / 210.6 FPS; 1,450 boxes, 17,576 triangles and 496
  object parts. Linux/WSLg ranges: objects 14.190–17.993 ms / 55.6–70.5 FPS
  stationary, 14.656–17.512 ms / 57.1–68.2 FPS traversal; baseline
  10.632–13.529 ms / 73.9–94.1 FPS.
- **Memory:** OpenKTG textures 2,097,152 B + imported 1,048,580 B =
  3,145,732 B total; host object records 1,720 B; host arrays 2,528 B vs 808 B;
  loader 45,811; heap 34,768; GC 2. Windows model load 1.7–2.2 ms; WSLg
  23–28 ms.
- **Preservation:** no frozen S1, parser, evaluator, GC, memory-map, GCS-7 or
  material recipe changed. Phase A surface composition/materials are preserved;
  the near/far change causes only subpixel edge-AA differences (mean absolute
  channel difference ≤1.92; measured in
  `evidence/phase-b-correction/phase-a-preservation.txt`). Architecture and
  object hashes remain deterministic; grid 100-room regression and frozen S1
  pass. Packaged Windows launcher path remains
  `experiments\glon-gcs11-materials\specs\spaceship.glon` and was verified
  with the imported model loaded.
- **Limits:** imported model is a single comparison resource using an unlit
  material shader; no lighting bridge or external model library. Procedural
  objects remain low-poly. No Phase C, enemies, combat, Android, material
  refinement, editor, push, merge, tag or deployment. Evidence:
  `experiments/glon-gcs11-materials/{README.md,RENDERING-INVESTIGATION.md,OBJECT-CATALOGUE.md,evidence/phase-b-correction,evidence/windows-phase-b-correction,assets,dist/windows}`.

## 25. GCS-11 industrial cargo bay and procedural resource reference [MEASURED]

[MEASURED 2026-11-19, branch `glon-gcs11-materials`, base `25b38e2`,
implementation `5b35b63`, raylib 5.5, Linux/WSLg and x86_64 Windows interop;
64K reference map]

- **Result:** the seven-room spaceship now demonstrates two different
  interiors from the same Glon vocabularies. Bridge, medical, laboratory,
  storage, engineering and crew keep the approved clean surfaces; the cargo
  bay is an industrial compartment. The difference is Glon-authored: cargo
  room palette 3, 49 object records in `specs/spaceship.glon`, and eight new
  reusable industrial object definitions. The host has no cargo-bay-specific
  construction or placement algorithm. No descriptor layout, parser,
  evaluator, GC, memory-map or frozen S1 file changed.
- **Material decision [DECISION]:** palette 3 remaps the existing eight
  OpenKTG graphs (`door-armoured` walls/ceiling, `trim-metal` panels/trim,
  `floor-nonslip` floors, `vent-grille` vents). Graph definitions total 3,907 B;
  retained textures remain 2,097,152 B. No industrial texture recipe was added
  and the 2 MiB budget/graph cap was not raised. Hazard stripes are flat
  yellow/black geometry, not a texture. A richer palette (two or three existing
  GCS-7 display graphs, +524,288–786,432 B, requiring 10–11 graphs and
  2.5–3 MiB) is a recorded proposal only; it requires explicit approval and was
  not adopted.
- **Object decision [DECISION]:** added reusable procedural types 11 structural
  beam, 12 structural rib, 13 pipe run, 14 vent duct, 15 industrial light,
  16 storage rack, 17 hazard marker and 18 floor grate. They support existing
  position/yaw/uniform-scale/finish/flags/collision semantics. Cargo compositions:
  8 ribs, 4 beams, 2 pipes, 2 ducts, 4 lights, 2 racks, 7 hazard markers,
  3 grates, 9 crates, 2 machinery, 2 cabinets, 1 locker, 1 console, 1 chair,
  1 screen. Existing crates are scaled/stacked; no cargo-container type was
  needed. Imported models remain a comparison option only; the single Kenney
  console remains in the bridge.
- **Emitter correction:** `arch/build-objects` previously recursed once per
  object and overran the return stack at 84 objects (n=2099). It now writes ten
  records per frame and `arch/emit-obj` is bounds-safe. This is a Glon
  vocabulary robustness fix, not a capacity or memory-map change. Object block
  844 cells; host records 3,360 B; host arrays 4,168 B; loader 46,595; heap
  35,168; GC 2 (no-object baseline 808 B/46,579/34,304/1).
- **Hashes/regressions:** spaceship architecture `22c8ce3a250dc639`; object
  `d4df022f51f6e413`; both repeat-identical. Alternate/mixed architecture hashes
  remain `d7ee669ae9c59759`/`082fa02e0c2d1bb3`; alternate object
  `52a8e15fcab6a7eb`; mixed empty. Grid 100-room `WORLD_TEST ALL PASS`; frozen S1
  PASS. `--object-test`: 84 objects, 19 types, 19 definitions; malformed fields
  rejected; dry coplanar audit **0 box-face pairs for all 18 procedural
  definitions** using `box_faces_only=1` (curved-primitive AABB contacts are
  explicitly ignored). No new coplanar/z-fighting regression; projection remains
  near 0.05/far 300; object UV repeat/tint and world tint are unchanged.
- **Rendering measurements:** Windows 1280×720/600 frames: no objects
  2.069 ms/2.617 p95/483.3 FPS/995 boxes/11,940 tris; all objects stationary
  6.736 ms/7.700/148.5 FPS/1,796 boxes/21,728 tris/885 parts; traversal
  6.524 ms/7.398/153.3 FPS. Linux/WSLg: no objects 8.685 ms/115.1 FPS; objects
  13.608 ms/73.5 FPS stationary and 13.597 ms/73.5 FPS traversal. Counts are
  geometry submissions, not instrumented GPU draw calls.
- **Startup/memory:** Windows object build 11.1–11.7 ms, material 63.7–66.7 ms,
  packaged launcher total 459.954 ms, imported load 1.873–6.886 ms; Linux object
  build 16.9–18.8 ms, material 66.7–78.0 ms, startup 538–559 ms. OpenKTG
  textures 2,097,152 B + imported 1,048,580 B = 3,145,732 B total; industrial
  milestone adds 0 B texture. Object vocabulary source adds 4,645 B draw code
  and 288 B `ObjectDef` entries; host C diff +165/−18 lines.
- **Preservation:** clean-room Linux shots are pixel-identical to the approved
  Phase B correction for every clean view except `03-laboratory.png`, whose
  clean doorway now reveals the industrial bay. Windows clean crops are identical
  for medical/engineering/crew/screens/machinery/bed; bridge crops differ around
  the imported comparison console/chair while clean wall/floor/ceiling surfaces
  are unchanged. No clean material, recipe, object or GCS-7 file changed.
- **External reference [EXTERNAL]:** `daivuk-64kb-shooter-techniques.md`
  records the owner-supplied 64 KB talk techniques, Glon relationship and
  supported/partial/unimplemented status. Glon did not adopt the 64 KB
  executable target. Texture-instruction evaluation, bevel/mirrored-bitmask/
  emissive-texture operators, lighting probes, skeletal/keyframe animation,
  procedural audio and a new VM are not implemented. The milestone applied the
  reuse/compact-definition lessons through palette remapping, reusable object
  definitions and flat hazard geometry.
- **Windows:** packaged launcher path
  `experiments\glon-gcs11-materials\dist\windows\run-gcs11.bat` was run with
  no arguments through interop; it loaded 7 rooms, 84 objects, 19 types, the
  eight-graph scene and imported bridge console. Physical Windows playtest of
  the industrial milestone is pending and not claimed.
- **Limits:** no new industrial texture recipe; no PBR/normal shader; no mesh
  cache/GPU instancing; no lighting probes, animation, audio, Phase C automatic
  furnishing, enemies, combat or Android. Imported console remains unlit. No
  push, merge, tag or deployment. Evidence:
  `experiments/glon-gcs11-materials/{README.md,INDUSTRIAL-CARGO-BAY.md,INDUSTRIAL-MATERIALS.md,OBJECT-CATALOGUE.md,daivuk-64kb-shooter-techniques.md,evidence/industrial-cargo-bay,evidence/windows-industrial-cargo-bay,dist/windows}`.

## 26. GCS-11 industrial materials and environmental lighting [MEASURED]

- **Approved budget:** the OpenKTG cap was raised from eight to eleven display
  graphs; retained budget 2,097,152 -> 2,883,584 B (2.75 MiB). The imported
  Kenney console texture (1,048,580 B) remains separate; total retained textures
  3,932,164 B. No auxiliary normal graph is loaded.
- **Selected graphs:** `bulkhead-recessed` (wall/panel/ceiling),
  `floor-industrial` (floor) and `steel-brushed` (door/trim/structural detail),
  all reused verbatim from the accepted GCS-7 library. Existing eight graphs and
  clean palettes 0-2 are unchanged. Added graph-definition text is 2,422 B.
  Palette 3 expanded mapping is wall/panel/ceiling 8, floor 9, door/trim 10,
  vent 6; the 8-graph comparison mapping remains available with
  `GCS11_INDUSTRIAL_MATERIALS=0`.
- **Lighting experiment:** palette-3 rooms can use Glon-placed type-15 fixture
  objects as actual point lights. Four cargo fixtures, 17 ray/AABB occluders,
  a 12x12 floor lighting grid, ambient 0.32/0.34/0.38 and specular 0.16. Local
  fixture light, deck falloff, rack/machinery shadows, steel highlights and
  emissive indicators are visible. Generic ceiling strips are skipped when
  palette 3 has fixture lights. Clean corridors/rooms keep the accepted clean
  path. No PBR/deferred renderer, shadow maps, normal maps, probe field or new
  shader was added.
- **Glon/host boundary:** Glon owns palette selection, object placement, fixture
  placement/scale/finish, environmental state and the three graph recipes. The
  native host owns graph evaluation, material binding, floor-grid construction,
  CPU vertex shading and ray/AABB occlusion. No cargo-specific coordinates,
  object IDs or decoration are hardcoded in C.
- **Render order:** clean rooms/objects render before the industrial palette;
  industrial surfaces then render before industrial objects. This prevents the
  expanded palette state from changing accepted clean materials/lighting. The
  rule is keyed on palette 3, not on the cargo room.
- **Four-state evidence:** accepted baseline (`evidence/industrial-lighting/
  accepted-baseline/`), materials-only (`GCS11_INDUSTRIAL_LIGHTING=0`),
  lighting-only (`GCS11_INDUSTRIAL_MATERIALS=0`) and combined. The regenerated
  baseline was not used as evidence; the accepted `evidence/industrial-cargo-bay/`
  views remain the baseline.
- **Measurements (Linux/WSLg, 1280x720, 600 frames):** combined 15.595 ms /
  64.1 FPS stationary, 15.994 ms / 62.5 FPS traversal; 1,791 boxes, 21,944
  triangles, 885 object parts. Windows interop: 6.955 ms / 143.8 FPS
  stationary, 7.129 ms / 140.3 FPS traversal. Accepted baseline: 148.5/153.3
  FPS, 21,728 triangles.
- **Material generation:** Linux `--oktg-test` 11 graphs, prepare 97.746 ms,
  generation 97.100 ms, final 2,883,584 B, peak 2,101,248 B, scratch 4,096 B;
  repeated identical. Windows graphs repeat-identical within the platform but
  hashes differ from Linux, as with the earlier graphs.
- **Startup:** Windows packaged no-argument launcher total 429.827 ms, 84
  objects, 19 types, 11 graphs, imported console. The launcher path is
  `experiments/glon-gcs11-materials/dist/windows/run-gcs11.bat`.
- **Regression:** frozen S1 `f90496c26dc45c7a387d8fc8639cd2781507d3d2` PASS;
  arch spaceship `22c8ce3a250dc639`, object `d4df022f51f6e413`, alternate/mixed
  unchanged; object audit 0 box-face pairs; grid 100-room ALL PASS; GCS-7
  library tests PASS; scene/OKTG PASS. Clean views 17/19/21 etc. are identical;
  changed clean-camera regions are where the industrial bay is visible through
  openings or where the industrial palette shares the frame. One bridge pixel
  differs by 16 levels.
- **Technique status:** layered graphs, recessed panels, vent detail,
  directional metal grain, restrained noise and reusable graph construction are
  reused; fastener/socket suggestion is partial; true bevel/inner bevel,
  emissive texture regions, mirrored bitmasks and a probe lighting field remain
  unsupported/deferred. See `INDUSTRIAL-MATERIALS.md`,
  `LIGHTING-INVESTIGATION.md` and `daivuk-64kb-shooter-techniques.md`.
- **Limits:** no full lighting probe implementation, no mesh caching/GPU
  instancing, no PBR/normal shader, no animation/audio, no Phase C, enemies,
  combat or Android. Physical Windows playtest of this extension is pending and
  not claimed. No push, merge, tag or deployment.

## 27. GCS-12 Phase A functional surface library [MEASURED, PHASE A ONLY]

- **Scope:** separate worktree/branch from accepted GCS-11 `d17d655`; Phase A local commit `48c0676`. Only
  reference analysis, OpenKTG capability audit, eight functional surface
  prototypes, a resolution/memory experiment and a Windows texture demo were
  performed. Phase B geometry-versus-texture comparisons are **not started**.
  GCS-11 implementation remains unchanged.
- **QUOD reference:** owner-supplied `QUOD_textures.zip` was found at
  `C:\Users\anon_\Downloads\QUOD_textures.zip` (642,963 bytes, SHA-256
  `e255c370af6329c2d87a72113b057d805e09d5addc61592811d8db7342530e9f`). It
  contains 88 PNGs, mostly 64²/128² plus non-square strips, panels, signs,
  hazard bands and alpha cut-outs. It was analysed only; no QUOD image is
  committed, packaged or redistributed. See `QUOD-REFERENCE-ANALYSIS.md`.
- **Capability audit:** existing OpenKTG supports flat/gradient/noise/cells/
  glyph/transform/tile/blend/blur/distort/normals/bump/colourise/glowrect.
  Rectangular/rounded masks, layering, gradients, blend modes, recesses,
  repeated fasteners/vents and directional noise are expressible; true bevel,
  multi-stop ramp, mirror, subgraph references, non-square sizes, alpha-mask
  composition and emissive texture channels are not. A bounded adapter
  resolution extension now honours 32/64/128/256 square sizes. No OpenKTG
  engine change. See `OPENKTG-CAPABILITY-AUDIT.md`.
- **Phase A catalogue:** eight original recipes — reinforced bulkhead,
  machinery face, equipment rack, control panel, cargo container, maintenance
  hatch, vent shutter and indicator panel. Sizes 3×256², 2×128², 3×64²;
  9–19 nodes each; 8,899 B recipe text. Retained **966,656 B**, 33.5% of the
  GCS-11 2,883,584 B baseline (saving 1,916,928 B). Localised edge/relief
  shading is baked; no room illumination is baked. Preview/contact sheet and
  simple-cube demo are in `FUNCTIONAL-SURFACES.md` and `materials/previews/`.
- **Resolution experiment:** bulkhead/control panel generated at 32/64/128/256
  (8 graphs, 696,320 B). 64² preserves major bevels, 128² is a good general
  equipment face, 256² is appropriate for hero close-ups; 32² only for tiny
  strips/icons. Non-square would be preferable for hazard/light strips but is
  unsupported. Linux 60.9/60.0 ms; Windows 47.4/47.3 ms.
- **Demo:** `dist/windows/run-gcs12.bat` + `glon-gcs12-demo.exe`, manifest
  `demo/functional-demo.glon`, eight generated previews, contact sheet and
  examples. No-argument launcher verified; all eight textures loaded at their
  native sizes and actual Windows-rendered grid/close-up screenshots captured.
  Physical Windows assessment pending and not claimed. No QUOD assets.
- **Verification:** Linux/Windows functional and resolution `--oktg-test` PASS,
  repeated identical within each platform; cross-platform hashes differ
  (platform floating point, as in GCS-11). GCS-11 architecture/object hashes
  unchanged; object audit 0; grid 100-room ALL PASS; GCS-7 library PASS; frozen
  S1 PASS. No architecture/object/collision file changed.
- **Limits:** Phase B not started; no object simplification, geometry/triangle
  comparison or z-fighting/collision re-test for simplified objects. No true
  bevel, mirror, subgraph, non-square, alpha-mask or emissive texture; no PBR,
  probe lighting, mesh caching/instancing, animation, audio, Android, Phase C,
  enemies or combat. No push/merge/tag/deployment.

## 28. GCS-12 Phase B1 imported QUOD resources and cargo comparison [MEASURED, PHASE B1]

- **Scope:** separate experimental worktree from GCS-11 `d17d655`; Phase A
  prototypes preserved. No frozen S1, parser, evaluator, GC, managed-memory-map,
  Android or Phase C change. Phase B1 local commit `ab7998b`.
- **Licensing correction:** official QUOD page verified as CC0 1.0 Universal
  (Public Domain Dedication). The earlier assumption that QUOD textures could
  not be incorporated is superseded for the released texture collection only.
  Ten selected PNGs are included under `assets/quod/` and in the Windows bay
  package; code/music/models/levels are not covered by that permission.
- **Resource interface:** generic `material N type=image file=... repeat=...`
  provider using raylib `LoadImage`/`LoadTextureFromImage`, original dimensions,
  RGBA/alpha preservation, trilinear mipmaps, repeat wrap, path-keyed sharing and
  scene-lifetime cleanup. Generic `palette` lines map Glon-owned material ids to
  wall/panel/ceiling/floor/door/trim/vent/bed plus machinery/rack/control/
  container/hazard roles. No QUOD-specific selection branch exists in C.
- **Cargo assignment:** `scenes/cargo-quod.gcs` supplies imported image
  materials; `specs/spaceship-quod.glon` changes only cargo palette and cargo
  object finish roles. Clean compartments remain on the accepted GCS-11
  palette. `scenes/cargo-procedural.gcs` supplies the B comparison from original
  Phase A OpenKTG recipes.
- **Comparison:** identical cargo cameras; A is accepted GCS-11, B is GCS-12
  procedural, C is imported QUOD. B-to-C is controlled; A-to-B/C also changes
  cargo object finish roles, documented. C is materially more legible on walls,
  floor, containers and racks but is not QUOD parity: floor aspect/repetition,
  wall tiling, under-used control/indicator textures and dark machinery remain.
- **Pipeline:** imported images use the same trilinear/mipmap/repeat path as
  OpenKTG; no linear/sRGB conversion, no normal-map binding, no emissive channel;
  hard-coded architecture base colours modulate imported wall textures. A
  gamma/tint-neutralisation pass is a separate measured decision, not applied.
- **Resources (C):** 10 PNG 95,088 B on disk; 9 used, 416,768 B decoded RGBA;
  OpenKTG clean baseline 2,883,584 B; total 3,300,352 B. B total 3,850,240 B.
  C material prepare 283.9 ms vs B 185.7 ms. C bench 17.50 ms/57.1 FPS; B
  15.92 ms/62.8 FPS at n=180, same 1797 boxes/22,016 triangles.
- **Simplified geometry:** the three existing cargo objects are switched to a
  simplified draw path in `spaceship-quod-simple.glon`; same dimensions,
  placement, orientation and collision/power flags (84 objects in both specs).
  Parts cabinet 9->5, machinery 15->6, console 22->5; boxes 1797->1772,
  triangles 22,016->21,716. Whole-scene timing is noisy and not claimed as a
  speed-up. Coplanar contacts 0; arch/nav PASS. Machinery protrusions should be
  retained pending visual assessment.
- **Verification:** image loading/dimensions/sharing/alpha PASS; C material test
  PASS; B OpenKTG repeated identical; architecture and object tests PASS; GCS-11
  arch/object hashes preserved; grid 100-room ALL PASS; GCS-7 library PASS;
  frozen S1 PASS. Windows bay launcher no-arg loaded all textures; actual
  Windows C screenshots captured. Physical visual assessment pending.
- **Limits:** Phase B2 not implemented. No substantial OpenKTG extension. The
  smallest proposal is directional bevel/inner bevel plus non-square graph
  dimensions; subgraph reuse/multi-stop ramp next; alpha/emissive need a
  renderer decision and approval.

## 29. GCS-12 final rendering correction and emissive materials [MEASURED, PHASE B1 CORRECTION]

Phase B1 was manually playtested and accepted on Windows, subject to a bounded
rendering correction. Implementation is local commit `4f30aba` on
`glon-gcs12-functional-textures`, based on `d17d655` and B1 `ab7998b`.

The correction keeps Glon authority over material selection: scene text supplies
independent `repeat_x`/`repeat_y`, `uv_offset_x`/`uv_offset_y`, `tint` and
`emissive`. The C floor preserves its 192x128 3:2 source aspect with
`repeat_x=3.2`, `repeat_y=2.133333`; the wall uses a low-repeat cropped
128x128 plate to remove texture-frame repetition; trim uses a darkened vent
material. Cargo structural ribs, overhead beams and service runs are remapped
to the darker machinery finish in `spaceship-quod.glon`; the global finish table
was restored to B1, so clean compartments remain pixel-identical.

A bounded emissive material channel adds palette roles `screen`, `light` and
`indicator`, mapped by object finish 5/6/8/9 only when an imported or OpenKTG
material supplies a texture and `emissive>0`. Surfaces are unshaded and retain
source RGBA; powered-off parts dim. This is appearance only — it does not
illuminate nearby geometry, does not add bloom and is not PBR. Existing
vertex/point lighting is unchanged.

Materials: 11 QUOD PNGs / 96,237 B disk; C decoded 426,760 B; C total texture
3,310,344 B; B total 3,850,240 B. C material test 11 images/11 paths,
emissive=3, missing=0; sharing test 2 paths -> 2 images; cleanup remains
scene-lifetime. Final host bench n=180: C 20.480 ms/p95 25.415/48.8 FPS,
material 155.691 ms, startup 777.589 ms; B 21.142 ms/p95 27.724/47.3 FPS,
material 178.686 ms, startup 720.135 ms. Same 84 objects, 1,797 boxes, 22,016
triangles. Host measurements only.

Clean preservation: `16-crew-objects`, `18-screen-close` and
`19-machinery-close` are pixel-identical to a build of B1 `ab7998b`. C
architecture/object hashes are `db86ac0ebd0b1309` / `d6d1df77a3a10013`
(simple object `0f45fec0dfe12653`); GCS-11 architecture/object hashes remain
`22c8ce3a250dc639` / `d4df022f51f6e413`; collision/navigation PASS; object audit
coplanar 0; grid 100-room PASS; GCS-7 PASS; frozen S1 PASS. Windows package
no-argument launcher final startup 341.433 ms (observed 341–597 ms across runs); actual Windows corrected frames
were captured. Physical visual assessment of the correction pass is pending.

Phase B2 is deferred; the eight functional prototypes and capability audit are
preserved. The bounded lighting-probe proposal (`LIGHTING-PROBE-PROPOSAL.md`) is
not implemented and awaits approval. No push, merge, tag or deployment.

## 30. GVA playable encounter on the accepted GCS-12 environment [MEASURED; PHYSICAL PLAYTEST PENDING]

- **Baseline/scope:** separate `gva-playable-encounter` worktree branched from
  accepted GCS-12 `475612a`. GCS-12 remains accepted; GCS-13 lighting probes are
  parked and unimplemented here. Seven rooms, architecture, objects, materials
  and collision remain the accepted baseline.
- **Authority:** `experiments/gva-playable-encounter/gameplay.glon` (182 lines,
  6,389 B) owns player health, weapon ownership, ammo, fire cooldown, damage,
  alien health/state, attack timing, detection decisions, result, restart and
  switch/door rules. The host supplies input edges, camera ray/sphere and
  segment-LOS queries, collision, room-graph next-portal query, rendering,
  sprite selection, audio playback and resource loading. No weapon/health/
  damage/actor-state rule is implemented in C.
- **Recovered capabilities:** accepted AVP G6f.2 supplied the pulse-rifle image
  and Glon hitscan/ammo/damage vocabulary, alien idle/walk/attack art, CC0
  impact/shriek/thud/rifle audio and detection/pursuit/attack concepts. The AVP
  SDL/span renderer, Doom-style map and mixer are incompatible with the GCS-12
  raylib 3D host; GVA ports the vocabulary/assets rather than merging the old
  renderer. GCS-12 architecture mode did not run its previous component state
  machine, so GVA defines one door/switch interaction rather than restoring
  180-door capacity.
- **Encounter:** player starts on the bridge; rifle pickup is at
  `(bridge + 4.6, -2.4)`; one switch at `(bridge - 5, -2)` controls the closed
  bridge/laboratory door; the alien patrols cargo `(14, -15)`. States are 0
  idle, 1 pursuit, 2 attack, 3 hit, 4 death, 6 patrol. Four 25-damage rifle hits
  kill the alien; 10-damage alien attacks have a 60-tick cooldown. Victory,
  failure and `R` restart are Glon-owned.
- **Navigation:** native `gva_next_waypoint` uses the existing room/connection
  graph and returns the next portal; Glon selects pursuit. Native movement
  rejects walls, doors and objects. Patrol uses cargo-local points. This is a
  bounded room-graph query, not a new navmesh.
- **Resources:** 4 alien frames 130,211 B; rifle 315,109 B; 4 CC0 audio clips
  424,302 B; 11 QUOD PNGs 96,237 B. Glon actor state is about 27 tagged cells
  (~216 B) plus the program. Loader remains 48,308 cells over 10,000 ticks;
  managed high-water is 35,168 cells. Baselines: 84 objects / 19 types / 1,797
  boxes / 22,016 triangles; architecture/object hashes
  `db86ac0ebd0b1309` / `d6d1df77a3a10013`.
- **Measurements:** Linux WSLg 1280x720 MSAA4x: startup 1.783 s, 180 stationary
  frames 29.728 ms / 33.6 FPS, Glon tick+status 325,416 ns, collision 34.5 ns.
  Native Windows package: startup 739.018 ms warm / 970.603-1,175.966 ms latest (observed 657-1,176 ms), 180 frames
  17.447 ms / 57.3 FPS, tick+status 453,236 ns, collision 41.5 ns.
- **Verification:** Linux and packaged-Windows GVA tests PASS acquisition,
  miss/hit, ammo, victory, restart, switch/door, player death, post-death
  restart, loader stability and native ray/collision. Architecture/object
  registration, material, 100-room grid and frozen S1 PASS. The actual packaged
  `run-gva.bat` launcher was run without arguments and produced Windows cargo
  and winning screenshots. Physical gameplay acceptance remains owner work.
- **Limitations:** no reload; no authored death frames; one bounded door/switch;
  patrol/pursuit are room-graph/waypoint based; audio is loaded/triggered but its
  acoustic result is unmeasured; Linux WSLg timing is not a native performance
  claim. No push, merge, tag or deployment.

## 31. GVA door usability correction [MEASURED; PHYSICAL PLAYTEST PENDING]

- **Observed blocker:** the original GVA switch had generic drawn geometry at
  bridge `(-5,-2)`, `y=1.2`, not beside the bridge/laboratory door at
  `(0,-7.75)` (2.6 m aperture). Separation was about 7.6 m, while the only
  interaction query used a 2.2 m radius. The HUD therefore showed no prompt at
  the door; the switch was not an accessible door control and increasing its
  radius would not fix the placement.
- **Reusable component:** `GvaInteraction` records type, id, world position,
  normal axis/face and radius; the same records drive drawing and nearest-object
  selection. One door is populated from its connection. Four panels (two
  lateral positions on each wall side) are mounted at `y=1.35`; panel material
  role 10 uses the QUOD control surface. Panels show a recessed button and red
  closed / green open lamps. The old GVA switch is not instantiated.
- **Door semantics:** Glon owns `gva/switch`, `gva/door-open`,
  `gva/door-target`, obstruction and the `gva-door-toggle` event. Existing
  sliding-leaf animation and collision are retained. `door_open`/
  `door_target` drive collision and panel colour. Door open/close uses the
  existing CC0 `door_open.wav`/`door_close.wav`. A native occupancy query sends
  `gva-door-blocked`/`gva-door-clear`; Glon keeps the door open while the player
  is in the aperture.
- **Interaction vocabulary:** host nearest-component selection renders exact
  prompts `[E] PICK UP PULSE RIFLE`, `[E] OPEN DOOR`, `[E] CLOSE DOOR`; prompts
  clear out of range. Glon owns the permitted action and objective state.
  Objectives are `Locate and acquire the pulse rifle.` -> `Proceed to the cargo
  bay.` -> `Eliminate the alien.`
- **Player-facing verification:** new `--gva-e2e` walks with native `try_move`,
  uses normal E/fire conditions and no direct player/door state changes. Linux
  and packaged Windows pass start -> rifle prompt/acquire -> prompt clear ->
  bridge panel/open -> doorway -> lab-side close/reopen -> cargo -> alien
  detection -> player death -> restart -> repeat -> victory -> restart with
  door/switch/pickup restored. `--gva-test` and architecture/material/grid/
  frozen-S1 regressions pass.
- **Measurements:** Glon source 195 lines / 6,787 B; host 7,856 lines vs GCS-12
  6,887; loader 48,516 stable over 10,000 ticks; heap 35,168; actor state ~27
  tagged cells. Linux startup 2.271 s, 180 frames 37.491 ms/26.7 FPS,
  tick+status 511,171 ns, collision 34.9 ns. Packaged Windows no-arg startup
  739.552 ms latest, 180 frames 18.308 ms/54.6 FPS, tick+status 354,110 ns,
  collision 57.8 ns. Audio now includes six clips (724,378 B).
- **Evidence:** Linux and Windows start/bridge/panel/door-open/cargo/combat/
  victory/failure screenshots under `experiments/gva-playable-encounter/
  evidence/`; e2e logs under `evidence/tests/`. Physical first-time-player
  acceptance remains pending. No push, merge, tag or deployment.

## 32. GVA physical gameplay corrections [MEASURED; PHYSICAL PLAYTEST PENDING]

- **Door controls:** the second physical test showed the wall-side panels were
  not integrated with the doorway. GVA now derives one control per approach
  side from the door connection and mounts each on the inner edge of the jamb at
  `y=1.35`, with the plate/button/LED using the existing QUOD control surface.
  The interaction approach point is derived from the door opening so the jamb
  remains reachable; the old four decorative panels are removed. Door
  animation, obstruction, collision, audio and Glon state are unchanged.
- **Alien side-shuffle recurrence:** GVA had copied only AVP's four
  front/idle/walk/attack images and always used a camera-facing billboard; it
  did not carry forward AVP's directional heading/frame selection. The walking
  pair could therefore show a frontal pose during lateral movement. GVA now
  updates a host actor heading from the actual patrol/pursuit vector, faces the
  player in attack, and selects the existing `front1/front2`, `threeq`, `side`
  (runtime-mirrored), `rear`, `idle` or `attack` frame from the camera-relative
  bearing. Glon retains state/detection/attack authority. The directional set
  has only two frontal approach frames and one each three-quarter/side/rear;
  side/rear/turn movement has no true walk cycle (rear is static). The smallest
  practical correction is matched side/rear walk pairs, not faster playback.
- **HUD:** health bottom left, large ammunition bottom right with dark backing
  and red `00` at zero, crosshair centre, objective upper centre, prompt lower
  centre. The weapon is drawn before HUD and left of the ammunition block.
- **Muzzle flash (third physical correction):** the accepted native pixel is
  the visible barrel opening at `(188,96)` of the `768x406`
  `pulse-rifle-hands.png`; the full texture is drawn without crop/flip, so no
  margin or orientation correction is added. `(0.035,0.660)` was on the
  supporting forearm and is rejected. `gva_weapon_rect()` and
  `gva_muzzle_point()` apply the same scale/recoil rectangle; the 80 ms flash
  follows resize and recoil. Annotated source and rendered before/after evidence
  are in `evidence/muzzle/`; F3 continuously marks the attachment.
- **Weapon damage root cause:** the old 2D LOS sampled movement colliders with
  `PLAYER_RADIUS` and treated every object as full height. Standing near a
  doorway/crate/wall put the first sample inside the inflated collider, so
  visible aliens produced BLOCKED shots and zero damage. The new `gva_los` is a
  3D camera-height ray: point walkability, true object AABBs/heights, and closed
  door leaves/frames at the ray height; open apertures clear. The hit volume is
  a `1.30x1.80x1.30` AABB matching the rendered 1.8 m billboard (the old sphere
  missed head/feet). Range remains 60 m and damage remains 25; the muzzle point
  is never the hitscan origin. A hitmarker, impact sound and hit tint provide
  feedback.
- **Diagnostics:** F3/`GVA_DIAG=1` shows health/state, AABB, ray, intersection,
  distance, first blocker, HIT/MISS/BLOCKED/OUT OF RANGE, damage delivered and
  the continuous muzzle point. `--gva-ray-test` prints fixed probe results.
  Captures cover doorway, cargo, close, beside and wall-blocked shots.
- **Measured:** Linux startup 1.864 s latest; 180 frames 33.341 ms/30.0 FPS;
  tick 357,987 ns; collision 41.9 ns. Final packaged Windows no-arg startup
  581.728 ms bench; 180 frames 16.844 ms/59.4 FPS; tick 325,962 ns; collision
  33.4 ns. Host 8,410 lines; Glon source 195 lines/6,787 B; loader 48,516
  stable; heap 35,168. Directional art is 367,512 B; legacy four-frame fallback
  retained.
- **Verification:** Linux and Windows e2e pass jamb controls from both sides,
  pursuit heading, death/restart/victory/restart. New tests cover closed-door
  blocked/open-door clear LOS, the cargo-doorway-edge false-block regression,
  and a four-shot doorway fire through the actual
  camera/spatial path to damage and death, without injecting `gva-hit`.
  Directional selection, native muzzle point, arch/object/material/grid and
  frozen-S1 pass. Manual first-time-player acceptance remains pending. No
  push/merge/tag/deploy.

## 33. GVA alien perception and AVP proximity scanner [MEASURED; PHYSICAL PLAYTEST PENDING]

- **Reported failure:** physical playtest said the alien did not detect the
  player until the player entered the cargo bay. Investigation found no explicit
  player room-ID restriction in GVA. The old host used a 7 m `near` radius plus
  LOS and had no facing/FOV, awareness memory, hearing or damage alert; this
  produced the apparent room-restricted behaviour.
- **Perception:** Glon owns visual range `18 m`, total FOV `120°`, hearing
  `30 m`, awareness (`0` unaware, `1` investigate, `2` alerted), detection
  reason (`visual`/`gunfire`/`damage`/`lost`), state transition, attack timing
  and result. The host supplies an actual spatial query: range + player bearing
  against the alien heading + the corrected 3D segment from alien eye to player
  chest (walls/void, real object heights, door leaves at ray height). No room
  membership is used.
- **Alerts and memory:** gunfire within hearing range and actual damage raise
  awareness and set the last-known player point. When sight is lost while
  alerted, Glon enters investigate; the host follows the room-graph path to the
  last known point and signals arrival, after which Glon returns to patrol.
  Recovering sight returns to alerted pursuit. The alien turns toward the
  current target. Closed doors, walls and solid equipment block visual contact.
- **AVP proximity scanner:** recovered from `doom-host.c` functions
  `tracker_blip`, `tracker_contacts`, `tracker_contact_xy`, `gl_draw_tracker`
  and `G5M-INVESTIGATION.md`. The raylib HUD reproduces the dark panel, green/
  amber bar, ring, crosshair, centre tick, green/red blip and no-contact dot.
  AVP's 700-unit range maps to 10.94 m (`scanner-range=1094` cm); directional
  side/depth is relative to player view; living contacts are shown all-around
  with no LOS filter, matching the original proximity rule. Door-blocked paths
  turn the bar amber. Glon owns `scanner-detected`; host supplies positions,
  range/contact query and rendering. Placed above the preserved health panel;
  no tracker image or audio asset existed, so no artwork/audio was added.
- **Diagnostics:** F3 adds detection distance, visual range, FOV half-angle,
  bearing, in-range/in-FOV/LOS, awareness, reason, scanner contact/range/
  side/depth/door-block. Captures are `evidence/screens/gva-percept-*`,
  `gva-scanner-combat.png` and Windows equivalents.
- **Measured:** Linux startup 1.204 s latest (observed 1.210-4.240 s; host load variable); 180 frames
  35.443 ms/28.2 FPS; tick 614,742 ns; collision 25.4 ns. Final Windows package:
  startup 690.129 ms bench; 180 frames 16.945 ms/59.0 FPS; tick 402,794 ns;
  collision 30.8 ns. Loader 48,980 stable; heap 35,168. Glon source 250
  lines/8,734 B; host 8,753 lines. Architecture 4,168 B.
- **Verification:** Linux and Windows e2e/test pass visual detection through
  open doorways, closed-door concealment, outside-FOV rejection, gunfire and
  damage alerts, pursuit through an open doorway, last-known investigation,
  loss/recovery and scanner range/direction. Existing muzzle/hitscan/HUD/door
  tests and arch/object/material/grid/frozen-S1 pass. Physical acceptance
  remains pending. Muzzle attachment, hitscan, HUD, door controls and existing
  rules are preserved. No new artwork, rendering development, Android,
  architecture or frozen-S1 changes. No push/merge/tag/deploy.

## 34. GVA-2 scuttlers, cocoons and streamed AVP music [EXPERIMENTAL; PHYSICAL PLAYTEST PENDING]

- **Branch:** `gva-scuttlers-cocoons`, based on accepted GVA `572c52e`; the
  single-alien baseline is preserved unchanged.
- **Recovered AVP resources:** G6h/G6h.2 scuttler frames and tuning (64x32
  directional, 50 health, 25 player damage per scuttler hit, speed 4 AVP
  units/tick, 0.75 m lunge, six-tick visual/timing attack, dead frame); G6j/G6j.3
  cocoon frames and lifecycle (dormant/alert/hatch/hatched/destroyed, 480 + 48
  ticks, health 2, destructible, spawn); G6a ambience.
- **Shared vocabulary:** one Glon actor table with five slots (adult, two active
  scuttlers, two reserve actors) and one `actor-step`; per-actor health, state,
  awareness, hit/attack timers, active state; two Glon cocoon records with
  state/health/timer/link. Per-actor visible/heard/damaged/attack input flags and
  cocoon near/damaged flags; done flags for investigation return. Glon owns
  behaviour; the host owns positions, headings, 3D collision/LOS/path queries,
  rendering, animation selection, scanner projection and audio.
- **Encounter:** two scuttlers at different cargo positions, adult retained,
  two cargo cocoons hatch reserve actors 3/4. Shared 18 m/120°/30 m perception,
  room-graph pursuit, 3D LOS, hitscan and player collision. Scuttler lunge is
  visual/timing only, matching recovered AVP; no player damage or scuttler sound
  was invented. Death state 4/dead frame.
- **Scanner/combat:** multi-contact AVP proximity HUD, 10.94 m, no LOS filter,
  player-relative side/depth, dead-contact removal, adult and scuttler blips.
  Hitscan selects nearest forward actor/cocoon AABB with 3D LOS; per-actor
  volumes match visible dimensions; shared ammo/muzzle/hitmarker/impact.
  Victory requires all hostile actors; objective has no room-entry condition;
  restart restores actors/cocoons.
- **Music:** recovered `ambient_loop.wav` (33 s, Freesound 873687, Tommaso
  Motteran, CC BY 4.0), restored byte-for-byte (SHA-256 `679a6011...`), streamed
  by raylib `Music`, looped, set to 1.80 (AVP effective gain was about 1.08),
  paused/resumed by Glon `music-on`; no overlapping restart streams; unloaded on
  exit. Attribution in `LICENSING-PROVENANCE.md` and
  `licenses/CC-BY-4.0.txt`.
- **Measured:** Linux 41.590 ms/24.0 FPS, tick 4,074,077 ns; Windows packaged
  20.418 ms/49.0 FPS (90-frame bench), launcher bench 764.642 ms (actual capture
  422.460 ms). Loader 51,844 cells (+2,864 over 48,980; map capacity unchanged);
  heap 35,168 unchanged; 5 x 84 B host actor records; Glon 506 lines/17,204 B;
  host 9,558 lines; package 56,732,079 B/223 files; exe 2,225,664 B.
- **Movement correction (2fd8c5e+):** adult death leaves result 0, both
  scuttlers active, corpse non-solid and movement available. The freeze was an
  overlapping-live-collider trap; `gva_circle_blocks` now permits escape from an
  existing overlap. Dormant/alerted/hatching cocoons explicitly block victory;
  destroyed cocoons or dead hatched actors resolve them. F3 reports player
  position/result/move mask/active-alive counts/cocoons/music.
- **Soundtrack correction:** restored exact AVP runtime file
  `ambient_loop.wav` SHA-256 `679a6011...` (original source `1280420e...`),
  Tommaso Motteran, Freesound 873687, CC BY 4.0. AVP gain 3.0 x 60% (~1.08
  effective) was lost as 0.30 in GVA; runtime instrumentation proved device/
  load/update/playing worked. Raylib now uses 1.80, with M/N diagnostics and
  `--gva-music-test`.
- **Credits:** original AVP credits restored verbatim plus verified soundtrack/
  asset attribution; `C` overlay during play or win/loss. See
  `GVA-2-MOVEMENT-AUDIO-CREDITS.md`.
- **Verification:** Linux/Windows `--gva-test`, `--gva-multi-test`,
  `--gva-e2e`, `--gva-music-test`, architecture/object/material/grid/frozen-S1 pass. Multi tests
  cover initial actors, simultaneous scanner contacts, multi-hearing, scuttler
  room pursuit, overlap hit selection, independent death, dead-contact removal,
  cocoon activation/hatch/destruction, lunge timing, all-hostile victory and
  restart. Physical acceptance pending. No new engine, weapon, Android,
  architecture or frozen-S1 work; no push/merge/tag/deploy.

## 35. GVA-2 clicking-sound correction [EXPERIMENTAL; VERIFIED]

- **Report:** repetitive clicking appeared to stop when scuttlers died. Audio
  inventory found no scuttler-specific sound trigger and no scuttler reuse of the
  adult shriek. Scuttler hits use the shared `cargo_impact.wav`.
- **Trace:** `GVA_AUDIO_TRACE=1` and `--gva-click-test` logged event, asset,
  actor ID/state and timestamp. Before the fix, after a hit, impact fired on
  every idle frame with `actor=0 state=4 why=damage this frame`.
- **Cause:** `gva_shot.damage` was updated only when `fire` was true, then read
  every frame by the audio path. A stale 25 retriggered/truncated
  `cargo_impact.wav` every frame. This was not music, movement, lunge, attack or
  cocoon audio; it could stop when a later shot overwrote damage, not because
  all scuttlers were dead.
- **Fix:** assign `gva_shot.damage = fire ? damage : 0` every frame. No asset
  changed. Before/after traces in `evidence/tests/gva-click-*`.
- **Measured:** Linux 37.688 ms/26.5 FPS, tick 3,464,094 ns; Windows 18.732
  ms/53.4 FPS, tick 3,427,823 ns; loader 51,844; heap 35,168; Glon 506 lines/
  17,204 B; host 9,656 lines; package 56,882,405 B/226 files; exe 2,229,248 B.
- Linux/Windows gameplay, multi, e2e, music-test and click-test pass; frozen S1
  and existing audio assets preserved. No push/merge/tag/deploy.

## 36. GK-0 reusable Game Kit vocabulary [EXPERIMENTAL; WINDOWS PACKAGE VERIFIED]

- **Branch/worktree:** `glon-game-kit-gk0` from GVA-2 `f134b45`; the GVA-2
  baseline remains separate. The GK-1 demonstration extends the existing GVA
  encounter rather than adding a new engine.
- **Ownership:** Glon owns gameplay state/policy and data amounts (health,
  ammo, item-taken, inventory counts, objectives, restart, music policy). The
  native host owns world geometry, collision/LOS/navigation queries, input
  bindings, rendering/animation, audio decoding/mixing and HUD drawing.
- **Vocabulary:** documented in `GLON-GAME-KIT.md`: WORLD, ACTOR, PLAYER, ITEM,
  INVENTORY, HEALTH, WEAPON, COMBAT, INTERACTION, TRIGGER, NAVIGATION, MISSION,
  AUDIO, HUD and GAME-STATE. Current `gva/*` names are the reference adapter for
  the proposed `gk/*` names. No parser/evaluator changes.
- **Input:** one configurable `gk_bindings[]` action table; SPACE primary fire,
  LMB alternative fire, WASD, arrow turn/look, E/R/C/M/F3/Esc. F retired.
  Turning/looking is frame-time independent; defaults are 110/80 deg/s and
  `GVA_TURN_SPEED`/`GVA_LOOK_SPEED` override them. Mouse deltas are ignored
  while an arrow is held, with a deadzone/clamp otherwise. Jump intentionally
  unbound so it can be added without taking Space from firing.
- **GK-1 items:** health pack 25 capped at 100, ammo pickup 12 capped at 48,
  medical station 30 repeatable capped at 100. Health/ammo pickups are one-shot
  (`item-taken`), update inventory counts, disappear from interactions and reset
  on restart. All use one generic item interaction/render path. No new artwork.
- **Measured:** Linux 26.966 ms/37.1 FPS, tick 2,956,881 ns; Windows 19.190
  ms/52.1 FPS (90-frame), tick 3,000,352 ns; loader 52,420 (+576 over GVA-2);
  heap 35,168 unchanged; Glon 561 lines/19,398 B; host 10,431 lines; package
  70,228,363 B/245 files; exe 2,251,776 B. Map capacity unchanged.
- **Corrections (2026-11-22):** Cocoon hit registration and Glon damage were
  already correct at 0.3/0.6/3.5 m, oblique and activated states; the visible
  defect was missing first-hit feedback and a resettable F3 damage value. Added
  health tint/flash and persistent last-hit diagnostics; AABB and damage
  unchanged. Adult death now uses a reusable low-poly fallen-actor model
  (segmented torso, elongated head, dorsal tubes, tail, limbs) rather than the
  old 0.8-scaled upright idle frame or a flat card; dead actors stay
  non-blocking and leave the scanner. Credits use bundled DejaVu Sans at larger
  sizes on an almost opaque scrolling panel. Arrow-key turn/look is part of the
  action map, frame-time independent and suppresses mouse deltas while held.
- **Verification:** Linux/Windows GVA test, multi test, e2e, item tests, frozen
  S1 and arch/object/material/grid regressions pass. Capability matrix and
  expansion contracts in `GAME-KIT-CAPABILITY-MATRIX.md`; natural-language
  authoring record in `GAME-KIT-AUTHORING-EXPERIMENT.md`. No push/merge/tag/
  deploy; stop before multiple weapons or vertical navigation.

## 37. Game Kit checkpoint and suspension [PARKED 2026-11-22]

- **Status:** active game development is suspended. The branch
  `glon-game-kit-gk0` is parked at the checkpoint documented in
  `GAME-KIT-CHECKPOINT.md`; no new milestone is running.
- **Preserved feature HEAD:** `76e5481` (`fix: improve corpse credits and
  keyboard aiming`), after GK-0/GK-1 and the cocoon/death/correction work.
  The GVA-2 baseline remains at
  `/mnt/d/repos/glon-worktrees/glon-gva-playable-encounter`, branch
  `gva-scuttlers-cocoons`, commit
  `f134b45`. No worktree, branch or commit was deleted.
- **Latest verified build:** Linux 26.966 ms/37.1 FPS, tick 2,956,881 ns;
  packaged Windows 19.190 ms/52.1 FPS, tick 3,000,352 ns; loader 52,420;
  heap 35,168; package 70,228,363 B/245 files; exe 2,251,776 B. No
  memory-map change; frozen S1 unchanged.
- **Verification:** Linux GVA/multi/e2e, arch/object/material/grid/ray/music/
  click and frozen S1 pass; packaged Windows GVA/multi/e2e/music/click pass.
  Latest evidence is `gk1-physical-corr-*` and the packaged Windows screenshots
  for standing/fatal/dead corpse, credits and keyboard-only aiming.
- **Outstanding:** physical acceptance of the latest low-poly corpse, readable
  credits and keyboard turning/looking. No new code or gameplay should start
  until that is explicitly reviewed.
- **Resume:** read `GAME-KIT-CHECKPOINT.md`, verify the clean branch HEAD, rerun
  the Linux/Windows checks, then resume one approved Game Kit capability at a
  time. No push/merge/tag/release/deployment.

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
