# How long a compiled call keeps the other tasks waiting

Tasks are cooperative, so a call that has begun ends before another task runs. That holds for an evaluated function that says no `yield`
as well, and a function that says `yield` is not compiled at all. So compiling a function never makes a place to yield disappear.
What changes is how long the call takes. `latency.py` measures it: one task only ticks and yields, another makes calls and yields between them.

| between two ticks | instructions, evaluated | compiled | compiled, usually | longest compiled / longest evaluated | frozen S1, evaluated | compiled | fast, evaluated | compiled |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `small`: nothing: the two tasks and the scheduler alone | 3,615 | 3,615 | 2,845 | 1 | 0.0535 ms | 0.0513 ms | 0.0451 ms | 0.0391 ms |
| `small`: the least call: in and out | 5,053 | 19,283 | 5,379 | 3.82 | 0.0488 ms | 0.0567 ms | 0.0487 ms | 0.0523 ms |
| `prime? 1499`: one short call | 268,986 | 30,090 | 10,070 | 0.112 | 0.569 ms | 0.0606 ms | 0.422 ms | 0.0537 ms |
| `primes 1500`: one long call | 71,962,127 | 1,312,828 | 1,292,808 | 0.0182 | 140 ms | 2.24 ms | 95.2 ms | 1.53 ms |
| `fib 20`: one long call, calling itself | 91,977,595 | 1,304,918 | 1,296,712 | 0.0142 | 170 ms | 2.37 ms | 111 ms | 1.68 ms |
| `mandelbrot 24 16 60`: one long call, with nested loops | 147,626,394 | 3,091,494 | 3,056,074 | 0.0209 | 280 ms | 5.46 ms | 185 ms | 3.56 ms |
| `longest 300`: one long call | 114,690,079 | 1,301,420 | 1,273,700 | 0.0113 | 215 ms | 2.29 ms | 142 ms | 1.56 ms |
| `primes 1500, in pieces`: the same work as `primes 1500`, by an evaluated loop that yields after each `prime?` | 268,600 | 26,326 | 5,820 | 0.098 | 0.566 ms | 0.075 ms | 0.399 ms | 0.0731 ms |
| `nested 0`: compiled code is left for the evaluator: 1 function waits | 9,413 | 150,956 | 137,052 | 16 | 0.0633 ms | 0.363 ms | 0.0579 ms | 0.284 ms |
| `nested 10`: the same, 11 wait | 60,773 | 925,466 | 911,562 | 15.2 | 0.191 ms | 2.14 ms | 0.126 ms | 1.54 ms |
| `nested 20`: the same, 21 wait | 112,133 | 1,699,976 | 1,686,072 | 15.2 | 0.279 ms | 3.89 ms | 0.207 ms | 2.79 ms |
| `nested 20, not left`: the same function with a number in the block | 111,984 | 21,708 | 7,804 | 0.194 | 0.274 ms | 0.0583 ms | 0.214 ms | 0.0502 ms |

Linux, the container's processor. Instructions are the same in every run; a time is the least of five runs of the longest gap in a run.
Absolute times on another machine differ, the instructions do not.

**What it shows**

- For work that is worth compiling, the longest wait becomes 9 to 88 times shorter: `longest 300` holds the machine 2.3 ms instead of 215 ms (frozen S1).
- There is no upper limit. A compiled loop holds the machine as long as it runs, as the evaluated one does. If the wait matters, keep the loop
  that yields evaluated and let it call compiled functions: `primes 1500` in pieces does the same work with a longest wait of 0.08 ms instead of 2.3 ms.
- The first call into a compiled file checks once that what it relies on has not changed: about 13,900 instructions here, 0.03 ms. More with more names.
- The least call costs the scheduler about what an evaluated one does: compiling very small functions that evaluated code calls gains nothing.
- **Leaving compiled code is the slow case.** When a value from a block turns out to be a function, the evaluator does what is left, for every function
  that waits: about 77,000 instructions each, 15 to 16 times what evaluating the whole call takes. In a task of this profile (3,400 cells) some 120 calls can wait;
  that is some 9 million instructions, about 20 ms (worked out from the rows above, not measured). The evaluated version of the same call ran out of stack before it was 40 deep.
- A program that takes functions from blocks all the time in a compiled function would pay this at every call, and be slower than evaluated. Such a function
  should not be compiled. Nothing does this by itself yet.
- No collection of garbage happens inside compiled code, since it makes no blocks. The cases above make little garbage and do not show what the collector adds
  to an evaluated call; that is not measured here.

**Room.** With the task module loaded 3,139 cells of code are free; `support.glon` takes 2,553 of them, so 586 are left for a compiled program.
The traffic simulation (2,257 cells) does not fit beside the task module.

# Putting a bound on it

`../../../research/glon-to-masm/latency/pause.py`, `primes 1500`, one other task that ticks. The first way needs nothing new. The second is compiled code changed by hand, to see what it would give.

| | longest wait, instructions | all of it, instructions | longest wait, fast S1 |
|---|---:|---:|---:|
| evaluated, one call | 71,962,173 | 71,962,173 | 95 ms |
| compiled, one call | 1,312,984 | 1,312,984 | 1.6 ms |
| **1.** an evaluated loop that yields; each compiled call does 1 number | 34,960 | 21,289,209 | 0.11 ms |
| each does 10 | 37,162 | 3,309,585 | 0.11 ms |
| each does 50 | 73,157 | 1,709,025 | 0.15 ms |
| **2.** the compiled loop itself yields, every round | 24,721 | 4,518,814 | 0.06 ms |
| every 10 rounds | 27,022 | 1,646,793 | 0.04 ms |
| every 50 | 63,597 | 1,391,313 | 0.11 ms |
| counts, but never yields | 1,329,572 | 1,329,572 | 1.5 ms |

- **What can be done today**: give the work to compiled code in pieces, and yield between them in evaluated code. Pieces of 50 cost 30% more work and make the longest wait 18 times shorter. It needs nothing new, and the program says where it gives way.
- **What could be compiled**: a `yield` that the source has. It costs 6% where the first way costs 30%, and works in the middle of nested loops. The code must keep the variables of all functions that wait, must hide its plain
  addresses from the collector (they are kept as numbers), and must look whether it is in a task at all. Two tasks in the same compiled function, with collections in between, gave the right answers (125 and 184).
- **Not advised**: compiled code that gives way by itself. Tasks here are cooperative. What a program does between two `yield`s is not interrupted, and programs may rely on that; compiling one would then change what it does.
- In all of them the bound holds only for work that ends in small steps. One collection of garbage (some 11 ms in fast S1) is still one piece. Loading a module no longer is: `../modules/README.md`.
