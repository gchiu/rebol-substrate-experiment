# Repair of `return`: it leaves its own function whatever its argument does

An experiment for review, on its own branch. The Glon-to-masm compiler does not have it, and nothing is merged.

## What was wrong

`return EXPR` could stop the machine, or return from another function and give a wrong answer without any error. `./run.sh GLON` runs nine
examples, each alone:

| call | should give | before | after |
|---|---|---|---|
| `direct 3`: `return identity n`, where `identity` uses `return` | 3 | stops the machine | 3 |
| `four 3`: `return wide n 1 2 3`, where `wide` has four parameters | 3 | stops the machine | 3 |
| `closure 3`: `return makes n`, where `makes` defines a function | 3 | stops the machine | 3 |
| `even 1`: `even` and `odd` each return the other | 0 | stops the machine | 0 |
| `h 1`: returned from the outer `h` | 1007 | **7** | 1007 |
| `+ h 1 h 1` | 2014 | **14** | 2014 |
| `by-name 3`, `three 3`, `even 2` | 3, 3, 1 | right | right |

`emit_return` in `r0_s1_runtime.c` put the site of the function to leave into the cell `RV_SITE`, worked out EXPR, then looked for the nearest call
with the site in `RV_SITE`. Three things in EXPR write to that cell: another `return`; the index a context gets with its fourth name, which
counts in it; and `func`.

## Why the repair is what `return` means

R0-S1-RESULTS.md, "Exact semantics of definitional RETURN", says which function `return` leaves: the one whose text it is in, and no other. So the
site is fixed by the block that has the `return`, before EXPR starts, and nothing EXPR does may change it. That block is `RV_BLK`:

- While EXPR is worked out, whatever runs another block (a call, `do`, `either`, `judge`) keeps `RV_BLK` in its frame and puts it back when it ends.
- What does not end normally (a `return` or SIN! that goes further out) never comes back to this `return` at all.
- The collector does not move the block, and nothing changes a block's site while its function runs.

So the site read from `RV_BLK` after EXPR is the one read before it. The repair reads it there. What `return` does with the site, the order in which
things happen, and what a `return` outside a function does (it stops before EXPR) are as before.

## The change

One place, `emit_return`:

1. The site is read from `RV_BLK` after EXPR, not before.
2. To make room for that, three pieces of the same routine say the same thing in fewer cells: the check for "outside a function" does without
   `RV_SITE`; both of its stops share one halt; a value is copied on the stack, not read back.

The second part is needed. The read alone takes 24 cells more, and the default memory profile has **two** cells to spare when the shop demo has
loaded `tuple-space.glon`: with four cells more it no longer loads, and 23 tests fail. As written, the evaluator is one cell smaller than before
(13,255 for 13,256).

A comment in `emit_build_hash` said that `RV_SITE` "is never live during binding". That was not so; now it is, and the comment says why.

## Tests

| | before | after |
|---|---|---|
| `r0_s1_return_tests.c`, new, 25 programs, part of `make test` | 19 fail | all pass |
| `./s1`, every other test | all pass (1080 checks) | all pass (the same 1080) |
| `gc-worklist-overflow-test`, `global-ctx-hash-constrained`, `test-vocab1`, `issue10-test` | | all pass |
| the nine examples on frozen S1, and translated to native code by `../s1-aot` | 6 wrong | all right |

27,463 random calls on both evaluators (the programs of the compiler's `fuzz.py`): 27,445 do the same. The other 18 all have a `return`, stopped the
machine before, and give an answer now. An earlier form of the repair was compared on another 45,770 calls, with 46 such changes and no other.

## What follows from it

- The evaluator's code is different, so native translations must be made again: `s1-aot` notices this by itself and falls back until then.
- Programs that relied on a wrong answer, such as 7 for `h 1`, change. No test of this repository did.
- The compiler copies the old behaviour, wrong answers included. With this evaluator its check for a `return` gone astray must go, and compiled
  `return` gets smaller. Until then the two **should not be used together**.
- S1 is as it was, no primitive is added, and no block, frame or context is laid out differently.
