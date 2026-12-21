# GL-SAFETY1 closeout — preservation, overhead reduction and publication handoff

**Date:** 2026-12-21
**Status:** GL-SAFETY1 at commit `50197f9ac9a3c377caa7e3f38847c92c49448e6e`
is provisionally accepted for native execution. This closeout is a follow-up
documentation/preservation commit; the implementation commit itself is
unchanged.
**Worktree:** `/var/tmp/glon-safety1` (`fix/glon-checked-arithmetic-blocks`).
**Frozen S1:** `s1-frozen-v1` = `f90496c26dc45c7a387d8fc8639cd2781507d3d2`;
`./check-frozen-s1.sh` passes. No merge, deployment or GitHub push was performed.

## 1. Preserved work and evidence

- Implementation, tests and normative documentation: commit `50197f9` on
  `fix/glon-checked-arithmetic-blocks`.
- Permanent regression suite: `r0_s1_safety1_tests.c` (wired into `s1`,
  `main.c` and `Makefile`), plus updated MASM fingerprint and `string_ext` D4
  tests.
- Investigation record: `research/runtime-safety/GL-SAFETY1-report.md`.
- Original reproduction corpus and report: branch `research/glon-runtime-safety`
  at `de729ed3af39a16cbc7897ed6197b737aab868c0` in
  `/var/tmp/glon-safety0` (`research/runtime-safety/GL-SAFETY0-report.md` and
  `research/runtime-safety/repro/`).
- OpenViking record:
  `viking://resources/glon/engineering-memory/gl-safety1-checked-arithmetic-blocks-closeout.md`.
- Native verification results are recorded in `GL-SAFETY1-report.md` §5 and
  `GLON-ARCHITECTURE-MEMORY.md` (2026-12-21 entry). Key preserved results:
  frozen guard PASS; new safety suite PASS natively and under ASan+UBSan;
  GL-SAFETY0 repros 22 PASS/MITIGATED, 0 DEFECT, 13 RAW-OBSERVED, 1 SKIP;
  task build `task_stack_judge` PASS plus task arithmetic/block judge checks;
  G1E, MASM, M3, strings, session, vocab1, issue-10 (core 10/10, task 4/4),
  profile-common, literal-store and JSON suites PASS; Newell/OVM/NaSch model
  tests PASS when run separately with adequate time.

## 2. How the runtime overhead fell from 1,171 cells to 74 cells

All figures are emitted S1 code cells for the default constrained 64K runtime
(`r0_s1_code_size()`; baseline at `f9a4bb1` is 12,926 cells). The figures are
**[Measured]** at the stated checkpoints; isolated attribution of every cell is
not possible because several emitter simplifications landed together.

| Stage | Runtime code | Change vs baseline | Delta |
|---|---:|---:|---:|
| Baseline `f9a4bb1` | 12,926 | 0 | — |
| First GL-SAFETY1 prototype | 14,097 | +1,171 | +1,171 |
| Block checks deferred out of the runtime (exploration only, not final layout) | 13,416 | +490 | -681 |
| Shared `ARG-EVAL` helper + tail-call conversions | 12,716 | -210 | -700 |
| Direct STORE pop-to + arithmetic rewrite/shared stubs | 12,576 | -350 | -140 |
| Final arithmetic/emitter shape before re-adding checked block natives | 12,543 | -383 | -33 |
| Compact shared block validator/native + final specialisations | **13,000** | **+74** | +457 |

The first prototype's +1,171 cells consisted of roughly +490 cells for checked
arithmetic/print and about +681 cells for the first checked-block
implementation. The final +74 consists of a net -383 cells for the
arithmetic/print/evaluator changes (denser emitter) plus +457 cells for the
shared checked-block validator/native, so the reduction is 873 cells in the
general arithmetic/emitter portion and 224 cells in the block portion. The
shipped libraries also shrank by 74 cells each (`prelude.glon` 416 -> 342,
`bootstrap.glon`/`common.glon` 802 -> 728, `linda.glon` 1,969 -> 1,895) because
the unchecked raw helpers they duplicated were removed in favour of the
runtime natives.

### Reusable mechanisms responsible

1. **Shared out-of-line expansion with a tail jump.** Every argument site used
   to emit `CALL subexpr` followed by an inline `CALL reduce` (two 21-cell
   call expansions). A single `ARG-EVAL` helper now calls `SUBEXPR` and
   tail-jumps to `REDUCE`, so `REDUCE`'s `EXIT` returns directly to the call
   site. This replaced 22 duplicate inline CALLs with one 26-cell helper,
   saving about 436 cells (measured together with the tail calls: -700).
2. **Tail-call instead of CALL+EXIT.** Seven GC trace/mark wrappers and the
   dynamic-invoke tail now emit a 5-cell branch instead of a 21-cell CALL plus
   17-cell EXIT. Each saves 33 cells (about 264 cells total). This is reusable
   wherever a routine's last action is a call whose result is returned
   unchanged.
3. **Denser primitive emitter idioms.**
   - `pop_to` is now a single `LIT addr ; !` (STORE pops the value), saving 6
     cells per use (about 140 cells measured).
   - A stack peek no longer rebuilds the top through `REG_SP`; `DUP` is one
     cell instead of four (about 15–24 cells).
   - Known-tag untagging subtracts the known tag instead of `DUP LIT 16 MOD
     SUB`, saving 3 cells per site (about 60 cells where the tag is already
     checked).
4. **Compact arithmetic and error construction.** One shared operand type
   check sits before untagging; a shared operation-word table plus two `math`
   error stubs replace repeated error-field construction; multiplication uses
   absolute values and a division bound (no overflowing intermediate) with a
   branchless sign factor; results are stored directly rather than through
   peek/store/drop. Together with the emitter idioms this is the measured
   -873-cell swing from the arithmetic/prototype portion.
5. **One shared checked-block validator/native.** Both `block-len` and
   `block-at` call one `BLOCK-CHECK` routine rather than duplicating checks;
   validation uses compact managed-header kind/size tests, fixed G1 buffer
   bounds, loader-region/count bounds and a single error path. A compile-time
   condition omits the redundant loader lower-bound check when
   `R0S1_LOAD_BASE == GC_HEAP_LIMIT` (the 64K map), and the native value
   evaluator is shared with arithmetic. Removing duplicate library helpers
   also keeps the G1E tuple-space workload at its original cell limit (end
   16,126, free 2) and the mem/ workload at end 15,983, free 145.
6. **Principle.** The reusable pattern is not a one-off squeeze: share repeated
   multi-instruction sequences behind a tail-called helper; replace inline
   `CALL`+`EXIT` pairs with branches; teach the C emitter the shortest exact
   S1 expansion for common idioms; and move policy that was duplicated in
   libraries into one compact checked runtime primitive.

No memory-map, code-limit or profile capacity was changed.

## 3. Outstanding items (recorded, not claimed done)

1. **Fresh WASM verification is outstanding.** No fresh WebAssembly build or
   browser/WASM test was run for GL-SAFETY1. The integer limits are expressed
   in terms of `sizeof(cell)` and the block validator uses the existing layout
   constants, but wasm32/native differential and runtime verification still
   need a fresh build from these sources.
2. **Pre-existing traffic-simulator timeout in `./s1` is outstanding.** The full
   `./s1` run reaches the IDM traffic simulator group and times out/exits 124
   in this environment; the baseline `s1` binary at `f9a4bb1` behaves the same
   at the same point. All test groups before it pass; Newell, OVM, NaSch and
   the new GL-SAFETY1 suite pass when run separately (NaSch needs a longer
   timeout under the O0 interpreter). Do not treat this as a GL-SAFETY1
   regression, but it remains an unresolved test-environment/traffic issue.
3. **Residual safety limits** recorded in `GL-SAFETY1-report.md` §6: raw
   `masm`/`raw` S1 hazards, main-world stack/heap machine fail-stops,
   reader-level out-of-domain integer literals, and loader-block identity
   (no per-block header). No ordinary modulo native; `=` and raw S1 semantics
   unchanged.
4. **Publication remains for Graham from PowerShell.** No push was attempted
   from this VM/WSL. Preflight and commands are below; see §4.

## 4. Windows publication handoff

**Accessibility finding from this VM:** this environment is a Linux VM with no
Windows mount (`/mnt` has no `c` or `d`), so the Windows repository cannot be
inspected from here. Historical trial logs refer to
`D:\repos\rebol-substrate-experiment`, but that path was **not verified**
here. The two local commits exist only in this VM (`/var/tmp/glon-safety0`
and `/var/tmp/glon-safety1`) and the remote does not yet contain either
branch. Therefore the commits are **not established as accessible in the
Windows repository**; Graham must check and, if absent, import them before
pushing. Do not assume the Windows clone has them.

PowerShell preflight (run in the Windows repository; adjust `$Repo` to its
actual path if different):

```powershell
$Repo = 'D:\repos\rebol-substrate-experiment'
Set-Location $Repo
git status --short
git remote -v
git cat-file -e de729ed3af39a16cbc7897ed6197b737aab868c0^{commit}; $safety0 = $LASTEXITCODE
git cat-file -e 50197f9ac9a3c377caa7e3f38847c92c49448e6e^{commit}; $safety1 = $LASTEXITCODE
"GL-SAFETY0 commit present: $($safety0 -eq 0)"
"GL-SAFETY1 commit present: $($safety1 -eq 0)"
```

If either preflight is `False`, import the branch bundle created with the
closeout handoff (`glon-safety-20261221.bundle`, SHA-256 recorded alongside
it) into the Windows repository first, then re-run the preflight:

```powershell
git bundle verify .\glon-safety-20261221.bundle
git fetch .\glon-safety-20261221.bundle `
  refs/heads/research/glon-runtime-safety:refs/heads/research/glon-runtime-safety `
  refs/heads/fix/glon-checked-arithmetic-blocks:refs/heads/fix/glon-checked-arithmetic-blocks
git cat-file -e de729ed3af39a16cbc7897ed6197b737aab868c0^{commit}
git cat-file -e 50197f9ac9a3c377caa7e3f38847c92c49448e6e^{commit}
```

After both preflight checks succeed (and only then), publish from PowerShell:

```powershell
git push -u origin research/glon-runtime-safety
git push -u origin fix/glon-checked-arithmetic-blocks
git ls-remote origin refs/heads/research/glon-runtime-safety refs/heads/fix/glon-checked-arithmetic-blocks
git log -1 --oneline refs/remotes/origin/research/glon-runtime-safety
git log -1 --oneline refs/remotes/origin/fix/glon-checked-arithmetic-blocks
```

The expected pushed tips are: `research/glon-runtime-safety` =
`de729ed3af39a16cbc7897ed6197b737aab868c0`; the implementation branch includes
`50197f9ac9a3c377caa7e3f38847c92c49448e6e` plus this closeout commit (check
the branch's local `git rev-parse fix/glon-checked-arithmetic-blocks` from
the imported history). Do not push from WSL or this VM.
