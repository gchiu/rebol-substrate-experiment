# GL-SAFETY0 standalone reproductions

These files reproduce the runtime-safety findings on the authoritative Glon
runtime branch `development/glon-worlds-w5.10` at
`f9a4bb10540de72dd5d847b0c30aa0ee4f8e0b26` (runtime source at
`dd235b2b5811058b9660dcab3d4f23f0b56cf344`). They are standalone investigation
artefacts; they do not change the runtime.

## Build a native binary

From the repository root:

```sh
make glon MODULES=
```

For the M1 task stack check, build a task-enabled profile:

```sh
make glon MODULES=task MEM_PROFILE=server-https
cp glon /tmp/glon-task
make glon MODULES=          # restore the constrained minimal binary
```

## Run the reproducible inventory

```sh
python3 research/runtime-safety/repro/run_repros.py --observe
# with the task binary optional:
python3 research/runtime-safety/repro/run_repros.py --observe --task-glon /tmp/glon-task
# include ASan/UBSan on the C probes:
python3 research/runtime-safety/repro/run_repros.py --observe --sanitize
```

Each `.glon` case is run in an isolated child process with a timeout; the
runner writes generated sources and compiled probes to a temporary directory.
`--observe` prints the observed behaviour and exits 0; without `--observe` the
runner exits 1 if any case does not meet its intended safe expectation (the
current arithmetic and prelude-block defects will therefore fail until fixed).

## Case groups

- **arithmetic**: `judge [ <operation> ]` wrappers that expect a catchable
  structured `SIN!` (`sin? e` outputs `1`). On the current baseline:
  - `/ 1 0` terminates the process with `SIGFPE`;
  - `+ max 1`, `- min 1`, `* max 2`, `0 - min` and `min / -1` silently wrap;
  - `judge` does not catch any of these.
- **malformed**: non-integer operands (`STRING!`, `NONE`) are untagged and
  treated as numbers; `judge` does not see an error. `print "A"` prints a
  payload-derived integer before continuing.
- **stack**: unbounded recursion in the main world ends in a clean fatal
  `halted (no SIN!: a machine-level fail-stop)`, not a signal and not a caught
  `SIN!`. `task_stack_judge.glon` (run with `--task-glon`) shows the M1 task
  path where stack exhaustion is a catchable `SIN!`.
- **heap**: managed-heap exhaustion (raw allocator path and ordinary literal
  allocation) halts cleanly with exit 1 and no signal; `judge` cannot catch it.
- **loader**: generated 35×500-byte literal source exceeds the loader heap and
  ends with `resource error: loader_exhausted`; `loader_oom_probe.c` checks
  `kind=3`, `R0_NONE`, and restored loader-heap pointer under ASan/UBSan.
- **library**: `block-at`/`block-len` are raw `masm` helpers in
  `jupyter/prelude.glon`; malformed type or huge out-of-range index reads
  arbitrary memory (including `SIGSEGV`).
- **raw**: `raw`/`masm` cases are recorded as observed unsafe trapdoor
  behaviour: raw `MOD` by zero (`SIGFPE`), out-of-bounds `@`/`!` (`SIGSEGV` or
  unchecked reads), raw `HOST_ALLOC` ignoring the managed-heap limit, and a raw
  push loop between guard checks. `s1_boundary_probe.c` probes the frozen S1
  host switch directly with raw 64-bit cells (`-fwrapv`); it is distinct from
  the higher-level tagged Glon integer payload range.

## Individual runs

Each file under `cases/` can also be run directly:

```sh
./glon research/runtime-safety/repro/cases/arithmetic_overflow_add.glon
./glon research/runtime-safety/repro/cases/stack_overflow_main.glon
```

Expected current results and the full defect inventory are in
`../GL-SAFETY0-report.md`.
