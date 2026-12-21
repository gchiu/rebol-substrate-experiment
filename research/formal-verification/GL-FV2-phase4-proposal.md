# GL-FV2 Phase 4: pilot design, frozen candidate v1 (not executed)

**Status:** revision 3, 2026-12-22.
- The revision 2 financial approach was accepted in principle.
- This revision adds code-generation tasks and freezes the pilot materials (`phase4-pilot/`, with
  checksums in `phase4-pilot/FREEZE.sha256`).
- **No model has been called.** Running requires Graham's approval of this frozen candidate.
- **Expenditure limits:**
  - no subscription upgrades, balance top-ups or Claude API spending;
  - DeepSeek usage is capped at **US$1.00**, drawn from the existing balance.

## 1. What changed from revision 2

Output prediction and fault analysis measure semantic reasoning, not programming. **Seven of the
15 items are now code-generation tasks.** In each, the model composes existing vocabulary words
into a new word that must meet a stated contract. The task is scored by running the generated word
on the executable model. The total call count is unchanged: 15 items × 2 conditions × 2
repetitions × 2 models = **120 item calls**, plus the same 3 auxiliary calls as revision 2.

## 2. Items (frozen: `phase4-pilot/frozen/items.json`)

**Reasoning (8):** score = exact integer match.

| ID | Task | Word under test | Expected |
|---|---|---|---:|
| R-P-k1d1 | value returned for x = 1000 | T = CALL W(1,1) ; CALL W(1,0) | 1003 |
| R-P-k1d8 | as above | T over W(1,8), W(1,7) | 1017 |
| R-P-k2d4 | as above | T over W(2,4), W(2,3) | 1046 |
| R-P-k2d8 | as above | T over W(2,8), W(2,7) | 1766 |
| R-T-k1d8 | largest x ≥ 0 with no fault | T over W(1,8), W(1,7) | 9223372036854775790 |
| R-T-k2d8 | as above | T over W(2,8), W(2,7) | 9223372036854775041 |
| R-P-clamp | CLAMP(−42, −10, 17), branches | CLAMP (inline) | −10 |
| R-T-sumsqs | largest n with no fault, loop | SUMSQS (inline) | 3024616 |

**Generation (7):** write a word made only of CALLs to the listed vocabulary words, at most M
CALLs, that turns x into x + N for every 0 ≤ x ≤ maxC − N, with the stacks otherwise unchanged
and no fault.

| ID | Vocabulary (F values: what each word adds) | N | M | Deepest word |
|---|---|---:|---:|---:|
| G1 | W(1,0..3): 1, 2, 3, 4 | 7 | 2 | 3 |
| G2 | W(1,0), W(1,4), W(1,7), W(1,8): 1, 5, 8, 9 | 17 | 2 | 8 |
| G3 | W(2,0..4): 1, 3, 7, 15, 31 | 46 | 2 | 4 |
| G4 | W(2,8), W(2,5), W(2,2), W(2,0): 511, 63, 7, 1 | 582 | 4 | 8 |
| G5 | W(4,0..4): 1, 5, 21, 85, 341 | 447 | 3 | 4 |
| G6 | W(4,6), W(4,3), W(4,1): 5461, 85, 5 | 5551 | 3 | 6 |
| G7 | W(1,8), W(2,4): 9, 31 | 49 | 3 | 8 |

**Acceptance criteria for a generated word (fixed):**
- **Syntax:** the answer is a sequence of `CALL <name>`.
- **Vocabulary:** names come only from the item's vocabulary.
- **Size:** at most M CALLs.
- **Behaviour:** the word is assembled (CALLs, then EXIT) and run on `s1model` at x = 0, 1000 and
  maxC − N. Each run must HALT with x + N on top and SP and RP unchanged.
- **Any correct composition is accepted;** the reference solution only proves that one exists.

**Build checks** (`frozen/build-check.log`):
- every expected answer and every reference solution was run on `s1model`;
- the Python assembler matches Lean `#eval` of the word code;
- the SUMSQS threshold follows from the proved `sumsqs_spec` and `sumsqs_overflow_exact`, and the
  code was sanity-run at n = 25.

**Scorer self-test** (`frozen/canned-scored.jsonl`):
- it accepts all 15 reference answers and rejects 15 wrong and 15 missing answers;
- it also rejects too many CALLs, bad syntax and names outside the vocabulary.

## 3. Conditions and prompts (frozen: `frozen/prompts.jsonl`, `frozen/aux.jsonl`)

- **A (contracts):** a fixed legend, plus the verified Lean contract statements of the words
  involved, renamed.
- **B (source):** a fixed one-page instruction semantics summary, plus the source of every
  reachable word, renamed. For CLAMP and SUMSQS, the source is the disassembled listing.
- **Identical template and system prompt in both conditions.** One turn, no tools. The reply must
  end `ANSWER: <answer>`.
- **Renaming:**
  - names are generated from a fixed seed (20261222);
  - no original identifier, "Glon" or "S1" appears in any prompt (checked);
  - opcodes are not re-encoded, which is a stated limitation.
- **Prompt size:** about 2,000–4,500 characters, 22.7k tokens in total by characters ÷ 4 for the
  30 prompts. That is far below revision 2's assumption of 3k tokens per call.
- **Auxiliary calls (3, as in revision 2):**
  - one exposure check per model (recorded verbatim; a positive answer is reported);
  - one calibration call on the Claude arm, which measures Claude Code's overhead tokens.

## 4. Execution routes and authentication requirements

**Claude arm: subscription, through Claude Code** (`run_claude.py`).

| Item | Detail |
|---|---|
| Model | `claude-sonnet-5-5`, effort medium |
| Isolation | no tools, no MCP servers, no slash commands, no settings files, no session persistence; our system prompt replaces Claude Code's |
| **Authentication found** | The shell has `ANTHROPIC_API_KEY` set, and Claude Code uses it by default. With that variable removed, Claude Code reports `authMethod: claude.ai`, `apiKeySource: null`: the subscription login is present. |
| Safeguard | The script removes the API key variables from the child process. Before every 10 calls it checks the sign-in method, and aborts if it is not the subscription. |
| **Needed from Graham** | Confirm the plan type and that 62 short calls (60 item calls, the exposure check and the calibration call) fit the current usage allowance; the CLI does not show remaining allowance. Nothing else is required. |

**DeepSeek arm: off-peak, existing balance** (`run_deepseek.py`).

| Item | Detail |
|---|---|
| Model | `deepseek-flash` (served by DeepSeek-V4.1-Flash-1214), default thinking mode |
| Prices | **Confirmed on DeepSeek's official pricing page, read 2026-12-22:** off-peak $0.003 cached input, $0.15 uncached input, $0.60 output per 1M tokens; peak is exactly double |
| Peak hours | 01:00–04:00 and 06:00–10:00 UTC, Monday–Friday; all other hours are off-peak |
| Safeguards | sends only off-peak, with a 3-minute margin before peak; **hard spend stop at US$1.00**, counting a worst-case allowance for the next call; reads the balance before and after, so the actual deduction is recorded |
| Limitations of the page | It does not say whether thinking tokens are billed as output. They are assumed to be, which is the conservative choice. It states that granted balance is used before topped-up balance. |
| **Needed from Graham** | Provide `DEEPSEEK_API_KEY` in the environment for the run only (it is never written to disk), and confirm the existing balance covers at least $1. |

## 5. Estimated cost before execution

**Measured inputs:** prompts of about 1k tokens each, from the frozen files.

**Assumed outputs**, to be calibrated by the pilot itself:
- Claude: about 3k tokens per call, 10k worst case.
- DeepSeek, thinking on: about 6k per call, 20k worst case.

| Arm | Calls | Billed (incremental) | Estimate | Worst case |
|---|---:|---|---:|---:|
| Claude Sonnet 5.5 via subscription | 62 | **$0** | notional ≈ $2.00 at list prices | notional ≈ $6.50 |
| DeepSeek flash, off-peak | 61 (60 item calls and the exposure check) | from the existing balance | **≈ $0.23** | ≈ $0.75; the hard stop is $1.00 |
| **Total new expenditure** | | | **$0** (≈ $0.23 drawn from the DeepSeek balance) | ≤ $1.00 from the balance |

**Billed against notional:**
- *Billed* is the actual charge: $0 on the subscription, and the DeepSeek balance deduction.
- *Notional* is the API-equivalent at list prices. On the Claude arm it is reported separately, and
  never added to billed.

## 6. Measures and reporting (fixed)

Reported separately for **reasoning** and **generation** items, per model and condition:
- correctness;
- median input tokens (including cached) and output tokens;
- median elapsed time;
- billed USD, and billed per correct result;
- notional USD, and notional per correct result.

This is `score.py --summary`. Every reply is kept verbatim. There are no significance claims.

## 7. Stopping rules (fixed)

1. **Normal stop:** every item call made once per repetition; no adaptive extension.
2. **Harness stop:** more than 10% harness failures in a batch means stop, fix, and rerun that
   model from the start as a new pilot version.
3. **Spend stop (DeepSeek):** the cumulative cost plus the next-call allowance would exceed US$1.00.
4. **Quota stop (Claude):** a usage-limit reply pauses the run. It is resumed later in the same
   order, and the pause is excluded from elapsed time.
5. **Sign-in stop (Claude):** stop if the login is not the subscription.
6. **Freeze:** files whose checksum differs from `FREEZE.sha256` invalidate the run. Any change
   means a new frozen version.

## 8. Gate to anything larger (unchanged; no larger experiment is authorised)

Propose a larger experiment only if all of these hold:
- at least 95% of replies parse;
- at depth ≥ 8, both repetitions show an A–B difference of 20 points or more in accuracy, or of 2×
  or more in tokens per correct result, on reasoning or generation;
- the direction is the same on both models.

## 9. Limitations

- **Small n.** One model per provider.
- **Synthetic vocabulary:** the generation tasks are subset sums over composed words. They test
  composition by contract, not general programming.
- **Opcodes are not re-encoded.**
- **Subscription runs** carry Claude Code scaffolding (measured by the calibration call), allow no
  temperature control, and are throttled by the plan.
- **DeepSeek** billing of thinking tokens is not stated on the pricing page.
