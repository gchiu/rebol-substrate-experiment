# Glon to masm: stages 1 to 3, corrected and joined with the repaired `return`

A compiler, written in Glon, from Glon functions to masm. The compiled functions replace their originals in a running Glon and must do
what the evaluator does: the same values, the same printing, the same SIN!s, the same stops. It is an experiment: S1, the runtime, the AOT
back end and the libraries are as they were, and there is no new primitive and no C in it. The one exception is the evaluator's `return`, repaired on this branch
(`research/evaluator-return`). The plan is in `research/glon-to-masm`, and an overview of the whole in `research/glon-to-masm/ARCHITECTURE.md`.

    ./build.sh OUT                                                    # on frozen S1; FAST=1 for ../s1-fast
    GLON=OUT/glon ./glon-to-masm programs/gcd.glon gcd.masm.glon      # exits 1, and says why, if a function cannot be compiled
    OUT/run/glon programs/gcd.glon support.glon link.glon gcd.masm.glon YOURS.glon

`--partial` compiles what can be, and leaves the rest to the evaluator. `--with LIBRARY.glon` names a file whose masm words the source uses, see "Libraries".

## What is compiled

A source is one block `[ ... ]`. In its functions: integers, `none` and words such as `'red`; parameters, locals, and globals of the same source that
hold values; `+ - * / < > <= >= =`; `print`; `either`; `return`; `loop/while`, `loop/repeat`, `loop/range`; `set 'global`; calls of functions of the
same source; **`block-at` and `block-len`; and the source's own small `masm` words**, which is how Glon programs change a block (there is no word for
it in the language); strings and blocks that are written out, see "Constants"; `raise`, of any value or of `create-sin a b c`. Everything else is refused by name: blocks that name something of the function around them, `do`, `reduce`, `judge`, functions as values,
words from elsewhere. So is a function that calls a refused one. `refused/` has each case and its message.

If a compiled function is given something that it was not compiled for, such as a function, the evaluator does that call. Such a call needs
more room than an ordinary one: a recursion in which every call goes back to the evaluator reaches 19 deep, not the evaluator's 40.
If `+`, a loop word, a masm word or one of the functions is given a new meaning, the originals come back for good.

Of the repository's 422 other Glon files, 73 have something that compiles, and in those 411 functions do (stage 2: 48 files, 140 functions). The most common
reason against one is a word from another file; then `reduce` and strings. That was counted before "Constants".

## Blocks

- **The same block, not a copy.** A block is one value, whatever it is called: what is changed under one name is changed under all, in compiled and evaluated code
  alike. Values are read when the evaluator would read them, so an argument that changes a block is seen by the next argument and not by the one before.
- **Any value may be in it.** What `block-at` gives is checked where it is used, and the SIN! for a wrong type, index or value is the evaluator's.
- **Binding.** Compiled code makes no blocks and runs none, so it never binds. A block that belongs to a call is only handled by the evaluator.
- **Masm words.** One is called only if its text shows that it uses its arguments, the scratch cells and memory, and leaves by `EXIT` with none or one
  result on every way through. So it cannot allocate, collect, raise, switch tasks or call Glon. Any other is refused, with the reason.

### A function from a block goes into a variable

The evaluator calls such a variable when it is next read, with arguments that no compiler can know. Stage 3 raised a SIN! there. Now compiled code is left for good at that
place, and the evaluator does the rest: of this function, then of each that waits for it, from the inside out, each with the values it had. The same happens with a block that belongs to a call.
The function may do anything there, also yield to other tasks. The compiler writes, for every place where this can happen, what is left to do (`NAME.restN`).

It is exact but slow: 15 to 16 times the evaluator's own time for such a call. No program in the repository does it.

### A bug of stages 1 and 2, repaired here

In Glon a function that assigns `i:` writes to the global `i`, if the program has one. The support code had ten such variables: `a b i j k n p s t ok` (stage 1 had seven of them: `a i j n p s t`). Loading a compiled file
changed a program's globals with these names, without a word, or crashed. They have names of their own now (`g2m-i`). The random tests had no such names, and have them in one program
of three now: with the old support code 22 of 60 programs differ.

### A bug of the published integration branch, repaired here

A module that was replaced while its code was being left could later write over live memory. `modules/README.md` has the cause.

### A bug of stages 1 to 3, repaired here

If a compiled function was redefined and garbage was then collected, the next call of another function of the same file could write over live memory. `modules/README.md` has the cause.

### A bug of all published stages, repaired here

When compiled code raised an error, the stack still held its raw numbers and addresses while the evaluator made the SIN!. If memory was collected at that very moment, the collector could take one for
a value, and the machine stopped. A loop of 100,000 errors showed it. Now `g2m/bare` clears those cells first, and `fuzz.py` collects memory at each such moment in every third program.

## Constants

- **A block that is written out** in a function is, for the evaluator, one block, made when the source is read: what one call changes in it, the next one sees. Compiled code uses the same one.
  A block that names a parameter or local, or has `return` in it, belongs to the call and is still refused.
- **A string that is written out** is a new one each time for the evaluator. Compiled code has one for all, and only where nobody can tell: where it is an argument of a function or masm word that
  only reads it. The compiler goes over all functions until it knows which parameters are kept, changed, answered or passed on to something that does so; anywhere else the function is refused.
  `print "text"` is one such place.
- Nothing is made when such code runs: 0 cells, against 32 for each string in the evaluator. A call with a string argument, 200,000 times on frozen S1: 0.08 s, against 2.30 s evaluated;
  with a fixed block 0.06 s, against 0.77 s.
- `lean/Constant.lean` proves for a small language that one string for all gives what new ones give, if functions can only read it. That the compiler's analysis lets nothing else through is
  tested: `cases/written.glon` has each way to keep or change one, and `check-mistakes.py` breaks the analysis in seven ways.

## Libraries

`--with` may be given more than once. Of a library the compiler knows only the masm words: those at its top, and those in `vocabulary v [ ... ]` as `v/NAME`. They are called like the source's own,
under the same rules. The file that the compiler makes has the hash of each library in its head. Loading checks that a word is a masm word with as many arguments, not that it is the same one:
the library that is loaded must be the one that was named.

A masm word may also keep something in the cells of the visual buffer, 29458 to 32017, by their numbers. The `G1_` names for the same buffer were allowed before.

## `raise`

Compiled code makes no SIN!. It hands the values to the evaluator where compiled code was entered, and the evaluator raises. The caller's `judge` gets what it would have got. `create-sin` anywhere
else is refused, and so are `judge` and `sin?`.

A mistake found on the way: the compiler in Glon took such a jump for a needless one when a label happened to have the same number, and left it out. The comparison with the Python reference showed
it; `cases/raising.glon` has it now.

## Tasks

Tasks (`../../modules/task.glon`) are cooperative: one runs until it says `yield`, `task-wait` or ends. Compiled code can say none of these, since such words use the
machine's registers and are refused as masm words, and it calls only compiled functions. So a compiled call that has begun ends before another task
runs (`results/latency.md`: how long that may be), or is left for good, and it is safe that a function has only one set of cells for its variables. A `yield` *between* compiled calls, or while the arguments of one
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

## `return`

In the runtime of stages 1 to 3 `return EXPR` could stop the machine or leave the wrong function. On this branch it is repaired, and compiled code follows: work out EXPR, drop
what is on the stack, leave. `link.glon` refuses to load into a runtime that is not repaired (`[g2m evaluator-not-repaired return]`), since the two would differ.

## Loading, replacing, taking out

`modules/` is an experiment with compiled code that comes and goes in a running Glon: it works, in code space that is used again, and with `unpack.glon` without using anything up.

## The compiler compiles itself

The report of this milestone, how to do it again, its limits and what is still to be verified: [self/MILESTONE.md](self/MILESTONE.md). The run on WSL: [self/WSL-RESULT.md](self/WSL-RESULT.md).

    ./build.sh OUT
    GLON=OUT/glon self/bootstrap.sh WORK        # about three minutes on frozen S1; no Python

| stage | made by | |
|---|---|---|
| 1 | the compiler, run by the evaluator | `stage-1.glon` |
| 2 | stage 1 | `stage-2.glon` |
| 3 | stage 2 | `stage-3.glon`, the same file as stage 2, byte for byte (and as stage 1) |

What is compiled is the core: `read`, `function`, `constant`, `leave`, `expression`, `settle`, `write`, `rest` and `compile.glon`, 298 functions, 60,345 cells of code. It needs no
other profile than `compiler.profile`, which is as it was. The script then compares stage 2 with the evaluated compiler: on `programs/` the same files, on `refused/` the same words and exit.

**What stays with the evaluator.** All of it is in `driver.glon`: 27 functions, and one masm word (`c/collect`).

| | functions | why |
|---|---|---|
| files | `l/read` `l/read-user` `c/read-more` `c/others` `c/file` `c/write-all` `c/write-more` `c/write-part` `c/write-some` `c/then` | they wait for the file module and give it functions to call |
| what is said, and errors | `c/compile` `c/judged` `c/fail` | only the evaluator has `judge` |
| memory for the tables | `c/make` `c/for-text` `c/no-text` | they make the arrays, and give them up, between the steps |
| order of the steps | `m/settle` `u/over` `u/over-again` `c/work` | `judge` around each function catches why it cannot be compiled; each compiled call ends and gives its stack back |
| SHA-256 | `h/tables` `h/numbers` `h/end` `h/say` `h/hex` `c/hashed` `c/hash-all` | they work on what was read and written; the block function itself is masm |

Beside those, the evaluator does what each file of the core does once when it is loaded: making small arrays and filling them.

**No fallback that nobody sees.** The core is compiled `--sealed-for driver.glon`: see below. Every one of its functions is overwritten where it is, by its compiled form or, when
only the core itself calls it, by one that raises an error. `bootstrap.sh` counts that these are all functions of the core.

`self/check-core.py` checks it in a Glon that has loaded the compiled compiler: of 298 functions, 27 are compiled code that `driver.glon` may call, 271 are closed to it, none is as it was. The
27 functions that stay are listed in `self/interpreted`; one more is an error. It also plants five faults, which must be noticed. What `driver.glon` does is part of what decides
which functions are compiled: the order of the steps and `judge` are there. It writes no masm.

### Sealed units

    glon-to-masm FILE.glon OUT.glon --sealed-for USER.glon

An ordinary unit goes back to the evaluator when a word has got another meaning, a value is not what the code is for, or there is too little stack, and so keeps every function's body. A sealed one
keeps none: it raises `[g2m sealed 0]`. Only functions that USER names can be called from outside. The file is less than half as large (462,000 characters for the core, not 1,070,000).
Loading it replaces those functions whatever they were; only a fixed block is taken from the source, and refused if it is not there.
`sealed.py` tests it: each call gives what the evaluator gives, or that error.

**How much stack.** A function's own need is what it has on the stack at most. A unit asks for the most that a chain of calls needs, until one that may be called again before it has
ended: such functions, whether they call themselves or come back through others, look for room themselves at every call. Compiled code cannot call a function that it was given as a value;
the evaluator can, and then the whole need is looked for again. When there is no room, the machine stops, as the evaluator does. `sealed.py` tries each depth around the greatest one:

| calls | compiled, to depth | evaluated |
|---|---|---|
| itself | 1,425 | 40 |
| one another | 771 | 27 |
| one another through others | 181 | 10 |
| from the evaluator, while it waits | 40 | 40 |

### What it took

- `base.glon`: the 18 words of `../s1-aot-glon/cells.glon` that the compiler uses, so that they take less of the code area. `compare.py` checks that they are the same.
- The output is held seven characters to a cell (`c/pack`), and tables are there only while a step needs them (`c/make`).
- A unit asks for as much data stack as its longest chain of calls takes, not for the sum over all functions: 146 cells for the core, not 2,991.
- Masm words may read the cells of the two stack pointers and their limits, by name or number, but not write them.
- `modules/arena-heap.glon` has room for modules in ordinary memory, since the code area is too small for the core; `modules/image` makes a large file into a module part by part.

### How full the tables are

The words that write into an array do not look at its size. So each table has a check, and `full.py` fills all of them until it answers: the compiler, evaluated or
compiled, then ends with an error and writes nothing (or refuses that one function, with `--partial`).

| table | before | now | the compiler itself needs |
|---|---|---|---|
| characters of the source and its libraries | 40,000 | 135,000 | |
| forms | 9,000 | 24,000 | 20,159 |
| names; letters in names | 3,000; 30,000 | the same | 1,041; 7,402 |
| functions | 250 | 320 | 298 |
| instructions said, all functions | 24,000 | 48,000 | 46,260 |
| and after settling | 24,000 | 30,000 | |
| and when written | 20,000 | 30,000 | |
| addresses in the code | 6,000 | 15,000 | |
| calls | 10,000 | 5,000 | 987 |
| places to leave | 4,000 | 3,000 | 708 |
| values and blocks around those | 40,000; 6,000 | 20,000; 4,000 | |
| errors, pieces | 1,500 each | the same | |

They are larger where the compiler itself needs it, and smaller where it left most of it unused, since all have to fit in the normal memory profile. The compiler uses 96% of the instructions.

**Every source of this repository** that has functions, 380 of them, was compiled with `--partial` by the compiler before these changes, and by this one, evaluated and compiled, and by
`reference.py`. The compiled compiler makes the same file as `reference.py`, or the same refusal, for 377; the other three, `examples/glon-worlds-g3b/server.glon`, `view/glon/intent.glon` and `view/glon/widget_gallery_full.glon`, are too large for it, as they were before. None of the
smaller tables refuses a source that compiled before. But the *evaluated* compiler now ends with `source-too-deep` for three sources that it compiled before, `demos/kaka/kaka-draw.glon`,
`view/glon/vid_look.glon` and `demo/shop/demos/linda.glon`: its functions are more and smaller, so it needs more of the return stack for each level. The compiled one takes all three.

**Until 27 December 2026 five of these had no check**: letters in names, a reason why a function is refused, all reasons together, the report, and the instructions said. A source with more than
30,000 letters in names, or with one word of a few thousand letters, stopped the machine, or never ended. No wrong file was ever seen, but nothing excluded it. The six published branches from
`experiment/glon-to-masm` to `-replacement` had this fault too, and a sixth such table; they were repaired on 28 December 2026.

### What the new parts gain

`measure-extensions.py`, frozen S1, 100,000 times each:

| | evaluated, s | compiled, s | heap cells each time, evaluated and compiled |
|---|---|---|---|
| a string as an argument | 1.595 | 0.026 | 48, 0 |
| a fixed block | 0.737 | 0.028 | 0, 0 |
| a masm word of a library | 0.872 | 0.031 | 0, 0 |
| `raise`, with `judge` around it | 1.607 | 1.865 | 32, 32 |
| early returns, as the compiler now has them | 2.938 | 0.018 | 0, 0 |

`raise` gains nothing: the evaluator makes the error, and compiled code has first to go back to it. It is there so that functions that contain it can be compiled.

## How it is tested

| | | result |
|---|---|---|
| `fuzz.py`, fast interpreter | 1,000 random programs, every fourth of a kind that leaves compiled code all the time, and `cases/`; 450 more of that kind | no difference |
| `fuzz.py`, frozen S1, compiler in Glon | 40 random programs, and `cases/` | no difference |
| `tasks.py`, fast interpreter | 400 random programs in tasks | no difference |
| `modules/test.py`, three back ends | 2,300 random programs loaded, one over the other | no difference |
| `compare.py` | `compile.glon` and `reference.py`, the same compiler in Python: the same file, or the same refusals; 400 random programs and `programs/`, `refused/`, `cases/` | no difference |
| `check-compare.py` | 22 faults planted in the compilers' results: missing, empty, cut, a function too few, by one of them and by both | all noticed by `compare.py` |
| `full.py` | 20 tables, each with sources that need little of it and too much; the compiler evaluated and compiled | the same file or refusal as `reference.py`, or the error of that limit |
| `sealed.py` | 180 random programs, sealed, each call by itself; and with less and less stack | the same, or the error `g2m sealed` |
| `check-mistakes.py` | 103 mistakes put into the compiler, the support code or the module loader | all noticed: `results/mistakes.txt` |
| `lean/prove.sh` | below | 73 theorems, 175 pieces of code; `modules.glon` and the search for references against their models |
| `modules/replace.py`, three back ends | the same module replaced again and again, also while a program runs; in steps, given up or failing at each step; with tasks waiting in it | no difference |
| the same, `SESSIONS` | 60 random sessions of 300 things: loading, failing, giving up, old functions, waiting tasks, too little stack, memory or slots | no difference |
| `modules/packed.py`, three back ends | 1,440 random programs with `return` and functions in functions, replaced in turn | no difference |
| `windows.py` | native Windows, against what Linux did | no difference; [results/windows.txt](results/windows.txt) |

What the 1,000 programs show, counted by call: 24,534 the same with compiled code; 5,815 the same but evaluated both times (redefined words, arguments of other types, refused
functions); 53,340 lines that call no function; 57 where both run out of stack, compared only up to there; 1 where both stop the machine; 656 that the reader itself refuses, and 183 in
programs with nothing to compile. Four programs do not end and are compared as far as they got. **Different: none.**
On frozen S1: 4,169 compiled, 294 evaluated both times, 25 out of stack. In tasks: 966 rounds of nine calls with compiled code, 86 evaluated, 3 out of stack.

The last fault was found because two mistakes put in on purpose were *not* noticed: the random programs had hardly any recursive call in the arguments of another that then left compiled code,
and that case was wrong. With the programs made for it, 16 of 60 differed; now none of 550.

The Glon compiler has less room than Python: with 8 sources of more than 40,000 characters and one nested too deeply (`integrity/stack-ok.glon`) it
stops with an error and writes nothing. Nothing is compared then, so `compare.py` fails, unless told how many such sources there are (`--stops 9`).

A source nested too deeply for it now ends with the error `source-too-deep`. Before, the seventh `either` inside another stopped the machine. `deep.py` nests
every construct in every other: of 2,100 random sources none stops the machine, and those compiled are the same as Python's. Without the look at the room left, 42 of 100 stop it.

Until December 2026 `compare.py` could end well when nothing had been compared: it counted a compiler that stopped on every source as "too deep", and two empty
files as the same. Now each result must be right by itself, and all sources must have been compared. `check-compare.py` plants 22 such faults, in one compiler and
in both.

Not tested: compiled code together with the network, file and window modules. The native back end ran the six programs only.

`reference.py` is independent of the Glon compiler, but one author wrote both from one reading of the runtime.

## What Lean 4 proves

`lean/prove.sh` checks 73 theorems, on the pinned model of S1's arithmetic and Lean's three usual axioms:

- `Templates.lean`: each operation gives what the rule says, or goes to the right error, for all arguments: `+ - * /` with 60-bit
  overflow and division by zero, comparison, `=` of any two values, the type check, and truth.
- `Flow.lean`: reading and writing variables; beginning and ending a function; `return` and the check for one that goes astray; a call,
  with what is kept across it; `either`; `loop/while`, `loop/repeat` and `loop/range`. Each is proved for any code inside it that does what it should.
  Each rule for leaving out instructions that do nothing is proved to change nothing.
- `Cells.lean`: `block-at` gives the value there, or the right error, for any two values; `block-len`; what may go into a variable; a call of a masm word, for
  any word that keeps to the rules; and the word `put!`, the usual one for changing a block: it changes that value and no other cell but the scratch ones, and
  `block-at` then gives the new value under every name of the block, and the old one everywhere else.
- `Fib.lean`: a whole program. The code made of `programs/fib.glon` gives the Fibonacci number for every argument whose result is a Glon integer.

- `Constant.lean`: one string for all calls instead of a new one each time, see "Constants". A model of its own, not joined to `Compose.lean`.
- `Compose.lean`: **composition**, for every program of a part of the language: integers, `+ - * /`, comparisons, `either`, variables, assignment, `loop/while`, `return`, and calls, also of itself. If
  the rules give a result, the compiled program gives it and leaves the stack as it was; if they give an error, the compiled program goes to that error. It includes which variables are kept across a call.

- `Self.lean`: what the compiler relies on **to compile itself**, as models. Seven characters packed into a cell come out as they went in, and stay below 2 to the 56th;
  before an error is made, exactly the cells of the compiled call become 0; and no chain of calls takes more stack than its unit asks for. Not proved: that the output of the
  compiler means what its source means. That is tested.
- `Modules.lean`: **modules**, as a model. After any sequence of loading, failing, taking out, leaving and coming back, no module's code lies over another's or outside the arena, code that is still gone back to is still
  there, and a unit is closed at most once and only while its functions are kept. And a slot that nothing in use points into can be written to: the program reaches the same cells, with the same contents.
  **Replacement**: at every step of loading, the program finds under every name what it would have found without it (`unseen`, `goes_on`); after the last step all names have their new meanings, and
  otherwise, whatever fails and wherever, all have their old ones (`all_or_nothing`); and all that is said above stays true with loading in steps, failing and giving up in the sequence (`always2`).
  **Errors**: one that goes past a waiting call is in the sequences too. The count of such calls is never too low, so nothing that is needed is given away (`always`), and counting anew gives all room back that nothing uses (`recounted`; before, it was lost: `stuck`).

`check-modules.py` compares that model with `modules.glon`: 15,169 steps, the same modules at the same places, as many open units and closings. With `g2m/close` as first published, 56 of 100 sequences differed. How the real calls are counted is not in the model.

- `Search.lean`: **the search for references is complete**, for a model of the whole memory. When it finds nothing, every cell that is still used either has no address in the slot or is in the slot itself. The cells that are left out are of 14 sorts;
  why each does not matter is an assumption, written down one by one (`Sound`). `check-search.py` puts an address in cells all over the memory and asks the search in a running Glon: 1,350 cells on three back ends, as the model says.

Not proved for modules: the masm of the search, how waiting calls are counted, `g2m/up`, and that the model of the collector is the collector. What limits remain: [results/limits.md](results/limits.md).

`check-compose.py` ties that to the real thing: the proved compiler writes the same code as `reference.py` in 4,500 random programs, before the last tidying (whose rules are proved one by one), and the
rules give what the evaluator gives in 3,000. `check-templates.py` compares the proved code with what `reference.py` writes and with `support.glon`: 175 pieces.
`compare.py` is what ties the Glon compiler to `reference.py`.

Preparing the proof of `*` found a mistake that random tests had missed: `* -576460752303423488 -1` gave a number, not an overflow.

Not proved, only tested: blocks, globals, `loop/repeat`, `loop/range`, values that are not integers and variables without a value *as parts of a whole program*; `g2m/enter`, linking, and
**leaving compiled code, where the fault above was**; that the check of masm words is right; that there is room on the stacks; that masm places the instructions as listed; that blocks, stacks and named cells do
not overlap.

A compiled program can be translated to native code as before: `../s1-aot`, unchanged.

### Windows

The same tests on Windows 11 (Ryzen 5 7535U, Python 3.14): the compiler wrote the same files, and evaluated and compiled code agreed in every program that could be
compared. So they did for this branch, with all tests of modules and their replacement on three back ends.

Eleven programs printed other numbers than on Linux, evaluated and compiled alike. The cause is in the frozen `s1.c`: `HOST_PRINT` gives the cell to
`printf` as a `long`, which has 32 bits on Windows, so `576460752303423486` is printed as `-2`. The number itself is right, and is printed in full inside a SIN!.
It is not repaired here, because S1 is frozen. When machines are compared, such numbers are now cut to 32 bits on both.

## Speed, size, memory

`results/measurements.md` has compiled against evaluated and how much really runs compiled, `results/density.md` each step of stage 2.

**The traffic simulation**, `demo/shop/demos/nasch.glon`, unchanged: 24 of its 27 functions compile, to 2,257 cells (stage 2: 7). The other three draw the page with
words from other files. 200 steps, with the same state at the end:

| | evaluated | compiled | |
|---|---|---|---|
| frozen S1 | 664 ms | 15.6 ms | 43 times faster |
| fast | 424 ms | 9.8 ms | 43 |
| native | 39.1 ms | 1.16 ms | 34 |

0.1% of the evaluator's work is left. Memory is 0.23 to 0.25 MB more. To compile it takes 1.7 s in Glon on frozen S1, 1.2 s on the fast interpreter, 0.04 s in Python;
to load it, 47 ms.

The five small programs are 31 to 88 times faster than evaluated, with the same code size as in stage 2. 2,862 cells are left for a program without tasks, 586 beside
the task module.

The compiler itself takes a source of up to 135,000 characters.
A source may have 320 functions. If the code does not fit, loading stops with an error; nothing runs half compiled.

## Is a compiled file intact, and is it current?

It carries the hash of its source and the hash of its own text. `../translation-check/check.py` asks the two questions apart.
