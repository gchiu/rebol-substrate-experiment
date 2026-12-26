# How long a compiled call keeps the other tasks waiting

Tasks are cooperative, so a call that has begun ends before another task runs. That holds for an evaluated function that says no `yield`
as well, and a function that says `yield` is not compiled at all. So compiling a function never makes a place to yield disappear.
What changes is how long the call takes. `latency.py` measures it: one task only ticks and yields, another makes calls and yields between them.

| between two ticks | instructions, evaluated | compiled | compiled, usually | longest compiled / longest evaluated | frozen S1, evaluated | compiled | fast, evaluated | compiled |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `small`: nothing: the two tasks and the scheduler alone | 3,615 | 3,615 | 2,845 | 1 | 0.0473 ms | 0.0485 ms | 0.0418 ms | 0.0371 ms |
| `small`: the least call: in and out | 5,053 | 18,953 | 5,379 | 3.75 | 0.0648 ms | 0.0634 ms | 0.0458 ms | 0.0624 ms |
| `prime? 1499`: one short call | 268,986 | 29,540 | 10,070 | 0.11 | 0.545 ms | 0.0571 ms | 0.385 ms | 0.0516 ms |
| `primes 1500`: one long call | 71,962,127 | 1,312,278 | 1,292,808 | 0.0182 | 138 ms | 2.25 ms | 95.2 ms | 1.51 ms |
| `fib 20`: one long call, calling itself | 91,977,595 | 1,304,698 | 1,296,712 | 0.0142 | 170 ms | 2.38 ms | 111 ms | 1.68 ms |
| `mandelbrot 24 16 60`: one long call, with nested loops | 147,626,394 | 3,090,504 | 3,056,074 | 0.0209 | 280 ms | 5.46 ms | 186 ms | 3.56 ms |
| `longest 300`: one long call | 114,690,079 | 1,300,650 | 1,273,700 | 0.0113 | 215 ms | 2.28 ms | 142 ms | 1.55 ms |
| `primes 1500, in pieces`: the same work as `primes 1500`, by an evaluated loop that yields after each `prime?` | 268,600 | 25,776 | 5,820 | 0.096 | 0.561 ms | 0.0755 ms | 0.374 ms | 0.0705 ms |
| `nested 0`: compiled code is left for the evaluator: 1 function waits | 9,413 | 123,931 | 110,357 | 13.2 | 0.0635 ms | 0.302 ms | 0.0573 ms | 0.244 ms |
| `nested 10`: the same, 11 wait | 60,773 | 762,311 | 748,737 | 12.5 | 0.162 ms | 1.71 ms | 0.141 ms | 1.26 ms |
| `nested 20`: the same, 21 wait | 112,133 | 1,400,691 | 1,387,117 | 12.5 | 0.269 ms | 3.14 ms | 0.194 ms | 2.28 ms |
| `nested 20, not left`: the same function with a number in the block | 111,984 | 21,378 | 7,804 | 0.191 | 0.273 ms | 0.0551 ms | 0.19 ms | 0.0465 ms |

Linux, the container's processor. Instructions are the same in every run; a time is the least of five runs of the longest gap in a run.
Absolute times on another machine differ, the instructions do not.

**What it shows**

- For work that is worth compiling, the longest wait becomes 9 to 88 times shorter: `longest 300` holds the machine 2.3 ms instead of 215 ms (frozen S1).
- There is no upper limit. A compiled loop holds the machine as long as it runs, as the evaluated one does. If the wait matters, keep the loop
  that yields evaluated and let it call compiled functions: `primes 1500` in pieces does the same work with a longest wait of 0.08 ms instead of 2.3 ms.
- The first call into a compiled file checks once that what it relies on has not changed: about 13,600 instructions here, 0.03 ms. More with more names.
- The least call costs the scheduler about what an evaluated one does: compiling very small functions that evaluated code calls gains nothing.
- **Leaving compiled code is the slow case.** When a value from a block turns out to be a function, the evaluator does what is left, for every function
  that waits: about 64,000 instructions each, 12 to 13 times what evaluating the whole call takes. In a task of this profile (3,400 cells) some 120 calls can wait;
  the longest hand-over found is then 8 million instructions, about 18 ms here. The evaluated version of the same call ran out of stack before it was 40 deep.
- A program that takes functions from blocks all the time in a compiled function would pay this at every call, and be slower than evaluated. Such a function
  should not be compiled. Nothing does this by itself yet.
- No collection of garbage happens inside compiled code, since it makes no blocks. The cases above make little garbage and do not show what the collector adds
  to an evaluated call; that is not measured here.

**Room.** With the task module loaded 3,139 cells of code are free; `support.glon` takes 2,553 of them, so 586 are left for a compiled program.
The traffic simulation (2,257 cells) does not fit beside the task module.
