# Glon to masm, stages 1 to 3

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

    ./build.sh OUT                                                    # on frozen S1; FAST=1 for ../s1-fast
    GLON=OUT/glon ./glon-to-masm programs/gcd.glon gcd.masm.glon      # exits 1, and says why, if a function cannot be compiled
    OUT/run/glon programs/gcd.glon support.glon link.glon gcd.masm.glon YOURS.glon

`--partial` compiles what can be, and leaves the rest to the evaluator.

## What is compiled

A source is one block `[ ... ]`. In its functions: integers, `none` and words such as `'red`; parameters, locals, and globals of the same source that
hold values; `+ - * / < > <= >= =`; `print`; `either`; `return`; `loop/while`, `loop/repeat`, `loop/range`; `set 'global`; calls of functions of the
same source; **`block-at` and `block-len`; and the source's own small `masm` words**, which is how Glon programs change a block (there is no word for
it in the language). Everything else is refused by name: strings, blocks written inside a function, `do`, `reduce`, `judge`, functions as values,
words from elsewhere. So is a function that calls a refused one. `refused/` has each case and its message.

If a compiled function is given something that it was not compiled for, such as a function, the evaluator does that call. Such a call needs
more room than an ordinary one: a recursion in which every call goes back to the evaluator reaches 19 deep, not the evaluator's 40.
If `+`, a loop word, a masm word or one of the functions is given a new meaning, the originals come back for good.

Of the repository's 422 other Glon files, 73 have something that compiles, and in those 411 functions do (stage 2: 48 files, 140 functions). The most common
reason against one is a word from another file; then `reduce` and strings.

## Blocks

- **The same block, not a copy.** A block is one value, whatever it is called: what is changed under one name is changed under all, in compiled and evaluated code
  alike. Values are read when the evaluator would read them, so an argument that changes a block is seen by the next argument and not by the one before.
- **Any value may be in it.** What `block-at` gives is checked where it is used, and the SIN! for a wrong type, index or value is the evaluator's.
- **Binding.** Compiled code makes no blocks and runs none, so it never binds. A block that belongs to a call is only handled by the evaluator.
- **Masm words.** One is called only if its text shows that it uses its arguments, the scratch cells and memory, and leaves by `EXIT` with none or one
  result on every way through. So it cannot allocate, collect, raise, switch tasks or call Glon. Any other is refused, with the reason.

### The one difference from the evaluator

A variable that is given a *function* from a block: the evaluator would call it when the variable is next read, with arguments that no compiler can know.
Compiled code raises `[g2m not-compiled <value>]` at the assignment, and does the same for a block that belongs to a call. Reading such a value from a block,
comparing it, or giving it back is as before. No program in the repository does this; twelve lines of `cases/blocks.txt` do, to show it.

### A bug of stages 1 and 2, repaired here

In Glon a function that assigns `i:` writes to the global `i`, if the program has one. The support code had ten such variables: `a b i j k n p s t ok`. Loading a compiled file
changed a program's globals with these names, without a word, or crashed. They have names of their own now (`g2m-i`). The random tests had no such names, and have them in one program
of three now: with the old support code 22 of 60 programs differ.

## Tasks

Tasks (`modules/task.glon`) are cooperative: one runs until it says `yield`, `task-wait` or ends. Compiled code can say none of these, since such words use the
machine's registers and are refused as masm words, and it calls only compiled functions. So a compiled call that has begun ends before another task
runs, and it is safe that a function has only one set of cells for its variables. A `yield` *between* compiled calls, or while the arguments of one
are worked out by the evaluator, comes before the cells are set. A SIN! or a stop leaves nothing in them that is read later: each call sets its own.
The room on the stack is looked up again at each entry, because each task has its own small stack.

`tasks.py` tests this: random programs whose calls run in three tasks at a time, giving way between and inside the arguments. The one difference
found is allowed: a task that runs out of stack gets a SIN! that says which of its two stacks it was, and compiled code uses less of the return stack, so
it may say 3 (data) and not 5 (return). No round was found where only the compiled version ran out.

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
| `tasks.py`, fast interpreter | 3,000 random programs in tasks | no difference |
| `compare.py` | `compile.glon` and `reference.py`, the same compiler in Python: the same file, or the same refusals | no difference in 535 of 544 sources; 9 excluded |
| `check-mistakes.py` | 46 mistakes put into the compiler or the support code | all noticed: `results/mistakes.txt` |
| `lean/prove.sh` | below | 43 theorems, 175 pieces of code |
| `windows.py` | the same tests on native Windows, against what Linux did | no difference between evaluated and compiled; [results/windows.txt](results/windows.txt) |

What the 3,000 programs do and do not show, counted by call (`cases/`, 3,277 compiled calls, was in each of the three runs of 1,000):

| | calls |
|---|---|
| the same, and compiled code ran | 75,507 |
| the same, but evaluated both times: redefined words, arguments of other types, refused functions | 23,427 |
| the same, but the line calls no function | 184,539 |
| both stop the machine at the same place | 246 |
| both run out of stack: compared only up to there | 198 |
| a function put in a variable (above): compared only up to there | 36, the same 12 three times |
| neither ends in the time allowed: not compared to the end | in 6 programs |
| the reader itself refuses the program: `set` of a name that is also a parameter | 735, in 8 programs |
| **different** | **0** |

On frozen S1: 4,557 compiled, 498 evaluated both times, 3,659 without a call, 30 stops, 11 out of stack, 12 functions in variables, 94 in a program that the reader refuses, and 2 programs that do not end.

In tasks, 8,999 rounds of nine calls: 7,497 the same with compiled code, 568 the same but evaluated, 95 where both run out of stack (not compared further), 11
both stop, and 828 excluded because program, tests and task module together do not fit the code space.

`compare.py` excludes 8 sources of more than 40,000 characters and one nested too deeply (`integrity/stack-ok.glon`): the Glon
compiler stops with an error and writes nothing. Python takes them.

Not tested: compiled code together with the network, file and window modules. The native back end ran the six programs only.

`reference.py` is independent of the Glon compiler, but one author wrote both from one reading of the runtime.

## What Lean 4 proves

`lean/prove.sh` checks 43 theorems, on the pinned model of S1's arithmetic and Lean's three usual axioms:

- `Templates.lean`: each operation gives what the rule says, or goes to the right error, for all arguments: `+ - * /` with 60-bit
  overflow and division by zero, comparison, `=` of any two values, the type check, and truth.
- `Flow.lean`: reading and writing variables; beginning and ending a function; `return` and the check for one that goes astray; a call,
  with what is kept across it; `either`; `loop/while`, `loop/repeat` and `loop/range`. Each is proved for any code inside it that does what it should.
  Each rule for leaving out instructions that do nothing is proved to change nothing.
- `Cells.lean`: `block-at` gives the value there, or the right error, for any two values; `block-len`; what may go into a variable; a call of a masm word, for
  any word that keeps to the rules; and the word `put!`, the usual one for changing a block: it changes that value and no other cell but the scratch ones, and
  `block-at` then gives the new value under every name of the block, and the old one everywhere else.
- `Fib.lean`: a whole program. The code made of `programs/fib.glon` gives the Fibonacci number for every argument whose result is a Glon integer.

`check-templates.py` then compares the proved code with what `reference.py` writes and with `support.glon`: 175 pieces.
`compare.py` is what ties the Glon compiler to `reference.py`.

Preparing the proof of `*` found a mistake that random tests had missed: `* -576460752303423488 -1` gave a number, not an overflow.

Not proved, only tested: that the compiler puts the pieces together rightly for every program (`fib` is the only whole one); which variables
are kept across a call; which checks are left out; `g2m/enter`, linking; that the check of masm words is right; and where a stray `return` ends up; that there is room on the
stacks; that masm places the instructions as listed; that blocks, stacks and named cells do not overlap; and that the evaluator follows the rules, which were read from the runtime's C.

A compiled program can be translated to native code as before: `../s1-aot`, unchanged.

### Windows

The same tests on Windows 11 (Ryzen 5 7535U, Python 3.14): the compiler wrote the same files, and evaluated and compiled code agreed in every program that could be
compared. Eleven programs printed other numbers than on Linux, evaluated and compiled alike. The cause is in the frozen `s1.c`: `HOST_PRINT` gives the cell to
`printf` as a `long`, which has 32 bits on Windows, so `576460752303423486` is printed as `-2`. The number itself is right, and is printed in full inside a SIN!.
It is not repaired here, because S1 is frozen. When machines are compared, such numbers are now cut to 32 bits on both.

## Speed, size, memory

`results/measurements.md` has compiled against evaluated and how much really runs compiled, `results/density.md` each step of stage 2.

**The traffic simulation**, `demo/shop/demos/nasch.glon`, unchanged: 24 of its 27 functions compile, to 2,272 cells (stage 2: 7). The other three draw the page with
words from other files. 200 steps, with the same state at the end:

| | evaluated | compiled | |
|---|---|---|---|
| frozen S1 | 681 ms | 16.0 ms | 43 times faster |
| fast | 435 ms | 10.1 ms | 43 |
| native | 39.3 ms | 1.18 ms | 33 |

0.1% of the evaluator's work is left. Memory is 0.17 to 0.19 MB more. To compile it takes 1.7 s in Glon on frozen S1, 1.2 s on the fast interpreter, 0.04 s in Python;
to load it, 47 ms.

The five small programs are 31 to 88 times faster than evaluated, with the same code size as in stage 2. Blocks took 293 cells of support code, so 3,115 are left for a
program, not 3,408, and the deepest recursion of `deep` is 1,587, not 1,734.

The compiler itself takes a source of up to 40,000 characters. Eight of the repository's files are longer; Python takes them.
A source may have 250 functions. If the code does not fit, loading stops with an error; nothing runs half compiled.

## Is a compiled file intact, and is it current?

It carries the hash of its source and the hash of its own text. `../translation-check/check.py` asks the two questions apart.
