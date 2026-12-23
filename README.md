# Glon

**An experimental computing platform investigating how AI can generate reliable
software economically, using a minimal, stable execution substrate and
composable vocabulary.**

- Website, demos and status: https://gchiu.github.io/rebol-substrate-experiment/
- Language reference: https://gchiu.github.io/rebol-substrate-experiment/language/
- Glon Challenges, for learning and evaluating the language: https://gchiu.github.io/glon/
- Support the project: [Patreon](https://www.patreon.com/cw/glon)

> **Status.** Glon is research software. It is not production-ready and is not
> a certified or safety-critical platform. It is, however, more than an
> architectural sketch: applications built on it are in real, small-scale use.
> Whether Glon makes AI programming more economical is **not yet shown**.

## Why Glon exists

Glon is not mainly an attempt to win human programmers from Python, Rust,
Rebol or Red. Its research question is about AI-driven software development:
can a small, frozen execution substrate, plus a vocabulary of composable,
well-specified words, let AI systems produce reliable software with fewer
tokens, fewer failures and less review than they need today?

The method is to keep the machine tiny and frozen, build everything else as
ordinary vocabulary above it, write down the laws that vocabulary obeys, and
then test whether those laws and contracts actually help.

## Where the code is

Most current work is on branches, not on `main`. `main` holds the original
experiment and serves the website from `docs/`. A branch is not a release:
only the GitHub [releases](https://github.com/gchiu/rebol-substrate-experiment/releases) (all pre-releases) are published
builds.

| Area | Branch or location |
|---|---|
| Website source and browser demos | [`glon-shop-g1a`](https://github.com/gchiu/rebol-substrate-experiment/tree/glon-shop-g1a) (`site/`, `demo/`, `experiments/`) |
| Runtime baseline used by current work (Worlds W5.10) | [`development/glon-worlds-w5.10`](https://github.com/gchiu/rebol-substrate-experiment/tree/development/glon-worlds-w5.10) |
| Formal verification research | [`research/glon-formal-verification`](https://github.com/gchiu/rebol-substrate-experiment/tree/research/glon-formal-verification/research/formal-verification) |
| Runtime safety (checked arithmetic and blocks) | [`fix/glon-checked-arithmetic-blocks`](https://github.com/gchiu/rebol-substrate-experiment/tree/fix/glon-checked-arithmetic-blocks/research/runtime-safety) |
| Glon Languages classroom | [`design/class-enrolment-01`](https://github.com/gchiu/rebol-substrate-experiment/tree/design/class-enrolment-01), [`mandarin-release-01`](https://github.com/gchiu/rebol-substrate-experiment/tree/mandarin-release-01), [`teacher-ui-01`](https://github.com/gchiu/rebol-substrate-experiment/tree/teacher-ui-01) |

## What has been built

Status terms: **implemented** (code exists), **tested** (automated tests
pass), **deployed** (running for real users), **experimental** (works, but on
a research branch or preview), **proposed** (designed, not built).

| Area | Status | Summary |
|---|---|---|
| S1 substrate | Implemented, tested, frozen | 65,536 cells, seven primitives (`LIT DUP DROP @ ! 0BRANCH HOST`). Frozen at tag `s1-frozen-v1` (`f90496c2`); `./check-frozen-s1.sh` verifies it. |
| Language and vocabulary | Implemented, tested | R0, a Rebol-family evaluator on S1: blocks, words, lexical closures, cooperative tasks, first-class `SIN!` failures. Written Alpha laws, `glon-alpha-v1`. |
| Native and WebAssembly | Implemented, tested; browser demos deployed | The same Glon source runs natively (Linux and Windows pre-releases) and in the browser as a small WebAssembly module. |
| Host capabilities | Implemented; varies by build | The browser build has browser services only. Native builds add optional capabilities chosen at build time, such as files, an HTTPS server and SQLite (TCP is on a development branch). The host moves bytes; application logic stays in Glon. |
| Glon View and GUI | Experimental | A declarative GUI dialect (Intent) on Linux with SDL2 and Cairo, the native Glon Paint app and game previews. [View tutorial](https://gchiu.github.io/rebol-substrate-experiment/view-tutorial/) |
| Glon Worlds | Tested; deployed as an experiment | A multi-user chat server written in Glon, backed by SQLite. Published source W5.10, 1,173 checks. [W5.10 docs](https://gchiu.github.io/rebol-substrate-experiment/w5.10/) |
| Glon Languages | Cantonese: deployed. Mandarin: supervised evaluation. Taishanese: experimental preview | A language-learning web app on the Glon HTTPS server. The Cantonese classroom is in use by a small class; a 48-lesson Mandarin intermediate course is released for supervised evaluation, pending native-speaker review; a Taishanese lesson is a private preview. [Student tutorial and video](https://learn.tungjung.nz/student/tutorial.html) |
| GLON vs ALIEN | Published Windows pre-release (Experimental Preview 0.1) | An experimental first-person shooter. Glon runs the game logic in one deterministic fixed-tick simulation: player movement, collision, doors, the rifle and combat, the alien's states, and three cocoons that hatch scuttlers after a countdown and can be destroyed. A native C host draws the world with SDL2 and OpenGL and plays the audio. Automated tests cover the build; full physical playtesting of this preview is not complete. Download for 64-bit Windows: [release `glon-vs-alien-v0.1`](https://github.com/gchiu/rebol-substrate-experiment/releases/tag/glon-vs-alien-v0.1) |
| Glon Fetch | Experimental; unsigned Windows development build published | A native Glon desktop application that demonstrates manifest-based authority. The app's manifest only requests authority. The app receives only what all three allow: what the host implements, what the manifest requests and what trusted host-side grants permit. Glon decides which authorised download runs. The host performs it as a brokered service (curl and SHA-256) and writes the bytes straight to disk, so they never pass through Glon. The interface is a browser View running the Glon WebAssembly runtime. The portable Windows bundle is built and smoke-tested in CI. [Windows release `glon-fetch-d10.3`](https://github.com/gchiu/rebol-substrate-experiment/releases/tag/glon-fetch-d10.3) |
| Glon RAD — Tung Jung Membership | Deployed for one association; source private | A metadata-driven rapid application development framework for REST-backed database applications, deployed for a New Zealand community association. A generic controller written in Glon turns declarative Glon application definitions into query forms with typed parameters, report tables, and list-and-detail record editing. It runs in the browser on the Glon WebAssembly runtime under a JavaScript host. A Python gateway forwards only the requests an application declares to the association's REST services, which hold the data in PostgreSQL. Access is role-based, and each save sends only the changed fields with the record version, so a stale edit comes back as a conflict. Tests boot an application definition the controller has never seen, with different sources, fields and labels, and render it with no code change. |
| Glon-Mets | Public test build; experimental | A Wellington public-transport journey app for phones: choose a destination and it follows the journey from your location to the stop, onto the bus and to the door. Glon, on the WebAssembly runtime, holds the journey state machine and every decision: stop and bus choice, leave-now advice, when to get off, and alerts. The JavaScript host supplies GPS, the clock, Metlink timetables and optional realtime data, and draws what Glon decides. The test build's bundled timetable expired on 21 November 2026; its simulated journey still runs. [Simulated journey](https://gchiu.github.io/glon-mets-pages/?demo=1) |
| Glon Shop and HTTPS | Experimental; pre-release published | A programmable HTTPS application server in under 300 KiB (Developer Preview 1, `v0.1.0-alpha.2`) and a browser storefront demo. [HTTPS page](https://gchiu.github.io/rebol-substrate-experiment/shop/https.html) |
| Runtime safety | Implemented and tested on a branch; not merged | GL-SAFETY1: ordinary arithmetic traps overflow and division by zero, and block access checks types and bounds, all as catchable `SIN!` errors. S1 unchanged. [Report](https://github.com/gchiu/rebol-substrate-experiment/blob/fix/glon-checked-arithmetic-blocks/research/runtime-safety/GL-SAFETY1-report.md) |
| Formal verification | Research results; model-level only | A Lean 4 model of S1 with 329 machine-checked theorems; see below. |

## Developer tools and integrations

- **Glon Jupyter kernel** ([`jupyter/`](https://github.com/gchiu/rebol-substrate-experiment/tree/glon-shop-g1a/jupyter)): A Jupyter kernel for Glon, usable from JupyterLab, Notebook and VS Code. Each kernel runs one persistent native Glon session, so definitions carry from cell to cell; values, printed output, `SIN!` errors, parse errors and resource limits map to standard Jupyter outputs. Its CI workflow builds the session host and runs the host-protocol, Jupyter-protocol and kernelspec install tests, and checks that S1 is unchanged; the latest run passed on 2026-12-22. Linux and WSL only; an interrupt restarts the session, losing its state.

Not an application, but a resource for learning and evaluating Glon:
[**Glon Challenges**](https://gchiu.github.io/glon/) is an independent suite
of REBOL Cookbook and Rosetta Code style problems solved with the published
grammar and vocabulary only, with no new primitives and no parser or runtime
changes. Each is checked against fixed cases on a pinned interpreter (8
challenges, 226 of 226 cases, at the time of writing). The same site
republishes the language documentation.

## Formal verification research

The S1 abstract machine has a formal model in Lean 4 (research milestones
GL-FV0 to GL-FV2).

- **329 machine-checked theorems**, each audited to use only Lean's standard
  axioms (no `sorry`): 275 about the S1 model and its word contracts, and 54
  in the Phase 3 scaling study.
- **Execution semantics:** determinism, a contract for every primitive and
  host operation, and general CALL/EXIT behaviour.
- **Compositional word contracts:** a word is proved once from the contracts
  of the words it calls, without unfolding their code.
- **Differential testing:** the executable Lean model was run against the
  frozen C `s1.c` on 28 corpus programs and 60,000 random programs (35,821
  with defined behaviour) under three compiler configurations, with 0
  disagreements.
- **Proof scaling (Phase 3):** for a generated family of composed words, the
  proof of a new word took about the same time at depth 16 as at depth 1. A
  program executing **2,271,893 instructions** had its top-level proof checked
  in about **3.25 seconds**, using contracts already proved for the words it
  calls. Proving the same facts by unfolding instructions stopped completing at
  65 steps.

**Limits.**
- The 3.25-second figure excludes the time to build the reusable proofs it relies on.
- The scaling result covers the tested synthetic family of compositions, not all programs.
- The proofs are about the Lean model. They are not a complete verification of the native C runtime.
- Differential testing is evidence, not a mathematical proof that the model and the C code are equivalent.
- Glon is not a certified safety-critical platform.

Reports: [research index](https://github.com/gchiu/rebol-substrate-experiment/blob/research/glon-formal-verification/research/formal-verification/README.md) ·
[GL-FV1](https://github.com/gchiu/rebol-substrate-experiment/blob/research/glon-formal-verification/research/formal-verification/GL-FV1-report.md) ·
[Phase 3 scaling](https://github.com/gchiu/rebol-substrate-experiment/blob/research/glon-formal-verification/research/formal-verification/GL-FV2-phase3-report.md) ·
[checking terms](https://github.com/gchiu/rebol-substrate-experiment/blob/research/glon-formal-verification/research/formal-verification/CHECKING-TERMS.md)

## Do contracts help AI write code? A negative pilot result

The Phase 4 pilot ([report](https://github.com/gchiu/rebol-substrate-experiment/blob/research/glon-formal-verification/research/formal-verification/GL-FV2-phase4-pilot-report.md), results
commit `8e775641`) gave Claude Sonnet 5.5 and DeepSeek flash the same 15
frozen tasks with either the verified contracts or the compact instruction-level
source of the vocabulary, twice each, with scoring fixed before any run. The
tasks were small S1 stack-machine programs over invented word names; they did
not use the Glon language itself, and the pilot compared no other languages.
See the report's section *What this experiment did and did not establish*.

- **Code generation:** both models were correct on every task in both
  conditions, checked by running the generated code.
- **Reasoning:** the only errors (2 of 16 per model, source condition) came
  from an ambiguous task wording (CLAMP). They were left as scored.
- **Cost:** with contracts, DeepSeek produced about **9.2 times** as many output
  tokens on the code-generation tasks, almost all hidden reasoning. Claude
  showed no comparable difference.
- **Verdict:** the criteria set in advance for a larger experiment were **not
  met**. On these tasks, contracts did not help either model.
- **Spend:** about US$0.12 of DeepSeek API credit, plus an existing Claude
  subscription.

Using different representations for different jobs (compact source for AI
generation, mathematical contracts for verification) is a possible research
direction, not an established architecture.

## What remains unproven

- Whether Glon makes AI-generated software cheaper or more reliable than
  mainstream languages. This is the central question, and it is still open.
- Whether formal contracts help AI programming at larger scales.
- That the native C runtime and its compilers match the Lean model in every
  case.
- Production readiness: there is no stability guarantee beyond the Alpha laws,
  and the deployed applications are small experiments.

## Support

Glon is developed independently. You can support it on
[Patreon](https://www.patreon.com/cw/glon).

---

## Background: the original architecture experiment

GLON began as an experiment in language architecture:

> How small can the underlying machine be if a REBOL-like high-level language
> is allowed to descend through a stable low-level "trapdoor" only when it
> needs machinery the evaluator itself does not provide?

The result is a small stack of layers:

    GLON / R0
        |
       RAW
        |
       S1
        |
    host / WASM / native

Ordinary programs are written at the REBOL-like level.

S1 is not intended as an application language. It is a tiny Forth-like
substrate used only when the high-level language cannot express some required
mechanism directly.

A useful shorthand is:

> stay in GLON unless you genuinely need to descend.

### S1

S1 is a frozen cell-addressed machine with only seven primitive operations:

    LIT
    DUP
    DROP
    @
    !
    0BRANCH
    HOST

IP, SP and RP are memory-mapped.

Calls, returns, jumps and other control mechanisms are therefore constructed
from the substrate rather than added as special VM primitives.

The frozen S1 baseline is tagged:

    s1-frozen-v1

### R0 / GLON

R0 is the current small REBOL-like evaluator running above S1.

It provides the experimental high-level language used by GLON, including:

- words and blocks
- contexts
- functions
- lexical closures
- recursion
- multiple results
- definitional RETURN
- first-class RAW values

RAW is the low-level trapdoor:

    raw [ ... ]

It exposes the S1 substrate without requiring another evaluator feature.

The frozen evaluator/trapdoor baseline is tagged:

    r0-trapdoor-v2

### Early milestones (R0 on S1)

The project has so far constructed several facilities above the same frozen
substrate without adding another S1 primitive.

These include:

- a genuine R0 evaluator running on S1
- functions, closures and recursion using S1 state
- non-local RETURN crossing unaware code
- a user-defined first-class escape mechanism
- a cooperative debugger
- suspension, inspection and resumption of R0 execution
- a standalone WebAssembly build
- runtime loading of GLON source in the browser

The hardened debugger survives repeated suspend/inspect/resume cycles while
ordinary recursive R0 closures execute during inspection.

No debugger-specific S1 primitive was added.

### Standalone WebAssembly

The original standalone browser runtime (the early counter demo) was:

    glon.wasm     22,459 bytes raw
                  6,508 bytes gzip

    glon.js        3,550 bytes handwritten

The deployed WASM has:

- no Emscripten JavaScript runtime
- no libc
- no WASI
- no virtual filesystem

It imports exactly two host services:

    env.host_print
    env.host_set_text

and exports:

    glon_alloc
    glon_init
    glon_load
    glon_call
    memory

The GLON source is supplied at runtime rather than compiled into the WASM.

The JavaScript host is deliberately small. It forwards browser events and
performs requested browser operations; language semantics remain inside
GLON/R0/S1.

### Why the trivial browser counter?

The counter demo is intentionally uninteresting as an application.

One line of JavaScript would obviously be simpler if the goal were merely to
increment a number.

The purpose of the demo is to establish that a REBOL-like language runtime can
live independently inside WebAssembly, maintain its own state, load source at
runtime, and ask the browser for only mundane host services.

### Embedding

The intended model is not primarily:

    launch GLON

but:

    embed GLON inside something else

For example:

    browser
        |
      GLON
        |
       S1

or:

    server
        |
      GLON
        |
       S1

or:

    native application
        |
      GLON
        |
       S1

Only the host boundary should change.

This is the idea behind the phrase:

> **A sort of REBOL for ROBOTs.**

### Build

These commands build the original experiment on `main`. Current runtimes
and applications build from their branches; each has its own instructions
(for example the [Worlds W5.10 getting-started guide](https://gchiu.github.io/rebol-substrate-experiment/w5.10/)).

Native tests:

    make test

Frozen S1 verification:

    ./check-frozen-s1.sh

Standalone WebAssembly:

    make wasm-standalone

Standalone WASM test:

    make wasm-standalone-test

To serve the generated browser demo locally:

    python3 -m http.server 8000

then open:

    http://localhost:8000/docs/standalone.html
