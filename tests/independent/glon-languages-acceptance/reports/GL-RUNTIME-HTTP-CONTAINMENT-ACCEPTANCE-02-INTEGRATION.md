# GL-RUNTIME-HTTP-CONTAINMENT-ACCEPTANCE-01: integration candidate

This is the independent acceptance test of DeepSeek's integration candidate for the SQLite reply containment fix. It ran on 2026-12-11. The tester (Claude) is independent of the implementation. It follows `GL-RUNTIME-HTTP-CONTAINMENT-ACCEPTANCE-01.md`, which tested the fix commit 699961cc applied to a4133ff6.

| | |
|---|---|
| Candidate | `integration/runtime-sqlite-reply-containment` at **df12b5f7**, in the VPS working directory `/var/tmp/glon-runtime-integration-candidate` (clean) |
| Base | 66ebe33e |
| Commits | 77a57778 (fix), 7d71093f and 0a9be27f (evidence), df12b5f7 (integration note) |
| Documents read | `docs/design/GL-RUNTIME-HTTP-FAILURE-CONTAINMENT-INTEGRATION.md`; `viking://resources/glon/engineering-memory/runtime-sqlite-reply-containment.md` |

## Decision

**PASS for incorporating this correction into the SRS9 pilot candidate** (server profile, `MODULES=http,sec,sqlite,loop`). Two conditions carry over from the first acceptance:

1. **The SRS9 app must keep every stored row under the 16,384-byte reply cap.** The runtime now refuses a larger row cleanly. An account holding one, though, gets 500 on every history sync while its saves keep succeeding. DeepSeek reports a 14,336-byte maximum row for SRS9; the SRS9 app was not provided, so that is not verified here.
2. **Before any deployment, remove or repair the five over-cap test rows on staging** (`s8pgrow`, quarantined, and four rows of `s8state`).

**Not accepted for merging into the canonical runtime for all profiles:** D1 is still uncorrected (see below). The integration note and the engineering memory still state a 3,616-byte constrained cap. The real cap is 7,400 bytes, and 5,000–7,394-byte rows still halt the constrained profiles. This does not affect the pilot.

**The branches are not preserved on GitHub.** `git ls-remote origin` and the GitHub branch list contain neither `fix/runtime-http-failure-containment` nor `integration/runtime-sqlite-reply-containment`. Both exist only in VPS working directories.

## Identity

- 66ebe33e changes nothing outside `tests/independent/` compared with a4133ff6. The candidate changes only `glon_sqlite.c`, `glon_sqlite.h`, `tests/runtime-http-containment/` and two design documents. It does not touch the independent acceptance tests.
- The candidate's `glon_sqlite.c`/`.h` are identical to 699961cc. `glon.c`, `glon_http.c` and `modules/web.glon` are identical to the tree tested in the first acceptance ("C").
- **The candidate's binaries are byte-identical to that tree's:**
  - server `739ac340967cbfff…`;
  - constrained `213470c135f553e7…`.

  Both were built locally with `-std=c17 -fwrapv -Wall -Wextra -O2` from a `git archive` of df12b5f7. Every result of the first acceptance therefore applies to the candidate. The key ones were rerun on the candidate's own binaries anyway.
- **Frozen S1:** `s1.c`, `s1.h`, `tests.c`, `adversarial.c` and `claims.c` at df12b5f7 are identical to f90496c2.

## Results on the candidate's binaries

| Check | Result |
|---|---|
| Original failure | `oversize8k.glon`, constrained: a4133ff6 halts (`sqlite/reply: ** halted`); the candidate gives 50 × STEP-ERR, then exit 0 |
| Original failure, in the app | SRS8 app (`app9457.glon`) on a4133ff6 halts at a 64,424-byte history row (first acceptance). On the candidate (`runtime-containment/p1_app.py`): the server stays up; the other student's syncs and logins succeed; a fresh restore (`history=0`) gives 200. The grown account's history sync gives 500 from 19,344 bytes onwards (50 of 50 retries) |
| Controlled rejection and boundaries (server) | A 16,378-character value is read and 16,379 refused. Two fields totalling 16,383 encoded bytes are read; 16,385 refused. 63,624 refused. A small query afterwards succeeds |
| HTTP availability | `httpserver.glon` (63,624-byte row), 32 concurrent clients, 2 × 1,920 requests: every `/big` 500 and every `/ok` 200; server alive; VmHWM 28.6 MB; p95 0.06 s; no halts |
| Repeated failures | 10,000 refused 20,000-character reads plus 10,000 small reads: all complete; peak RSS 13.9 MB, the same plateau as in the first acceptance |
| Fragmented heap (server) | 35 or 38 kept 12,000-character rows: completes, with over-cap rows refused. 40 kept: halts after an 8,186-character row (`HP=1081344`), as on a4133ff6. General allocator exhaustion is unchanged and out of scope |
| Constrained profile | Rows ≤ 3,616 are read. **5,000 and 7,394 halt (D1)**. 7,395 is refused |
| Ordinary SQLite and existing runtime | `make sqlite-acceptance-test`, `sec-acceptance-test`, `web-forms-test`, `https-bridge-test` and `acct-r4-test` all PASS on the candidate tree (acct-r4 peak RSS 44.2 MiB) |
| Frozen S1 | Unchanged |

**Not run:** `config-net-test`, the five-platform matrix and Windows. When merged, the http and sqlite parity baselines (`ACCT_R1_HTTP_BASE`, `HC2_HTTP_BASE`) will move for builds that include sqlite, so they need the usual separate baseline commit.

## D1 (uncorrected)

`encode_row` uses `R0S1_HEAP_LIMIT - R0S1_HEAP_BASE`, the worklist and loader region, where it means the managed heap, `GC_HEAP_LIMIT - GC_HEAP_BASE`:
- **constrained:** the cap is 7,400 bytes against 7,232 managed cells;
- **constrained-notask:** the cap is 12,768 bytes;
- **desktop-256k and every larger profile, including server:** 16,384 bytes, correct.

The correction is `(GC_HEAP_LIMIT - GC_HEAP_BASE) / 2`. That gives the documented 3,616-byte constrained cap and leaves every larger profile unchanged.

## Corrections to the candidate's documents

- "Constrained cap 3,616 B": the actual cap is 7,400 bytes (D1).
- "Baseline 18820f2c halts": that baseline is 7979586 at `-O0`, not the runtime the pilot uses. The failure does reproduce on a4133ff6, as above.
- The rebuild identities recorded in DeepSeek's documents could not be reproduced (see the first acceptance). Source identity and the local byte-identical rebuild are the evidence relied on here.

## Before merge or deployment

1. Push `fix/runtime-http-failure-containment` (ee509a69) and `integration/runtime-sqlite-reply-containment` (df12b5f7) to GitHub.
2. Correct D1 and the documented cap on the integration branch. That is needed before a canonical merge, not for the pilot.
3. Remove or repair the five over-cap staging rows.
4. Run the SRS9 app on this runtime through the unchanged `srs7/run_all.sh` and `srs8/run_srs8.sh` (with `GLA_ALLOW_SERVER_CRASH=1` on staging). P1 should then fail cleanly with no server restart.
