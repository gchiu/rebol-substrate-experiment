# Permanent regression tests (GL-FV2-R)

These tests are **empirical**: they prove nothing. They keep the model's fault paths and the
comparison adapters honest. They were added after the independent statement review found that
`Runner.lean` had hidden a model defect (finding F1).

| Script | What it runs | Pass condition |
|---|---|---|
| `regress.sh REPO OUT` | the curated corpus of `regress_corpus.py` (below) | the model meets every expectation; every defined image agrees exactly with the frozen C at O0, O2 and with sanitizers |
| `witness_fv2.sh REPO OUT` | the Lean witness images of `Witness2.lean` and `Witness3.lean`, with code printed from the checked definitions | the model gives each theorem's status, exact step count, cells and output; halting images agree with C; on each fault image, C's first sanitizer report names the theorem's operation (ADD, SUB, MUL or NEG) |

## Corpus (`regress_corpus.py`)

| Ids | Class | Contents |
|---|---|---|
| 101–111 | defined | unknown opcodes: C's final IP (past the opcode) and C's message; opcodes −1, 8, MAX, MIN; after output; at 65000 and at the last cell; reached by a branch; IP = 1 and IP = 2 |
| 201–206 | defined | the Runner's rendering of PUTCHAR, PRINT and DUMP at the extremes |
| 301–302 | defined | `wrap.c`'s status inference: HALT at the last cell; HALT reached by a branch |
| 401–402 | divergent | unknown host ids: the model stops, C prints and continues (shown, not compared) |
| 501–513 | UB | the model's faults: IP = 0, ADD overflow, NEG of MIN, DIV and MOD of MIN by −1, DIV by 0, out of bounds, ALLOC overflow, push onto SP, @ with SP = 1, LIT with SP = 1 (push onto IP; 513, added in Phase 3 for R3). Each is run alone on the sanitizer build; UBSan cannot detect the unsequenced ones |
| 601–606 | defined | layouts the random generator does not produce: self-modifying code, stack overlapping code, SP inside the register block, @ and ! on RP and HP |
| 611–619 | defined | arithmetic at the representable boundary: ADD to MAX, SUB to MIN, MUL at 3037000499², MIN/1, MIN/2, MIN%1, C truncation of −7/2 and −7%2, NEG of MAX, ALLOC to exactly MAX |

## Expectations (`regress_check.py`)

Each image's expectation line holds, in order:

- the expected model status;
- the class;
- any number of checks:
  - `cell=A:V`: final cell A holds V;
  - `steps=N`: the model took exactly N steps;
  - `out=HEX`: standard output, in hex;
  - `err=HEX`: standard error, in hex.

Model status names are `halt`, `badop`, `fault:<kind>` and `fuel`.
