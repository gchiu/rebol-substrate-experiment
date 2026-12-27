# Glon to masm, stage 1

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

> **Known bug: loading a compiled file overwrites globals of your program.** `link.glon` uses the names `a i j n p s t` as if they were its own
> variables. In Glon, a function that assigns `i:` writes to the global `i` if the program has one. So a program with a global of one of these names has another value in
> it after `link.glon` and the compiled file are loaded, without any message, or stops later because of it. The compiled functions' own parameters and locals are not affected.
>
> Until you have the repair, do not use these seven names for globals. It is repaired on the branch `experiment/glon-to-masm-blocks` (commit 0a8fa859), where the support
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

If a compiled function is given something that it was not compiled for, such as a function or a block, the evaluator does that call.
If `+`, a loop word, or one of the functions is given a new meaning, the originals come back for good.

What differs from the evaluator: how much room there is (below), and the numbers that symbols have inside.

Of the repository's 416 Glon files, 57 have something that compiles, and in those 204 of 1,742 functions. Most real functions use blocks.

## An oddity of the evaluator, kept

`return EXPR` stops the machine if working out EXPR calls another function that uses `return`, or one whose parameters and locals reach
four: `return g n`, for example. The evaluator keeps the function that returns in one cell, RV_SITE, which such a call overwrites.
Compiled code stops there too. It looks like a mistake in the runtime; nothing was changed.

## Repaired on 28 December 2026

**An error in compiled code while memory is collected (fault A).** When compiled code raises an error, the evaluator makes the SIN!, and may collect memory to do so.
After an overflow of `+` or `-` of two values, the raw sum was still on the stack. The collector could take it for a value and the machine stopped, instead of raising the
error. Now it is dropped first. (The later branches have the same fault in another form, and another repair.)
`fuzz.py` now collects memory at every such moment in a third of its programs and in all of `cases/`; without the repair that shows the fault.

**A full table in the compiler (fault B).** Six tables of the compiler in Glon had no check of their size: the letters of all names, one reason for a refusal, all
reasons, the report, the instructions of the code, and the text written. A source that filled one, for example with very long names, wrote over other memory: the compiler
stopped the machine, or never ended. No case is known where it wrote a wrong file. Now it ends with an error, or refuses the function and says why; a reason quotes at most
200 characters of the source. `full.py` fills each table, and compares what fits with `reference.py`.

> **Not repaired here:** a source nested too deep stops the machine that runs the compiler: the 7th `either`, the 5th `loop/repeat` or the 27th `+` inside one another.

## How it is tested

| | | result |
|---|---|---|
| `fuzz.py` | random programs and `cases/`, evaluated and compiled | no difference in the last 189 on frozen S1; none unexplained in some 7,900 before |
| `compare.py` | `compile.glon` and `reference.py`, the same compiler in Python: the same file, or the same refusals | no difference in the last 237 sources |
| `check-mistakes.py` | 22 mistakes put into the compiler | all noticed: `results/mistakes.txt` |
| `lean/prove.sh` | below | 16 theorems, 137 pieces of code |

Programs that ran out of time (5 of the 189) or code space (2) are not compared to the end. Compiled code inside tasks is not tested.

`reference.py` is independent of the Glon compiler, but one author wrote both from one reading of the runtime.

## What Lean 4 proves

`lean/Templates.lean` has the code for each operation as a list of instructions and proves, for all arguments, that it gives what the
rule says or goes to the right error: `+ - * /` with 60-bit overflow and division by zero, comparison, `=` of any two values, the type
check, and truth. The proofs rest on the pinned model of S1's arithmetic and on Lean's three usual axioms. `check-templates.py` then
compares those lists with what `reference.py` writes and with `support.glon`; `compare.py` is what ties the Glon compiler to that.

Not proved, only tested: calls, variables, loops, `return`, linking, which checks may be left out, that masm places the instructions as
listed, and that the evaluator follows the rules. The rules were read from the runtime's C.

A compiled program can be translated to native code as before: `../s1-aot/prove-blocks.sh`, unchanged, accepts every block of `gcd` and `mandelbrot`.

## Speed, size, memory

`results/measurements.md`, from `measure.py`. Compiled code is 30 to 68 times faster than evaluated on frozen S1 and on the fast
interpreter, and 22 to 54 times on the native back end. Memory is the same within 0.2 MB. Recursion goes 968 deep, not 40.

**Code space is the limit.** Before a program there are some 3,400 cells left for compiled code, and `gcd` alone takes 1,275. The traffic
simulation `nasch.glon` needs 3,609 for the 10 of its 27 functions that compile, so it does not fit.

The compiler itself takes a source of up to 40,000 characters. `modules/json.glon` and `view/glon/intent.glon` are longer; Python takes them.

## Is a compiled file intact, and is it current?

It carries the hash of its source and the hash of its own text. `../translation-check/check.py` asks the two questions apart.
