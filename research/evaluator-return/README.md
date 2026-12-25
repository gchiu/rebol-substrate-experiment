# A suspected bug in the evaluator: `return` and RV_SITE

Found by comparing compiled with evaluated programs. **Nothing here changes the runtime.** The Glon-to-masm compiler copies the
behaviour, wrong answers included, or refuses the function (last section).

## What goes wrong

`return EXPR` can stop the machine, or return from the wrong function and give a wrong answer without any error. `./run.sh GLON`, on
frozen S1 and the unchanged runtime:

| call | should give | gives | |
|---|---|---|---|
| `direct 3` | 3 | stops the machine | `return identity n`, where `identity` uses `return` |
| `four 3` | 3 | stops the machine | `return wide n 1 2 3`: `wide` has four parameters and no `return` |
| `closure 3` | 3 | stops the machine | `return makes n`: `makes` only defines a function |
| `even 1` | 0 | stops the machine | `even` and `odd`, each returning the other |
| `h 1` | 1007 | **7** | returns from the outer `h`; its `+ 1000` is never done |
| `+ h 1 h 1` | 2014 | **14** | the same, twice |

`x: identity n  return x` gives the right answer: only the work done inside the `return` matters. A stop cannot be caught by `judge`.

## Why

`emit_return` in `r0_s1_runtime.c` puts the number of the function to leave into the cell `RV_SITE`, works out EXPR, and then looks for
the nearest call with the number in `RV_SITE`. Nothing keeps the cell while EXPR is worked out, and three things write to it:

1. another `return`: its own function's number;
2. `emit_build_hash`, when a call's context gets its fourth name: it counts in `RV_SITE`, which is left at 4;
3. `func`: the number of the new function's body.

The comment in `emit_build_hash` says that RV_SITE "is written only by r_return and is never live during binding". Neither holds. If the
number left there belongs to a call that is still waiting, `return` goes there; if not, the machine stops. A function that returns a call of
itself is safe: the number is the same, and its nearest call is the right one.

## A possible repair, not made

The number comes from the running block, `RV_BLK`, which is the same after EXPR as before. Reading it again after EXPR, one line more in
`emit_return`, gives the right answer for all nine examples. That was tried on a copy that has been thrown away; no other test was run
on it. It changes the evaluator's code image, so AOT translations would have to be made again, and results such as `h 1` would change.

## What the compiler does

- A compiled `return` checks RV_SITE after its value is worked out. If it was overwritten, support.glon's `g2m/astray` has the evaluator
  itself do a `return` with that number, so it stops at the same instruction, or leaves the same call.
- If the function to be left could be a compiled one further out, the function is refused by name (`refused/returns.glon`) and stays with the
  evaluator. So `h 1` is 7 with the compiler loaded, too.

If the runtime is repaired, both can go, and compiled `return` gets smaller.
