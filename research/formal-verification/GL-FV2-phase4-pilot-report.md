# GL-FV2 Phase 4 pilot: results (frozen candidate v1)

**Status:** completed 2026-12-22.
- **Executed:** the Claude arm by Claude Code (Opus 5.5), the DeepSeek arm by Graham.
- **Scoring:** the frozen scorer only, with checksums verified before the runs and again before
  scoring (`FREEZE-OK`).
- **Nothing was changed after the runs:** no rerun, no rescoring, no edit to items or rules.
- **Raw data:** `evidence/fv2-p4/`.

## What this experiment did and did not establish

*Added 2026-12-23 (GL-FV2-PHASE4-CLARIFICATION-01). Documentation only: the data, scoring, proofs
and conclusions below are unchanged. Every figure here was rechecked against
`evidence/fv2-p4/` (its `SHA256SUMS` and the pilot's `FREEZE.sha256` both verify).*

**What was tested.** Two models answered 15 frozen tasks about a small stack machine (the S1
abstract machine): 8 reasoning items (predict a result) and 7 constrained code-generation items
(write a new word as a short sequence of `CALL`s and `LIT`/`HOST` instructions over a given
vocabulary). The vocabulary words had invented names (`gazama`, `luveso`, …). The tasks were at
S1's instruction level; **no task used the Glon surface language.**

**It was not a zero-shot programming experiment.** Every prompt supplied context about the
vocabulary, in one of two conditions:
- **A, contracts:** the Lean contract statements of the vocabulary words, with a fixed legend.
- **B, source:** the words' instruction-level source (or a disassembled listing), with a fixed
  summary of the instruction semantics.

**What it found** (frozen primary scoring, §3 and §5):
- Both models were correct on **58 of 60** replies: Claude Sonnet 5.5 and DeepSeek flash alike.
- Constrained code generation: **100% correct under both conditions for both models**: 14/14 in
  each of the four model × condition cells, each checked by running the generated word.
- All **four incorrect replies** were the CLAMP reasoning item under condition B, two per model,
  and arose from an ambiguity in that item's wording ("M[SP+2] afterwards", §5).
- **DeepSeek, code generation:** with contracts, it produced about **nine times** as many output
  tokens as with source (mean 5,984 against 653; 9.2×), almost all hidden reasoning (5,927
  against 597), **without any gain in accuracy** (14/14 in both). This applies to code
  generation only: over all 30 calls per condition the ratio is 1.5× (3,749 against 2,570), and
  on the reasoning items source used more (4,246 against 1,793, mostly the CLAMP replies).
- **Why** DeepSeek's reasoning was longer under contracts **is not known**. Its reasoning text was
  not recorded (§4 gives one untested hypothesis).
- **Claude** showed comparatively little difference between conditions: mean output 503 against
  508 tokens on code generation, and 506 against 950 on reasoning (563 against 732 without
  CLAMP).

**What it did not establish:**
- **No Glon-language programming errors were observed or tested.** The Glon language
  documentation lists general pitfalls for anyone, human or AI, writing Glon source: infix
  operators (Glon is prefix only), `true`/`false` literals (Glon has none), and habits carried
  over from Rebol, Red or Lisp (see `docs/language/ai-authoring.md`, "High-value traps", and
  `docs/language/primer.md` §10). That is guidance written from the language's design. It is
  **not** a record of what happened in this experiment. Phase 4 did not use the Glon language.
  None of the 56 generated answers contained such constructs, and none was observed or scored.
- **No comparison with any other language.** Glon was not compared with Python, Rebol, Rust or
  any other language.
- **No automatic detection of arbitrary programming errors.** Answers were scored against fixed
  expected results, and generated words by running them on the model at three inputs. Nothing
  here shows that contracts, Lean or Glon detect errors in programs in general.
- **No proof about the native runtime.** Lean verifies properties of the *mathematical execution
  model* of S1. That this model is equivalent to the native C implementation (`s1.c`) has **not**
  been formally proved; differential testing (GL-FV1) is evidence, not proof.
- **No general claim about contracts and AI.** The result covers these 15 small tasks, two
  models, two repetitions and one prompt format (§7, limits 1–4).

## 1. The conditions, unblinded

- **Condition A = contracts:** the verified Lean contract statements, with the fixed legend.
- **Condition B = source:** word-level source or the disassembled listing, with the fixed
  instruction-semantics summary.

## 2. Calls, answers and expenditure, reconciled

**Calls**

| | Claude Sonnet 5.5 | DeepSeek flash | Total |
|---|---:|---:|---:|
| Item calls (15 items × 2 conditions × 2 repetitions) | 60 | 60 | 120 |
| Exposure check | 1 | 1 | 2 |
| Calibration (protocol: Claude only) | 1 | 1 (outside protocol) | 2 |
| **Calls made** | 62 | 62 | **124** |
| Authorised | 62 | 61 | 123 |

- The one call outside the protocol was the DeepSeek calibration prompt. It was sent because the
  aux file contains both prompts and the run was not stopped after the first.
- That call is **excluded from all analysis**, and its cost (US$0.00003) is included in total
  expenditure.
- There were no harness errors, retries or reruns on either arm.

**Answers**
- Each model gave 60 scored replies: 32 reasoning and 28 generation.
- 120 of 120 replies contained an `ANSWER:` line.
- 116 were well-formed, 116 were correct (58 per model), and 4 were wrong.
- All 4 wrong answers are the CLAMP item under condition B (§5).

**Expenditure**

| | Actual billed | Notional API-equivalent |
|---|---:|---:|
| Claude, 62 calls, subscription login | **US$0.00** | US$0.5435 at list prices from usage (Claude Code's own `total_cost_usd`: US$0.6373, also not charged) |
| DeepSeek, item calls (60) | US$0.11764 by usage at off-peak prices | same |
| DeepSeek, exposure check (1) | US$0.00060 | same |
| DeepSeek, calibration (1, excluded from analysis) | US$0.00003 | same |
| **DeepSeek total** | **US$0.11827** by usage (reported to Graham as US$0.1182). Balance US$9.60 → US$9.48, a deduction of US$0.12 at the API's 2-decimal resolution | — |
| **Total new expenditure** | **US$0.00.** No top-up, upgrade or API-key billing; DeepSeek spend came from the existing prepaid balance | |

**Billing checks**
- **Claude:** before every block of 10 calls, the sign-in check showed `authMethod: claude.ai`,
  with no API key source. Every call reported model `claude-sonnet-5-5`.
- **DeepSeek:** all calls ran between 23:50 and 00:10 UTC, Monday to Tuesday, inside the off-peak
  window. The usage-based cost and the balance change agree.
- **A balance read that lagged:** the balance read straight after the item run showed US$9.50; the
  read before the aux run showed US$9.48. No calls were made in between, so deductions are posted
  with a delay.

## 3. Results by task type (frozen primary scoring)

**Reasoning (8 items × 2 repetitions = 16 replies per cell)**

| Model | Cond | Correct | Mean input tok | Mean output tok (median) | Mean reasoning tok | Mean elapsed s (median) | Billed per correct | Notional per correct |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Claude | A contracts | **16/16** | 2,011 | 506 (298) | n/r | 6.1 (4.4) | $0 | $0.0077 |
| Claude | B source | 14/16 | 1,692 | 950 (579) | n/r | 9.3 (6.1) | $0 | $0.0134 |
| DeepSeek | A contracts | **16/16** | 1,036 | 1,793 (1,027) | 1,722 | 7.3 (4.7) | $0.0011 | $0.0011 |
| DeepSeek | B source | 14/16 | 806 | 4,246 (1,106) | 4,142 | 17.3 (4.6) | $0.0030 | $0.0030 |

**Code generation (7 items × 2 repetitions = 14 replies per cell)**

| Model | Cond | Correct | Mean input tok | Mean output tok (median) | Mean reasoning tok | Mean elapsed s (median) | Billed per correct | Notional per correct |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Claude | A contracts | 14/14 | 2,676 | 503 (530) | n/r | 5.8 (5.8) | $0 | $0.0085 |
| Claude | B source | 14/14 | 1,831 | 508 (526) | n/r | 6.0 (5.9) | $0 | $0.0075 |
| DeepSeek | A contracts | 14/14 | 1,507 | 5,984 (4,062) | 5,927 | **28.6 (20.3)** | $0.0037 | $0.0037 |
| DeepSeek | B source | 14/14 | 882 | 653 (673) | 597 | **3.6 (3.2)** | $0.0004 | $0.0004 |

**Notes on the measures**
- "n/r": Claude Code does not report thinking tokens separately; they are included in output
  tokens.
- Claude's input tokens are mostly written to the prompt cache: each call is a fresh session.
- Claude's elapsed time includes Claude Code start-up, about 2–3 s. The calibration call took 2.7
  s for a 75-token reply.
- Every generated word that passed was accepted by running it on `s1model`, at x = 0, 1000 and
  maxC − N.

## 4. Why DeepSeek code generation was about 8 times slower under contracts

- **Size of the gap:** mean elapsed 28.6 s against 3.6 s, a ratio of 7.9 (median ratio 6.3).
- **Output length explains the time:** across all 60 DeepSeek calls, elapsed time correlates with
  output tokens at r = 0.992, at a near-constant 225 output tokens/s.
- **Input does not explain it:** contract prompts are only about 600 tokens longer.
- **The extra time is hidden reasoning:** a mean of 5,927 reasoning tokens under A against 597
  under B. In every one of the 14 pairs, the A run used more output than the B run.
- **The extremes come early in the list:** G1 rep 1 used 17,055 tokens (78 s) under A against 199
  under B, and G1 is the smallest task. G6 rep 2 used 14,563 tokens against 737.
- **The final answers do not differ:** they are equally short (mean 212 against 187 characters),
  correct in all 28 cases, and do not discuss preconditions or layout.
- **Claude shows no such gap:** 503 against 508 output tokens.
- **Why the reasoning is longer cannot be determined from the record.** The frozen script stored
  DeepSeek's final `content`, not its `reasoning_content`.
- **Hypothesis, not tested:** each A prompt states every vocabulary word's contract with absolute
  entry addresses (`hip`), layout bounds (`hE`, `hsr`, `hrN`) that vary with depth, a footprint
  predicate, and a fits precondition. DeepSeek may be trying to show that a new caller satisfies
  these, even though the legend says the layout hypotheses always hold. Under B there are no such
  obligations: the word-level source `CALL w ; CALL w ; LIT 1 ; HOST ADD` makes each word's effect
  (+F) visible at once.
- **What this means:** under contracts, the cost came from reading precondition-heavy statements,
  not from difficulty with the composition itself.

## 5. CLAMP wording defect (primary scoring kept)

- **The ambiguity:** the item asked for "M[SP+2] afterwards". The intended reading uses the
  initial SP; the clamped value is left at initial SP + 2, which is the new top of stack.
- **Condition A was protected:** its contract states the result as `s'.rd (sp + 2)` with sp the
  initial value, which removes the ambiguity. All 4 contract-condition replies were correct.
- **Condition B was not:** all 4 source-condition replies (2 per model) computed the value
  correctly. They then read SP as the *final* SP, and answered "undetermined" or "indeterminate"
  for the never-written cell at initial SP + 4. Both Claude replies state "M[SP] = -10" in their
  reasoning.
- **Primary scoring is unchanged:** these 4 answers are wrong under the frozen rule.
- **Sensitivity, for information only:** with CLAMP excluded, reasoning accuracy is 14/14 in
  every model and condition. Reasoning tokens per correct answer then become:

  | Model | A contracts | B source |
  |---|---:|---:|
  | Claude | 2,608 | 2,414 |
  | DeepSeek | 2,994 | 2,359 |

- **The defect also inflated B's cost:** DeepSeek spent about 23,000 reasoning tokens (92 s) on
  each CLAMP B reply. This accounts for most of DeepSeek's higher mean reasoning tokens and time
  under B for reasoning.

## 6. Exposure checks

- **Claude:** "Not recognised as a specific project; it's a generic Forth-style stack VM."
- **DeepSeek:** named "Dusk VM (Dusk OS)", a different project. The identification is unverified,
  and it does not mention Glon or S1.
- **Neither reply indicates prior exposure to this instruction set.**

## 7. Hypotheses and the predefined gate

**The research question:** does verified compositional vocabulary reduce reasoning complexity as
programs grow? The pilot's operational hypothesis was that contracts (A) would give higher
accuracy or fewer tokens per correct answer than source (B), especially at depth ≥ 8.

**Gate criteria (proposal rev. 3, §8), all required**

| Criterion | Result |
|---|---|
| ≥ 95% of replies parse | **Met:** 120/120 have an ANSWER line; 116/120 are well-formed |
| At depth ≥ 8, both repetitions: A–B difference ≥ 20 points in accuracy, or ≥ 2× in tokens per correct, on reasoning or generation | **Accuracy:** 0-point difference in every depth-≥8 cell (all correct). **Tokens per correct, B/A:** Claude reasoning 0.94 and 0.94, generation 0.83 and 0.79; DeepSeek reasoning 0.86 and 0.77, generation **0.20 and 0.34**. Only DeepSeek generation crosses 2×, and it favours **source** (contracts cost 3–5× more) |
| Same direction on both models | Both models favour source for tokens at depth ≥ 8 (weakly for Claude), but only DeepSeek crosses the threshold |

**Conclusion:**
- **The pilot does not support the hypothesis.** At this scale contracts brought no accuracy
  advantage, because both conditions reached the ceiling apart from the CLAMP defect.
- **Contracts used the same or more tokens.** Under DeepSeek code generation they cost several
  times more in reasoning tokens, time and money.
- **The gate for a larger experiment on the contract-benefit hypothesis is not met.** The one
  threshold crossing is in the opposite direction, on one model.
- **This is a negative result for the hypothesis as tested**, and it is reported as such.

**Limits on what the result shows, recorded rather than corrected**
1. **Ceiling effect:** the tasks were solvable from either material, so differences in accuracy
   could not appear.
2. **The source condition was already compositional:** word-level source shows each word as a few
   CALLs plus `+1`. This is a much smaller and easier material than an instruction-level
   expansion. The pilot compares contracts with compact compositional source, not contracts with
   expanded code.
3. **Lean contracts include proof-engineering detail:** absolute addresses, layout bounds and
   footprints are needed by the proof checker but are irrelevant to the model's task. They make
   the contracts longer, and may cause the extra DeepSeek reasoning (§4).
4. **Small n,** one model per provider, fixed sampling settings, and Claude run through Claude
   Code's scaffolding.

**What the result does not affect:** the Phase 3 finding about machine checking still stands.
Contract proofs cost the same at every depth, while expansion fails beyond small sizes. The pilot
tested something different: whether contract text helps a language model read or compose code.
At these sizes, it did not.

No larger experiment, further engineering or independent review is proposed or authorised by this
report.
