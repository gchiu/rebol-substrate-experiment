# Iteration in Glon

**Status of this page.** It is a descriptive reference, checked against the
implementation and its tests. It adds no language rules. If it conflicts with
the [Alpha laws](laws.md), the laws win.

Glon has **no loop syntax**. Iteration is written in one of two ways:

- **Recursion.** This works in every build, including the browser
  (WebAssembly) builds behind this site. It is the only iteration in the Alpha
  language itself.
- **Library words.** These are ordinary Glon or `masm` words, loaded as
  optional libraries. Some of them, notably the constant-depth `loop` words,
  exist only on the native **development line**. That line is the GPK-2
  branches, not this site's Alpha runtime.

None of these words is an S1 primitive or an evaluator keyword. The reader
grammar has no iteration productions, and none is needed. A loop is a call to
an ordinary word followed by ordinary blocks, so the
[grammar reference](../grammar/) is unchanged.

## 1. What exists, and where

| Construct | Provided by | Available in | Return-stack depth | Status |
|---|---|---|---|---|
| Recursion through `func` and `either` | the evaluator | every build | one activation per level | Alpha, frozen |
| `loop/while cond body`, `loop/repeat n body`, `loop/range 'word lo hi body` | `modules/loop.glon` (TASK-ITER-1), `MODULES=loop` | native development builds that select it | constant | implemented and tested; **provisional** |
| `loop/for lo hi f`, `loop/collect lo hi f`, `loop/until f`, and `list/each`, `list/map` and others | `demo/shop/list.glon` (GLON-LIB-1) | development line, where the library is loaded | about log2 of the count | implemented and tested |
| `repeat n block` | `modules/task.glon`, `MODULES=task` | native development builds with tasks | one activation per iteration | compatibility word |

Notes:

- **This site's runtime.** The browser demos and the live primer run the Alpha
  runtime from the `glon-shop-g1a` branch. Those builds have none of the
  library loop words above, so write recursion there. The Alpha specification
  lists `each`/`foreach`, `while`, `repeat` and `loop` as deliberate
  non-features ([spec §9](spec.md); [laws §14](laws.md) lists
  `EACH`/`FOREACH`). That remains true of the Alpha language.
- **Development line.** The `loop` module is on the GPK-2 branches, for
  example `design/gpk-2-web-foundation` at `459fe812`. The source is
  [`modules/loop.glon`](https://github.com/gchiu/rebol-substrate-experiment/blob/459fe812103a33add7fc4d449383d391b9d270e0/modules/loop.glon).
  It is native-only (`TARGETS=native-cli`). It is not loaded by the
  constrained 64K map or by the WebAssembly builds.
  - The build requires it for the `sec`, `sqlite`, `net` and `web-auth`
    modules, because those use `loop/*`.
  - Its catalogue status is `provisional`.

## 2. Recursion (all builds)

A function calls itself, and `either` decides when to stop. Every example in
this section prints the result shown on both the Alpha runtime and the
development runtime.

**Programs that use `return` must be wrapped.** Put the whole program in one
outer block, `[ ... ]`. That is how canonical hosts run source: `func` and
`return` are recognised inside a block, not in unwrapped top-level source
([spec §1.2](spec.md), [§3.6](spec.md)). The examples are wrapped throughout.

```glon
[
sum-to: func [n] [ either = n 0 [ 0 ] [ + n sum-to - n 1 ] ]
print sum-to 10                     ;; 55

fact: func [n acc] [ either < n 2 [ acc ] [ fact - n 1 * acc n ] ]
print fact 10 1                     ;; 3628800

count: func [n] [ either > n 0 [ print n count - n 1 ] [ none ] ]
count 3                             ;; prints 3, 2, 1
]
```

### 2.1 Termination and depth

- **Termination.** A recursive function stops when `either` takes the branch
  that does not call it again. Nothing else bounds it, so a missing or wrong
  base case recurses until the return stack is exhausted.
- **Each level is a live activation.** It has its own context frame on the
  return stack.
  - There is **no tail-call elimination**. `fact` above is tail-recursive, but
    it still uses one activation per level.
- **Exhaustion is a machine fail-stop**, not a `SIN!`. `judge` cannot catch
  it, and the run ends: `** halted (no SIN!: a machine-level fail-stop)`
  ([laws §6a](laws.md)).
- **Measured depth** for the tail-recursive
  `down: func [n] [ either = n 0 [ 0 ] [ down - n 1 ] ]`:

  | Build | Deepest `down n` that completes |
  |---|---|
  | Alpha 64K reference build | 84 (the spec's "about 84 nested calls", [§7.3](spec.md)) |
  | Development line, `server-https` profile | 40 |
  | Development line, inside a task | 27 |

  - Wider frames (more parameters and locals) reduce these figures.
  - The task figure is from the TASK-ITER-1 measurements.
- **Recursion through `case`.** Each tested `case` clause allocates a closure
  and promotes the enclosing context to the heap. Recursion through functions
  that use `case` is therefore bounded by the heap, at about 25 levels
  ([spec §5.2](spec.md)).

### 2.2 Getting more iterations from recursion

Depth is the limit, not the number of calls. Split the range in half at each
level and the depth becomes about log2 of the count. Here 100,000 additions
run at a depth of about 17:

```glon
[
sum-range: func [lo hi] [
    either > - hi lo 1 [
        + sum-range lo + lo / - hi lo 2  sum-range + lo / - hi lo 2 hi
    ] [
        either = - hi lo 1 [ lo ] [ 0 ]
    ]
]
print sum-range 0 100000            ;; 4999950000
]
```

`list.glon`'s `loop/for` and `loop/collect` use this technique, and
`loop/until` doubles its run instead (§4).

### 2.3 Nesting

Nested iteration is mutual or nested recursion. Each function keeps its own
counter as a parameter:

```glon
[
rows: func [r] [ either > r 0 [ cols r 3 rows - r 1 ] [ none ] ]
cols: func [r c] [ either > c 0 [ print + * 10 r c cols r - c 1 ] [ none ] ]
rows 2                              ;; prints 23 22 21 13 12 11
]
```

The depth is the sum of the nesting levels. Here that is `rows` plus `cols`,
at most 2 + 3 activations deep.

### 2.4 Closures and context frames

- **Each recursive call has its own context.** A closure created inside the
  call captures that call's context. If the closure escapes, the context is
  promoted to the managed heap, and the closure and the activation then share
  one context ([spec §3.5, §7.5](spec.md)).
- **Each level's closure is separate.** Closures made at different levels see
  different variables.
- **Same-site recursion and bare blocks.** Two live activations of the same
  function share a site. A *bare block* that travels between them therefore
  resolves against the innermost one ([laws §3](laws.md)). Use a closure, not
  a bare block, when you need the values of a particular level.

## 3. The `loop` words (development line, `MODULES=loop`)

The implementation is
[`modules/loop.glon`](https://github.com/gchiu/rebol-substrate-experiment/blob/459fe812103a33add7fc4d449383d391b9d270e0/modules/loop.glon).
This section restates the normative comment at its head and the behaviour its
tests check.

| Word | Arguments | Meaning |
|---|---|---|
| `loop/while cond body` | two blocks | Evaluate `cond`. While its value is truthy, evaluate `body`, then `cond` again. |
| `loop/repeat n body` | integer, block | Evaluate `body` `n` times. `n` is read once; `n <= 0` evaluates nothing. |
| `loop/range 'word lo hi body` | word, integer, integer, block | For each integer `i` with `lo <= i < hi`, ascending by 1: assign `word` the value `i`, then evaluate `body`. |

**Common rules:**

- **Result.** Every loop word answers `none`. The results of `body`, and of
  `cond` apart from its truth, are discarded on every iteration.
- **Truth.** This is the same as for `either`: `none` and `0` are false, and
  everything else is true.
  - The truth value is the last value `cond` produced.
  - An empty `cond` block is false.
- **Evaluation in place.** `cond` and `body` are evaluated as `do` evaluates a
  block: in the caller's context.
  - The loop makes no new context and no activation for the body.
  - The calling function's parameters and locals are visible inside the body,
    and the body can assign them.
- **`loop/range` bounds.** The range is half-open, ascending, with step 1.
  `lo` and `hi` are read once.
  - The loop keeps its own counter. Assigning to `word` inside the body does
    not change which `i` comes next.
  - Overflow is impossible: `i + 1` is formed only when `i < hi`.
  - After the loop, `word` keeps the last value assigned. If `hi <= lo`, it is
    never assigned.

```glon
loop/repeat 3 [ print 7 ]                     ;; 7 7 7
n: 0 loop/while [ < n 5 ] [ n: + n 1 ]
print n                                       ;; 5
s: 0 loop/range 'i 0 5 [ s: + s i ]
print s print i                               ;; 10 4
t: 0 loop/range 'i 0 1000000 [ t: + t 1 ]
print t                                       ;; 1000000, at constant depth
loop/repeat 0 [ print 1 ] loop/repeat -2 [ print 2 ] loop/range 'q 5 5 [ print 3 ]
                                              ;; prints nothing
```

### 3.1 The index inside a function

`loop/range` assigns `word` exactly as a set-word assigns it at run time. On
the development line, set-words follow the GLON-VOCAB-1 rule. A set-word inside
a function is decided by the loader:

- a parameter or local of that function, or of an enclosing one;
- otherwise, a global defined at the top level of the **same source**;
- otherwise, a new local.

The local made by a set-word has its own word, written `'local/name`.

**The recommended form** declares the index as a local, then passes its local
word:

```glon
[
sum-sq: func [n] [ t: 0 k: 0 loop/range 'local/k 1 + n 1 [ t: + t * k k ] t ]
print sum-sq 10                               ;; 385
]
```

**Two mistakes give wrong answers silently**, without an error:

- **Declaring `k: 0` and then passing a plain `'k`.** The loop then assigns a
  different word from the one the body reads. `sum-sq 3` answers `0`, not
  `14`.
- **A top-level `k: ...` anywhere in the same source.** The function's `k:`
  then binds to that global, so `'local/k` names a different word.
  `sum-sq 3` again answers `0`.

At top level, and in a task body at top level, the index is a global and is
shared like any other global.

### 3.2 Termination and errors

- **Normal end.** The loop ends when `cond` is false, or when the count or the
  range is used up.
- **`return`.** Inside a function, `return` in the body returns from the
  function. The loop is abandoned.

  ```glon
  [
  first-over: func [lim] [
      j: 0
      loop/range 'local/j 0 100 [ either > * j j lim [ return j ] [ none ] ]
      -1
  ]
  print first-over 50                         ;; 8
  print first-over 100000                     ;; -1
  ]
  ```

- **A raised `SIN!`** unwinds out of the loop to the nearest `judge`. In a
  task, that is the task's own `judge`, so only that task ends.

  ```glon
  e: judge [ loop/range 'i 0 10 [ either = i 3 [ raise create-sin 'user 'stop i ] [ none ] ] ]
  print sin-arg e                             ;; 3
  ```

- **A flag.** A variable that `cond` reads and `body` clears:

  ```glon
  going: 1 m: 0
  loop/while [ going ] [ m: + m 1 either = m 4 [ going: 0 ] [ none ] ]
  print m                                     ;; 4
  ```

- **Cancelling a task.** `task-cancel` stops a looping task.
- **Wrong argument types.** A `cond` or `body` that is not a block, an `n`,
  `lo` or `hi` that is not an integer, or a `word` that is not a word, raises
  `SIN! 'type`. The SIN!'s id is the loop's name and its argument is the
  offending value:

  ```glon
  e: judge [ loop/repeat "x" [ ] ]
  print = sin-type e 'type                    ;; 1
  print = sin-id e 'loop/repeat               ;; 1
  ```

- **A managed block as `body`.** A block built at run time, for example by
  `reduce`, is not executable code. Passing one as `body` is a machine
  fail-stop, exactly as `do` of it is.

### 3.3 Nesting

Each loop has its own counter on the data stack, so loops nest to any depth
without using more return stack:

```glon
grid: 0
loop/range 'r 0 3 [ loop/range 'c 0 4 [ grid: + grid 1 ] ]
print grid                                    ;; 12
```

Give nested loops distinct index words. An inner loop over the same word
assigns it, and the outer loop then reassigns it from its own counter on its
next step.

### 3.4 Closures made inside a loop body

The body runs in the caller's context. That context is the **same one on
every iteration**, so a closure created in the body sees the variable itself,
not its value on that iteration:

```glon
[
f: func [x] [ i: 0 g: 0 loop/range 'local/i 0 3 [ either = i 0 [ g: func [] [ i ] ] [ none ] ] :g ]
h: f 1
print h                                       ;; 2: the final i, not the i at capture
]
```

To keep one iteration's value, make the closure in a helper function. Each
call of the helper has its own context:

```glon
[
mk: func [v] [ func [] [ v ] ]
f: func [x] [ i: 0 g: 0 loop/range 'local/i 0 3 [ either = i 0 [ g: mk i ] [ none ] ] :g ]
h: f 1
print h                                       ;; 0
]
```

### 3.5 Escape law: a body that uses locals stays in its function

A loop body that refers to a function's locals is a *dependent* bare block.
It may be used only while that function's activation is running, and only
from that activation ([laws §3](laws.md), [spec §6.3](spec.md)).

- **Write the loop where the locals are.** That is legal.
- **Do not pass such a block to a helper function that runs it.** The block's
  references cannot resolve under the helper's activation, and the run
  fail-stops.
- **Pass a closure instead.** The closure carries its context, so the helper
  can call it.

```glon
[
twice-block: func [b] [ loop/repeat 2 b ]
twice-fn: func [f] [ loop/repeat 2 [ f ] ]
g: func [x] [ n: x twice-fn func [] [ n: + n 1 ] n ]
print g 0                                     ;; 2
;; h: func [x] [ n: x twice-block [ n: + n 1 ] n ]   would fail-stop
]
```

A top-level block uses only globals, so `twice-block` works at top level.

The same law applies to tasks. A task body must not depend on an activation:
`spawn` raises `'escape 'transport` and creates no task ([laws §12](laws.md)).

### 3.6 Loops in tasks

A loop's state lives on its own task's data stack. A loop therefore suspends
and resumes with its task when the task yields, anywhere in `cond` or `body`.
It needs no nested `run-tasks`. A collection sees the loop's blocks as roots
of that task's stack.

```glon
[
spawn [ loop/range 'a 0 3 [ print + 10 a yield ] ]
spawn [ loop/range 'b 0 3 [ print + 20 b yield ] ]
run-tasks                                     ;; 10 20 11 21 12 22
]
```

This needs `MODULES=task,loop`. Both together fit only the `server-https`
memory profile. The 16K-code profiles keep 384 cells after `task.glon`.

## 4. The list library's loops (GLON-LIB-1)

`demo/shop/list.glon` is an optional library on the development line, used by
Glon/View and the Standard configuration. These words take a **function**
rather than a block:

| Word | Meaning |
|---|---|
| `loop/for lo hi f` | Call `f i` for each integer `lo <= i < hi`, in order. |
| `loop/collect lo hi f` | Return a new block of `f i` for each `lo <= i < hi`, at most 64 items. |
| `loop/until f` | Call `f` with no arguments until it answers a truthy value. |
| `list/each`, `list/find`, `list/filter`, `list/map`, `list/sort` | Iterate over a list. |

- **Depth.** These words are recursive, but `loop/for` and `loop/collect`
  halve their range, so the depth is about log2 of the count. `loop/until`
  doubles its run, so the depth is about 2 log2 of the number of steps.
- **Closures.** Because the function is a closure, it keeps its own lexical
  meaning wherever it runs.
  - A function written in place makes a few small heap objects on each call of
    the iterating word.
- **Name clash.** `loop/for` here differs from the `loop` module's
  `loop/range`. The two libraries load together without either replacing the
  other's words.

```glon
[
s: 0 loop/for 0 5 func [i] [ s: + s i ] print s          ;; 10
b: loop/collect 0 4 func [i] [ * i i ] print block-at b 3 ;; 9
n: 0 loop/until func [] [ n: + n 1 > n 6 ] print n       ;; 7
]
```

This was run with `glon demo/shop/block.glon demo/shop/list.glon program.glon`.

**Measured depth inside a task.** At 100,000 steps on `server-https`, the
return-stack headroom left for the body falls from 22 to 5 with `loop/for`,
and to 0 with `loop/until` (TASK-ITER-1). For long loops inside tasks, prefer
the `loop` module.

`task.glon`'s `repeat n block` is still recursive, with one activation per
iteration. It is bounded at about 40 iterations in the main world and 28 in a
task, and a block that uses the caller's locals fail-stops. It remains for
compatibility only.

## 5. Stack and memory behaviour

| Construct | Return stack | Data stack | Heap |
|---|---|---|---|
| Recursion | One frame per level, holding the context and continuation. Exhaustion is a fail-stop. | Arguments and results | None unless a closure escapes, which promotes the frame's context |
| `loop/while`, `loop/repeat`, `loop/range` | Fixed: the loop's own call plus one RUN-BLOCK at a time, whatever the number of iterations | The loop's arguments and counter, in the caller's stack. The body's results are discarded after each iteration. | The loop itself allocates nothing. The body allocates whatever it allocates. |
| `list.glon`'s `loop/for`, `loop/collect`, `loop/until` | About log2 of the count (`loop/until`: about 2 log2 of the steps) | Arguments and results | Closure calls make a few small objects; `loop/collect` allocates its result |
| `task.glon`'s `repeat` | One frame per iteration | Arguments and results | None |

- **The tested claim.** The TASK-ITER-1 suite checks that return-stack
  headroom is the same after 1, 1,000 and 1,000,000 iterations of the `loop`
  words. It runs in the main world, and in tasks that yield and force a
  collection on every step.
  - At acceptance of this page the suite passed on `459fe812`:
    `GLON_LOOP PASS (80 checks, 0 failures)` and
    `task-iter-test: PASS (constrained desktop-4m server-https)`.
- **Code space.** The `loop` module costs 778 code cells, and only when it is
  loaded. Selecting it changes no emitted runtime code.
- **Performance.** No speed comparison between the `loop` words and recursion
  has been measured. This page makes no performance claim.

## 6. How iteration is built on frozen S1

Frozen S1 has seven primitives: `LIT DUP DROP @ ! 0BRANCH HOST`. None of them
is a loop.

| Construct | How it is built from S1 |
|---|---|
| Conditional branch | `0BRANCH` itself. masm `ZBRANCH`, 2 cells. |
| Unconditional branch | A store into the memory-mapped instruction pointer: `LIT target LIT IP !`. masm `BRANCH`, 5 cells. |
| Call | Pushes a continuation on the return stack, then jumps. A fixed 21-cell sequence. |
| Exit | A fixed 17-cell sequence. |

Every construct is then built from these:

- **Recursion** is the evaluator's ordinary function call. A call pushes an
  activation with its context frame, and `either` evaluates the chosen block.
  No iteration-specific code exists.
- **The `loop` words are `masm` words.** A `masm` word is assembled from S1
  instructions when the library loads.
  - Each loop calls the evaluator's own `RUN-BLOCK` routine, the one `do`
    uses, through the masm symbol `CALL run-block`.
  - After each iteration it drops the results by moving the stack pointer.
  - It then branches backwards with `BRANCH`.
- **The change TASK-ITER-1 made.** It added one assembler symbol,
  `run-block`, to masm. It emits no runtime cells. S1, the generated runtime
  and the initial memory image are unchanged.
- **The `list.glon` words** are ordinary Glon recursion. One check is a
  `masm` word.

**Formal verification.** The GL-FV research branch proves, in a Lean model of
frozen S1, the exact results, step counts and termination of small S1 loops:
sum, sum of squares through a verified square contract, and a printing
countdown. These are proofs about the **model**, linked to the C
implementation only by differential tests. They do not cover the evaluator,
recursion through `func`, or `modules/loop.glon`.

## 7. Known limitations

- **No loop words in Alpha.** The Alpha language and the browser builds have
  no loop words. Their only iteration is recursion, bounded by return-stack
  depth (§2.1).
- **No tail-call elimination.** Tail-recursive functions still use one frame
  per call.
- **Exhaustion cannot be caught.** Running out of return stack ends the run;
  `judge` cannot catch it.
- **The `loop` module is provisional.** It is native-only and opt-in.
  - It costs 778 code cells.
  - With `task`, it fits only `server-https`.
- **Two names for a range loop.** `loop/range` (the `loop` module) and
  `loop/for` (`list.glon`) differ in name and in argument form.
- **The index trap.** Inside a function, the `loop/range` index must be
  declared and passed as `'local/i` (§3.1). The wrong form gives silently
  wrong results.
- **One context for all iterations.** Closures made in a loop body share the
  loop's context (§3.4).
- **Loop bodies cannot be handed on.** A body that uses a function's locals
  cannot be passed to another function to run (§3.5).
- **Missing words.** There is no `each`/`foreach` over blocks, no `break` or
  `continue`, and no descending or stepped range. Use a flag, `return`,
  `judge`, or arithmetic on the index.
- **No loop values.** The loop words answer `none`. Accumulate results in a
  variable.

## 8. Sources and tests

- **Normative.** [Alpha laws](laws.md) §3 (blocks and the escape law), §6a
  (SIN! and fail-stops), §12 (tasks) and §14 (non-features).
- **Descriptive.** [Specification](spec.md) §3.5–§3.7, §5.2, §7.3 and §9;
  [evaluation model](evaluation.md).
- **Implementation**, at `459fe812`:
  - `modules/loop.glon`, with the normative comment at its head;
  - `config/options/loop.option` and `config/libraries/loop.library`;
  - `modules/task.glon` (`repeat`);
  - `demo/shop/list.glon`;
  - in `r0_s1_runtime.c`: `RUN-BLOCK` and the masm `run-block` symbol;
  - `s1.c` (`asm_branch`, `asm_call`).
- **Tests.**
  - `make task-iter-test`, `make task-iter-cli-test`, `tests/task-iter/`
    (`loop_tests.c`, `loops.glon`, `tasks.glon`);
  - the GLON-LIB-1 list tests.
- **Example check.** Every example on this page was run on 2026-12-22 against
  two builds:
  - the Alpha runtime (`glon-shop-g1a` at `1573ddca`, `make glon`);
  - the development runtime (`459fe812`,
    `make glon MODULES=task,loop MEM_PROFILE=server-https`).

  The results are the ones shown. The section 2 examples gave the same output
  on both runtimes.
