# Glon to masm, stages 1 and 2

A compiler, written in Glon, from Glon functions to masm. The compiled functions replace their originals in a running Glon and must do
what the evaluator does: the same values, the same printing, the same SIN!s, the same stops. It is an experiment: S1, the runtime, the AOT
back end and the libraries are as they were, and there is no new primitive and no C in it. The plan is in `research/glon-to-masm`.

    ./build.sh OUT                                                    # on frozen S1; FAST=1 for ../s1-fast
    GLON=OUT/glon ./glon-to-masm programs/gcd.glon gcd.masm.glon      # exits 1, and says why, if a function cannot be compiled
    OUT/run/glon programs/gcd.glon support.glon link.glon gcd.masm.glon YOURS.glon

`--partial` compiles what can be, and leaves the rest to the evaluator.

## What is compiled

A source is one block `[ ... ]`. In its functions: integers and `none`; parameters, locals, and globals of the same source that hold
plain values; `+ - * / < > <= >= =`; `print`; `either`; `return`; `loop/while`, `loop/repeat`, `loop/range`; `set 'global`; and calls
of functions of the same source. Everything else is refused by name: blocks and strings as values, `block-at`, `do`, `reduce`, `judge`,
functions as values, words from elsewhere. So is a function that calls a refused one. `refused/` has each case and its message.

A function that reads a global which the source defines as a block, `masm`, `func` or `reduce` is refused too: it could never run compiled.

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

## How it is tested

@TESTS@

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

@SPEED@

Before a program there are 3,408 cells left for compiled code. The traffic simulation `nasch.glon`, which did not fit in stage 1, does:
7 of its 27 functions compile, to 384 cells. 200 steps end in the same state, in 0.58 s and not 0.70: its inner loops use blocks, so the
evaluator still does them.

The compiler itself takes a source of up to 40,000 characters. `modules/json.glon` and `view/glon/intent.glon` are longer; Python takes them.
A source may have 250 functions. If the code does not fit, loading stops with an error; nothing runs half compiled.

## Is a compiled file intact, and is it current?

It carries the hash of its source and the hash of its own text. `../translation-check/check.py` asks the two questions apart.
