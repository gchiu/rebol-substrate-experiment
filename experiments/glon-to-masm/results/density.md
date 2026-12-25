# Where the code space went, and each saving

The code is that of Python's `reference.py`, which writes the same files as the Glon compiler. CODE_CAP was not raised:
it is the 20,480 cells of stage 1, of which code may use the first 20,224.

## Before (stage 1, `space.py`)

Left: the five measured programs, 10 functions of 599 cells on average. Right: the 211 functions of the repository's own files that compiled then, 404 on average.

| | five programs | the repository |
|---|---|---|
| the words the evaluator calls, one wrapper for each function | 31.9% | 45.5% |
| reading and writing variables, on a stack | 19.9% | 9.7% |
| operands to and from SCRATCH | 10.8% | 7.9% |
| did it overflow? | 6.3% | 4.6% |
| calls into support.glon | 5.6% | 2.0% |
| tags, off and on | 4.6% | 3.1% |
| jumps | 3.4% | 2.5% |
| making and leaving frames | 3.3% | 4.0% |
| the operation itself | 3.3% | 3.3% |
| everything else | 10.9% | 17.4% |

`space.py` knows the code of stage 1 only.

## Each step

1. One shared routine, `g2m/enter`, through which the evaluator enters every compiled function. A function's own wrapper is 7 cells.
2. Variables have cells of the function's own, not places on a stack. A call is 7 cells, not 21, and there is no frame. A function that may
   be called again before it is finished keeps, on the data stack, only the variables that are wanted afterwards.
3. The operands of an expression stay on the stack. Arithmetic with its checks is a shared routine; a number written in the source is
   checked in place.
4. Instructions that together do nothing are left out: `INT k DROP`, a value put away and fetched again, a jump to the next place.
5. `support.glon` and `link.glon` themselves, which every program needs once.

| cells | fib | gcd | collatz | primes | mandelbrot | together | support and link |
|---|---|---|---|---|---|---|---|
| stage 1 | 412 | 1,275 | 1,057 | 1,131 | 2,115 | **5,990** | 2,301 |
| step 1 | 241 | 726 | 715 | 789 | 1,701 | **4,172** | 2,622 |
| step 2 | 190 | 467 | 470 | 534 | 1,326 | **2,987** | 2,575 |
| step 3 | 125 | 240 | 284 | 255 | 486 | **1,390** | 2,712 |
| step 4 | 123 | 227 | 266 | 233 | 451 | **1,300** | 2,712 |
| step 5 | 123 | 227 | 266 | 233 | 451 | **1,300** | 2,006 |

Milliseconds for the call that measure.py makes, compiled, on frozen S1 / on the native back end. They were taken at the time of
each step, on a shared machine: differences under some 15% mean nothing.

| | fib | gcd | collatz | primes | mandelbrot |
|---|---|---|---|---|---|
| step 1 | 24.73 / 1.408 | 5.31 / 0.397 | 3.27 / 0.226 | 3.38 / 0.199 | 6.23 / 0.409 |
| step 2 | 17.25 / 1.334 | 3.38 / 0.355 | 2.57 / 0.174 | 2.49 / 0.193 | 5.53 / 0.322 |
| step 3 | 16.52 / 1.383 | 3.58 / 0.381 | 2.39 / 0.196 | 2.51 / 0.192 | 5.81 / 0.437 |
| step 4 | 16.64 / 1.421 | 3.50 / 0.378 | 2.44 / 0.184 | 2.34 / 0.260 | 5.82 / 0.419 |
| step 5 | 16.18 / 1.405 | 3.76 / 0.448 | 2.33 / 0.169 | 2.28 / 0.262 | 5.46 / 0.426 |

| | milliseconds to load, least and most of the five | memory, MB | recursion of `deep` |
|---|---|---|---|
| step 1 | 5.0 to 7.4 | 2.07 to 2.09 | 917 |
| step 2 | 5.5 to 8.7 | 2.07 to 2.08 | 1420 |
| step 3 | 6.2 to 9.5 | 2.07 to 2.10 | 1380 |
| step 4 | 5.9 to 9.0 | 2.07 to 2.10 | 1381 |
| step 5 | 6.9 to 11.8 | 2.07 to 2.11 | 1734 |

## Stage 1 and the end of stage 2, measured one after the other (`density.py`, 5 rounds)

| | cells | frozen S1, ms | native, ms | to load, ms | memory, MB |
|---|---|---|---|---|---|
| fib | 412, now 123 | 25.11, now 16.39 | 1.452, now 1.325 | 4.5, now 6.7 | 2.07, now 2.07 |
| gcd | 1275, now 227 | 5.78, now 3.48 | 0.388, now 0.391 | 7.0, now 10.3 | 2.10, now 2.10 |
| collatz | 1057, now 266 | 3.23, now 2.25 | 0.210, now 0.197 | 6.5, now 9.9 | 2.10, now 2.11 |
| primes | 1131, now 233 | 3.32, now 2.34 | 0.199, now 0.261 | 6.2, now 9.5 | 2.09, now 2.11 |
| mandelbrot | 2115, now 451 | 6.23, now 5.59 | 0.398, now 0.429 | 6.8, now 11.5 | 2.07, now 2.11 |

Recursion of `deep`: 968, now 1,734. What got worse: loading, by 2 to 5 ms, since support.glon compares functions in plain Glon now
(step 5) and has more to fill in; and `primes` on the native back end. Native speed is otherwise the same within the noise.

The repository, without the last rule: 85,237 cells for 211 functions, now 17,764 for 204. Of these, 64 read a block or
code from a global and would go back to the evaluator at every call; they are refused now. The 140 left take 13,038 cells, 93 each.
