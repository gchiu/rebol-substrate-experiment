# GL-FV2 Phase 3: compositional scaling (report)

**Status:** Phase 3 initial investigation complete, 2026-12-22. Authorised by Graham after DeepSeek's
confirmation review (`11be58d9`). This report is provisional pending independent review.
**Scope kept economical, as authorised:** one synthetic family, depths 1, 2, 4, 8 and 16, selected
fan-out cases, expansion stopped once it consistently exceeded the cap.
**Frozen S1:** unchanged. All results are about the Lean **model** of S1, not the C implementation.
**Proof checking:** Lean elaboration with its kernel check, plus an axiom audit. Neither official
kernel replay nor genuinely independent proof checking was run in Phase 3 (`CHECKING-TERMS.md`);
no proof-kernel work was authorised.

Labels: **[Measured]** comes from the logs in `evidence/fv2-p3/`. **[Hypothesis]** is not tested here.

## 1. What was built

**A family of callable words with controlled depth d and fan-out k** (`lean/scaling/gen.py`):

```
W(k,0) = LIT 1  HOST ADD  EXIT                              ( x -- x+1 )
W(k,d) = CALL W(k,d-1)  (k times)   LIT 1  HOST ADD  EXIT   ( x -- x + F(k,d) ),  F = k*F(k,d-1) + 1
```

- **One word per level.** The callee is shared, as a vocabulary word is. Code therefore grows
  linearly in d, while executed steps grow as k^d: 13 steps at the leaf, 2,271,893 for W(4,8).
- **Arithmetic is deliberately trivial,** to isolate composition (authorisation item 2). The
  preconditions are `0 ≤ x` and `fits (x + F)`; every intermediate value lies between the two.
- **Every word has the same contract shape:**
  - entered by CALL, with the return address on the return stack;
  - leaves `x + F` in place and returns;
  - footprint `scFp sp rp d`: the registers, four data-stack cells, and the d return cells used by the nested calls;
  - the code requirement is one predicate, `Lib(k,d)`: this word's code plus `Lib(k,d-1)`. The
    specification's size therefore does not grow with the call tree.

**Two proofs of the same statement for each word:**

- **Contract proof** (`lean/Scaling/K{k}D{d}.lean`). It uses only the existing CALL, LIT, ADD and EXIT
  contracts from Phases 0–2 and the contract of W(k,d−1). It never unfolds a callee's code. Each
  module contains:
  - a *call-site lemma*: CALL plus the callee, by its contract;
  - the word's contract, which applies that lemma k times.
- **Expansion proof** (`lean/Scaling/X/K{k}D{d}.lean`). It unfolds all reachable code and executes
  every instruction symbolically (`s1_run`), using no word contracts. It differs from the contract
  statement in one way only: it is given each intermediate `fits` fact, derived from the same
  precondition.

**Measurement setup:**

| Item | Setting |
|---|---|
| Cap | the Phase 1–2 cap: 600 s wall, 3.5 GB resident (watchdog), `maxHeartbeats` 2,000,000 for both proof styles |
| Order | modules run one at a time (`lean/scaling/run.sh`) |
| Machine | one WSL machine; 2 runs of every contract module, 1 run of each expansion |
| Context size | characters; tokens ≈ characters/4, with no tokenizer (plan decision 5) |

## 2. Results [Measured]

The full table, with every word, is `evidence/fv2-p3/measures.md`. This is a summary.

### 2.1 Contract proofs do not grow with depth

| Family | Depths | Check time per word (median, 2 runs) | Peak memory | Proof lines | Spec (chars) | Contract context (chars, ~tokens) |
|---|---|---:|---:|---:|---:|---:|
| k = 1 (chain) | 1–16 | 1.37 s (1.31–2.48) | 637–665 MB | 52 | 418–427 | 2,278–2,294 (~570) |
| k = 2 | 1–8 | 1.61 s (1.54–2.98) | 678–704 MB | 59 | 418–427 | 2,296–2,309 (~575) |
| k = 3 | 1 | 2.08 s | 756–762 MB | 66 | 419 | 2,314 (~578) |
| k = 4 | 1–8 | 3.25 s (2.98–4.56) | 879–925 MB | 73 | 420–433 | 2,332–2,355 (~587) |
| leaf W(k,0) | — | 0.73–0.84 s | 574–602 MB | 33 | 418 | 1,830 (~457) |

- **From depth 1 to depth 16,** the proof of a new word has the same size, needs the same context
  and takes the same time. The specification grows only by the digits of its constants.
- **Executed steps do not matter.** W(4,8) runs 2,271,893 instructions; its contract proof checks
  in 3.25 s and 905 MB, with 73 lines.
- **The outliers** (2.48 s, 2.98 s, 4.56 s) occur in one run each, and the other run of the same
  module is typical. They are timing noise on a shared machine.

**Contract context** is what a prover reads to prove W(k,d):
- its own code and `Lib` definitions;
- the callee's contract statement;
- the four primitive contracts (1,612 chars);
- `scFp`.

It is constant in d.

### 2.2 Fan-out: per-word cost grows with call sites in one body

- **With the call-site lemma,** check time is 1.37, 1.61, 2.08 and 3.25 s for k = 1–4. That is
  mildly superlinear in the number of call sites in a single proof.
- **The first generator wrote each word as one straight-line proof** (`contract-run-mono.log`). It
  gave 1.6, 3.6 and 10.9 s for k = 1–3. At k = 4 it exceeded the memory cap: 3.5 GB at 25.7 s. At
  the default heartbeat limit it exceeded the heartbeat cap.
- **Moving each call site into its own lemma removed most of that growth.** That is the same
  compositional principle applied inside one word body: for k = 3, 10.9 s / 1.87 GB became
  2.1 s / 0.76 GB.
- **This is a proof-engineering result about Lean,** not about S1: long proofs accumulate context,
  and every side goal pays for it.
- **Practical consequence:** words with many call sites should be proved through intermediate lemmas.

### 2.3 Expansion stops completing at about 40–65 instructions

| Word | Executed steps | Code cells | Contract proof | Expansion proof |
|---|---:|---:|---|---|
| W(1,0) leaf | 13 | 21 | 0.8 s, 0.60 GB | **ok**: 18.3 s and 20.2 s; 0.83 GB |
| W(1,1) | 39 | 63 | 1.4 s, 0.64 GB | **ok**: 141.9 s and 139.2 s; 2.24 GB |
| W(1,2) | 65 | 105 | 1.4 s, 0.64 GB | **heartbeat cap** at 164.7 s and 161.1 s (2.0 GB) |
| W(2,1) | 65 | 84 | 1.7 s, 0.68 GB | **heartbeat cap** at 162.6 s and 163.2 s (2.2 GB) |
| everything larger | 91 – 2,271,893 | — | 1.3–4.6 s | **untested**: not run, by authorisation item 4 |

Expansion and contract proofs were each run twice; the second numbers are from the final generator.

- **Expansion cost per step rises with run length.** The leaf takes 1.4 s per step; the 39-step
  word takes 3.6 s per step. This is the growth Phase 1–2 attributed to the symbolic memory term
  gaining a write layer per step. The contract/expansion ratio is about 24× at 13 steps and 97× at 39.
- **Both 65-step shapes hit the same cap,** one deeper (chain) and one wider (fan-out 2), so the
  limit is in run length rather than shape. This agrees with Phase 1–2, where expansion failed above
  about 30 instructions for words with branches.
- **What failure here means:** under this cap and this tactic. A more economical expansion strategy
  could go further.
- **The general point stands:** expansion work is proportional to executed steps, and the steps
  here grow to 2.27 million, while contract work does not grow.

### 2.4 Context: what a prover must read

| Word | Contract proof | Expansion proof |
|---|---|---|
| W(1,16) | ~570 tokens: own code, the callee's contract and four primitive contracts | the code of all 17 words (693 cells), the CALL, >R and EXIT definitions, and the model's step semantics (S1/Model.lean, 11,701 chars, ~2,900 tokens), traced over 429 executed steps |
| W(4,8) | ~590 tokens | 861 cells and the model, traced over 2,271,893 steps |

- The expansion characters in `measures.md` count only Lean definitions, which are compact: each
  call site is one `callCode` term.
- The quantity that grows is executed steps. These are measured exactly, as the steps in each
  theorem's `After` count.

### 2.5 One-time construction cost against reuse

**One-time costs:**

| Item | Size | Check |
|---|---|---|
| Primitive contracts (CALL, LIT, ADD, EXIT), from Phases 0–1 | used unchanged | already in the library |
| `Scaling/Base.lean`: footprint, code-keeping and frame-glue lemmas | 24 lines | 0.31 s |
| The generator `scaling/gen.py` | 223 lines | — |
| The leaf word | 33 proof lines | 0.8 s |

**Reuse costs:**
- Each new word costs one module: about 52 proof lines at k = 1, 73 at k = 4, checked in
  1.3–3.3 s with constant context.
- Inside W(k,d), the contract of W(k,d−1) is applied k times through the call-site lemma, with no
  re-proof.
- **The whole chain library,** 17 words from depth 0 to 16, checks in about 24 s in total. A single
  65-step word does not complete by expansion.

**Construction effort (the author's, approximate, not instrumented).**
- Writing and debugging the generator took one working session. That included about six fix cycles:
  - tactics unavailable without Mathlib;
  - a malformed simp list;
  - missing intermediate `fits` facts in the expansion proof;
  - the fan-out remedy in §2.2.
- Once working, generating and checking 38 modules was mechanical.
- The proofs are **generated**, not written per word. Proof effort for hand-written or AI-written
  proofs is a Phase 4 question.

## 3. Failed experiments and resource limits

- **Expansion of the 65-step words** hit the heartbeat cap. All larger expansions are **untested,
  not failed** (authorisation item 4).
- **The straight-line contract proof at fan-out 4** exceeded the memory cap (§2.2). It was superseded
  by call-site lemmas, and its log is kept as evidence.
- **No contract proof failed,** in any family, at any depth.
- **Peak memory** in all completed runs was ≤ 2.25 GB. WSL memory was never close to exhaustion, and
  runs were strictly sequential.

## 4. Conclusions supported by the measurements

1. **For this family, proving a new word from its callees' contracts costs the same at depth 16
   as at depth 1:** the same time, memory, proof size, specification size and context. The cost is
   also independent of executed steps, up to 2.27 million. **[Measured]** This is the curve H1 asked
   for, for one controlled family.
2. **Instruction-level expansion stops completing at a few dozen instructions** under the same
   cap, whether the call tree is deep or wide. **[Measured]** This is consistent with Phase 1–2,
   and with GL-FV1's SUMSQ data point.
3. **Breadth inside a single word body still costs.** It is kept nearly flat only by decomposing
   the body into lemmas. **[Measured]** Contracts help at word boundaries; long proofs still need
   structure.
4. **A prover's context stays constant for contract proofs** (about 570–590 tokens by chars/4), but
   grows with the call tree for expansion. **[Measured]** These are character counts; tokens are
   estimated, and **no AI reasoning was measured.**

**What is not shown:**
- **[Hypothesis]** That AI systems program or reason more efficiently from contracts. Phase 3
  measured Lean proof cost and the size of context, not model accuracy, tokens consumed or
  productivity. That is Phase 4.
- **The family is synthetic,** with linear arithmetic and no branches or loops in the new words.
  Phase 1–2 covered branches and loops at small scale. Real vocabularies will have messier
  preconditions.
- **Single machine, two runs, no variance analysis;** a single expansion tactic.

## 5. Phase 4 readiness

**Ready to design and commit the protocol.** The materials it needs exist:
- word families with contracts at controlled depth;
- an executable model for checking answers;
- Lean for checking composed contracts.

The proposed protocol and cost estimate are in `GL-FV2-phase4-proposal.md`.

**Before Phase 4 runs:**
- Graham authorises the paid API budget;
- the protocol and prompts are committed before any data is collected;
- the prior-exposure controls are prepared;
- DeepSeek access and pricing are confirmed.

Genuinely independent proof checking remains absent. It does not block Phase 4, which tests AI
reasoning, not proof soundness.

## 6. Also in this commit: GL-FV2-R minor corrections

DeepSeek's confirmation review raised R1–R4. They are corrected in `review/REVIEW-RESPONSE.md`,
with a summary in its §F. The corpus gains image 513, LIT with SP = 1, the fourth unsequenced form;
the full corpus passes (`evidence/fv2-p3/regress-513.log`). R5, the CLAMP status wording, is
recorded but not changed.

## 7. Files

- `lean/Scaling/Base.lean` and `lean/Scaling/K{k}D{d}.lean`: the contract modules for k = 1
  (d ≤ 16), k = 2 (d ≤ 8), k = 3 (d ≤ 1) and k = 4 (d ≤ 8).
- `lean/Scaling/X/K1D0.lean`, `K1D1.lean`, `K1D2.lean`, `K2D1.lean`: the expansion proofs that were
  run. The others are untested and are not committed. The generator can produce them.
- `lean/scaling/gen.py`, `run.sh`, `measure.py`, `layout-k*.txt`.
- `evidence/fv2-p3/`:
  - `contract-run.log`, `contract-run-2.log`, `contract-run-mono.log`;
  - `expansion-run.log`, `measures.md`;
  - `axioms.txt` (54 theorems: all `[propext, Classical.choice, Quot.sound]`, no `sorryAx`) and `Axioms.lean.txt`;
  - `regress-513.log`.

**Reproduce:** from `lean/`, after `lake build S1`:
```
python3 scaling/gen.py 1 16; python3 scaling/gen.py 2 8; python3 scaling/gen.py 3 1; python3 scaling/gen.py 4 8
scaling/run.sh Scaling/Base.lean Scaling/K1D*.lean ...   # in dependency order (see the logs)
python3 scaling/measure.py
```
