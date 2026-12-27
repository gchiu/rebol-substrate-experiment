# Glon to masm, stages 1 and 2

> # ⚠ Warning: this branch can corrupt memory
>
> **When:** a compiled function is given a new meaning, garbage is then collected, and another function of the same compiled file is called.
>
> **What happens:** the support code gives all functions of the file their own bodies back, also the old one that the collector has already freed. It writes over whatever is
> in that place by then: your blocks, functions or strings. There is no message. Wrong values or a stop may follow much later, somewhere else.
>
> **Repaired** on the branch `experiment/glon-to-masm-integration` (commit 134bccb8), and **not** on this one. Use that branch.
>
> **If you must stay here:** do not redefine a compiled function in a running program, or first keep the old one under another name, `keep-area: :area`, before
> `area: func ...`. The collector then leaves it alone. `known-bugs/collected.sh OUT/run/glon` shows the damage, and that keeping it avoids it.

A compiler, written in Glon, from Glon functions to masm. The compiled functions replace their originals in a running Glon and must do
what the evaluator does: the same values, the same printing, the same SIN!s, the same stops. It is an experiment: S1, the runtime, the AOT
back end and the libraries are as they were, and there is no new primitive and no C in it. The plan is in `research/glon-to-masm`.

> **Known bug: loading a compiled file overwrites globals of your program.** `link.glon` uses the names `a b i j k n p s t ok` as if they were its own
> variables. In Glon, a function that assigns `i:` writes to the global `i` if the program has one. So a program with a global of one of these names has another value in
> it after `link.glon` and the compiled file are loaded, without any message, or stops later because of it. The compiled functions' own parameters and locals are not affected.
>
> Until you have the repair, do not use these ten names for globals. It is repaired on the branch `experiment/glon-to-masm-blocks` (commit 0a8fa859), where the support
> code has names of its own (`g2m-i`). It is **not** repaired on this branch. The random tests here did not find it, because their programs had no such globals.
> `known-bugs/globals.sh OUT/run/glon` shows it.

    ./build.sh OUT                                                    # on frozen S1; FAST=1 for ../s1-fast
    GLON=OUT/glon ./glon-to-masm programs/gcd.glon gcd.masm.glon      # exits 1, and says why, if a function cannot be compiled
    OUT/run/glon programs/gcd.glon support.glon link.glon gcd.masm.glon YOURS.glon

`--partial` compiles what can be, and leaves the rest to the evaluator.

## What is compiled

A source is one block `[ ... ]`. In its functions: integers and `none`; parameters, locals, and globals of the same source that hold
plain values; `+ - * / < > <= >= =`; `print`; `either`; `return`; `loop/while`, `loop/repeat`, `loop/range`; `set 'global`; and calls
of functions of the same source. Everything else is refused by name: blocks and strings as values, `block-at`, `do`, `reduce`, `judge`,
functions as values, words from elsewhere. So is a function that calls a refused one. `refused/` has each case and its message.

A function that reads a global which the source defines as a block, `masm`, `func` or `reduce` is refused too: unless the program put something else there first, it could never run compiled.

If a compiled function is given something that it was not compiled for, such as a function or a block, the evaluator does that call. Such a call needs
more room than an ordinary one: a recursion in which every call goes back to the evaluator reaches 19 deep, not the evaluator's 40.
If `+`, a loop word, or one of the functions is given a new meaning, the originals come back for good.

What differs from the evaluator: how much room there is (below), and the numbers that symbols have inside.

Of the repository's 416 Glon files, 48 have something that compiles, and in those 140 functions do. Most real functions use blocks.
(Stage 1 said 204: 64 of those read a block or code from a global, so every call of them went back to the evaluator.)

## What the code looks like

A compiled function has cells of its own for its variables and for where to go back to; the values of an expression are on the data stack.
A call is 7 cells. A function that may be called again before it is finished keeps on the stack only what is wanted afterwards.
The evaluator enters every compiled function through one routine, `g2m/enter`, and arithmetic with its checks is shared too.
What was tried, and what each step gave, is in `results/density.md`.

## An oddity of the evaluator, kept

`return EXPR` can stop the machine, or leave the wrong function and give a wrong answer, if working out EXPR calls something that
uses `return` or has four variables. It looks like a mistake in the runtime. Nothing was changed: `research/evaluator-return` has nine
examples and the cause. Compiled code does the same, wrong answers included, or the function is refused. Stage 1 got one case of
this wrong: it stopped where the evaluator gives a wrong answer.

## Repaired on 28 December 2026

**An error in compiled code while memory is collected (fault A).** When compiled code raises an error, the evaluator makes the SIN!, and may collect memory to do so.
The cells of the stack that had held the arguments of the compiled function then still held raw numbers and addresses. The collector took them for values and the machine
could stop, instead of raising the error. Now they are cleared first (`g2m/bare` in `support.glon`), also where a call finds no more room (`g2m/deep`)
and where a `return` goes astray (`g2m/astray`; nothing is known to allocate there, so that one was found only by forcing a collection).
`fuzz.py` now collects memory at every such moment in a third of its programs and in all of `cases/`; without the repair that shows the fault.

**A full table in the compiler (fault B).** Six tables of the compiler in Glon had no check of their size: the letters of all names, one reason for a refusal, all
reasons, the report, the instructions of the code, and the text written. A source that filled one, for example with very long names, wrote over other memory: the compiler
stopped the machine, or never ended. No case is known where it wrote a wrong file. Now it ends with an error, or refuses the function and says why; a reason quotes at most
200 characters of the source. `full.py` fills each table, and compares what fits with `reference.py`.

> **Not repaired here:** a source nested too deep stops the machine that runs the compiler: the 7th `either`, the 5th `loop/repeat` or the 27th `+` inside one another.

## How it is tested

| | | result |
|---|---|---|
| `fuzz.py`, fast interpreter | 3,000 random programs, and `cases/` | no difference |
| `fuzz.py`, frozen S1, compiler in Glon | 60 random programs, and `cases/` | no difference |
| `compare.py` | `compile.glon` and `reference.py`, the same compiler in Python: the same file, or the same refusals | no difference in 532 of 541 sources; 9 excluded |
| `check-mistakes.py` | 30 mistakes put into the compiler or the support code | all noticed: `results/mistakes.txt` |
| `lean/prove.sh` | below | 36 theorems, 158 pieces of code |

What the 3,000 programs do and do not show, counted by call (`cases/`, 3,013 compiled calls, was in each of the three runs of 1,000; 23 calls added to `cases/` later pass too):

| | calls |
|---|---|
| the same, and compiled code ran | 69,442 |
| the same, but evaluated both times: redefined words, arguments of other types, refused functions | 26,728 |
| the same, but the line calls no function | 77,364 |
| both stop the machine at the same place | 257 |
| both run out of stack: compared only up to there | 387 |
| neither ends in the time allowed: not compared to the end | 4, in 43 programs |
| the program has nothing that compiles | 55, in 1 program |
| **different** | **0** |

On frozen S1: 4,206 compiled, 574 evaluated both times, 1,554 without a call, 28 stops, 17 out of stack, 1 program that does not end.

`compare.py` excludes 8 sources of more than 40,000 characters and one nested too deeply (`integrity/stack-ok.glon`): the Glon
compiler stops with an error and writes nothing. Python takes them.

Not tested at all: compiled code inside tasks; stage 2's code on native Windows. The native back end ran the five programs only.

`reference.py` is independent of the Glon compiler, but one author wrote both from one reading of the runtime.

## What Lean 4 proves

`lean/prove.sh` checks 36 theorems, on the pinned model of S1's arithmetic and Lean's three usual axioms:

- `Templates.lean`: each operation gives what the rule says, or goes to the right error, for all arguments: `+ - * /` with 60-bit
  overflow and division by zero, comparison, `=` of any two values, the type check, and truth.
- `Flow.lean`: reading and writing variables; beginning and ending a function; `return` and the check for one that goes astray; a call,
  with what is kept across it; `either`; `loop/while`, `loop/repeat` and `loop/range`. Each is proved for any code inside it that does what it should.
  Each rule for leaving out instructions that do nothing is proved to change nothing.
- `Fib.lean`: a whole program. The code made of `programs/fib.glon` gives the Fibonacci number for every argument whose result is a Glon integer.

`check-templates.py` then compares the proved code with what `reference.py` writes and with `support.glon`: 158 pieces.
`compare.py` is what ties the Glon compiler to `reference.py`.

Preparing the proof of `*` found a mistake that random tests had missed: `* -576460752303423488 -1` gave a number, not an overflow.

Not proved, only tested: that the compiler puts the pieces together rightly for every program (`fib` is the only whole one); which variables
are kept across a call; which checks are left out; `g2m/enter`, linking, and where a stray `return` ends up; that there is room on the
stacks; that masm places the instructions as listed; and that the evaluator follows the rules, which were read from the runtime's C.

A compiled program can be translated to native code as before: `../s1-aot`, unchanged.

## Speed, size, memory

`results/measurements.md` has compiled against evaluated, `results/density.md` each step of stage 2.

Compiled code is 27 to 85 times faster than evaluated, and memory is the same within 0.2 MB. Against stage 1 the five programs take 1,300
cells and not 5,990, frozen S1 runs them 10% to 40% faster, native code runs as before (`primes` slower), and loading takes 2 to 5 ms more.

Before a program there are 3,408 cells left for compiled code. The traffic simulation `nasch.glon`, which did not fit in stage 1, does:
7 of its 27 functions compile, to 384 cells. 200 steps end in the same state, in 0.58 s and not 0.70: its inner loops use blocks, so the
evaluator still does them.

The compiler itself takes a source of up to 40,000 characters. Eight of the repository's files are longer; Python takes them.
A source may have 250 functions. If the code does not fit, loading stops with an error; nothing runs half compiled.

## Is a compiled file intact, and is it current?

It carries the hash of its source and the hash of its own text. `../translation-check/check.py` asks the two questions apart.
