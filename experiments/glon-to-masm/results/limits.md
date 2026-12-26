# When something runs out, and what still can go wrong

26 December 2026, the compiler's profile (the default memory with a 20,480-cell code space), S1 frozen, the runtime unchanged.

## Something is short while a module is loaded

The runtime has no gentle way to say that it is full: when memory, names or the main stacks run out the whole program stops, and in a task a full stack raises an error wherever it is, also halfway
through a change. So the loader looks before each step, and refuses with an error that a program can `judge`. Nothing has been done then; the old version goes on.

| what is short | when it is refused | the error |
|---|---|---|
| slots | something in use points into every one | `every-slot-is-held` |
| the size of a slot | the module needs more cells | `slot-too-small` |
| code space | the arena has no room even without the old version | `no-room-for-a-module`; when only both do not fit, the old one goes on evaluated |
| places in the table of functions | the module has more functions than the slots were made for | `needs-more-places` |
| permanent memory, when the slots are made | they do not fit | `no-room-for-slots` |
| return stack | fewer than 1,000 cells are free where it is called | `stack-too-full` |
| data stack | fewer than 48 are free | `stack-too-full` |
| collected memory | 4,096 cells and the size of the module are not free in one piece, also after a collection | `memory-too-full` |
| names | the module's new ones and 8 more do not fit in the 1,024 | `too-many-names` |

A step was measured to need at most 621 cells of the return stack and 14 of the data stack. `stack-too-full` and `memory-too-full` can also come between two steps; loading then waits where it was, and can go on later or be cancelled.

Tested in `modules/replace/full.glon`, `names.glon` and `stress.glon` on fast S1, frozen S1 and native. At every depth of 0 to 49 calls in a task, and 15 to 31 in the main program, loading was either
done or refused; with a loading in steps, and with giving up, the same. Before these checks 32 of 50 loadings from deep in a task were left half done, and one of them mixed two versions.

## The random sessions

`stress.glon`: 300 things in random order in one Glon. A task loads at once or in steps, gives up, damages a text, puts an error in a module, lets an error go past waiting calls, keeps old functions for a
long time, goes deep, and fills the memory. Two other tasks call and wait meanwhile. After each thing the program must be wholly in one version, every kept function must answer as it did, and at the end every slot must be free again.

| | sessions | wrong answers |
|---|---:|---:|
| fast S1 | 40 | 0 |
| frozen S1 | 8 | 0 |
| native | 12 | 0 |

In a typical one: 50 loadings, 90 refusals for seven reasons, 80 waiting calls of which 35 saw a change, 5 old functions kept at once.

They found two ways in which a free slot seemed to be in use. Nothing wrong was computed, but that slot was lost for as long as it lasted. Both are repaired:

1. A running block is known also by where it *ends*. When the main program's block ended exactly where the slots begin, that looked like a reference to the first slot. There are 16 free cells between them now, and at the end of each slot.
2. The cell after the last character of a string was looked at, and could have an old address in it. Strings are passed over now.

## What limits remain

**Of loading**

- The main program can call so deeply that it still works but asking for a loading stops it: one level of calls before its own end (depth 36 of 36 in the test). In a task this is an error, not the end. Load from near the top.
- Being refused takes a garbage collection. The longest step is one: 11.5 ms in fast S1 and 16.4 ms in frozen S1 here, 12.7 and 26.2 on the Windows laptop. It grows with the memory that is in use, and the loader cannot divide it.
- A function that is kept for ever holds its slot for ever. There must be one more slot than old versions that are kept.
- When code space is short the new version runs evaluated, which is right and slow.
- A name that had no meaning before means `none` after a first loading that failed.
- What a module's statements do to things that are not its own names is not undone.
- Only packed modules can be replaced without end. Ordinary source takes a place in the table of functions for each `func`, 1,024 in all, and never gives it back. That is option B, which is deferred until an application needs it.
- With `modules.glon` alone, without `unpack.glon`, an error that goes past a waiting call still keeps all freed code room from being used again. It is safe and is said when the arena is full.
- With all of `modules/task.glon` the loader does not fit in the code space.
- A module fits one build of Glon and one place of the support code. That is checked. Which *compiler* made it is not.

**Of the compiler**

- Compiled: integers, `none`, words and blocks as values, `either`, the three loops, `return`, variables and globals, calls. Anything else is refused by name and stays evaluated.
- A compiled function does not yield. `latency.md`.
- Code that must be left for the evaluator again and again is slower than none, and nothing takes it out by itself.
- Newly loaded code is run by S1, also in a native Glon. `where.md`.
- The compiler in Glon cannot read sources above some 40,000 characters. The one in Python can.

**Of the proofs**

- The search is proved complete for a *model* of it, given 14 assumptions about cells that are left out (`lean/Search.lean`, `Sound`). The masm of the search is compared with the model by trying cells, not proved.
- Assumed there: the collector frees only what nobody has; code holds no address of a slot (looked at after 14 loadings: none); what is below the top of a stack is not read; an object's unused cells are not read.
- `check-search.py` leaves out cells just below the top of a stack and cells whose change stops the program.
- Not modelled: the walk along the calls that counts waiting ones, `g2m/up`, the collector itself, and the C code of the interpreter and the native back end.

**Not tested**: compiled code together with the network and window modules; other profiles; machines other than Linux and Windows on x86-64.
