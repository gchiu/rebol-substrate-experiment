# Issue #10 — unbound words, SIN! and judge

Focused regression scenarios for
`Investigate structured unbound-word errors and SIN!/judge propagation`.

Baseline: published W5.10 `ead5164b7b36857394f77cbb692f5149245b4636`.

## Run

Against the current baseline:

```sh
python3 tests/issue-10-unbound/run.py --glon ./glon --expect current
```

Against the corrected branch, the normal integrated target is:

```sh
make issue10-test
```

It runs the non-task scenarios on the constrained 64K reference build and the
task scenarios on a task-capable `server-https` build.

The same checks can be run manually:

```sh
# non-task scenarios on the constrained reference (MODULES=, default profile)
make glon MODULES=
python3 tests/issue-10-unbound/run.py --glon ./glon --expect fixed --group core

# task scenarios need room for task.glon
make glon MODULES=task MEM_PROFILE=server-https
python3 tests/issue-10-unbound/run.py --glon ./glon --expect fixed --group task
```

`--group all` is the default and needs the task-capable build. The constrained
profile cannot load `task.glon`: the unmodified W5.10 baseline already fails
with `masm code space exhausted`, so this is a pre-existing profile boundary,
not an issue #10 regression.

`current` records the published baseline and passes there. On the corrected
branch, `fixed` passes 14/14 with a task-capable build. The `fixed`
`get_judge` case uses the same value-mode `LOOKUP` check as WORD and GET-WORD,
so no separate prelude wrapper is needed.

## Scenarios

| File | Purpose |
|---|---|
| `shallow_judge.glon` | unbound executable word directly under `judge` |
| `nested_judge.glon` | unbound word after 20 nested calls under `judge` |
| `inert_block.glon` | a block containing an unbound word loads and is never executed |
| `literal_block.glon` | block loads with an unbound word; failure occurs only on `do` |
| `no_judge.glon` | unbound word with no enclosing judge |
| `getword_judge.glon` | `:mold` must not leak the raw lookup sentinel |
| `get_judge.glon` | prelude `get 'mold` must not leak the raw lookup sentinel |
| `recovery.glon` | ordinary SIN! caught after 40 calls; state and work continue |
| `nested_judge_sin.glon` | nearest-judge propagation through a helper |
| `bound_minus_one.glon` | a normal integer `-1` remains a valid bound value |
| `task_judge.glon` | an unbound word inside a task is caught by that task |
| `task_no_judge.glon` | task-run's judge records the unbound SIN! in `tasks/error` |
| `task_boundary.glon` | a main-world judge does not catch a task raise; `tasks/error` does |
| `task_control.glon` | an ordinary task SIN! is caught; main world continues |

## Baseline observations

- Executable-word miss: `[dump]` then `** halted (no SIN!: a machine-level
  fail-stop)`; no word name and no judge recovery.
- `:mold` and `get 'mold` produce the raw `-1` lookup sentinel; using that value
  as a word later reproduces the same fail-stop.
- Ordinary SIN! propagation, nested judges, task judges and post-catch recovery
  already work.
- A normal integer `-1` is distinct from the raw sentinel and still works.

No runtime files are modified by these tests.
