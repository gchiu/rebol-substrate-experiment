# ACCT-R4: memory and code budget of the account vocabulary

Measurement assets for GL-ACCT ACCT-R4. They are not wired into CI and
change no runtime code. Repeat them after R2 and R3.

| File | Purpose |
|---|---|
| `edu.glon` | Representative vocabulary. Accounts: scrypt N=16384, r=8, p=1; sessions as a SHA-256 hash of a token, with a CSRF value. Attempt and SM-2 review recording, with a progress upsert in one transaction. Teacher queries (class summary, student detail, difficult items) returning JSON. It is written in the continuation style of Worlds, over `sec/` and `sqlite/`. |
| `w.glon` | Workload. N students register, are enrolled (informed), log in and check their session. Each then records `r4/attempts` attempts and `r4/reviews` reviews. The teacher then logs in, reads the class summary and every student's detail, and a second teacher is refused one student's detail. Prints `M <phase>` markers and `R4_*` results. |
| `cfg30.glon` | 30 students, 40 attempts and 20 reviews each. |
| `cfg-year.glon`, `seed_year.py` | 12 months for 30 students (216,000 attempts, 144,000 reviews, 2,400 progress rows), followed by the teacher phase only. |
| `stamp.py` | Turns the `M` markers into per-phase times (median, p95, max). |
| `measure.patch` | Scratch instrumentation for glon.c, enabled by setting `R4_REPORT=1`. At exit it prints the loader peak, code, globals, symbols, sites, the deepest main return stack seen in any run (file or reply), the heap high water and the GC count. Apply it to a scratch copy only, never to the branch. |

## Running it

```sh
S=$(mktemp -d); git archive HEAD | tar -x -C "$S"; cd "$S"
git apply tests/acct-r4/measure.patch
make glon MODULES=http,loop,sec,sqlite MEM_PROFILE=server CFLAGS="-std=c17 -fwrapv -O2"
W=$(mktemp -d); cp modules/json.glon tests/acct-r4/{edu,w,cfg30}.glon "$W"; cd "$W"
R4_REPORT=1 stdbuf -oL "$S/glon" --io-root . --allow-file-read --allow-file-write \
    --host-bridge native json.glon cfg30.glon edu.glon w.glon | python3 "$S/tests/acct-r4/stamp.py"
```

Use `--host-bridge native`. In the source form, a 285-byte `CREATE TABLE` was refused, through its failure callback.

## Results on 8cadf512 (WSL2, x86-64, `server` profile)

The binary is `MODULES=http,loop,sec,sqlite`, with `json.glon`, `edu.glon` and the workload loaded.

| Resource | Used | Capacity | Notes |
|---|---|---|---|
| Code cells | 16,484 | 17,152 | 668 free. Runtime 12,945; libraries +2,325; `json.glon` +1,214. Application Glon uses no code cells. |
| Loader cells | 26,633 at peak | 500,000 | 5% |
| Globals | 242 | 512 | Libraries 121; json 73; `edu.glon` about 30; the driver 18 |
| Symbols | 547 | 1,024 | |
| Function sites | 196 | 640 | |
| Managed heap live after GC | 27,312 (workload), 53,568 (year detail) | 1,048,576 | The frontier reaches the cap and is collected (20 to 21 collections). |
| Deepest main return stack | 4,060 (year: 80-row detail), 3,036 (30-row summary) | 7,168 | About 20 cells per JSON array element |
| Peak RSS, workload | 33 MB | n/a | Includes scrypt's 16 MiB working buffer |
| RSS, HTTPS server, 32 workers | 9.5 MB idle; 26 MB (`-O0`) or 30 MB (`-O2`) after 960 requests (12 clients × 48 requests × 20 rounds) | n/a | 34 threads, 2.3 GB of virtual address space |

Phase times, in ms (median, or the single value where there is one run):

| Phase | `-O0` | `-O2` |
|---|---|---|
| Register (scrypt + 2 queries) | 73 | 58 |
| Login + session check | 104 | 74 |
| One attempt (BEGIN, insert, upsert, COMMIT) | 31 | 18 |
| One review | 17.5 | 11 |
| Class summary, 30 students | 362 | 222 |
| Student detail, 40 attempts | 39 | 23 |
| Class summary, 12 months | 466 | 309 (SQLite alone: 160) |
| Student detail, 12 months (80 lessons) | 694 | 364 |

A bare host round trip, such as `sec/time` or `sqlite/exec "SELECT 1"`, costs 0.8 to 1.0 ms of Glon evaluation. This cost does not depend on the profile: desktop-256k, large and server measure the same. gprof attributes 99% of the time to `s1_run`. Recording one attempt takes about 21 round trips (prepare, 6 to 7 binds, step and finalize, twice, plus BEGIN and COMMIT). With SQLite's default `synchronous=FULL` in WAL mode, the fsync at each commit adds about 3.4 ms on this disk.

## Rules the representative code had to follow

- Declare every global at the top level. In a function, a set-word for a global that doesn't exist yet makes a local. A later read of the unset global halts the machine without raising a SIN!.
- Walk row lists with `loop/while`. A recursive walk costs about 96 return-stack cells per row and overflows at about 70 rows.
- Set `json/max-items` (default 32, which applies to encoding as well as decoding). Paginate any list that can exceed about 150 elements.
- `sec/` allows one outstanding request; a second one raises `'sec 'busy`.
- An uncaught SIN! in a reply callback stops the CLI (`sqlite/reply callback failed`).
- Avoid the word `raw` as a parameter name: it doesn't parse.
- The loader ignores text after the first top-level block. An extra `]` silently truncates a file.
