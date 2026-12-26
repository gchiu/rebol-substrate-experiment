# Giving back places in the function table: a design proposal

Decided: options A and C stay, B is deferred (last section). Nothing here is done in the runtime; the part that needs no change to it (option C) exists as an experiment for compiled modules,
`experiments/glon-to-masm/modules/unpack.glon`.

## Summary

- Every `func` that the reader reads takes one of 1,024 places in a table for good. After 1,024 of them, no source with a function can be read any more. Permanent memory has the same trouble a little later.
- For modules that are replaced in a running program this is solved **without any change to the runtime**: 3,000 replacements took no memory and no place in the table.
- For ordinary source, read again and again in a session, it cannot be solved outside the runtime.
- **Recommendation:** keep to option C for modules. Where a long session reads much source, choose a profile with a larger table (option A), which is a setting. Take up option B, the change in the runtime,
  only when a real program needs it.

## What is used up

| | room | taken by | given back |
|---|---:|---|---|
| table of functions (`SITE_PARENT_CAP`) | 1,024; 8,192 in `desktop-4m` | one for each `func` that is read | never, except when a source is refused while it is read |
| permanent memory | 500,000 cells | every block and string that is read | never |
| code space | 20,224 cells | every `masm` that is read | never; modules use one part of it again and again |

An ordinary compiled module with its source took 16 places and about 2,250 cells at each loading. So the table was full after 64 loadings, and the memory would have been after some 220.
**Giving back places alone therefore would gain a factor of three or four, not an end to the limit.** Both have to be given back.

## Who holds a place

A place is a number, its *site*. `return` uses it to find the call to leave, and a function inside another uses it to find the variables around it. It is held by:

| holder | how the site is held | does the collector know? |
|---|---|---|
| a block that was read, in permanent memory | in its second cell, sometimes negated | no: such blocks are never looked at or freed |
| a function | `CLOSURE_SITE` | the function yes, the number no |
| a call under way | `FRAME_SITE` on the return stack | the number no |
| the variables of a call that a function outlives | `CTX_ESCSITE` | the object yes, the number no |
| the table itself | the site around this one | no |
| the reader, while it reads | its own stack | no |

And a running call holds its **block** as three plain addresses (where it begins, where it is, where it ends). The collector does not know them as such. The same is true of waiting tasks.

## Stale references: what goes wrong if a place is used again too early

1. A `return` in an old function finds the call of a *new* function with the same number, and leaves that one. The program goes on with a wrong answer and no error.
2. An old function looks up a variable by the site around it and finds another function's variables.
3. A call that is still running reads its next word from a block that has been written over.
4. A function that is kept in a block or a variable, and called much later, does any of these.

The last is the hard one: whoever has replaced a module cannot know who has kept its functions.

## Options

### A. A larger table

A setting of the memory profile; `desktop-4m` already has 8,192 places. No new danger. It puts the end off, and permanent memory must grow with it.

### B. In the runtime: sites that are never reused, places that are

*This changes the runtime's architecture and needs approval first.*

- A site becomes a number that only goes up, so no two functions ever have the same one. With 60 bits it does not run out.
- Its place in the table is found from the number (its remainder by the size of the table), and the place says which site it belongs to. A stale site finds another owner there, which is an error and not a wrong answer.
- What is read at one time is one *region*: its blocks and its sites. The collector marks a region when it meets a block, a function, a call or a set of variables that belongs to it. Calls and tasks need a new cell, or a
  search, that says which region their three plain addresses are in.
- A region that was not marked is given back as a whole. Regions differ in size, so there must be a list of free ones.

What it costs, estimated and not measured: some 150 to 300 cells of the evaluator, which has **2 cells to spare** in the default profile; something at each entry of a function with `return`; and longer collections. It touches the collector, the
reader, `return`, tasks and the debugger. Every test, the native back end's blocks and the compiler's assumptions about the runtime must be gone through again.

### C. Outside the runtime: slots, and looking everywhere before one is used again

This is what `unpack.glon` does for modules.

- Some slots of permanent memory are set aside once. A module comes as numbers; Glon makes its blocks in a slot, without the reader. So no place in the table is taken.
- Before a slot is written to, garbage is collected, and then **every cell that is in use anywhere** is looked at: both stacks, waiting tasks, the registers, all live objects, the rest of permanent memory and the other slots. If one of them
  points into the slot, the slot is left alone. A number that only looks like an address keeps a slot too, which is safe.
- When all slots are held, loading is refused, and the program goes on with what it has.

*Since the first version of this proposal:* each slot has places of its own in the table, taken once, when the slots are made. They are used again together with the slot. No
separate search is made for them: a site is only looked up for a block, a function or a call of the same slot, and each of those has an address in the slot, which the search finds. So `return` and a `func` inside a function now work in such modules. Loading can go in steps, and a loading that fails changes nothing.

What it does not do: it is only for what is packed, not for ordinary source.

| measured | |
|---|---|
| replacements in a row, native / fast / frozen S1 | 3,000 / 400 / 400, no wrong answer |
| permanent memory and places in the table taken | 0 |
| the step of the traffic simulation, 34 functions, fast / frozen S1 | 64 / 92 ms (before: about 600 on fast), in steps of at most 11 / 15 ms |

Lean 4 proves that such a slot is safe to write to: if nothing that is in use outside the slot points into it, the program reaches the same cells with the same contents afterwards (`experiments/glon-to-masm/lean/Modules.lean`, `reuse_safe`).
That every place is looked at is proved too, for a model of the whole memory: each cell is looked at, or in the slot, or of one of 14 sorts, for which the assumption is written down (`lean/Search.lean`). Writing the first proof down showed that one place was missing: the other slots.

### D. Blocks in collected memory

This looked like the simplest way, and does not work. The evaluator stops when it is to run a block there (even `do reduce [ 5 ]`), with reason: a running call has its block as plain addresses only, and the collector would take
it away underneath. Lifting that is most of option B.

## Comparison

| | A | B | C | D |
|---|---|---|---|---|
| ends the limit | no | yes, for everything | yes, for packed modules | |
| change to the runtime | a setting | large | none | large |
| if a stale reference is overlooked | cannot happen | an error | wrong memory is written to; the search is meant to rule it out | |
| `return` and inner functions | yes | yes | yes | |
| done | exists | no | works as an experiment | not possible as it is |

## If B is taken up later

In this order, each step a branch of its own, to be looked at before the next:

1. Numbers that only go up, with the owner in the table; nothing is given back yet. Measure size and speed. It stops here if it does not fit the default profile.
2. The collector marks regions, and only reports what it *would* give back. Compare with option C's search, which is independent of it, in random programs.
3. Give back sites; then memory.

## Decision

26 December 2026: A and C stay. B is deferred until a demonstrated application requires it.
