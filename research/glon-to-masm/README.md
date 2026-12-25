# Reconnaissance: a general Glon-to-MASM compiler

25 December 2026. Local branch `research/glon-to-masm`. Nothing in S1, the runtime, the evaluator or the AOT backend was changed.
The programs here are sketches for measuring, not a compiler to use.

## Recommendation

Build a small general compiler in stages, with the evaluator kept as the fallback and as the reference.

- **It is worth trying.** Compiled integer code ran 40 to 62 times faster than evaluated code, on frozen S1 and as native code alike.
- **It is not a way to compile everything.** 60% of the Glon functions in the repository, by words, use only what a first compiler could
  take. Large programs do not fit in S1's code space.
- **Expect less on real programs.** The Glon translator would gain at most about 5 times, because 17% of its work is masm already.
- **The first stage should be a decision point.** It should compile whole functions exactly, errors included, and show a real gain
  on a program nobody tuned for it.

## What there is to gain

Seconds, start-up taken off (`measure.py`, `results.txt`; Linux cloud machine).

| Program | Evaluated, frozen S1 | Compiled, frozen S1 | Evaluated, native | Compiled, native | Cells of code |
|---|---|---|---|---|---|
| `fib 25` | 1.821 | 0.040 | 0.111 | 0.0023 | 310 |
| sum of 12,000 gcds | 1.642 | 0.039 | 0.085 | 0.0021 | 736 |
| longest Collatz run below 4,000 | 4.331 | 0.070 | 0.245 | 0.0046 | 678 |

- "Compiled" keeps the type and overflow checks. Without them it is up to 1.5 times faster still, which is not worth losing them.
- These are small integer programs, the best case. Text and block work spends more time in masm and the allocator already and will gain less.
- The evaluator spends its time finding names, dispatching, and calling closures (earlier measurement: 29%, 27% and 21% for `fib`).
  A compiler removes most of those three for every program, which is why this beats tuning programs one at a time.

**The Glon translator on itself:** 6,271 million S1 instructions, 83.1% in the evaluator and 16.9% in masm. If all of the evaluator's
part became 45 times faster, the whole would be 5.3 times faster: about 0.2 s, where Python takes 0.065 s. That is a ceiling, not a forecast.

## What existing Glon asks for

`survey.py` read 2,065 functions (66,401 words) in 122 files and put each in the first class that has all it uses.

| Class | Needs | Functions | Words |
|---|---|---|---|
| A | numbers, text, variables, `either`, loops, calls by name | 1,561 | 60% |
| B | also blocks as data, `reduce`, `do` and `judge` of a literal block | 262 | 21% |
| C | also makes closures | 65 | 4% |
| D | also `do`, `invoke` or a body worked out when it runs | 177 | 14% |

By area, class A is 98% of the games, 83% of the Glon translator, 54% of the libraries, 50% of the View code, and 40% of LaTeX and DEFLATE.

This is a reading of the text. It does not see which functions take the time, nor a variable that holds a closure. At least 61 functions are
given a closure by some call.

## What compiled code must keep

| Rule of Glon | What the compiler does |
|---|---|
| A word is looked up when it runs, so a function can be redefined | Check, at each call, that the global still holds the function compiled against; if not, call the evaluator |
| 60-bit integers, checked types and overflow | A fast path with checks; anything else runs the original expression in the evaluator |
| An error is a particular `SIN!` | The same: the evaluator raises it. The sketch does not do this and stops the machine |
| Left to right, arguments first | Same order |
| The collector must see every live value | Tagged values on the data stack only, never raw numbers kept across an allocation |
| Closures keep their variables | Functions that make closures stay with the evaluator at first |
| Printing or examining a function shows its source | Keep the original beside the compiled one |

Handing the *rest of a half-done expression* to the evaluator is only safe if nothing in it has already had an effect. So a check must come
before the effect, or only the failing operation is handed over.

## Obstacles, and what was found about each

**1. Code space is the main one.** The largest profile has 20,224 usable addresses. The sketch makes 12 to 18 cells for each word. The Glon
translator's 2,333 words would need about 27,000 to 43,000 cells, and 1,791 are free beside it. A call alone costs 21 cells, because S1 has no call
instruction and the return address goes by hand.

*A way out works.* S1 runs a cell wherever it is, and the collector never moves data. `heap-code.glon` moved the compiled `fib` into an ordinary
array on the heap. It gave the right answers before and after 3,000 allocations that filled the heap several times, at the same speed on frozen S1. No
part of S1 or the runtime was changed. The cost: the AOT backend runs such code correctly but only at interpreter speed, until it is
extended to translate code outside the code space.

**2. The assembler's limits.** One masm block takes 511 tokens, 64 labels and 128 references. The compiled Collatz program already had about 507 tokens.
A compiler that writes S1 cells itself has none of these limits.

**3. Reaching globals, other functions and errors.** masm has no words for these. `link.glon` shows that they can be filled in after loading,
with the assembler as it is: a compiled word read and changed a Glon global, called another masm word and raised the right `SIN!`.

**4. The return stack.** 4,096 cells. An evaluated call uses about 97, a compiled one far fewer. So deep recursion that fails today would succeed
when compiled. That is a visible difference and needs a decision about whether it counts as one.

## Designs considered

| Design | For | Against |
|---|---|---|
| **1. Glon to masm text**, into the code space | Works today with the assembler, AOT and Lean as they are | Small programs only; assembler limits |
| **2. Glon to S1 cells on the heap** | No size limits; runs on frozen S1 | AOT must be extended, and its proofs with it |
| **3. Glon to resolved data**, walked by a small masm loop | Compact | Not a masm compiler; slower than 1 and 2; not measured |
| **4. Compile the whole program**, no evaluator | Smallest result | Breaks `do`, redefinition and exact errors |

Use 1 first, with a front end that does not depend on it, and add 2 when programs outgrow the code space. An earlier project note argued
against masm as the target for generated code. Its reasons, the assembler's limits, are real, and design 2 is the answer to them.

## Verification

- **Lean covers the step from S1 code to C.** Compiled Glon is S1 code like any other, so `prove-blocks.sh` checks its translation
  unchanged. That says nothing of whether the S1 code means what the Glon meant.
- **For that step, compare with the evaluator**: results, output, errors, and the state of globals, on random programs of the
  supported subset, on frozen S1. Add planted mistakes, as for the Glon translator.
- **A Lean proof of the compiler is a later matter.** It needs a formal meaning of a Glon subset, which does not exist. Class A
  without text would be the place to start.

## Plan

| Stage | Work | Go on only if |
|---|---|---|
| 1 | Class A numbers and calls, to masm. Exact errors, redefinition checks, evaluator fallback. Written in Python, for speed of change | No difference from the evaluator on random programs, and 10 times faster on integer code with every check in |
| 2 | Text, calls to library and masm words, literal blocks. Choose functions by a profile | At least 2 times faster on two real programs, unchanged |
| 3 | S1 cells on the heap; AOT and its Lean check extended to them | Same results on all three backends |
| 4 | The compiler rewritten in Glon, compared with the Python one, as was done for the translator | Same output from both |

The thresholds are proposals. Stage 1 changes neither S1, the runtime nor the AOT backend; stage 3 changes the AOT backend and would need its own approval.

## Not established

- The gain on text, blocks and allocation. Only integer programs were compiled.
- The cost of exact errors and redefinition checks. The sketch has neither, so stage 1 will be somewhat slower and larger than the table.
- Anything on Windows for the sketch.

## Files

| File | |
|---|---|
| `g2m.py` | the sketch: one file of integer functions to one masm word |
| `fib.glon`, `gcd.glon`, `collatz.glon` | what it was measured on |
| `measure.py`, `results.txt` | times, sizes, and where the translator's instructions go |
| `survey.py`, `survey.txt` | what the repository's Glon uses |
| `link.glon` | reaching globals, masm words and errors from masm |
| `heap-code.glon` | running code from the heap |
