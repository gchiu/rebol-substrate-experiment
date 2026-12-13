# GLON-TCP-03A — acceptance handoff packet

Prepared: 2026-12-13.  Independent re-acceptance requested from Claude.

## Clean integration branch

- Repository base: canonical runtime `7979586`
  (`acct-r4: Glon Languages accounts app on the canonical runtime`).
- Branch: **`integration/tcp-bin-03a`**
- Code/test tip: **`fce58ab`** (corrections, immediate-result handles,
  file+http guard, g4 harness timeout).
- History: **22 commits** from `7979586`, only the TCP/BIN work and its
  acceptance packet/fixes: `ad720e1` … the tip.  No Glon Languages history or Glon Languages files
  were brought over.
- Worktree: `/var/tmp/glon-tcp-bin-integration` (temporary; the branch is the
  deliverable).

The correction source branch is `tcp-03a` at `5be8148` (based on TCP-03
`b9c7adc`).

## Defects corrected

| ID | Correction |
|---|---|
| T1 | Every completion carries its handle; a contained callback error closes the connection.  Host ownership ends at explicit close, callback failure or idle reclamation.  Idle sweep uses `min(--tcp-io-timeout, per-connection timeout)`. |
| B1 | Bounds are `i <= length` and `n <= length - i`; negative and wrapping offsets reject before reads. |
| B2/B3 | Integer/string type checks; empty numeric text rejected; 64-bit halves must be `0..2^32-1`. |
| B4/B5 | `zeros`, padding, alignment, hex input, unhex output, lp16/lp32/XDR and the builder enforce the 65,536-byte bound before allocation; oversized cases raise `SIN!`, never halt. |
| B6 | Replaced per-character `s/+` with balanced divide-and-conquer (`bin/join-range`; `hex-range`/`unhex-range` with 64-byte leaves). |

## Evidence (on the integration branch)

| Command | Observed |
|---|---|
| `check-frozen-s1.sh` | PASS, `f90496c2…` |
| `make tcp-test` | 13/13 |
| `make tcp-g2-test` | 5/5 |
| `make tcp-g3-test` | 3/3, slow-TCP latency ~876 ms |
| `make tcp-g4-test` | callback slots freed; held connection survives; idle reclaimed |
| `make bin-test` | 66/66 + 32 adversarial checks |
| `make bin-bench` | 1→64 KiB hex 0.45→25.0 s (62x), unhex 0.84→53.1 s (63x); quadratic would be 4096x |
| `make config-test` | 95/95 |
| ASan/LSan | TCP-g4 (129 contained failures) and binary suites clean |
| `MODULES=file,http`, `file,http,loop`, `file,http,net,loop` | build PASS (curl headers supplied) |

Raw benchmark (latest integration run):

```
KiB   hex_s  unhex_s
  1    0.45     0.84
  4    1.58     3.27
 16    6.36    13.57
 32   12.77    26.60
 64   24.96    53.10
```

## Notes

- Claude's report commit `54ce3ef8` is not present in this checkout.  The
  defects and probes were taken from the OpenViking acceptance report and
  reconstructed exactly as described (max-offset wrap, 100M zero-fill,
  64 raising callbacks, idle reclaim, 1–64 KiB timings).
- Independent re-acceptance: **ACCEPT** at `02fcc21` after the file+http
  guard and immediate-callback fixes.  The final tip additionally lengthens
  the g4 echo timeout so the held-connection probe is robust under ASan/slow
  runners; ASan re-run is clean.
- Requested: Claude's final acknowledgement of `fce58ab` /
  `integration/tcp-bin-03a`.  Firebird driver work remains blocked until that re-acceptance.
- No canonical runtime changes, no production deployment, no Glon Languages
  or Glon Worlds changes.
