# GL-FV2: research plan

**Status (2026-12-21):** the direction is approved in principle, with staged authorisation.
**Phase 0 is complete** (`GL-FV2-phase0-report.md`). **Phases 1 and 2 are complete but provisional**
(`GL-FV2-phase12-report.md`). They were provisionally accepted on 2026-12-21, pending DeepSeek's
independent review of the statements. **Phases 3 and 4 are not started.** They will not start until
DeepSeek has reviewed the theorem statements independently and a separate authorisation is given.
No further implementation is authorised at present. Conditions set when Phase 0 was approved are folded in below and marked
*(condition)*.
**Builds on:** GL-FV1 (`d62f0c23`, accepted 2026-12-21), the same Lean 4.33.1 toolchain, and frozen
S1 `f90496c2`.
**Constraints carried forward:**

- S1 stays frozen, and the runtime is unchanged.
- No production dependencies, no merging, no deployment.
- Proofs are about the model. Measured results are kept apart from hypotheses, and no measurement is
  invented.

## 1. Primary research question

> **Does verified compositional vocabulary reduce reasoning complexity as programs grow in size and in
> composition depth?**

"Reasoning complexity" has three measurable parts. GL-FV2 reports each one separately and does not
combine them into a single score.

| Part | Measured as |
|---|---|
| **C1. Mechanical proof effort** | Proof lines, Lean check time, and peak memory, for each new word |
| **C2. Required context** | The text a reasoner must read to establish a word's behaviour: characters, plus tokens from a real tokenizer (§7). Measured with contracts and with implementations. |
| **C3. Reasoning accuracy and cost for AI** | The correctness and the token use of language-model answers, with contracts only and with implementations only (§6) |

### Hypotheses (stated before any measurement; each can be falsified)

- **H1 (proof effort):** with contracts, the proof effort for a word depends on its *direct* callees
  only, not on its composition depth. *Falsified if* proof lines or check time grow with depth when the
  number of direct callees is held fixed.
- **H2 (context):** the contract context for a word at depth d is bounded by the size of its direct
  callees' contracts. Expansion context grows with the total size of the word's call tree. *Falsified
  if* contract preconditions, such as the layout bounds that grew from 6 to 15 in GL-FV1, grow with
  depth faster than the expansion does.
- **H3 (AI reasoning):** at sufficient depth, a language model given **contracts only** answers
  behaviour questions at least as accurately as one given **implementations only**, using fewer
  tokens. *Falsified if* accuracy with contracts only is lower at every depth tested, or if the
  token use is not lower.
- **H0 (the null hypothesis, which must be allowed to win):** contracts move the cost rather than
  reducing it. That is, the time spent writing contracts and their preconditions outweighs what using
  them saves.

## 2. Phase 0: close GL-FV1's outstanding obligations (prerequisite)

These items come from GL-FV1 §14.2–14.3. They are small, and they make the later phases sound.

1. An explicit determinism statement for `step` and `exec`. It is trivial, but it should be on record.
2. Standalone contracts for each primitive: DUP, DROP, @, !, 0BRANCH (two cases) and the remaining 13
   HOST operations.
   - PUTCHAR, PRINT and DUMP need an **event-aware `After`** (`AfterT n s evs Q`). Words that print can
     then be composed.
3. The theorem that **>R and R> are inverses**.
4. A **generic CALL/EXIT lemma**: if the callee meets contract C and returns through EXIT, then
   `CALL q` meets C and continues at its successor. GL-FV1 did this by hand for SQ.
5. A **region abstraction** that replaces the growing lists of layout inequalities. A word would
   declare its regions (code, the scratch cells it uses, depth used below SP and RP). Composition would
   check those regions once. This tests whether H2's precondition growth can be controlled.
6. **Rechecking** (terms as in `CHECKING-TERMS.md`):
   1. run `leanchecker` from the toolchain: an official kernel replay, not independent;
   2. if approved, recheck with an external kernel (Lean4Lean or nanoda; compatibility with 4.33.1
      must be checked first);
   3. have a second agent, such as DeepSeek, review the **theorem statements** against the C and the
      brief.

## 3. Phase 1: conditionals

- A 0BRANCH contract in which the postcondition depends on the flag: one branch for 0, the other for
  any other value.
- Words to prove:
  - `max a b` (GL-FV0's candidate): LT, 0BRANCH, SWAP, DROP;
  - `abs x`;
  - `clamp lo hi x`, which composes `max` and `min`.
- **Question:** do contracts with case-split postconditions still compose with `After.seq`? A word's
  step count now depends on which path is taken. The likely answer is either a sum type for the
  postcondition or an existentially quantified step count (§4).

## 4. Phase 2: loops

- A loop rule: an invariant and a decreasing measure, with the number of steps as a function of the
  input or existentially quantified (`∃ n, After n s Q`).
  - **Design decision to make:** whether exact step counts (GL-FV1's choice) survive loops. Exact
    counts give timing information but are brittle. An existential count is robust but loses that
    information.
- Words to prove:
  - `sum 1..n` (GL-FV0's candidate);
  - `mul` by repeated addition;
  - a loop whose body *calls* a verified word, for example a sum of squares through SQ. This tests a
    contract used inside a loop.
- The fault-freedom ranges become explicit, for example `n·(n+1)/2` must fit.

## 4a. Open items carried from Phases 1–2 *(recorded at provisional acceptance)*

1. **Fault theorems not yet proved:**
   - SUMSQS for n < 0, and when `sqsum n` does not fit;
   - exact fault steps for SUM: `sum_overflow` and `sum_neg` are existential in the step;
   - `mul` by repeated addition is not done.
2. **Layout preconditions are not minimal.** Examples: code below the data stack, `sp + 2 ≤ rp`, and SQ placed
   after the loop. They are sufficient, and chosen to keep side goals within `omega`. Minimising them, or
   replacing them with declared footprints (Phase 0 item 5), is open.
3. **CLAMP specification question.** `clamp_spec` returns `min (max x lo) hi`, which is `hi` when `lo > hi`.
   It is undecided whether CLAMP should keep this total semantics or take `lo ≤ hi` as a precondition. This
   is review question 15.
4. **Proof checking:** genuinely independent proof checking has not been performed (`CHECKING-TERMS.md`).

*GL-FV2-R (2026-12-21):*
- item 1: the SUMSQS faults and exact SUM fault steps are proved (`FaultsExact.lean`); `mul` remains open;
- item 2: documented, still open;
- item 3: total semantics kept, as Graham prefers;
- item 4: unchanged.

All review findings are in `review/REVIEW-RESPONSE.md`. DeepSeek confirmed the response (`11be58d9`); Graham
authorised Phase 3, which is reported in `GL-FV2-phase3-report.md` (2026-12-22, provisional). Phase 3 was accepted. The Phase 4
zero-cost pilot (`GL-FV2-phase4-proposal.md`, rev. 3) was authorised and run on 2026-12-22. Results are in
`GL-FV2-phase4-pilot-report.md`: the pilot does not support the contract-benefit hypothesis, and the gate for a
larger experiment is not met.

## 5. Phase 3: scaling in composition depth and program size (the main experiment)

**A family of words with controlled depth and fan-out:**

- `P_d`: a chain of depth d, where each level calls the level below exactly once and adds a constant
  amount of its own code. For example, `P_d x = SQ(P_{d-1} x)`, giving x^(2^d), with `fits`
  preconditions.
- `T_{d,k}`: a tree of depth d and fan-out k, which tests breadth.
- Depths 1, 2, 4, 8 and 16 where feasible, and fan-out 1, 2 and 4.

**For each word, measured both compositionally and by expansion:**

| Quantity | Contracts | Expansion (no contracts) |
|---|---|---|
| Proof lines for the new word | ✓ | ✓ |
| Check time and peak memory | ✓ | ✓, under a fixed memory cap and time-out (§8). The depth at which expansion stops completing is itself a result. |
| Context characters and tokens (C2) | the contracts of direct callees, plus the word's code | the word's whole call tree, plus the model |
| Number of preconditions | ✓ | — |
| Step count of the word | ✓ | ✓ |

**Output:** curves of each quantity against depth and size. These are the direct evidence for H1 and
H2. GL-FV1 gave one data point (SUMSQ: about 7 s compositionally, against no completion within
4.8 GB and 218 s by expansion). GL-FV2 turns that into a curve, or shows it does not generalise.

## 6. Phase 4: AI reasoning from contracts without implementation access

This is a **controlled experiment**. Its design would be fixed and committed *before* any run.

**Subjects:**

- Language-model sessions that start fresh, with no access to the repository or to this research.
  For example, Claude via the API, and DeepSeek if available.
- The agent that designed the materials (me) is **not** a subject, because I have seen every
  implementation.

**Conditions**, randomised per task:

- **A, contracts only:** the word's code, plus its callees' *contracts*.
- **B, implementations only:** the word's code, plus its callees' *code*, plus the model's step
  semantics.
- **C, both.**
- Optionally **D, informal:** stack-effect comments only, the usual Forth-style practice.

**Tasks.** Each task has a machine-checkable answer, so that no human judgement is involved:

1. **Predict:** given an input state, give the final stack and the return address. This is checked by
   running `s1model`.
2. **Preconditions:** state when the word faults, for example which inputs overflow. This is checked
   against the model.
3. **Compose:** write the contract of a new word built from the given words. This is checked by trying
   to prove it in Lean.
4. **Locate a fault:** one callee's code or contract is mutated, and the subject must say which word
   breaks and why. This is checked against the known mutation.

5. **Generate** *(condition)*: write a *new* word that meets a given specification, from either the
   vocabulary's contracts (A) or its implementations (B). This tests whether contracts help with
   *initial program generation*, not only with later verification.
   - Checked by running the generated code on the executable model with fixed test inputs.
   - Then by attempting a Lean proof of the specification. Proof effort is recorded under C1, kept
     separate from generation success.

**Subjects, widened** *(condition)*: both **frontier and smaller models**, from more than one
provider where possible. Model size is a factor of the analysis, not a nuisance. The exact model
identifiers, versions and dates are recorded.

**Controls** *(condition)*:

| Factor | Control |
|---|---|
| **Model** | the exact model identifier is fixed per run and recorded; each condition is run on the same models |
| **Reasoning budget** | where the API exposes it (extended thinking, effort or reasoning settings), it is fixed per run and recorded; budget is varied as a separate factor, never mixed with condition |
| **Prompt content** | each condition's prompt comes from one template; conditions differ *only* in the material slot (contracts or code); the prompt texts are committed before data collection |
| **Prior exposure** | words are renamed to fresh identifiers; the S1 opcodes are re-encoded per run; the Glon repository is never supplied; a pre-test asks each subject what it knows of S1 and Glon; any model shown to know the material is reported separately |

**Measures:**

- accuracy per task, condition and depth;
- **input and output tokens, as reported by the provider's API usage fields**, which are real
  measurements, not estimates;
- the number of turns, if the protocol allows any follow-up.

**Controls:**

- the same tasks at every depth;
- the order of conditions counterbalanced;
- the sampling temperature fixed and recorded;
- several runs per item to measure variance;
- the analysis plan committed before data collection.

**Threats to validity,** stated in advance:

- the subjects' prior knowledge of Forth idioms;
- leaking word names (mitigated by renaming words);
- the effect of prompt wording;
- the small number of tasks.

## 7. Measurement rules

- Characters are counted as in GL-FV1, without comments, by a committed script.
- **Tokens only from a real tokenizer or real API usage.** Never estimate them. Counting tokens
  through a provider's API sends the material to that provider. The material is the public research
  code, but this still needs your approval (§10).
- Every number is labelled **[Measured]**, **[Proved]** or **[Hypothesis]**, and every raw result
  goes under `evidence/fv2/` with SHA-256 manifests, as in `evidence/fv1/`.

## 8. Resources and safety on this machine

The machine has 5.9 GB of RAM and WSL has crashed from memory exhaustion before.

- **Expansion experiments run one at a time under a hard memory cap**, for example `ulimit -v` at
  about 3 GB, with a fixed time-out. GL-FV1's uncapped expansion reached 4.8 GB.
- Browser-free work only. One Lean process at a time when running big proofs.
- **Disk:** the toolchain is reused (4.0 GB, kept as instructed). The estimated new disk use is under
  200 MB of builds and evidence, and will be reported at each phase.
- **AI experiment cost** *(condition)*: no paid run happens before a written estimate is approved.
  - The estimate is (items × conditions × models × repeats) × (measured tokens per item from a
    small *unpaid or minimal* pilot), at the providers' prices **looked up on the day** from their
    official pricing pages. No price is assumed from memory.
  - The estimate states a ceiling, and the run stops at that ceiling.

## 9. Deliverables and stopping points

| Phase | Deliverable | Stops for review? |
|---|---|---|
| 0 | GL-FV1 obligations closed; recheck report | yes |
| 1–2 | Conditional and loop contracts; `max`, `abs`, `sum 1..n`, a loop calling SQ | yes |
| 3 | Scaling curves (C1, C2) with raw evidence | yes |
| 4 | Pre-registered protocol, **reviewed before any run**; then results (C3) | yes, twice |
| 5 | GL-FV2 report: H0–H3 answered, with measurements and limits | final |

## 9a. Measurement separation *(condition)*

Proof effort (C1), context (C2) and AI performance (C3) are measured and reported **separately**.
Each has its own null hypothesis: *contracts merely relocate complexity* (H0). For C1 this means
writing the contracts costs as much as the expansion it avoids. For C2, contract text grows as fast
as the code. For C3, the AI does no better, or costs more tokens. A result for one measure is never
used as evidence for another.

## 10. Decisions requiring approval before work starts

1. ~~Whether to approve Phase 0 as a prerequisite~~ (**approved; complete**).
2. ~~Whether to install an external Lean kernel~~ (**approved**; lean4lean used, see the Phase 0
   report §4). Still open: whether to add nanoda, a separately written Rust kernel, for a more
   independent check. It needs a Rust toolchain and an exporter that matches Lean 4.33.
3. ~~Whether DeepSeek should review the theorem statements~~ (**approved**; the review package is in
   `review/`). Still open: when to hand it over.
4. **Step counts:** exact (GL-FV1's choice) or existential, for loop contracts.
5. **Tokenisation:** a provider API (sends public research material externally) or a local tokenizer
   (needs a download).
6. **AI experiment:** which models are subjects, the budget, and whether DeepSeek participates as a
   subject or as a reviewer. It should not be both.
7. Whether the memory cap and time-out values for the expansion experiments are acceptable.

## 11. Non-goals

- Verifying `s1.c` itself, or its compilation.
- The R0 evaluator. Translation validation of the R0 image (GL-FV0 §12) is a separate later study.
- Any change to S1, the runtime, or binding semantics. In particular, no sealing.
- Integer-semantics decisions, which are tracked in issues #16 and #17 and in the OpenViking design
  question.
