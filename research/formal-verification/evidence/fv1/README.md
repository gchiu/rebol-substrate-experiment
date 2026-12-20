# GL-FV1 evidence

These are the results behind `../../GL-FV1-report.md`. Everything here is produced by the committed
harness. The large raw files (program images and per-program results) are not committed. They are
listed with their SHA-256 in `raw-results.sha256` and can be regenerated from their seeds.

## Determinism of the evidence [Measured]

Seed 1 (20,000 programs) was run twice, in separate runs (`run-s1` and `run-final`). The two runs
produced byte-identical files:

- the program image: `rand.img` begins `77b536c87a982f81`;
- the model results: `rand-model.res` begins `e37d26ca3ca9d051`;
- the C results, which were also identical across the -O0, -O2 and sanitizer builds: all begin
  `1a27d74d4a91`.

Regenerating a seed and comparing hashes against `raw-results.sha256` checks a reproduction.

## Files

| File | Contents |
|---|---|
| `runs/seed1-20000.summary.txt` | The full `run.sh` output for seed 1: encodings, corpus, random programs and the sanitizer probe. This is the final run. |
| `runs/seed1-20000.first-run-ub_probe.txt` | The sanitizer probe from the first seed-1 run, rerun after `ub_probe.py` gained its 20 s time-out. The original probe stopped on a program that never halts (unknown host id; C continues). |
| `runs/seed2-20000.summary.txt`, `runs/seed3-20000.summary.txt` | `run.sh` output for seeds 2 and 3. These runs predate the encodings step, which was added afterwards. |
| `runs/seed4-5000-clean-copy.summary.txt` | Seed 4, run from a clean copy of commit d62f0c23's files, built from scratch |
| `encodings.out` | The frozen assembler's output for the 9 code sequences. All match the Lean lists. |
| `frozen.sha256` | SHA-256 of the frozen `s1.c`, `s1.h`, `tests.c`, `adversarial.c` and `claims.c` used |
| `raw-results.sha256` | SHA-256 of every raw image, result and log file in the five runs |
| `axiom-audit.txt` | `lean Audit.lean` on the clean build: the axioms each theorem uses |
| `sumsq-expanded.log` | The SUMSQ full-expansion experiment, stopped by signal 15 |

## Measurements recorded from the session (not otherwise in files)

- **Clean `lake build`** of the model, runner and all proofs, 12 CPUs: 30.08 s wall time, 90.38 s CPU
  time, peak memory 1,758,920 kB.
  - Per module: `S1.Model` 0.7 s; `S1.Exec` 1.1 s; `S1.Derived` 21 s; `S1.Compose` 6.8 s; `Runner`
    0.5 s.
- **SUMSQ full expansion:** stopped by me after 218.39 s wall time, at a peak of 4,805,664 kB. The
  machine had about 410 MB available at that point.
- **`run.sh` duration with 20,000 programs:**

  | Run | Duration | Note |
  |---|---:|---|
  | seed 1, first run | 87.4 s | stopped at the sanitizer-probe time-out |
  | seed 2 | 37.2 s | |
  | seed 3 | 35.0 s | |
  | seed 1, final run with encodings | 48.9 s | |

- **Lean toolchain:** `lean-4.33.1-linux.zip`, 896,280,645 bytes, SHA-256
  `0376ac87487246b40dd077268c097e701f552e94c6d020d2373b50c7444fa22f`.
  - This equals the digest GitHub publishes for that asset on the `leanprover/lean4` release v4.33.1
    (published 2026-08-21), checked on 2026-12-21 with the GitHub releases API.
  - All 17,505 unpacked files match the archive's CRC32 values and sizes.

## Superseded

`out.juuX`, a 2,000-program seed-1 run made before the opaque `fitsB` change, is superseded by the
runs above. It is kept only in the local work directory.
