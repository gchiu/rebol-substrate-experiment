# Glon-to-MASM compiler: architecture report

26 December 2026

The compiler turns Glon functions into S1 code that runs 34 to 49 times faster in the traffic simulation. A running program can replace such code without end. S1, the runtime and the default memory profile are unchanged.

## The parts

```
Glon source
    |
Compiler, in Glon  ------>  compiled file  ------>  link.glon    checks and opens it; its room is used for good
(writes masm, or refuses        |                       |
 a function and says why)       | image.py, pack.py     v
    :                           v                   compiled code, run by frozen S1, fast S1 or the native back end
Reference, in Python        packed module              ^
(must write the same file)      |                       |
                                +---------------->  unpack.glon  loads in steps, all or nothing; room is used again

What is not compiled, and what compiled code leaves, the evaluator runs.
```

A compiled file is read once and stays. A packed module can be replaced as often as wanted, in a program that goes on running. Everything between source and code is Glon, except the packing tools and the reference compiler, which are Python.

## The compiler

A compiled function must do exactly what the evaluator does: the same values, printing, errors and stops.

|  |  |
| --- | --- |
| Compiled | integers, `none`, words and blocks as values; arithmetic and comparison; `either`; `return`; the three loops; variables and globals; calls; a source’s own small `masm` words |
| Refused by name, and left to the evaluator | strings, blocks written inside a function, `do`, `reduce`, `judge`, functions as values, words from another file, and any function that calls a refused one |
| Handed back while running | a variable that turns out to hold a function, an argument of an unexpected type, a word that was given a new meaning |

- **Binding and aliasing hold because compiled code makes no blocks and runs none.** A block is the same one under every name, compiled or evaluated.
- **Tasks are safe because compiled code never yields.** A call that has begun ends, or is handed back for good, before another task runs.
- **Code is small** because entry and checked arithmetic are shared routines, and variables have fixed cells. A call takes 7 cells. The code space was not enlarged.

Of the repository’s 422 other Glon files, 73 have something that compiles: 411 functions.

## Loading and replacing

A packed module goes into a *slot* of permanent memory. Each slot also has its own places in the runtime’s table of functions, so nothing is used up.

1. **Prepare.** Collect garbage, then look at every cell in use. If one points into the slot, try the next slot.
2. **Build beside the old version.** Read the numbers, check the sum, and carry out the module’s statements one at a time. Between steps the program sees only the old version.
3. **Change.** One short step gives all names their new meaning. If anything fails before it, everything is put back.

Calls that began in the old version end in it, also in waiting tasks. A function that somebody kept stays the old one, and its slot stays untouched.

### When something runs out

The runtime itself stops the whole program when memory or stacks are full. So the loader looks before each step and refuses instead. The program can catch the refusal and goes on with the old version.

| Too little of | What happens |
| --- | --- |
| Free slots | Refused: something in use points into every one |
| Stack | Refused below 1,000 free return cells or 48 data cells |
| Memory | Refused if 4,096 cells and the module do not fit in one piece |
| Names | Refused if the new names and 8 more do not fit in the 1,024 |
| Code space | The new version runs evaluated, or is refused if it would not fit even alone |

## Speed and size

The traffic simulation, 200 steps, on the Windows laptop (Ryzen 5 7535U), milliseconds:

| | evaluated | compiled | |
| --- | ---: | ---: | --- |
| frozen S1 | 1,145.9 | 25.51 | 45 times faster |
| fast S1 | 661.2 | 13.51 | 49 |
| native | 54.6 | 1.56 | 35 |

- **On Linux** the factors are 43 on frozen and fast S1, and 34 native.
- **Size:** 24 of the simulation’s 27 functions compile, to 2,257 cells of a code space of 20,224. Memory grows by about 0.25 MB.
- **Newly loaded code is run by S1, also in a native Glon.** The simulation then takes 3.5 ms on Linux, against 1.2 ms when the module was built in and 39 ms evaluated.
- **Handing back is slow.** A call that must be left for the evaluator takes about 15 times as long as one that was never compiled. No program in the repository does it.

### How long loading holds the program

The simulation’s step function as a module: 34 functions, loaded in 54 steps.

| Milliseconds | Fast S1, Linux | Frozen S1, Linux | Fast S1, Windows | Frozen S1, Windows |
| --- | --- | --- | --- | --- |
| Longest step | 11.5 | 16.4 | 12.7 | 26.2 |
| Making the change | 0.5 | 0.7 | 0.6 | 1.1 |
| All steps together | 67 | 97 | 82 | 164 |

The longest step is one garbage collection. The loader cannot divide it, and it grows with the memory in use. Each step is the best of five runs, so pauses that the operating system adds are not in it.

## Evidence

Three kinds of evidence support each other. None of them alone covers the whole.

| Claim | Proved in Lean 4 | Compared or tested |
| --- | --- | --- |
| Each operation is right | For all arguments | 1,000 random programs, no difference |
| Whole programs are right | For integers, `either`, variables, `loop/while`, `return` and calls | The same programs, on fast and frozen S1; blocks, globals and the other loops are only tested |
| Both compilers agree | Not proved | 400 random programs, the same file or the same refusal |
| Modules never overlap, and are closed once | After any sequence of events, in a model | 1,000 sequences, 15,169 steps, model and loader the same |
| Loading is all or nothing | In a model | Failure at every step, on three back ends |
| A slot in use is never written over | The search is complete, in a model of the whole memory | 1,350 cells tried on three back ends, as the model says |
| It holds up over time | Not proved | 60 random sessions of 300 actions, no wrong answer |

Lean checks 67 theorems. As a test of the tests, 79 mistakes were put in on purpose, one at a time. All are noticed.

### What the search proof assumes

The proof divides all 2,178,416 cells. Each is looked at, lies in the slot itself, or is of one of 14 kinds that are left out. For each kind the reason is an assumption about the runtime, written down one by one. The main ones:

- The collector frees only what nobody has.
- Code holds no address of a slot. A scan after 14 loadings found none.
- Nothing reads below the top of a stack, or the unused cells of an object.

The search’s own machine code, the collector and the C code are not proved.

## Faults found on the way

Each older branch carries a warning and an example that shows its fault.

| Fault | Effect | Branches that have it |
| --- | --- | --- |
| Loading a compiled file changed the program’s variables of the same name | Wrong values | Stages 1 and 2 |
| A replaced function could be collected and then written to | Memory damaged | Stages 1, 2 and 3 |
| A module could be closed twice | Memory damaged | Integration |
| An error past a waiting call kept freed code room from being used again | Loading refused in the end | Reliability |
| Loading from deep calls could stop halfway | A half-made change, or the program stops | Replacement, as published at `84bdb306` |
| Too little memory or too many names while loading | The program stops | Replacement, as published at `84bdb306` |
| A free slot could look occupied, in two ways | A slot lost for a while | Replacement, as published at `84bdb306` |

The last three were found by today’s stress tests. They are repaired in commits that are not published yet.

## Remaining limitations

**Loading**

- Load from near the top of the main program. One level of calls before the program’s own limit, asking for a loading still stops it. In a task it is an error that can be caught.
- A function that is kept for ever holds its slot for ever.
- What a module’s statements do to things other than its own names is not undone.
- Only packed modules can be replaced without end. Ordinary source takes one of 1,024 table places for each `func`. That is option B, deferred until a demonstrated application requires it.
- With the whole task library the loader does not fit in the code space. The tests leave out nine of its words.
- Nothing checks which version of the compiler made a file.

**Compiler**

- Strings, `do`, `reduce` and functions as values stay evaluated.
- Nothing takes out compiled code that keeps being handed back.
- The compiler in Glon takes sources up to 40,000 characters. The Python one has no such limit.
- The packing tools are Python.

**Not tested:** compiled code with the network and window modules, other memory profiles, and processors other than x86-64.

## Branches

The current branch is `experiment/glon-to-masm-replacement`. It holds the compiler, both evaluator repairs, the loader and the proofs. `main` and frozen S1 are unchanged, and nothing has been merged.

| Branch (`experiment/…`) | Holds | State |
| --- | --- | --- |
| `glon-to-masm-replacement` | All of the above | Current; published at `84bdb306`, repairs of today not yet |
| `glon-to-masm-reliability` | First version of the slots | Superseded, with a notice |
| `glon-to-masm-integration` | Modules, evaluator’s `return` repaired | Superseded, with a warning |
| `glon-to-masm-blocks`, `-density`, `glon-to-masm` | Stages 3, 2 and 1 | Superseded, with warnings |

[The function table proposal](../function-table/README.md) has options A to D and the decision to stay with A and C.
