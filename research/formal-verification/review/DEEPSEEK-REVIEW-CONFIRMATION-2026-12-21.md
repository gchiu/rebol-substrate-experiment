# Confirmation review: GL-FV2-R response

**Reviewer:** DeepSeek (independent of the author)
**Date:** 2026-12-21
**Subject branch:** `research/glon-formal-verification` at commit
`287a9b3b59d961cbca2983299c4fbd1b619a388c`
**Response reviewed:** `research/formal-verification/review/REVIEW-RESPONSE.md`
**Original review:** `research/formal-verification/review/DEEPSEEK-REVIEW-2026-12-21.md`
on `research/glon-formal-verification-review` at `8d8ab08`
(reviewed tree: `9cd21814`).
**Frozen S1 compared:** `s1-frozen-v1` =
`f90496c26dc45c7a387d8fc8639cd2781507d3d2`.
**Review worktree:** `/var/tmp/glon-fv2-review`, branch
`research/glon-formal-verification-review`.

## Scope and method

This is a **confirmation of the response's statements and evidence**, not a re-check
of the Lean proofs. No Lean toolchain (`lean`, `lake`, `leanchecker`, `lean4lean`) is
installed in this review environment. I did not run the Lean build, kernel replay,
second-kernel checker, model runner, or the Lean witness images, and I did not
modify the model or any proof. **Genuinely independent proof checking has still
not been performed**; the kernel/replay claims in `evidence/fv2-r/` are inspected
as committed evidence, not independently reproduced here.

I independently:

- verified the target commit and that `s1.c`, `s1.h`, `tests.c`, `adversarial.c`
  and `claims.c` are byte-identical to `s1-frozen-v1` on the target tree;
- read the changed model/runner/theorem/witness/audit/coverage/expansion sources
  and scripts, and the committed evidence logs;
- re-ran `review/extract_statements.py lean` and compared its output byte-for-byte
  with `review/STATEMENTS.md` (275 theorem entries);
- parsed the 275 theorem names in `STATEMENTS.md` and in
  `evidence/fv2-r/axioms-audit.txt`: the sets are identical (no missing or extra
  names), and the per-module counts match `REVIEW-RESPONSE.md` §D.2;
- inspected `Coverage.lean` and `witness-coverage.txt`: the reported counts are
  57 W, 49 D, 137 T and 32 `-`, but the W/D definitions are looser than the
  response prose (see R1 below);
- compiled the frozen C (`-std=c17 -O0`) with the committed wrapper and ran all 34
  curated `defined` corpus images (11 `badop`, 23 `halt`): every status, checked
  cell, stdout and stderr matched `regress.expect`;
- compiled and ran a frozen-C probe for an unknown opcode 99 at address 256:
  C returned with `IP = 257` and stderr `s1: bad opcode 99 at 256\n`, confirming
  the F1 target state;
- inspected the six changed expansion contract files and the matched-run log:
  Top/All theorem sets, file-wide heartbeat setting, resource cap, and the SQ-body
  attempt are consistent with the response.

## Verdict

**No blocking finding was found in the F1/F2 remediation or in the changed model
statement.** The `badOpcode` model state now matches frozen C, the runner no longer
repairs it, and SUM/SUMSQS now have exact fault judgements with cause, iteration
bound and exact fault step (with the stated limitations). The remaining items are
non-blocking documentation/coverage inaccuracies.

**From the statement-review standpoint, Phase 3 can proceed** subject to Graham's
authorisation and correction/acknowledgement of the minor items R1–R4 below. This
does not establish genuinely independent proof checking, which remains absent, and
does not assess Phase 4.

## Original findings

Classifications use exactly: **Resolved**, **Partially resolved**, **Unresolved**,
**New regression**.

| ID | Classification | Confirmation |
|---|---|---|
| **F1** | **Resolved** | `Model.lean` `step` now returns `.fault (.badOpcode op) (some (s.wr 0 (ip + 1)))`; `badOpcode_spec` states that state; `Runner.lean` only renders `at {IP-1}` and no longer changes the state. `badopWitness` states the concrete IP 257 result. Source inspection and the independent frozen-C probe agree. The 11 curated badop images also pass the independent C check. |
| **F2** | **Resolved** | `FaultsExact.lean` proves `sumsqs_overflow_exact` (n : Nat, non-fitting total: iteration j < n, MUL or ADD, exact step) and `sumsqs_neg_exact` (n < 0: iteration j ≤ maxC, MUL/ADD/SUB disjuncts, exact step). This covers every previously missing SUMSQS case. The SUB-unreachability question remains explicitly open and does not make the disjunctive theorem incomplete. |
| **F3** | **Resolved** | `FaultsExactlyAt n s ip f` is defined as a silent `After n` run at `ip` whose next step faults, with `.faultsAt`, `.not_before`, and `FaultsAt.mono`; `FaultsAt` is now documented as "within n steps". The older existential SUM theorems remain with a note that the exact theorems supersede them. Minor prose off-by-one in response §B is R2. |
| **F4** | **Partially resolved** | Coverage is computed from proof terms and the key named Phase-1/2 gaps (`min_spec`, `sel_spec`, `sumPrint_spec`, SUM fault theorems, exact SUMSQS faults) have direct W/D evidence. However, `over_spec` and several other contracts named in Q10 are marked **T only**, not D or W, contrary to the response's claim that every Q10-named contract is D or W. The W count also includes helper lemmas in witness modules. See R1. |
| **F5** | **Resolved** | `clamp_spec` remains total `min (max x lo) hi`; docstrings and phase-1/2 report now explicitly state that `lo > hi` returns `hi` and `clamp_meaning` needs `lo ≤ hi`. This is a documented API decision, not a hidden unsoundness. |
| **F6** | **Resolved** | Event abstraction is explicit: `Runs`/`Event` are model events; C's `putchar`/`printf` renderings and implementation-defined conversions are in §D.3; regression images 201–206 cover extremes. No theorem claims byte-level C output. |
| **F7** | **Resolved** | `fetch_spec` and `store_spec` docstrings now say `2 ≤ a < N`, explicitly include RP/HP and exclude only IP/SP. Evidence sentence about witness images on RP/HP is imprecise (R4), but the contract statements and C runs 605–606 support the correction. |
| **F8** | **Resolved** | `Cfg` now has `hR : 10 ≤ N`; `c64` satisfies it. The unbounded-`Int` over-approximation remains documented in the model/report and is explicitly listed as a limitation (no C-reachable predicate yet). |
| **F9** | **Resolved** | `Laws.lean` now explicitly documents that `hpre` is stronger than post-CALL `Pre`: it must survive CALL's footprint. The weaker variant remains explicitly unproved/future work; no implicit assumption was added. |
| **F10** | **Resolved** | `gen_contract.py` generates matched Top and All contract files, all with file-wide `maxHeartbeats 2,000,000`; `run_compare.sh` uses the same 600 s/3.5 GB cap; SQ-body expansion was attempted and hit the memory cap. Response records one-machine/no-variance and pre-existing GL-FV1/Phase-0 helper limits. |
| **F11** | **Partially resolved** | Platform assumptions, generator biases and trusted-base scope are documented, and the curated corpus adds significant coverage. However it does not cover all four model `unsequenced` forms (LIT with SP = 1, i.e. push target 0, is missing), several "every HOST boundary" claims are overstated, and the response points to the older `regress.log` rather than `differential-fresh.log` for the final corpus. See R3. |
| **F12** | **Resolved** | `Audit.lean` now derives its theorem list from the Lean environment; independent comparison confirms 275 extracted statements and 275 audited names are identical. The older 116/200/118 counts are explained as history and annotated in the old reports. |

No finding was classified **Unresolved** or **New regression**.

## Answers to the 20 review questions

| Q | Classification | Confirmation |
|---|---|---|
| 1 | **Resolved** | F1's `badOpcode` state is corrected in the model and `Runner.lean` no longer compensates; all other step/dispatch orderings were re-inspected and unchanged. |
| 2 | **Resolved** | The model still faults all C-UB cases including all four unsequenced forms; `Cfg.hR` removes the degenerate `N < 4` no-op register issue; F6's event abstraction is documented. The fourth unsequenced form is not in the curated corpus (R3), but the model statement is present. |
| 3 | **Resolved** | `tdiv`/`tmod` semantics are unchanged; new C boundary cases cover MIN/1, MIN/2, MIN%1, −7/2, −7%2, and MIN/−1, MIN%−1 fault contracts are stated and witnessed. |
| 4 | **Resolved** | `badHost` remains a documented deliberate divergence; regression 401–402 shows C continuing and printing while the model faults. |
| 5 | **Resolved** | Determinism/event-trace answer was already agreement; sources are unchanged and no hidden state was introduced. |
| 6 | **Partially resolved** | F1/F6/F7 are resolved and DIV/MOD MIN/−1 and ALLOC overflow contracts were added. Out-of-bounds and unsequenced primitive fault contracts remain unstated and are explicitly marked Open by the response. |
| 7 | **Resolved** | `swap_exact` is unchanged and now has `swapExactWitness` in direct coverage; its exact footprint statement was already found complete. |
| 8 | **Resolved** | `Laws.lean` now explicitly qualifies "inverse" as live-stack/pointer-only; direct witnesses for both composition laws exist. |
| 9 | **Resolved** | F9 is documented in `Laws.lean`; hypotheses remain explicit. The weaker post-CALL `Pre` variant remains open as stated. |
| 10 | **Partially resolved** | No unsatisfiable contract was found and many named contracts now have direct W/D witnesses, but the claim that every Q10-listed contract is D or W is contradicted by T marks (including `over_spec`); coverage's T category is explicitly indicative only. See R1. |
| 11 | **Resolved** | `fits` placement is unchanged and correct for representable operations; `Cfg.hR` and the documented unbounded-cell over-approximation address F8's caveat. |
| 12 | **Resolved** | Runner state correction for badop is removed; adapter audit §A matches source; independent C run of the 34 defined regression images and the badop probe agree with expectations. Differential comparison scope remains as originally stated. |
| 13 | **Partially resolved** | A curated corpus is added for IP boundaries, self-modifying/overlapping layouts, register-adjacent stacks, arithmetic boundaries and several unsequenced forms. It still misses LIT at SP = 1 and some claimed HOST boundaries, and its final evidence is in `differential-fresh.log` rather than the cited `regress.log` (R3). |
| 14 | **Resolved** | §D.3 lists the trusted kernel/axioms/model, C toolchain/harness scripts, platform assumptions and explicit non-covered scope (profile generator, other compilers/platforms). This is adequate disclosure; genuinely independent proof checking is still absent and correctly not claimed. |
| 15 | **Resolved** | MAX/MIN/ABS/CLAMP statements are unchanged; F5's total CLAMP semantics is explicitly documented as the retained API decision. |
| 16 | **Resolved** | `Runs`/`Runs.seq` semantics are unchanged and exact at the model-event level; F6's bytes caveat is explicit. |
| 17 | **Partially resolved** | Core F2/F3 gap is closed by exact SUM/SUMSQS fault theorems with causes, iteration bounds and steps; DIV/MOD/ALLOC overflow faults were added. Out-of-bounds/unsequenced primitive fault contracts and `mul` by repeated addition remain Open; SUMSQS SUB unreachability remains unproved. |
| 18 | **Resolved** | Layout preconditions are still documented as sufficient, not minimal; phase-1/2 report notes the harmless `y ≤ 9` and no hidden defect was found. |
| 19 | **Resolved** | The single `c.fits (sqsum n)` precondition and its intermediate-value proof are unchanged and still cover the loop; no new arithmetic gap was introduced. |
| 20 | **Resolved** | Matched Top/All measurement, equal heartbeat and resource caps, and the SQ-body attempt address the prior comparison caveats; the remaining single-machine/variance and pre-existing-library limits are documented. |

## New minor findings (non-blocking)

### R1. Witness-coverage prose overstates D/W coverage and "witnesses"

`Coverage.lean` marks every theorem in `S1.Witness`, `S1.Witness2` and `S1.Witness3`
as `W`, including helper lemmas such as `Mem.rd_load_out`,
`Mem.codeAt_load_gen`, `absWitness_rd`, `sumImg_rd`, `pimg_rd` and
`tri_maxC_not_fits`. It also marks `D` any user theorem named anywhere in a witness
proof, and `T` anything reachable from those proofs. The reported counts
(57 W, 49 D, 137 T, 32 `-`) match the log, but:

- `over_spec` is marked `T`, not `D` or `W`, despite being one of F4's named gaps;
- several other Q10-named contracts (`dup_spec`, `drop_spec`, both branch specs,
  `hostPrint_spec`, `hostLt_spec`, `hostSub_overflow`, `call_exit_spec`,
  `call_sq_spec`, `sq_spec`, among others) are also `T` only;
- therefore `REVIEW-RESPONSE.md` §D.4's "Every contract the review named in Q10 is
  now witnessed: D or W" and Q10's "every contract ... now has a witness" are
  inaccurate as written.

This does not show any contract is vacuous (notably `sel_spec`'s proof calls
`over_spec` unconditionally on the concrete `selWitness` state), and the core
Phase-1/2 witnesses are direct. It is a reporting/coverage-label issue, not a
soundness defect.

### R2. Fault-step prose off by one in response §B

`FaultsExactlyAt n` means *n silent steps then the fault is step n+1*; the response
itself states that correctly in §B's definition and uses fault steps 49/33/27/117
correctly in the witness table. But §B then calls `(1+8)+(27j+12)` (and the
SUMSQS analogue) "the exact step"; those are the silent prefix counts, while the
faulting step is one greater. The theorem statements and witness evidence are
correct; only the summary sentence needs the `+1` wording correction.

### R3. Curated corpus coverage and evidence-link claims are overstated

Source inspection of `regress_corpus.py` shows:

- unsequenced forms present: 501 (IP = 0), 511 (push target = 1, SP = 2), 512
  (pop with SP = 1); the fourth model unsequenced case — LIT with SP = 1 so the
  push target is cell 0 (IP) — is absent;
- `MOD MIN 2` is not tested, `MIN % -1` is UB (504/505), not a success boundary, and
  the claim "every HOST success boundary" is therefore not literal;
- the response links `evidence/fv2-r/regress.log` for F11, while that file is the
  earlier partial run; the full 101–111/201–206/301–302/401–402/501–512/601–619
  results are in `evidence/fv2-r/differential-fresh.log` (as the response's own
  final note says). The older log should not be cited for the final corpus.

### R4. F7 evidence sentence about RP/HP witnesses

`fetchWitness` and `storeWitness` in `Witness3.lean` use address `100`, not RP (2)
or HP (3). The C runs 605/606 do exercise `@` on RP and `!` on HP, and `fetch_spec`/
`store_spec` allow RP/HP generically, so the source contracts are correct; the
response's phrase "Witness images and C runs on RP and HP were added" is imprecise
for the witness images.

### R5. Minor CLAMP wording

`REVIEW-RESPONSE.md` calls CLAMP "kept as decided" and "a design decision for
Graham", while the phase reports say "as Graham prefers". The technical resolution
(total semantics documented) is clear; the status wording should be made consistent.

## Independent evidence notes

- `git diff s1-frozen-v1 287a9b3b59d961cbca2983299c4fbd1b619a388c -- s1.c s1.h
  tests.c adversarial.c claims.c` is empty; individual SHA-256s of frozen
  `s1.c`/`s1.h` match the tag.
- `review/STATEMENTS.md` is byte-identical to fresh extraction and contains 275
  theorem entries; its names match `evidence/fv2-r/axioms-audit.txt` exactly.
- Committed logs report: clean build success; 275 theorems audited with no
  `sorryAx` (147 propext/choice/Quot, 99 propext/Quot, 5 propext, 24 none);
  `leanchecker --fresh` and `lean4lean --fresh` exit 0; negative control rejected
  by both checkers. These are evidence inspected, not reproduced in this
  toolchain-less environment.
- The defined-curated-corpus check performed independently here passed 34/34
  (11 badop, 23 halt), with the frozen-C badop probe also passing. The committed
  logs record O2 and sanitizer agreement as well.
- No `sorry`, `native_decide`, `axiom`, `skipKernelTC`, `unsafe`, `implemented_by`
  or `extern` was found in the Lean sources by source search.

## Recommendation

1. **Phase 3:** may proceed from the statement-review standpoint, subject to
   Graham's authorisation. No blocking model/proof/statement defect remains from
   the original findings.
2. **Before calling GL-FV2-R documentation final:** correct R1–R5 in
   `REVIEW-RESPONSE.md`/reports (or explicitly record them as tracked minor
   corrections), ideally add the missing LIT-at-SP=1 regression and a direct
   `over_spec` witness or relabel it as transitive-only.
3. **Open technical items remain tracked, not silently closed:** SUMSQS SUB
   unreachability is unproved; out-of-bounds/unsequenced primitive fault contracts
   and `mul` by repeated addition are not done; the weaker post-CALL `Pre` variant
   is not proved; genuinely independent proof checking has not been performed.

No model or proof file was modified by this review.
