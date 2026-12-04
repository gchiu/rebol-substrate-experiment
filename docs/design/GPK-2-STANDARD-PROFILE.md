# GPK-2: a general-purpose memory profile for Glon Standard, and library promotion (proposal, for review)

Status: **adopted (P1, 2026-12-04): `profiles/general.profile` with the
capacities below, CODE_CAP 18,432.** The proposal text follows as reviewed. It follows the capability-inventory
review (`docs/design/GPK-2-CAPABILITY-INVENTORY.md`, decisions of
2026-12-02).

No profile, catalogue, preset, runtime, frozen-S1, Worlds, View or Games
change. No `glon` builds, no CI.

**How it was measured.** The C4 budget probe (`tests/config/budget_probe.c`)
was compiled once per profile, serially, in a scratch directory. It loaded
each candidate library chain in dependency order, the way the CLI loads
sources (`;;` comments stripped, one session), and reported code, loader,
globals, symbols and sites after each library.
- Four existing profiles (constrained, desktop-1m, server, server-https) and
  two scratch variants of the proposed profile were measured, on commit
  `2297e344`.
- Library deltas are the same in every profile; only the capacities differ.
- **[M]** measured here; **[R]** recorded earlier (`GLON-VIEW-CORE-CODECAP.md`,
  catalogue); **[A]** estimate.

## 1. Measured cost of each candidate Standard library [M]

The libraries were loaded in this order after the core (prelude, binding,
strings).

| Library (file) | Code | Loader | Globals | Symbols | Sites | Selectable today |
|---|---:|---:|---:|---:|---:|---|
| core: prelude + binding + strings | 787 | 801 | 41 | 68 | 9 | always |
| strings-ext (`demo/shop/strings-ext.glon`) | 504 | 1,232 | 10 | 23 | 6 | yes |
| case (`demo/shop/case.glon`) | 0 | 214 | 2 | 3 | 2 | no |
| block (`demo/shop/block.glon`) | 124 | 230 | 5 | 6 | 2 | no |
| list (`demo/shop/list.glon`) | 131 | 7,209 | 55 | 72 | 66 | no |
| strings-text (`demo/shop/strings-text.glon`) | 170 | 2,059 | 20 | 44 | 21 | no |
| numbers (`demo/shop/numbers.glon`) | 0 | 608 | 9 | 18 | 9 | no |
| file + file-stream + file-atomic (`modules/`) | 0 | 4,058 | 36 | 114 | 65 | file, file-stream: with `file`; file-atomic: no |
| loop (`modules/loop.glon`) | 778 | 151 | 5 | 5 | 0 | yes (`loop`) |
| json (`modules/json.glon`) | 1,214 | 9,784 | 73 | 185 | 53 | yes |
| block PARSE (`demo/shop/parse.glon`) | 0 | 699 | 8 | 25 | 0 | no |
| string PARSE, Stage 1 (`experiments/glon-parse-web/parse.glon`; experimental) | 27 | 5,198 | 53 | 100 | 36 | no |

- String PARSE loaded cleanly with the core `strings-ext`, although the
  playground ships its own copy, which differs. Whether it *works* with the
  core copy is part of its native acceptance tests (decision 4).
- The **text set** (strings-ext, case, block, list, strings-text, numbers)
  costs **929 code cells** and 11,552 loader cells together.

## 2. Candidate Standard combinations, cumulative [M]

The totals are beyond the runtime. The free code is what remains for the
program's own functions.

| Combination | Code | Loader | Globals | Symbols | Sites | Free code: 64K | desktop-1m / server (17,408) | server-https (20,480) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Minimal (core) | 787 | 801 | 41 | 68 | 9 | 2,194 | 3,164 | 6,236 |
| + text set | 1,716 | 12,353 | 142 | 234 | 115 | 1,265 (loader 13,124 / 14,800) | 2,235 | 5,307 |
| + file trio | 1,716 | 16,411 | 178 | 348 | 180 | **does not load: 64K loader exhausted** | 2,235 | 5,307 |
| + loop | 2,494 | 16,562 | 183 | 353 | 180 | — | 1,457 | 4,529 |
| + json (**intended Standard**) | 3,708 | 26,346 | 256 | 538 | 233 | — | **243** (below the 256 warning) | 3,315 |
| + block PARSE | 3,708 | 27,045 | 264 | 563 | 233 | — | 243 | 3,315 |
| + string PARSE (optional) | 3,735 | 32,243 | 317 | 663 | 269 | — | 216 | 3,288 |

**Conclusions:**
- **The 64K reference cannot hold Standard.** Its 14,800-cell loader is
  exhausted by the text set plus file, before code space runs out. That
  agrees with decision 5: Minimal stays 64K and does not pay for json.
- **The 17,408-code profiles are too tight:** 243 cells for the program,
  and below the validator's tight warning.
- **server-https fits,** but by your decision it is not to be used merely
  for code space.
- **Globals:** 256 with the intended Standard and 317 with string PARSE.
  That exceeds the 64K and large caps (256) and leaves little in server's
  512 for applications.

## 3. The proposed profile: `general`

`general` is a general-purpose scripting profile, named for its use and not
for a distribution, because memory stays independent of capability
selection. Status `provisional` until validated. It is new; no existing
profile changes, and the 64K reference is untouched.

```
NAME=general
STATUS=provisional
MEM_CELLS=auto            # derived: 1,334,128 cells (about 10.7 MB with 8-byte cells)
CODE_CAP=18432            # code limit 18,176; main return stack 6,144
MANAGED_CELLS=1048576     # as large and server: JSON documents and lists
WORKLIST=after-heap
WORKLIST_CELLS=40000      # >= managed / 32
LOADER_CELLS=200000       # as large; the intended Standard uses 29,421 of it, including the base
TAIL_CELLS=1024
TASKS=3                   # as every tasked profile; costs 10,736 cells, keeps task selectable
TASK_CELLS=3400
TASK_DS_OFF=400
TASK_RS_OFF=3400
GLOBAL_CAP=1024           # intended Standard uses 256
SYM_CAP=2048              # uses 538
SITES=after-worklist
SITE_CAP=1024             # uses 233
```

**Layout:**
- Checked with `scripts/glon-profile.sh` on a scratch copy [M]:

  | Region | Start | End |
  |---|---:|---:|
  | code | 256 | 18,176 |
  | data-stack reserve | 18,176 | 18,432 |
  | main return stack | 18,432 | 24,576 |
  | fixed runtime state | 24,576 | 32,768 (unchanged) |
  | managed heap | 32,768 | 1,081,344 |
  | worklist | 1,081,344 | 1,121,344 |
  | sites | 1,121,344 | 1,122,368 |
  | loader | 1,122,368 | 1,322,368 |
  | task arena and table | 1,322,368 | 1,333,104 |
  | tail | 1,333,104 | 1,334,128 |

  Hash radix 1,024. `RS_INIT` (24,576) and `HEAP_BASE` (32,768) stay
  frozen, as the generator asserts.
- The budget probe compiled against it (the layout's compile-time checks
  passed) and loaded the whole chain [M].

**What it gives the intended Standard:**

| | CODE_CAP 18,432 (proposed) | CODE_CAP 19,456 (alternative) |
|---|---:|---:|
| free code at start | 4,975 | 5,999 |
| free after the intended Standard (with json) | **1,267** | **2,291** |
| free after + string PARSE | 1,240 | 2,264 |
| main return stack | 6,144 | 5,120 |
| recursion levels (desktop-1m variants, `lim/sum`) [R] | **62** | 52 |
| loader left for programs (of 200,000) | 170,579 (164,682 with string PARSE) | the same |
| globals / symbols / sites left | 768 / 1,510 / 791 | the same |

**Why 18,432:**
- **Code space:** about 1,270 cells remain for application functions,
  five times what 17,408 leaves.
- **Recursion:** 62 levels. GLON-VIEW-CORE-CODECAP already named that
  variant as the next step "only if margin" allows.
- **The recursion floor:** 62 is below C2's 70-level `limits.glon` floor.
  It is acceptable for Standard because Standard includes `loop`, which
  iterates at constant return-stack depth. But it is a real trade-off for
  recursive scripts.
- **19,456** doubles the application code space at the cost of another 10
  levels (52).

**To decide:** 18,432 (recommended) or 19,456. A measured application
workload (for example the vocab1 apps and representative scripts) would
settle it.

**What adopting it requires (later, approved steps):**
- `profiles/general.profile` itself;
- `profile-check` and `code-capacity-check` (recursion re-measured in
  `general` itself);
- `profile-common-test`. Its `limits.glon` expectation for a new
  return-stack size must be recorded, as it was for desktop.
- an `m1-large`-style collector run at 1M managed cells;
- C3 parity and C5 manifests for `general` builds;
- `config/validated.list` entries only after those pass.

## 4. Library promotion: the smallest viable sequence

**Principles:**
- **Promote, don't copy.** The shop libraries keep their current semantics
  and their single source, `demo/shop/*.glon`, which the shop, WASM and
  View builds also use. The catalogue points at those paths, as it already
  does for `strings-ext` and `strings`.
- **Relocation is optional and separate.** Moving them to a neutral
  `lib/` directory would be a cleanup step with its own reference updates.

1. **L1: catalogue entries only.** Add `config/libraries/` entries for
   `case`, `block`, `list`, `strings-text`, `numbers`, `file-atomic` and
   block `parse`, with these measured costs and dependencies:
   - list requires block;
   - strings-text requires strings-ext and list;
   - file-atomic requires the `file` option's libraries.

   Effects:
   - `glon-config.sh check` counts them;
   - `config-costs-test` re-measures each in the four profiles
     automatically, so drift is caught;
   - it is a catalogue change only: no build, runtime or `glon.c` change.

   The open point from GLON-VIEW-CORE-V1 (C2 `find.glon` and
   `strings-text` both define `s/find`) is kept as a validator conflict
   rule if both are ever catalogued.
2. **L2: stage selected libraries for configuration builds.**
   - `make CONFIG=… config-build` copies the selection's `LIBRARIES` into
     `glon-lib/`.
   - The C5 manifest hashes them as outputs, closing the "json/web are not
     hashed" limitation.
   - Programs load them by naming them first: `glon glon-lib/list.glon
     app.glon`. That is how extra libraries are loaded today; `glon.c`
     loads only the core and the compiled-in features' libraries.
   - Direct builds and `make glon` are unchanged.
3. **L3: native CLI acceptance.**
   - Port the `lib1` checks (47) to run through the real `glon` with
     staged libraries, in `general` (scratch until adopted), desktop-1m and
     64K where they fit.
   - Add a small "Standard script" acceptance set: split/join, list
     building, JSON round trip, a file read/transform/write with
     `file-atomic`, and loops.
4. **P1: adopt `general`** (section 3), with its validation, after your
   approval of the capacities.
5. **Later, each its own reviewed step:**
   - string PARSE native acceptance (decision 4: stays optional and
     experimental until it passes);
   - the CivetWeb HTTPS client investigation (decision 2);
   - only then the Standard preset and distribution (`native-cli`,
     `general`, `file loop`, the text set plus `json`). **Done for RC1
     (owner decision B2, 2026-12-05): `config/presets/standard.config`.**
6. **Optional, deferred:** have `glon` load selected libraries at start
   (like `loop`), so programs need not name them. That changes `glon.c`
   and needs its own review.

## 5. Questions for review

1. Should `general`'s `CODE_CAP` be 18,432 (recommended: 62 recursion
   levels, about 1,270 code free for applications) or 19,456 (52 levels,
   about 2,290 free)?
2. Do the other capacities suit you? They are 1M managed cells, a 200,000
   loader, 1,024 globals, 2,048 symbols, 1,024 sites and 3 task slots:
   about 10.7 MB in all.
3. Is the name `general` right? It is a profile name, chosen to stay
   independent of the distribution name.
4. Should promotion start with L1 (catalogue only) and L2 (staging, plus
   manifest hashing), with L3's CLI acceptance on the runner before the
   profile is adopted?

## 6. Recorded design question: explicit quiet library loading (later)

L3 found that the `glon` command prints each source file's final value
unless it is `none`. The module libraries end with `none`; the shop
libraries end with a definition. Loading a shop library as a source
therefore prints `#[func]`, which is noise in a script's output. The results
are unaffected.

**Decision (2026-12-02 review):** leave the printing unchanged for now. The
shared shop sources and `glon.c` are not modified in the L1–L3 or
validator-correction passes.

**Later question:** how should `glon` load libraries explicitly and
quietly? Candidates:
- a library option (`--lib FILE`) whose final value is never printed;
- loading the configuration's staged libraries at start, as `loop` is
  loaded;
- a library convention: a trailing `none`. This touches shared sources
  used by the shop and WASM bundles and by the primer check.

Each needs its own review.
