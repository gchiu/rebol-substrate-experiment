# A second, faster backend for S1 (experimental)

`s1_fast.c` runs S1's instructions like the frozen `s1.c`, 1.5 to 1.6 times faster on the
cloud machine and 1.5 to 2.8 times on a Ryzen laptop (1.5 to 1.9 in Windows). **It replaces nothing.** `s1.c` is the
authoritative S1, byte for byte the frozen one, and `s1_fast.c` includes it: memory, layout,
assembler and `host()` are the frozen ones, and the frozen loop is still there as
`s1_run_frozen`. No opcode is added. Not merged, not pushed, not the default anywhere.

A program gets it by linking `s1_fast.c` in place of `s1.c`. For any makefile:

    make CC="$PWD/experiments/s1-fast/cc-fast" test

## What is the same

| | Rule | Where in `s1_fast.c` |
|---|---|---|
| `M[0]`, `M[1]` | right whenever anything can read them; a store to either works at once | `SYNC`, `FETCH`, `STORE` |
| Stack or code in the registers' cells (0 to 3) | one instruction at a time in the frozen text | `enter`, `low_literal` |
| Addresses outside M | the same | `PLAIN` |
| HOST 0 to 11 | done here; division by 0 or -1 goes to the frozen text, so a trap finds the same M | `BINARY`, `DIV`, `MOD` |
| HOST 12 to 15 and unknown ids | the frozen `host()` | `slow_operand_1` |
| Unknown opcodes | the frozen message, IP and return | `slow` |
| Used cells above the stack | the same values are left behind | every push writes M |
| Code that changes itself | nothing is remembered between instructions | |

What can differ: `M[0]` and `M[1]` are behind while it runs, so another thread or a
debugger stopping it in the middle would see old values. If a program pops the stack
past the end of M, or runs past it, C gives neither backend a meaning; tests found
no difference there either.

## Checked

| Test | Result |
|---|---|
| `state_diff.c`: random programs aimed at the registers, faults and self-changing code; all of M, the output and the signal | 100,629 programs, 0 differ (gcc -O0 and -O2, zig, both forms of dispatch) |
| The test itself: 7 mistakes put in on purpose | all 7 found |
| `lean-diff.sh`: the Lean 4 model of S1 (branch `research/glon-formal-verification`) | 24,507 programs and 28 from the frozen tests, 0 differ, in five builds, one with sanitizers |
| `check-step.py`: the careful path is the frozen text | same |
| `scripts/ci/native-suite.sh` | 33 of 35 steps pass on both; `conformance` and `file-inplace` fail on both |
| 18 View test targets | the same output on both; some fail on both here, where there is no window manager |

The model gives no meaning to overflow, division by 0, unknown HOST ids and accesses
that C leaves undefined. Those are compared with frozen S1 only. This is testing, not proof.

`file-inplace` expects a refusal that the root user does not get. `conformance`
ends in Glon's own `math overflow` at its fifteenth case, with frozen S1 as well.

## Speed

Best of 3, milliseconds, `cc -O2`, cloud machine. Same output from both.

| Program | Frozen | Fast | Times |
|---|---|---|---|
| fib 25 | 1,661 | 1,080 | 1.54 |
| Traffic, 25 cars, 300 steps | 2,985 | 1,855 | 1.61 |
| LaTeX to MathML, its tests | 47 | 30 | 1.55 |
| JSON, its J2 tests | 2,518 | 1,726 | 1.46 |
| DEFLATE, its unit tests | 122 | 77 | 1.57 |
| Patrol, the game's rules | 7,226 | 4,534 | 1.59 |
| Kaka, the game's rules | 2,136 | 1,374 | 1.55 |

On the laptop, in Linux: fib 25 4,867 to 1,756 (2.77), traffic 4,890 to 3,161 (1.55), LaTeX
101 to 47 (2.16).

On the laptop, in Windows, built with Zig, best of 2, **on battery**. A second run agreed
within about 4 %. Same output from both backends.

| Program | Frozen | Fast | Times |
|---|---|---|---|
| fib 25 | 3,748 | 2,197 | 1.71 |
| Traffic, 25 cars, 300 steps | 5,193 | 3,232 | 1.61 |
| LaTeX to MathML, its tests | 111 | 74 | 1.50 |
| JSON, its J2 tests | 4,809 | 2,838 | 1.69 |
| DEFLATE, its unit tests | 247 | 157 | 1.57 |
| Patrol, the game's rules | 15,105 | 7,818 | 1.93 |
| Kaka, the game's rules | 4,212 | 2,363 | 1.78 |

## Next

`../s1-aot`: native code from the same instructions, made ahead of time.

## Files

`s1_fast.c` the backend; `cc-fast` a compiler that puts it into any build; `state_diff.c`, `lean-diff.sh`,
`check-step.py` the comparisons; `build_apps.sh`, `bench_apps.py` the timings.
