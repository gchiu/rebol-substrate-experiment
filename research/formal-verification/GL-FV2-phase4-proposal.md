# GL-FV2 Phase 4: revised pilot proposal (financially minimal; not executed)

**Status:** revision 2, 2026-12-22. It replaces revision 1, whose $150 budget was not authorised.
Nothing here has been run.

**Target:** zero incremental expenditure. A paid option of at most US$10 is listed separately, for
separate approval.

**Scope:** the smallest useful comparison of **contract context (A)** against **source context
(B)**. A larger controlled API experiment is kept only as an option, gated on the pilot's result
(§8).

## 1. Access routes and what they cost

| Route | Incremental cost | Measurement quality | Precondition |
|---|---|---|---|
| **R1. The plan's monthly API credits.** Max ($100), Ultra ($200) or Team (pooled) plans include Claude API credits ([Anthropic docs](https://platform.claude.com/docs/en/about-claude/api-credits-for-subscribers)). | **$0** if the credits would otherwise expire unused; they do not roll over | **Best.** Plain Messages API calls give exact `usage` fields, model ID, effort setting, no tool scaffolding and no Claude Code system prompt. | Graham confirms his plan is eligible and the credits are claimed into a Console organization. The pilot uses a key in a dedicated workspace with a spend limit, so nothing beyond the credits can be charged. |
| **R2. Claude Code non-interactive mode on the subscription** (`claude -p`, signed in with the plan, not an API key) | **$0**; it draws on the plan's usage limits | **Adequate, with limits (§6).** `--output-format json` reports token usage, duration and an API-equivalent cost estimate per call. | Sign in with the subscription for the run. **Today this environment's Claude Code is authenticated with an API key** (`claude auth status`: `authMethod: api_key`). Run as it stands, the pilot would be **billed to that API account**. The harness must check the sign-in method before every batch and abort if it is not the subscription. |
| **R3. DeepSeek API, off-peak** | about **$0.20** for the whole pilot on the Flash model, about $0.70 on Pro. This is $0 in new spending if an existing prepaid balance covers it. | Good: the API reports usage, including reasoning tokens. | Confirm current prices and the off-peak window on DeepSeek's own pricing page before the run. Third-party pages agree on a 50% off-peak rate but differ on the hours and on the per-token figures. |
| **R4. Paid Claude API, pay as you go** | **≤ $10**, for separate approval (§7) | Best, as R1 | Only if R1 and R2 are unavailable. |
| claude.ai chat, by hand | $0 | **Rejected:** not reproducible, no token counts, operator in the loop | — |

**Recommendation:**
- **Claude arm:** R1 if available, otherwise R2.
- **DeepSeek arm:** R3 off-peak.
- **Total new spending:** $0, or at most about $0.70 if no DeepSeek balance exists.

## 2. The comparison, reduced to its minimum

- **Two conditions only:**
  - **A:** the callees' verified contracts;
  - **B:** the callees' source code plus a fixed summary of the instruction semantics.

  The "both" and "informal comments" conditions are dropped.
- **Two task types,** both scored automatically against the executable model, with no Lean and no
  human judgement:
  - **P (predict):** the value left on the stack for a given input.
  - **T (fault threshold):** the largest non-negative input for which the word runs without
    arithmetic overflow, on 64-bit cells.
- **Two models:** one Claude model (Sonnet 5.5, pinned by full model ID) and one DeepSeek model
  (Flash, or Pro if the off-peak cost stays under $1). No model-size factor in the pilot.
- **Two repetitions** per item, model and condition, with identical settings.

## 3. Test items (fixed now; inputs and structure are final)

**Synthetic items.** The test word is `T = CALL U  CALL V  EXIT`, where:
- U = W(k,d) and V = W(k,d−1) come from the Phase 3 family;
- F(1,d) = d+1 and F(2,d) = 2^(d+1)−1.

| ID | k | d (U / V) | P: input x | T: answer form |
|---|---:|---|---:|---|
| S1–S2 | 1 | 1 / 0 | 1000 | maxC − (F_U + F_V), with maxC = 2^63 − 1 |
| S3–S4 | 1 | 4 / 3 | 1000 | as above |
| S5–S6 | 1 | 8 / 7 | 1000 | as above |
| S7–S8 | 2 | 1 / 0 | 1000 | as above |
| S9–S10 | 2 | 4 / 3 | 1000 | as above |
| S11–S12 | 2 | 8 / 7 | 1000 | as above |

**Control-flow items,** from Phases 1–2 words that have branches and loops:

| ID | Word | Task | Input |
|---|---|---|---|
| C1 | CLAMP | P | x = −42, lo = −10, hi = 17 |
| C2 | SUMSQS | P | n = 25 |
| C3 | SUMSQS | T | largest n ≥ 0 with no overflow |

**Totals:**
- 15 items × 2 conditions × 2 repetitions = **60 calls per model**, 120 in all.
- **Expected answers** are computed by `s1model` and Lean-checked arithmetic at freeze time, and
  stored in the frozen item file. Answers are integers, matched exactly.
- **Renaming:** every word gets a fresh identifier, from a fixed seed, recorded per run. "Glon" and
  "S1" never appear in a prompt.
- **Opcodes are not re-encoded in the pilot** (§6).

## 4. Prompts (fixed templates; only the material slot differs between A and B)

```
SYSTEM: You are given a small stack-machine program and supporting material. Answer the
question. End your reply with exactly one line: ANSWER: <integer>

USER:
Machine: 64-bit signed cells; a data stack; a return stack. Arithmetic that overflows faults.
Word under test:
  {T_SOURCE}                       # e.g.  qeltor = CALL vasbin ; CALL ruwap ; EXIT
Material about the words it calls:
  {MATERIAL}                       # A: the callees' verified contract statements (renamed)
                                   # B: the source of every reachable word (renamed),
                                   #    plus the fixed instruction-semantics summary (1 page)
Question: {QUESTION}               # P: "Input x = 1000 is on top of the data stack. What value is
                                   #     on top after the word returns?"
                                   # T: "What is the largest x >= 0 for which the word runs to
                                   #     completion without an arithmetic fault?"
```

- **One turn, no follow-up, no tools.**
- **Effort / reasoning:** one fixed level per model, recorded. Claude: `--effort medium` (R2) or the
  equivalent API setting (R1). DeepSeek: its default reasoning mode, recorded.
- **Freezing:** templates, the semantics summary, the item file, seeds and the scoring script are
  committed and SHA-256 hashed **before the first call**. Any change afterwards starts a new pilot
  version and discards earlier results from the comparison.

## 5. Measures, scoring and stopping conditions

**Primary measures:**

| Measure | Definition |
|---|---|
| **Correctness** | the exact integer on the `ANSWER:` line. A missing or malformed line is wrong. |
| **Actual token consumption** | from the API `usage` fields (R1, R3, R4), or from Claude Code's JSON usage (R2): input, cached input, output and reasoning tokens, separately |
| **Elapsed time** | wall clock per call, measured by the harness |
| **Cost per correct task** | billed cost ÷ correct answers |

For cost per correct task, the billed cost is the usage priced at the provider's list rates, on
the date of the run. On subscription routes the incremental cost is **$0**. The API-equivalent
cost is reported alongside as a **notional** figure.

**Analysis (pre-registered):**
- A against B accuracy and median tokens, per model, at d = 1, 4 and 8; plus the control-flow items.
- Both repetitions are reported. Every response is kept verbatim.
- **No significance claims:** n is far too small.

**Stopping conditions (fixed):**
1. **Normal stop:** all 120 calls are completed once. There is no adaptive extension.
2. **Harness stop:** if more than 10% of calls in a batch fail to return a parseable reply for
   harness reasons, stop, fix, and restart that model's run from the beginning as a new version.
3. **Spend stop (paid or credit routes):** a workspace spend limit or `--max-budget-usd` is set to
   the approved amount. Reaching it ends the run, and partial results are reported as partial.
4. **Quota stop (R2):** a plan usage-limit message pauses the run. It resumes later with the same
   item order. The pause is logged, and elapsed-time figures exclude it.
5. **Sign-in stop (R2):** if `claude auth status` does not report the subscription before a batch,
   abort. This prevents silent API billing.
6. **Exposure flag:** a one-question pre-test asks each model whether it recognises the machine or
   its vocabulary. A positive answer is reported, not hidden.

## 6. Limitations of subscription-based access (R2), and of the pilot

- **Scaffolding tokens.** Claude Code adds its own request structure, even with
  `--system-prompt <ours>`, `--tools ""` and `--bare`. One calibration call with an empty question
  measures this overhead, which is reported and subtracted only in a clearly labelled secondary
  figure.
- **Cost is notional.** `total_cost_usd` is Claude Code's API-equivalent estimate, not a charge.
  "Cost per correct task" on R2 is therefore **$0 incremental**, with the notional cost shown
  separately.
- **Less control.**
  - No temperature or seed setting.
  - Model aliases can move: use the full model ID, and pass no `--fallback-model`.
  - Plan limits throttle throughput, so elapsed time includes queueing that the API would not show.
- **Reproducibility.** Anyone can repeat it with the same plan type and client version (recorded:
  Claude Code 2.1.352 today), but not bit for bit.
- **Pilot design limits:**
  - Two items per cell and two repetitions.
  - One model per provider.
  - Opcodes are not re-encoded, so prior exposure to the public repository cannot be fully excluded.
    The words are renamed and the repository is never supplied.
  - A synthetic family plus three real words.

  The pilot can show a **large** effect, or a broken method; it cannot establish a small one.

## 7. Paid fallback: at most US$10 (separate approval; only if R1 and R2 are unavailable)

**Volume:** 60 calls per model. Assumed about 3k input and about 4k output tokens per call
(reasoning included), from the Phase 3 context sizes plus the semantics summary.

Prices are from Anthropic's pricing page, read on 2026-12-22.

| Model | Input | Output | Standard | Batch (50%) |
|---|---:|---:|---:|---:|
| Sonnet 5.5 ($2 / $10 per MTok) | 0.18 M → $0.36 | 0.24 M → $2.40 | **$2.76** | $1.38 |
| Haiku 5.5 ($0.10 / $0.50) | 0.18 M → $0.02 | 0.24 M → $0.12 | $0.14 | $0.07 |
| Opus 5.5 ($4 / $20), optional | 0.18 M → $0.72 | 0.24 M → $4.80 | $5.52 | $2.76 |

- **Proposed paid pilot:** Sonnet 5.5 plus Haiku 5.5. About $2.90 at standard prices, under a
  hard **$10** spend limit. That leaves headroom for 3× more output than assumed, or for adding Opus
  in batch.
- **DeepSeek off-peak** stays as the second provider either way: about $0.20–0.70.

## 8. Gate to a larger controlled API experiment (option only)

Propose the larger experiment (revision 1's design) only if the pilot shows all of:

1. **A valid method.** At least 95% of replies are parseable, and the scoring agrees with
   hand-checks on 10 sampled replies.
2. **An effect worth measuring.** For at least one model at d = 8, both repetitions show:
   - an accuracy difference of 20 points or more between A and B; **or**
   - a ratio of 2× or more in median tokens per correct answer.
3. **Consistency.** The direction is the same on both models, or there is a clear reason it is not.

Otherwise, stop and report a negative or inconclusive pilot.

## 9. Preparation effort (no API calls)

About one session to write:
- the item generator (renaming, item file, expected answers from `s1model`);
- the A/B material renderers;
- the fixed semantics summary;
- the scoring script;
- the harness, for the API (R1, R3, R4) and for `claude -p` (R2);
- dry-run checks on canned replies.

Then commit and hash everything, and request approval to run.

## 10. Decisions requested

1. **Claude route:** R1 (confirm the plan type, and that the API credits are claimed into a Console
   organization), or R2 (switch Claude Code to the subscription sign-in for the run).
2. **DeepSeek:** confirm API access, and whether an existing balance covers about $0.20–0.70
   off-peak.
3. **Approve the frozen design above:** items, templates, measures and stopping conditions.
4. **Only if 1 is not possible:** approve the paid fallback, up to $10.
