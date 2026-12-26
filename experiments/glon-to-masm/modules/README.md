# Loading compiled code into a running Glon

> # Notice: this branch loses code space after an error, and is superseded
>
> **When:** an error (a SIN!) is raised while a compiled call of a *module* (`modules/`) waits for the evaluator, and is caught further out with `judge`.
>
> **What happens:** the waiting call never comes back, but it is counted as waiting for ever. From then on no code space of a module that is replaced or taken out is used again. After some more replacements
> loading is refused with `SIN! g2m no-room-for-a-module`, until Glon is started anew. No memory is overwritten and no answer is wrong: the version that is
> loaded, or its source, goes on. Compiled files that are not modules are not affected.
>
> **Repaired** on the branch `experiment/glon-to-masm-replacement` (commit cb3510e9) for modules loaded with `unpack.glon`, and **not** on this one. Use that branch.
>
> **If you must stay here:** after such an error, when no compiled call waits anywhere, also in no task, do `set 'g2m/leaving 0`. While one waits, this is unsafe.
> `../known-bugs/room-lost.sh OUT/run/glon` shows the fault, and that this repairs it.

Can compiled functions be loaded into a Glon that is running, replaced by newer ones and taken out again, safely? Yes, on S1, the runtime and the host as
they are. What limits it is not the code space but the runtime's table of functions, which the reader fills and nothing empties; `unpack.glon` does without the reader, and then nothing does.

    GLON=OUT/glon ../glon-to-masm area.glon area.masm.glon          # as always
    ./image.py OUT/run/glon area.masm.glon area.module.glon
    OUT/run/glon ../support.glon ../link.glon modules.glon area.glon area.module.glon ...

    g2m/unload 'area          ; its functions are the evaluator's again, and its room is free

## Why a compiled file is not enough

`masm` is assembled by the reader, one block after another, and the reader never goes back. A compiled file can be loaded at any time in a session, but its room is
gone for good, also after its functions have been replaced: a module of 284 cells can be loaded 9 times and then the code space is full.

So here one masm block is set aside once, the *arena* (2,380 cells; its size is one line in `modules.glon`). A module is a compiled file in which the code is
written as numbers, and Glon writes them into the arena. `image.py` makes it: the program that will load it reads the code at two places, and what
differs is an address. The rest of the compiled file is the same text. A module checks that it is loaded into the Glon it was made with.

A module has no masm in it, so it is ordinary Glon: its text can be read now and done later, `staged: [ ... ]` and then `do staged`, also inside a task. That
matters, because no file is read while `run-tasks` is under way.

## What makes it safe

1. **No compiled function is ever under way when Glon runs.** Compiled code calls only compiled code; when it needs the evaluator it is left for good, with its state in
   ordinary values. So code can be changed whenever a line of Glon can run, and no address of it is on a stack.
2. **One exception**: while compiled code is being left (`g2m/up`), what waits is known by addresses of code. A task may be suspended there. As long as that is so
   anywhere, no room is used again. A SIN! that ends it leaves the count too high: then room is never used again, which is safe, and loading says so when it is full.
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

What the reader reads is never given back, so an ordinary module can be loaded 64 times. `pack.py` writes a module as numbers, and `unpack.glon` makes its blocks and functions from them, in slots of permanent memory that are used in turn.
A slot is written to only when no cell in use anywhere points into it. How, and why not otherwise, is in `../../../research/function-table/README.md`.

    ./pack.py OUT-DIR a.masm a.module b.masm b.module      ; a.packed, b.packed, words.glon
    g2m/slots 3 8192                                       ; once: how many, and how many cells each
    g2m/load TEXT                                          ; again and again; TEXT is what a .packed file has, from a file for example

`replace.py` tests it: old functions that are kept, all slots held, a version replaced while it runs, a file cut short, a block in one slot that points into another; 3,000 replacements in a row
(native; 400 in each interpreter); and **a traffic simulation that goes on while its rules are read from disk 60 times**, in every state the same as evaluated. No permanent memory and no place in the table of functions was used up.

- A replacement takes 15 ms in native Glon, 130 in the fast interpreter, 210 in frozen S1 for the small test module; the traffic step takes about 0.6 s in the fast one. Nothing else runs meanwhile.
- Functions made this way have no place in the table, so `return` and a `func` inside a function do not work in them. `pack.py` refuses such a module; it can still be loaded in the ordinary way.
- When every slot is held, loading is refused (`SIN! g2m every-slot-is-held`), and all goes on as it was.
- It must not be used inside a task.
- Newly loaded code is executed by S1, also in a native Glon: `../results/where.md`.
- Nothing checks that a compiled file or module was made by the compiler that belongs to this `link.glon`. An older one is taken, and may do wrong.

## Tests

`test.py GLON WORK N`: the cases written out in it (replacing, holding on to an old function, redefining, taking out, loading half, the wrong source, garbage collection
all the time, taking out while code is being left, replacing from inside a task while two others wait half way out), and N times ten random programs with the same names, one
after another in one Glon. Room that is given back is filled with a number that is no instruction, so going there would stop the machine.

| | random programs loaded | compiled code entered | values compared | different |
|---|---:|---:|---:|---:|
| fast interpreter | 1,500 | 1,400 | 134,661 | 0 |
| frozen S1 | 200 | 175 | 17,025 | 0 |
| native back end, with native code made for one module (`native.py`) | 600 | 537 | 54,031 | 0 |

In a few sequences (one of these 230) the evaluator alone gives different answers depending on what else is in memory: a call that lacks arguments at the end of a block takes whatever lies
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

## Limits

- `image.py` is Python and starts Glon twice. It is a tool for the experiment; the compiler could write numbers itself.
- A module is right for one build of Glon and one place of the support code. It is refused anywhere else.
- In a function, `x: 1` means the global `x` if there is one when the function is read. So a source that is read again in a session may not mean what it did when it was compiled. The module notices
  and refuses, and the evaluator does the work.
- Compiled code that is left again and again is slower than none (`../results/latency.md`), and nothing takes such a module out by itself. `g2m/unload` now could.
- Loading is itself one long piece of work that does not yield.

## If it is to go on

Worth doing: let the compiler write modules, unload one that keeps being left, and let a compiled file say which compiler made it. Not possible without changing the runtime: giving back places in the table of functions to ordinary source, or room of `masm` words.
