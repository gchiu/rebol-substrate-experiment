# A call that lacks an argument raises an error

An experiment for review, on its own branch, separate from `experiment/evaluator-return-fix`. The Glon-to-masm compiler does not have it, and nothing is merged.

## What was wrong

A call takes its arguments from what follows it in its block. Nobody looked whether the block had ended, so the last call of a block took whatever lies behind
the block in memory. `[ h: func [ a b c ] [ c ] h 1 ]` answers `0`, without an error; what it answers depends on what else has been read. `docs/language/spec.md`
called this unresolved. `./run.sh GLON` runs eleven such calls:

| call | before | after |
|---|---|---|
| `h 1`, `h 1 2` (three parameters), `one`, `one one` | `0` | `SIN! call missing-argument none` |
| `+ 1`, `+ 1 one` | `1` | the same |
| `x:` | `0` | the same |
| `do` | a word nobody wrote | the same |
| `either 1 [ 5 ]` | `5` | the same |
| `k 3` where `k: func [n] [ + n ]`; `r 3` where `r: func [n] [ return ]` | `3`; `0` | the same |

## The change

One place, `emit_subexpr` in `r0_s1_runtime.c`, gets a second entry, `r_need_subexpr`: is `RV_CUR < RV_END`? If so it goes on as ever, if not it raises an ordinary
SIN!, which `judge` catches. Everything that wants an argument uses this entry: calls, `x:`, the evaluator's words, and `return`. A statement does not, because whoever runs a block looks for its end
before each one.

`either 1 [ 5 ]` answered `5` before because the missing second block was never used. It now raises. That is the one case here where a program that happened to be right stops.

Two endings in the same routine are shared, to make room. The evaluator is 13,249 cells, before 13,256; the default memory profile has only two to spare.
The frozen S1 is unchanged, and there is no new instruction or host call.

## Tests

| | before | after |
|---|---|---|
| `r0_s1_missing_argument_tests.c`, new, part of `make test` | nearly all fail | all pass |
| `./s1`, every other test | all pass | all pass |
| 23,710 random calls (the programs of the compiler's `fuzz.py`) | | 23,681 do the same; the other 29 all lack an argument, and raise now |

Of those 29, 28 gave an answer or another error before, and one stopped the machine.

The new tests first had three with a lone `func`. The reader refuses that before anything runs, so the tests were wrong, and are gone.
`./s1` was run whole with them in; after that only the new file was run again.

## What it costs

The check is made for every argument: `fib 24` takes 9.3% longer, the traffic model 6.2%.

## Not covered

- A block that is given to `do` or `either` where something else belongs is still not checked.
- With both this and the repair of `return`, the same routine changes twice. They have not been put together or tested together. Compiled files need the repair of
  `return`: on this branch alone each says `SIN! g2m evaluator-not-repaired return` and is not used.
