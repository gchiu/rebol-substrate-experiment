# tests/buf-g1 — GLON-BUFFER-01

`make buf-test` builds `MODULES=loop MEM_PROFILE=general` and runs `run.py`:

- `part1.glon` … `part4.glon`: 84 vector checks (load after `strings-ext`,
  `loop`, `bin`, `buf`; the parts share `bt/` state and are split because a
  block literal holds at most 512 values);
- `exhaust.glon`: keeps 64 KiB buffers live until the managed heap cannot hold
  another; records that this is a machine fail-stop, not a SIN!.

`make buf-bench` (`bench.sh <glon> [label]`) times `buf/hex`/`buf/unhex`
against `bin/hex`/`bin/unhex` and buffer building against `s/+` and the `bin`
builder; it is a measurement, not a gate.  See `docs/design/GLON-BUFFER-01.md`.
