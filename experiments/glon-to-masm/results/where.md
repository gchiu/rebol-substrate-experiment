# Does newly loaded MASM run on S1, or as native code?

`modules/where.py`: the step of the traffic simulation, 200 steps, Linux. The answer is the same in all rows.

| back end | the step is | 200 steps | translated blocks in use |
|---|---|---:|---:|
| frozen S1 | evaluated | 664 ms | |
| fast interpreter | evaluated | 426 ms | |
| native | evaluated | 38.6 ms | 419 of 419 |
| frozen S1 | a loaded module | 15.9 ms | |
| fast interpreter | a loaded module | 9.99 ms | |
| native, built without the module | a loaded module | 3.52 ms | 351 of 419 |
| native, built with the module in it | a loaded module | **1.19 ms** | 472 of 472 |
| native, built with it, but loaded twice | a loaded module | 3.06 ms | 402 of 472 |

- **Newly loaded MASM is executed by S1, also in a native Glon.** Native code is made when a Glon is built (`../s1-aot`), and nothing in a running one makes any. The new code goes through the S1 interpreter that is inside
  the native build. Only what it shares with everything else (arithmetic with its checks, entering a function) is native. That gives 3.52 ms where native code for all of it gives 1.19 ms.
- That is still 11 times as fast as evaluating the same function natively, so loading a module pays in a native Glon too.
- Native code for a module is used only if the module is loaded in just the place, and with its tables in just the place, that it had when that Glon was built, since the code has these addresses in it. Loaded once
  more, it is somewhere else, and S1 executes it again. It is never wrong: a block is used only if the cells are those that were translated.
- `S1_AOT_REPORT=1` makes any native Glon say how many of its blocks are in use when it ends.

A module could be native wherever it is loaded only if its code had no addresses in it, or if code were translated in the running program, which is the native JIT proposal of its own.
