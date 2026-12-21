# GL-FV2 Phase 4: proposed protocol and cost estimate (not executed)

**Status:** proposal only, 2026-12-22. Nothing here has been run, and no API spend has occurred.
It needs Graham's authorisation, and the final protocol must be committed before any data is
collected.

## Question

Does giving an AI system **verified contracts** instead of **implementations** change its accuracy
and cost on programming tasks, as composition depth grows? This is H1/H2 for AI reasoning. Phase 3
measured only proof cost and context size in Lean.

## Materials (all exist)

- **Words.**
  - The Phase 3 family W(k,d), at d ∈ {1, 2, 4, 8} and k ∈ {1, 2}.
  - Four Phase 1–2 words with branches and loops: MAX, CLAMP, SUM and SUMSQS. These cover control flow the synthetic family lacks.
- **Checking.**
  - Answers about behaviour are checked against the executable model, `s1model`.
  - Composed contracts are checked by Lean.
  - Generated code is checked by running the model on fixed inputs, then by attempting a Lean proof.

## Design

| Factor | Levels |
|---|---|
| Condition (material slot only) | **A** callee contracts; **B** callee implementations plus the model's step semantics; **C** both |
| Task | Predict (final stack and return), Preconditions (when it faults), Compose (write the new word's contract), Locate fault (one mutated callee), Generate (write a new word meeting a specification) |
| Depth | 1, 2, 4, 8 (plus the four Phase 1–2 words) |
| Model | Claude Opus 5.5, Claude Sonnet 5.5 and Claude Haiku 5.5 (frontier and small). Claude Fable 5.2 is optional. DeepSeek if API access is confirmed. |
| Reasoning budget | fixed per run and recorded; one level in the main run. A second level is an optional factor, never mixed with condition. |
| Repetitions | 3 per item, model and condition, at fixed settings |

- **Items.** 5 tasks × (4 depths × 2 fan-outs, plus 4 words), with mutation variants for
  Locate fault. That is about 60 items, and about 540 calls per model.
- **Prompt control.**
  - Each condition's prompt comes from one template, and conditions differ only in the material slot.
  - Templates and items are committed and hashed before the first call.
- **Prior-exposure control.**
  - Words are renamed to fresh identifiers, and S1 opcodes are re-encoded per run.
  - The Glon repository is never supplied.
  - A pre-test asks each model what it knows of S1 and Glon. Any model that shows knowledge is reported separately.
- **Subjects.** Fresh API sessions only, with no tools or repository access. The agent that designed
  the materials is not a subject.
- **Measures.**
  - Accuracy per task, condition, depth and model, all machine-checked with no human judgement.
  - Input, output and thinking tokens from the API usage fields: measured, not estimated.
  - Generation success is recorded separately from proof success.
- **Analysis plan (pre-registered).**
  - Accuracy and tokens against depth, per condition.
  - The main contrast is A against B at d = 8.
  - Report every item, including failures and refusals.

## Cost estimate

**Prices.** USD per million tokens, from Anthropic's pricing page, read on 2026-12-22:

| Model | Input | Output |
|---|---:|---:|
| Opus 5.5 | $4 | $20 |
| Sonnet 5.5 | $2 | $10 |
| Haiku 5.5 (prompts up to 100k) | $0.10 | $0.50 |
| Fable 5.2 | $8 | $40 |

The Batch API halves these prices; thinking tokens are billed as output.

**Assumptions per call.**
- Input: about 3k tokens (A), 8k (B) or 10k (C), so a mean of about 7k. This includes the
  newer tokenizer's roughly 30% overhead on the Phase 3 character counts.
- Output, including thinking: about 5k.

| Model | Input (540 × 7k) | Output (540 × 5k) | Standard | Batch |
|---|---:|---:|---:|---:|
| Opus 5.5 | 3.8 M → $15 | 2.7 M → $54 | ~$69 | ~$35 |
| Sonnet 5.5 | 3.8 M → $8 | 2.7 M → $27 | ~$35 | ~$17 |
| Haiku 5.5 | 3.8 M → $0.4 | 2.7 M → $1.4 | ~$2 | ~$1 |
| **Main run (3 models)** | | | **~$105** | **~$53** |
| Fable 5.2 (optional) | | | +$138 | +$69 |
| Second reasoning-budget level (optional) | | | about ×2 on the affected models | |

**Recommended budget.** A cap of about **$150**, covering the pilot and the main run on three
Claude models at batch prices with headroom; about $300 including Fable and a second budget level.
- **Pilot first:** about 10% of items, about $10. This calibrates the token assumptions, which
  could be off by 2× either way.
- **DeepSeek:** not estimated. Its pricing and access must be confirmed.
- **Local compute** for checking (the model runner and Lean) is negligible: 1–5 s per check.

**Effort.** About 2 sessions to build the item generator, the prompt templates, the checkers and the
batch harness. Then 1 session to run and 1 to analyse.

## Decisions requested

1. Authorise the budget cap, with a pilot gate before the main run.
2. Confirm the model list, and whether DeepSeek is included.
3. Approve the pre-registration: templates and items committed and hashed before any call.
