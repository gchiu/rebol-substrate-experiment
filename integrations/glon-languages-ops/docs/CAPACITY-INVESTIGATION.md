# Application capacity investigation (reconnaissance only)

Question: why can the classroom app take only "about three more top-level
functions", and what does that mean for future features? No refactoring was
done and no runtime limit was changed.

## Method
`capacity/probe_capacity.sh` starts the **production runtime** (glon-o2
196288e4…, web.glon) on copies of the app with padding inserted just before
`app/start`, on a loopback port with a throwaway database, and bisects the
largest padding that still loads. Four kinds of padding isolate each limit.

## Measured headroom (2026-12-23)
| Padding | Live app 9253d0c3 | login-01 candidate d52e395d | Error at first failure |
|---|---|---|---|
| A top-level `name: func [] [..]` | **3** | 3 | parse error `too_large` |
| B functions inside a nested `do [ ]` | **6** | **4** | resource error `site_table_full` |
| C top-level `name: 0` | 7 | 7 | parse error `too_large` |
| D global words inside a nested block | 109 | 109 | resource error `context_full` |

## Causes
1. **Outer block: 512 values per block** (parser, `r0_s1_runtime.c:1216`,
   `if (n >= 512) … TOO_LARGE`). The app is one block whose top level holds
   ~217 definitions (`name: value` = 2 values, `name: func [args] [body]` = 4)
   and 8 nested `do [ … ]` groups. 14–15 values remain: 3 functions or 7
   plain values. This is the "three functions" limit. It is a **parse-time
   per-block limit**, easily side-stepped by putting new code in a nested block.
2. **Function-site table: 640 sites** (`SITE_PARENT_CAP`, fixed at cell 32,024
   in every server profile; `server.profile SITES=fixed`). Every `func`
   literal in the source takes one site at parse time, nested or not
   (web.glon 12 + app 557 + runtime/library). **6 remain in the live app, 4
   after login-01.** This is the real limit: the app's style (continuation
   callbacks for every SQLite step) uses 5–20 function literals per endpoint.
3. **Global context: 512 words** (`GLOBAL_CAP=512`): 109 left. Set-words inside
   function bodies are globals here, so this also shrinks as code is added,
   but it is not the first limit.
Memory is not a limit: the app runs in 18–60 MB.

So the classification is: an **evaluator/runtime capacity limit (site table),
reached because of the application's structure** (one monolithic app in CPS
style). Not a memory limit, and not an S1 property.

## Options that leave frozen S1 unchanged
| Option | Gain | Cost / risk |
|---|---|---|
| a. New code in nested `do` blocks | lifts limit 1 only | none; does not help sites |
| b. Share repeated callbacks (e.g. 15 × `func [e] [ failure e ]`, 11 × finalize-on-error, 8 × `raise e`) through named helpers or small closure factories | up to ~60–80 sites (80 single-line callbacks are duplicates) | careful refactor of tested code; full regression needed |
| c. Split into two or three Glon processes behind the accounts Caddy by path (e.g. student API, teacher API, sync), sharing the SQLite WAL database | each process gets its own 640 sites, 512 globals; **also uses more than one CPU core** (see load test) | SQLite write contention needs busy-timeouts; deployment and monitoring of 2–3 units; moderate work |
| d. Runtime profile with a larger site table (`SITES=after-worklist` + `SITE_CAP`, as the desktop profiles 2,048–8,192 and the documented 1,024-site HTTPS variant do) | 1,024+ sites | **runtime change: separate approved experiment** under AGENTS.md; not done here |

## Implications for teaching features
- With 4 sites left after the login fix, **no new server endpoint of any
  size can be added** without option b, c or d. Small changes that reuse
  existing helpers (SQL text, parameters) still fit.
- The load test shows the same monolith is also the throughput limit (one
  core, ~7 signed-in requests/s). Option c addresses both; it is the
  recommended direction before further server-side features.
- Client-only features (lesson content, UI, offline behaviour) are unaffected.
