# Loading compiled code into a running Glon

Can compiled functions be loaded into a Glon that is running, replaced by newer ones and taken out again, safely? Yes, on S1, the runtime and the host as
they are. What limits it is not the code space but the runtime's table of functions, which the reader fills and nothing empties; `unpack.glon` does without the reader, and then nothing does.

    GLON=OUT/glon ../glon-to-masm area.glon area.masm.glon          # as always
    GLON=OUT/glon ./image OUT/run/glon area.masm.glon area.module.glon
    OUT/run/glon ../support.glon ../link.glon arena.glon modules.glon area.glon area.module.glon ...

    g2m/unload 'area          ; its functions are the evaluator's again, and its room is free

## Why a compiled file is not enough

`masm` is assembled by the reader, one block after another, and the reader never goes back. A compiled file can be loaded at any time in a session, but its room is
gone for good, also after its functions have been replaced: a module of 284 cells can be loaded 9 times and then the code space is full.

So here one masm block is set aside once, the *arena* (2,040 cells; its size is one line in `arena.glon`). A module is a compiled file in which the code is
written as numbers, and Glon writes them into the arena. `image` makes it: the program that will load it reads the code at two places, and what
differs is an address. It also says where each word begins, and so how long it is: nothing else has to know what masm becomes. The rest of the compiled file is the same text. A module checks that it is loaded into the Glon it was made with.

A module has no masm in it, so it is ordinary Glon: its text can be read now and done later, `staged: [ ... ]` and then `do staged`, also inside a task. That
matters, because no file is read while `run-tasks` is under way.

## What makes it safe

1. **No compiled function is ever under way when Glon runs.** Compiled code calls only compiled code; when it needs the evaluator it is left for good, with its state in
   ordinary values. So code can be changed whenever a line of Glon can run, and no address of it is on a stack.
2. **One exception**: while compiled code is being left (`g2m/up`), what waits is known by addresses of code. A task may be suspended there. As long as that is so
   anywhere, no room is used again. A SIN! that goes past such a call leaves the count too high. `unpack.glon` therefore counts them anew when a loading begins, by following every call that is under way;
   without `unpack.glon` room is then never used again, which is safe, and loading says so when it is full.
3. **A function that is replaced is noticed**, as before: every entry looks if the names still mean what they did, and if not, all functions of the unit get their own bodies back.
4. **Taking out** gives all functions of the unit their own bodies first, also those that somebody still holds under another name, and closes every entry. Only then is the room free.
5. **A new module of the same name** takes the old one out before anything of it is written. If loading stops half way, for whatever reason, its functions are the
   evaluator's, and the half-loaded one goes at the next loading.

## What it found: a bug in every stage so far

A unit's table has the addresses of its functions, and the collector does not follow addresses. If a compiled function was redefined, the old one could be collected;
the next call of another function of the unit then gave all of them their bodies back, the collected one too, and wrote over whatever was there by then.
Stages 1, 2 and 3 have this. It takes a redefinition, then a collection, then a call; the three lines are in `test.py`
("a compiled file without a module"). It is repaired in `../link.glon`: units keep their functions. An older unit with a function of the same name is now closed too, when a compiled file is loaded.

## A second fault, repaired after the integration branch was published

A module that is taken out while its code is being left was closed at once, and closed again when its room was given back. By then the collector may have given the memory of its functions
to something else, and the second closing wrote over it. `replace/once.glon` shows it. Now a unit is closed only while its functions are still kept. Lean proves that this is so after any sequence of loading, taking out and leaving,
and that it was not before (`../lean/Modules.lean`: `always`, `twice`).

## Replacing without end: `unpack.glon`

What the reader reads is never given back, so an ordinary module can be loaded 64 times. `pack` writes a module as numbers, and `unpack.glon` makes its blocks and functions from them, in slots of permanent memory
that are used in turn. A slot has its own places in the table of functions too, so `return` and a `func` inside a function work as they do in source that was read.

    GLON=OUT/glon ./pack OUT/run/glon OUT-DIR a.glon a.masm.glon a.module.glon ...   ; a.packed, and words.glon.  Glon's own reader says what each function is
    g2m/slots 3 8192                                              ; once: how many, and how many cells each

    g2m/load TEXT                                                 ; all at once.  TEXT is what a .packed file has, from a file for example
    g2m/load-begin TEXT   loop/while [ 0 < g2m/load-step ] [ ... ] ; or a step at a time, with other work between the steps
    g2m/load-cancel                                               ; and nothing has happened

**All or nothing.** The new version is made beside the old one. While it is made, the program between the steps sees the old one: each statement of the new module is carried out with the new meanings of its names, and the
old ones are put back before the step ends. The last step gives all names their new meanings and opens the new code. That is one step, in which nothing else runs. Whatever goes wrong before it, a damaged or shortened text,
no room, an error in a statement, or giving up, leaves the old version as it was. The one thing that is not put back is what a statement does to things that are not its own names.

**What is still in use is left alone.**

- A call that is under way in the old version, also in a waiting task, goes on in the old version to its end. A function that somebody kept stays the old one, and still works.
- A slot is written to only if garbage has been collected and no cell in use anywhere points into it. How, and why not otherwise, is in `../../../research/function-table/README.md`.
- Code that is gone back to when compiled code has been left stays where it is until the last such call is through; that call then clears up.
- If every slot is held, loading is refused (`SIN! g2m every-slot-is-held`) and all goes on as it was. The same when there is too little stack, memory, code space or room for names: `../results/limits.md`.

### How long the program waits

The step function of the traffic simulation as a module: 34 functions, 7,168 cells. `steps.py`, one machine, milliseconds:

| | fast interpreter | frozen S1 |
|---|---:|---:|
| before: all of it, in one piece | about 600 | |
| now: all of it | 67 | 97 |
| **longest step** | **11.5** | **16.4** |
| what that is | one garbage collection | the same |
| looking if a slot is free | 3.3 | 4.7 |
| longest of the 34 statements | 6.2 | 9.4 |
| the change itself | 0.5 | 0.7 |

On the Windows laptop: the longest step 12.7 ms in fast S1 and 26.2 in frozen S1, again the garbage collection; all 54 steps 82 and 164 ms. Each step is the best of five runs, so a pause that Windows itself adds is not in it.

The collector is the runtime's and cannot be divided from outside; it takes as long whenever it runs, loading or not. What made the rest fast: two masm words read the numbers and carry out the swap, where Glon did it cell by cell.

### What it does not do

- `masm`, `raw` and `vocabulary` inside a function are refused when the module is packed.
- Room in the arena is not given to others while a call waits in compiled code that was left. Loading may then be refused, or the new version goes on evaluated.
- A name that had no meaning before means `none` after a first loading that failed.
- If the program gives one of the module's names a new meaning while loading is under way, the last step replaces it.
- With the whole of `modules/task.glon` there is not enough code space for all this in the compiler's profile. The tests with tasks leave out nine of its words that they do not use.
- Newly loaded code is executed by S1, also in a native Glon: `../results/where.md`.
- Nothing checks that a compiled file or module was made by the compiler that belongs to this `link.glon`. An older one is taken, and may do wrong.

### Tests of replacement

`replace.py`, thirteen cases on three back ends: old functions that are kept, all slots held, a version replaced while it runs, each kind of damage to a file, giving up after each step, an error in each statement, other work between the steps,
tasks waiting in an old version, errors that go past a waiting call, a block in one slot that points into another, many replacements in a row, too little of everything; long random sessions; and **a traffic simulation that goes on while its rules are read from disk**, in every state the same as evaluated.

`packed.py`: random programs with `return`, functions inside functions, functions and blocks that are kept from older versions, eight versions one after another.

| | loadings | values compared | different |
|---|---:|---:|---:|
| fast interpreter | 800 | 82,558 | 0 |
| frozen S1 | 160 | 16,430 | 0 |
| native back end | 480 | 49,282 | 0 |

`../check-mistakes.py` puts 31 mistakes into the loader, one at a time, such as not looking at a stack, not looking at waiting tasks, or opening the new code too soon. All are noticed.

**A fault these tests found before:** one of 220 sequences was refused a loading for lack of room. A program had raised an error in the middle of a compiled call that had been left, twice; both calls were waited for
for ever, and no code room was given back after that. Nothing wrong was computed, but in a long-running program one such error would have ended all further replacement. Repaired as said above; `replace/errors.glon`.

## Tests

`test.py GLON WORK N`: the cases written out in it (replacing, holding on to an old function, redefining, taking out, loading half, the wrong source, garbage collection
all the time, taking out while code is being left, replacing from inside a task while two others wait half way out), and N times ten random programs with the same names, one
after another in one Glon. Room that is given back is filled with a number that is no instruction, so going there would stop the machine.

| | random programs loaded | compiled code entered | values compared | different |
|---|---:|---:|---:|---:|
| fast interpreter | 1,500 | 1,400 | 134,661 | 0 |
| frozen S1 | 200 | 175 | 17,025 | 0 |
| native back end, with native code made for one module (`native.py`) | 600 | 537 | 54,031 | 0 |

In a few sequences the evaluator alone gives different answers depending on what else is in memory: a call that lacks arguments at the end of a block takes whatever lies
after the block. `[ h: func [ a b c ] [ c ] h 1 ]` answers `0`. The test finds such programs and counts them apart. That is a fault of the runtime, and is not touched here.

## What it costs

`reload.py`: two versions of a module of 6 functions, in turn:

| | loadings until something is full | what is full | one loading, fast | frozen S1 |
|---|---:|---|---:|---:|
| the source alone, nothing compiled | 253 | the table of functions | 0.09 ms | 0.14 ms |
| source and compiled file | 9 | code space | 5.7 ms | 8.9 ms |
| source and module | 64 | the table of functions | 8.9 ms | 14.4 ms |

The table (`SITE_CAP`) has 1,024 places in this profile and 8,192 in `desktop-4m`. Every `func` that is read takes one for good, so any session that reads new functions for long
enough stops, compiled or not. A module takes three times what its source does on top of it: for each function a copy, a stub, and what is left to do when compiled code is left.
Beside `modules/task.glon` about 580 cells are free for the arena.

## The tools

`image` and `pack` are shell scripts that run `image.glon` and `pack.glon`, which share `tokens.glon`, in the program that runs the compiler. They need no Python. `image.py` and `pack.py`
do the same and are kept to compare with:

    ./compare.py OUT/glon OUT/run/glon WORK N       ; the same bytes from both, for programs/, special sources, N random programs, and groups of modules
    ./check-compare.py OUT/glon OUT/run/glon WORK   ; 28 planted faults must be noticed

`pack` takes up to 63 modules at a time, and as much as fits in its arrays: 200,000 bytes of each file, 80,000 words and numbers in all, 180,000 printed numbers,
120,000 cells. Blocks inside each other use up the return stack, as in the compiler. Beyond a limit both stop with an error and write no file.

## Limits

All that is known is in `../results/limits.md`. Of this directory:

- `image` starts Glon four times. The compiler could write numbers itself.
- A module is right for one build of Glon and one place of the support code. A Glon in which the numbers it was made with are different refuses it; builds that agree in them take it, and it is right there.
- In a function, `x: 1` means the global `x` if there is one when the function is read. So a source that is read again in a session may not mean what it did when it was compiled. The module notices
  and refuses, and the evaluator does the work.
- Compiled code that is left again and again is slower than none (`../results/latency.md`), and nothing takes such a module out by itself. `g2m/unload` now could.
- Loading `image`'s modules is one long piece of work that does not yield; `unpack.glon` goes in steps.

## If it is to go on

Worth doing: let the compiler write modules, unload one that keeps being left, and let a compiled file say which compiler made it. Not possible without changing the runtime: giving back places in the table of functions to ordinary source, or room of `masm` words.
