# Runtime engineering issue — `glon_run` exhausts the persistent heap

Date: 2026-12-10
Status: **open runtime issue; not changed in the canonical runtime.**
Observed in the standalone WASM runtime built from `a4133ff6`.

## Symptom

The learner scheduler used the primer ABI:

```js
glon_run("sm2 reduce [0 250 0 0] 2 100")
```

Every call returned normally until call **4,083**, then the result became:

```text
** halted (no SIN!: a machine-level fail-stop)
```

No `SIN!` is raised; the WASM module remains unusable for further scheduling.
`tests/srs8/scheduler_limit.js` reproduces this with no learner code.

## Root cause

`glon_run` (standalone/glon.c) calls `r0_s1_show_run`, which:

1. copies the source into `progbuf`;
2. calls `r0_s1_parse`, allocating parsed cells and interning source words
   through `malloc`;
3. runs the persistent machine and formats the result.

The standalone `malloc` is a bump allocator over a **persistent 64 KiB heap**
(`static unsigned char heap[1 << 16]`). Only the separate host-argument arena
(`abi_heap`) is reset at each execution entry. The heap comment says it is
deliberately persistent because `dup_str`/the interner keeps symbol spellings
for the machine's lifetime. Repeated `glon_run` parses therefore consume the
same heap, about 16 bytes per run, until `malloc` returns NULL; parsing then
fails and the machine fail-stops. This is an allocation-lifetime defect in the
**runtime ABI**, not Glon language semantics, the scheduler policy or the
JavaScript binding.

## Proposed correction (not applied)

Preferred: give `glon_run` a **transient parse arena** separate from the
persistent interner heap, reset at every `glon_run`. The run's result is copied
to `resultbuf` as text; no parsed cells should survive the call.

If a separate arena is too invasive, add a runtime export
`glon_run_mark/glon_run_release` (or make `glon_run` save `heap_used` before
`r0_s1_show_run` and restore it afterwards once the result text is formatted).
The latter is only safe if a `glon_run` program cannot publish a word binding
that later calls depend on; that constraint should be asserted or documented.
`glon_call`/`glon_event` programs, which intentionally persist bindings, must
not use the transient path.

Tests to add in the runtime repository: 100,000 `glon_run` calls with stable
results and bounded heap; a run that interns a new word followed by a run that
does not; and a persistent `glon_load` program that must keep its symbols.

## Temporary application mitigation

`student/scheduler.js` caches the WASM module and library/scheduler source and
re-instantiates the **pure** scheduler instance every 3,000 calls. The old
instance is discarded; no page reload and no policy change. This is a
bounded workaround until the runtime issue is fixed. `tests/srs8/scheduler_100k.js`
demonstrates 100,000 calls, 34 boots, about 118 s and 75 MB RSS.
