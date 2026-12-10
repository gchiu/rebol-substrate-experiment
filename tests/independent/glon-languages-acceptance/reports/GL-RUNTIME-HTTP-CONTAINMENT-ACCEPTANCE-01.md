# GL-RUNTIME-HTTP-CONTAINMENT-ACCEPTANCE-01

This is the independent acceptance test of DeepSeek's runtime correction for the SRS8 pilot blocker P1: an oversized SQLite reply halts the server. It ran on 2026-12-11. The tester (Claude) is independent of the implementation.

| | |
|---|---|
| Branch | `fix/runtime-http-failure-containment` (VPS worktree; not on GitHub) |
| Fix | `699961cc` (`glon_sqlite.c`, `glon_sqlite.h`) |
| Evidence | `b91081f9`, `ee509a69` (docs, reproducers) |
| DeepSeek's record | `viking://resources/glon-languages/gl-runtime-http-failure-containment-01.md` |

## Decision

**PASS for the SRS9 pilot candidate (server profile), on these conditions:**

1. **Apply `699961cc` to a4133ff6; do not merge the branch.** The branch is based on 7979586, the R4 commit. That base predates the runtime the pilot already depends on: request isolation (0c7f0efe), the bounded-stack form decoding (63cace6d and 9c88eb59) and a4133ff6. Merging the branch head as it stands would drop those fixes. The patch applies cleanly to a4133ff6, and that combination ("C" below) is the one tested here.
2. **The application must bound stored rows (SRS9).** The runtime fix keeps the server up. On its own, though, it leaves an account whose history row has grown past 16,384 bytes permanently unable to sync its history (500 on every sync), while the app goes on accepting saves that make the row bigger.

**Not ready to merge into the canonical runtime for all profiles** until defect D1 is corrected. It does not affect the server profile.

| Requirement | Result |
|---|---|
| Independent rebuild | Done. Three trees from `git archive`: A = a4133ff6 (staging runtime); B = branch head ee509a69; C = a4133ff6 + `699961cc`. All built `-O2`, for the server and constrained profiles. B and C have identical `glon_sqlite.c`/`.h`. DeepSeek's recorded binary hashes could not be reproduced (see "Identity") |
| Original failure, baseline | Reproduced: constrained 8 KB row on A halts; SRS8 app on A halts at a 64,424-byte history row |
| Oversized replies, corrected | Contained on server, desktop and general profiles. **Not contained on constrained profiles (D1)** |
| Boundaries and multiple fields | Exact at 16,384 encoded bytes |
| Fragmentation | Replies above 16 KB are now refused cleanly. Allocator exhaustion still halts both builds at about 45% live heap (out of scope; see below) |
| Repeated rejections | No leak and no termination (10,000 rejected replies; 3,840 HTTP requests from 32 clients) |
| Ordinary SQLite | Works; the existing suites pass |
| Existing applications and profiles | Pass; constrained profiles: see D1 |
| Frozen S1 | Unchanged |
| Row-size compatibility | Rows of 16,385 to about 58,000 bytes become unreadable. On staging only 5 rows are affected, all on test accounts |
| Reply path versus general allocator exhaustion | Distinguished; see "What the fix does not cover" |

## Defects in the correction

**D1. The constrained profiles' cap is computed from the wrong region and is larger than their whole managed heap.** `encode_row` uses `R0S1_HEAP_LIMIT - R0S1_HEAP_BASE` as the "managed heap". That region is the worklist and loader heap above the managed heap. The managed heap is `GC_HEAP_LIMIT - GC_HEAP_BASE`.

| Profile | Managed cells | Region used | Effective cap | Halts (C build) |
|---|---|---|---|---|
| constrained | 7,232 | 14,800 | **7,400** (README says 3,616) | rows of 5,000–7,394 characters halt; 7,395 is refused |
| constrained-notask | 7,232 | 25,536 | **12,768** | 5,000–12,762 halt; 12,763 is refused |
| desktop-256k | 65,536 | 153,104 | 16,384 | none; 16,378 read, 16,379 refused |
| desktop-1m, desktop-4m, general, large, server, server-https | ≥ 262,144 | ≥ 240,000 | 16,384 (clamped) | none |

DeepSeek's constrained reproducer passes only because its 8,192-byte row is above the mistaken 7,400 cap. The correction is to use `(GC_HEAP_LIMIT - GC_HEAP_BASE) / 2`. That gives 3,616 on constrained and leaves every other profile at 16,384. The server profile, which the pilot uses, is unaffected.

**D2. DeepSeek's evidence used an older baseline.** Its "baseline binary" is 7979586 built at `-O0`, not the staging runtime. DeepSeek's README notes that its server-profile HTTP baseline returned 200. Here too, a4133ff6 reads a 63,624-byte row on an empty heap (960/960 × 200). The server-profile failure needs heap occupancy. It is reproduced below with the SRS8 app itself.

## Tests and results

### Original failure and the corrected reply path

- **DeepSeek's `oversize8k.glon` (8,192-byte row, 50 reads, then a small read):**
  - constrained: A halts (`sqlite/reply: ** halted`); B and C give 50 × STEP-ERR, then `ok`, exit 0;
  - server: every build reads the row, because 8 KB is not oversized there.
- **SRS8 app (`app9457.glon`, build srs8-06) on a local server-profile runtime** (`runtime-containment/p1_app.py`): student A grows one history row by 40 events per save; student B syncs between rounds.
  - **A, baseline:** stored row 57,984 bytes, still read. At 64,424 the sync returns 500 and the server halts in `sqlite/reply`, followed by `service drain failed`. From then on, every request from every student fails. This is P1 exactly.
  - **C, fixed:**
    - the server stays up through 12 rounds and 50 further syncs;
    - B is never affected; logins work;
    - A's fresh restore (`history=0`) returns 200.
  - **But** from 19,344 bytes (round 2) onwards, every history sync for A returns 500, while A's saves keep succeeding and growing the row. The 16,385–57,984-byte range was readable on the baseline and is now unreadable.

### Boundaries and multiple fields (server profile; `runtime-containment/gen_reply_tests.py`; 3 reads each)

Sizes are text lengths. A single text value encodes as length + 6 bytes.

| Query | A (a4133ff6) | C (fixed) |
|---|---|---|
| 100, 8,186, 8,187, 16,377, **16,378** | read | read |
| **16,379**, 16,384, 20,000, 32,768, 57,978, 57,984, 63,618, 63,624, 65,529, 65,530 | read | refused |
| 70,000 | refused (the existing 65,536 limit) | refused |
| two fields of 8,186 (16,383 encoded) | read | read |
| two fields of 8,187 (16,385 encoded) | read | refused |

Every refusal reaches the error callback, the statement finalizes, and later reads succeed.

### Heap fragmentation (server profile)

N single-string rows of 12,000 characters are fetched, every other one is kept alive, and then rows of 100 to 63,624 characters are read three times each.

| Rows kept alive | A | C |
|---|---|---|
| 20, 30, 35 (240,000–420,000 cells) | all read | ≤ 16,378 read; larger refused; completes |
| 38 (456,000) | **halts after reading a 32,768-character row** | completes; larger rows refused |
| 40–50 (480,000–600,000) | **halts after an 8,186-character row** | **halts after an 8,186-character row** |

Keeping every row alive instead, both builds hold 70 × 12,000 characters and halt at 80. This shows that a STRING! costs about one cell per byte. The halts at 40–50 come from fragmentation: less than half the heap is live, yet an allocation fails.

The dumps (`IP=4216`, `HP=1081344`) show the failure happens in evaluator code inside the callback, after the row was delivered. The runtime still labels it `sqlite/reply: ** halted`. So **that label does not prove that the reply string itself caused the failure.** It appears for any allocation failure during a SQLite callback. The staging crash dumps carry the same `HP=1081344` signature.

### Repeated rejections (server profile)

| Run | Peak RSS |
|---|---|
| 30 rejected 20,000-character reads + 30 small reads | 6.5 MB |
| 3,000 rejected + 3,000 small | 13.8 MB |
| 10,000 rejected + 10,000 small | **13.8 MB** |
| for comparison, 3,000 accepted 16,000-character reads + 3,000 small | 14.1 MB |

There is no growth beyond the normal heap plateau, and no statement finalization failed.

**HTTP** (DeepSeek's `httpserver.glon`, 63,624-byte row; `runtime-containment/http_hammer.py`, 32 concurrent clients alternating `/big` and `/ok`, two rounds of 1,920 requests each):
- **A:** 1,920 × 200 per round. The baseline reads the row on an empty heap.
- **C:** each round, 960 × 500 on `/big` and 960 × 200 on `/ok`. The server stays alive, VmHWM is 28.6 MB after both rounds, and p95 latency is 0.06 s.

### Existing suites and profiles (tree C)

| Suite | Result |
|---|---|
| `make sqlite-acceptance-test` | PASS |
| `make sec-acceptance-test` | PASS |
| `make web-forms-test` | PASS |
| `make https-bridge-test` | PASS |
| `make acct-r4-test` (accounts app) | PASS, peak RSS 44.2 MiB |

- **Builds:** constrained, constrained-notask, desktop-256k and server all build `-O2`, with no new warnings.
- **Frozen S1:** `check-frozen-s1.sh` gives OK at f90496c2. All five frozen files are identical to f90496c2, both in the branch head and in tree C.
- **Not run here:** config-net, the CI matrix and Windows. The http and sqlite parity baselines (`ACCT_R1_HTTP_BASE`, `HC2_HTTP_BASE`) will move for builds that include sqlite.

### Row-size compatibility on staging (read-only; `runtime-containment/row_sizes.py`)

There are 7,060 lesson rows across 159 accounts. Only 5 encode to more than 16,384 bytes when every column is selected:
- `s8pgrow` (quarantined), at 64,541 bytes;
- four rows of DeepSeek's `s8state` test account, at 26,920–34,491 bytes.

The largest genuine-student row is under 7,200 bytes. The cap affects no real student. Those test rows will return 500 on any history sync under the fix.

## What the fix does not cover

- **General allocator exhaustion remains a fail-stop.** Any allocation the non-moving heap cannot satisfy still halts the whole server. That includes a reply under 16 KB, the app's own page assembly (sync pages up to 60,000 bytes) and any other evaluator allocation. In the fragmentation test this happened with under half the heap live. The fix only removes single replies over 16 KB as a trigger. The SRS8 acceptance figures (peak glon RSS 47 MB, 10,000-review accounts) suggest the pilot's working set is well below that level, but no test here proves a margin. This is an allocator property, out of scope as instructed.
- **Storage growth:** the server-side history union is still unbounded in the SRS8 app. Bounding it is the SRS9 app's half of P1. DeepSeek reports 40-event, 7,000-byte segments and a 14,336-byte maximum row, plus a repair tool. **The SRS9 app and repair tool were not available for this test and are not verified here.**

## Identity

- **Reproduced:** sources `git archive` of ee509a69 (B) and of a4133ff6 with `699961cc`'s `glon_sqlite.c`/`.h` diff (C). DeepSeek's worktree is clean at ee509a69.
- **My builds** (`-std=c17 -fwrapv -Wall -Wextra -O2`, WSL2, system SQLite):
  - A server `5296d55337a4bca1…`, A constrained `39b3274d4dd22e79…`;
  - B server `48286c7822176e4e…`, B constrained `14d7da3a8fc59027…`;
  - C server `739ac340967cbfff…`, C constrained `213470c135f553e7…`.
- **Not reproduced:** DeepSeek's recorded binaries (`18820f2c…`, `e11e7c69…`, `bf95cdbf…`) could not be matched. Rebuilding on the VPS with DeepSeek's SQLite headers and default flags gave `e1bd861f…`, `f224e2a8…` and `1b26d865…`. The binary now in the worktree is `d726e78c…`, which matches none of the recorded hashes. The `.text` sections differ even with debug information stripped. The difference is probably the build path, which the binary embeds. These hashes are not evidence for or against the source; the source identity above is what this test relies on.

## Test location

`tests/independent/glon-languages-acceptance/runtime-containment/`:
- `gen_reply_tests.py`: generates the boundary, fragmentation and leak programs;
- `p1_app.py`: P1 against the accounts app on a chosen runtime;
- `http_hammer.py`;
- `row_sizes.py`.

The reproducers in DeepSeek's branch (`tests/runtime-http-containment/`) were used unchanged.
