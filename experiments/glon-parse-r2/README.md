# Glon PARSE R2 — Stage 2A–2E

A bounded Rebol 2 `parse` rule engine written entirely in Glon and running on
the frozen seven-primitive S1-7 CLI. The host only compiles/loads Glon sources
and captures output; it does not parse or match input.

## GPK-2 PA1: the string-parse library (2026-12-04)

`parse.glon` is catalogued as the **experimental** GPK-2 library
`string-parse` (`config/libraries/string-parse.library`), staged as
`glon-lib/string-parse.glon` by `make CONFIG=... config-build`. It is in no
preset and no validated library set. This file stays its canonical source.
The browser playground (`experiments/glon-parse-web/parse.glon`) keeps its
own, older copy and is unchanged.

**What changed: iteration only.** The engine scanned by recursion, once per
input byte, sequence element, alternative, repetition, charset pair, capture
record and rule-block element. On the `general` profile `some digit` stopped
the machine (an uncatchable return-stack stop) after 36 characters, and
`thru` after 48. PA1 rewrites those scans as `loop/while` loops: `p/find`,
`p/set?`, `p/seq`, `p/alt`, `p/repeat-loop`, `p/exact-loop`,
`p/bounded-loop`, plus `p/cap-get`, `p/find-bar` and `p/lookup`, whose
recursion grows with input or rule size between nesting checks. The rule
semantics are unchanged: all 151 checks pass.

- **Needs `modules/loop.glon`** (the `loop` feature), loaded after
  strings-ext. `make test` here loads it.
- **Long input.** Return-stack use no longer depends on input length: the
  lowest free return stack at a rule check is the same at 100 and 100,000
  characters. Inputs up to 100,000 characters are parsed from files on
  `general`. The 64K map's managed heap (7,232 cells) holds only about 2,000
  characters, so longer input stops there on memory, not on the stack.
- **Nesting is bounded, and catchable.** Rule nesting (a rule inside a rule,
  named or recursive rules) still recurses. `p/rule` raises
  `SIN! parse too-deep` when the depth passes `p/depth-limit` (100), or when
  the free return stack (`p/rs-free`, a read-only `masm` read of RP - SP)
  falls below `p/rs-reserve` (1,024 cells). One nesting level uses at most
  540 cells between two checks (measured over nine rule shapes). The
  machine's own guard stops about 140 cells above the floor. The reserve
  covers both, plus the raise.
- **Usable nesting is shallow.** One level costs about 530 to 1,700 cells
  depending on the rule shape. Measured through the native `glon`, the
  deepest match from the top level ranges from 3 levels on constrained
  (`some` inside alternatives) to 10 (a plain recursive rule), and from 2
  to 7 on general. Called from 20 levels of a script's own recursion it is
  2 to 7 and 1 to 3. `make config-string-parse-test` reports the measured
  depth per shape and profile.
- **Speed.** The interpreter is slow on rules of many alternatives. Two
  measurements, both on `general` with `-O2`:

  | Environment | Named ten-alternative rule (`some digit`) | Charset rule |
  |---|---|---|
  | Developer laptop, WSL2 on `/mnt/d`; in-memory input, budget probe | about 7 ms per character (10,000 in 69.7 s) | about 0.6 ms (10,000 in 6.4 s) |
  | GitHub `ubuntu-24.04` runner; file input, real `glon` (run 47259615472) | about 3 ms (10,000 in 30.4 s, 100,000 in 303 s) | about 0.3 ms (100,000 in 30.9 s) |

  The ratio, about ten to one, is the same in both. On the laptop the loops
  cost about 25% more than the recursion did on the same input.
- **Names.** The engine's temporaries (`p-res`, `p-r`, `p-pos`, ...) are
  function locals because no global of those names exists when `parse.glon`
  is loaded. A library loaded *before* it that defines such globals would
  break it; none of the catalogued libraries does.
- **Cost** (after strings-ext and loop): code 58, loader 5,573, globals 55,
  symbols 124, sites 36.
- **REBOL 2.7.8 evidence is historical.** The 127 oracle results below were
  recorded in November 2026 with the binary and are used as fixtures (the
  expected values of the 151 checks). No fresh REBOL run was made for PA1:
  the binary is not in this tree.

## Rule representation

No textual Rebol rule parser is included. Rules are ordinary Glon DATA built
with `reduce` (literal Glon blocks are code, so strings must be produced by
`reduce`). The encoding is:

| Glon data | Meaning |
|---|---|
| `"literal"` | literal string; case-insensitive by default |
| `[ ... ]` | sequence |
| `[ a 0 b ]` | ordered alternatives (`0` is the separator) |
| `[ 1 rule ]` | `some` (one or more) |
| `[ 2 rule ]` | `any` (zero or more) |
| `[ 3 rule ]` | `opt` (zero or one) |
| `word` | named rule in the flat registry |
| `end` / `none` | not implemented in Stage 1 |

Stage 2 adds encoded operator blocks (used inside sequences; a sequence
needs a nested block for each operator):

| Glon data | Meaning |
|---|---|
| `[ 4 ]` | `skip` one byte |
| `[ 5 "target" ]` | `to` literal target; leaves it unconsumed |
| `[ 6 "target" ]` | `thru` literal target; consumes it |
| `[ 7 ]` | `end` |
| `[ 8 descriptor ]` | charset; descriptor is a byte string of `[lo hi]` pairs |
| `[ 20 n rule ]` | exact numeric repetition |
| `[ 21 min max rule ]` | bounded numeric repetition |
| `[ 9 'name rule ]` | `copy` capture (Stage 2D) |
| `[ 10 'name rule ]` | `set` marker (unsupported in R2 string parse) |
| `'none` | zero-length success rule; no consumption |

Stage 2 charset matching is case-sensitive, matching the R2 oracle. `to`/`thru`
currently require a literal string target, not an arbitrary rule. Numeric
repetition skips intervening whitespace; zero-length rules cannot satisfy a
positive count. `copy` stores a source slice in the Glon capture log; `set` is
rejected because Rebol 2.7.8 does not support it in string rules (it is a block
parse operation).

The registry is a flat data block `[ name rule name rule ... ]`. Example:

```
digit: reduce [ "0" 0 "1" 0 "2" 0 "3" 0 "4" 0 "5" 0 "6" 0 "7" 0 "8" 0 "9" ]
digits: reduce [ 1 'digit ]
rules: reduce [ 'digit digit 'digits digits ]
x: p/parse rules "101" 'digits
```

`p/parse` (default), `p/parse-all`, and `p/parse-case` return `1`/`0` only when
the whole input is consumed. `p/match*` returns `[success position]` so partial
matches and trailing input can be observed. The default mode skips intervening
ASCII whitespace between patterns, as documented for Rebol 2; `/all` does not.
Case-insensitive literal matching is the default; `p/parse-case` enables ASCII
case sensitivity.

## Commands

```
make
make test
# or
bash test.sh
```

The suite runs in separate native processes because the test data/code must fit
the 64K machine. It consists of **151 checks across thirteen groups** (`A`–`E`
Stage 1; `F1`/`F2` Stage 2A; `G` Stage 2B; `H` Stage 2C; `I1`/`I2` Stage 2D;
`J` Stage 2E).

## Compatibility status

Stage 2A–2E are implemented to the verified extent and all **151/151 local
checks** pass. Representative native process measurements including CLI/library
startup (`/usr/bin/time -v`): Stage 2A F groups **2.33 s / 2.18 MB**, Stage 2B G
**0.16 s / 2.05 MB**, Stage 2C H **0.07 s / 2.05 MB**, Stage 2D I1 **0.13 s /
2.18 MB**, I2 **0.08 s / 2.05 MB**, Stage 2E J **0.16 s / 2.18 MB**. These are
smoke measurements, not parse benchmarks.

- literal matching, default ASCII case-insensitivity and `/case`;
- sequences, ordered alternatives, nested blocks;
- `some`, `any`, `opt`;
- named rule references and recursive named rules;
- complete success, partial/trailing input, failure positions;
- default whitespace skipping and `/all`;
- zero-length repetition guards;
- `skip`, `to`, `thru`, `end`;
- exact/bounded numeric repetition and charset ranges;
- charset case sensitivity and charset repetition.

Rebol 2 reference: the REBOL/Core Users Guide, chapter 15 “Parsing”
(<https://www.rebol.com/docs/core23/rebolcore-15.html>), plus the genuine
REBOL/Core **2.7.8.4.10** Linux x86-64 binary (`rebol-core/rebol`) under WSL.
`make oracle` runs `r2-oracle.r` (42 Stage 1), `r2-stage2-oracle.r` (54
Stage 2A–2C), `r2-capture-oracle.r` (16 Stage 2D) and
`r2-stage2e-oracle.r` (15 Stage 2E) probes: **127 total**. All comparable
boolean outcomes and capture values match. `ahead` and `not` are not available
in R2 string parsing and are documented as unsupported; `set` remains an R2
error/Glon `unsupported-set` case. Rebol 3 was not used as an R2 oracle.

Stage 2A–2C implement `skip`, `to`, `thru`, `end`, exact/bounded numeric
repetition, and minimal range/member charsets. Stage 2D implements `copy` with
a Glon capture log; `set` is unsupported because R2 2.7.8 rejects it in string
rules. Still not implemented: textual Rebol rule syntax, `|` as a word, `none`,
block parsing, general charsets/bitsets beyond the minimal pair descriptor,
general R2 actions, and full `/all`/`/case` surface syntax. `p/parse` is the Glon
API, not a native `parse` primitive.

R2-verified semantics: alternatives are ordered with no re-entry after a
successful branch (`E6` matches R2). Leading whitespace is accepted; trailing
whitespace after a literal is rejected. `some` can consume trailing whitespace
when it ends at input end. `some ""` is false; `any ""` is false on nonempty
input and true at end. These outcomes match the R2 binary and avoid infinite
repetition. The textual rule dialect and the unimplemented operators remain
Stage 2 work, not claimed compatibility.

## Proof of execution

`parse.glon` contains the matching, sequence/alternative control flow,
repetition and named-rule lookup. `parse-tests-*.glon` are Glon data/programs;
there is no host parser, regex, PEG library, or precomputed result. The only
masm helpers are the safe value-tag read used to distinguish strings/blocks
from rule words and (PA1) the read-only return-stack headroom read `p/rs-free`.

The full matrix, oracle translation note, and corrected deviations are in
`COMPATIBILITY.md`.

## Limits / next obstacle

Stage 2A–2E are an encoded, bounded subset, not full Rebol 2. The next
compatibility obstacle is the textual rule dialect/parser, general actions and
block parsing; those should be introduced incrementally with the same data
format and R2 oracle comparisons, without adding VM features. `set` and
`ahead`/`not` have no R2 string-parse semantics to implement and remain
explicit unsupported cases. No Stage 3 was started.
