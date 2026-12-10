# Runtime SQLite reply containment: independent tests

These are the tests for GL-RUNTIME-HTTP-CONTAINMENT-ACCEPTANCE-01; see `../reports/`. They exercise a built `glon`, independent of DeepSeek's reproducers in `tests/runtime-http-containment/`, which were also run unchanged.

| Script | Purpose |
|---|---|
| `gen_reply_tests.py OUT REPEAT FRAG_N FRAG_LEN QUERY...` | Writes a Glon program. It optionally fragments the heap (FRAG_N rows of FRAG_LEN characters, every other one kept alive), then prepares, steps and finalizes each query REPEAT times, printing `Q i ROW len` or `Q i ERR`. Run it with `glon --host-bridge native --io-root DIR --allow-file-read --allow-file-write OUT` |
| `p1_app.py RUNTIME_DIR BINARY APP_DIR WORK ROUNDS` | Runs the accounts app (`APP_DIR/app9457.glon`) on a runtime tree's binary, at 127.0.0.1:9455, without Caddy. Student A grows one history row by 40 events per round while student B syncs. The script reports server liveness and each student's status codes |
| `http_hammer.py N` | 32 concurrent clients, alternating `/big` and `/ok` N times each, against `tests/runtime-http-containment/httpserver.glon` on port 9460 |
| `row_sizes.py` | With `GLA_DB` set, reports the encoded size of every stored lesson row, read-only |

Generator notes for Glon:
- a string literal inside a plain block is an unevaluated `mk-string` form, so the query list uses `reduce`;
- `length` is the STRING! length word, and applying it to a block halts the machine, so the query count is emitted as a constant.
