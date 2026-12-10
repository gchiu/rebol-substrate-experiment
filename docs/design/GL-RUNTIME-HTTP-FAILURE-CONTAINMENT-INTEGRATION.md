# Integration note — SQLite reply containment

Date: 2026-12-10
Fix branch: `fix/runtime-http-failure-containment` (`ee509a6`)
Integration candidate: `integration/runtime-sqlite-reply-containment` (`0a9be27`, based on `66ebe33`)
Target: `design/gpk-2-acct-r` (the current canonical runtime + accounts baseline)
Status: **prepared; not merged. Merge only after independent acceptance.**

## What the candidate contains

Three commits on top of the independent acceptance baseline `66ebe33`:

| Commit | Content |
|---|---|
| `77a5777` | `glon_sqlite.c`/`.h`: cap an encoded reply at min(16,384 B, half the managed heap); return `sqlite/too-large` through the normal failure callback. |
| `7d71093` | Root-cause and evidence document. |
| `0a9be27` | SRS9 maximum-row acceptance and rebuild identity note. |

Also added:

- `tests/runtime-http-containment/oversize8k.glon` — application-independent 8 KiB constrained-profile reproducer.
- `tests/runtime-http-containment/httpserver.glon` — 63,624-byte row HTTP availability probe.
- `tests/runtime-http-containment/README.md` — build and run commands.

No application, scheduler, account, SRS or frozen S1 file changes.

## Verification on the integration candidate

Performed in `/var/tmp/glon-runtime-integration-candidate`:

```text
./check-frozen-s1.sh
OK: S1 substrate frozen at f90496c…; all frozen files unchanged.

constrained build + oversize8k.glon
50 × STEP-ERR, ok, DONE, exit 0, 0 halts

server build + httpserver.glon (port 9460)
50 × HTTP 500 on /big, then /ok = 200, process alive, 0 halts
```

The candidate applies cleanly by cherry-pick from `699961c`, `b91081f`,
`ee509a6` onto `66ebe33`.

## Merge procedure (after approval only)

```sh
cd /home/graham/repos/glon-acct-canonical   # or the canonical worktree
git fetch origin
git switch design/gpk-2-acct-r
git merge --no-ff integration/runtime-sqlite-reply-containment
```

Then:

1. `./check-frozen-s1.sh`
2. Build the deployment targets:
   `make glon MODULES=http,sec,sqlite,loop MEM_PROFILE=server`
3. Run the two runtime reproducers in `tests/runtime-http-containment/`.
4. Rebuild the accounts runtime binary and redeploy it with the existing
   `RUNTIME-DEPLOY-*` procedure.
5. Re-run the independent acceptance suites unchanged:
   `srs7/run_all.sh` and `srs8/run_srs8.sh`.
6. Record the new runtime binary SHA-256, `modules/web.glon` SHA-256 and the
   build profile in the deployment record.

## Why every Glon application inherits it

`glon_sqlite.c` is linked into every build that selects `MODULES=sqlite`.
Applications do not call the cap directly: `sqlite/step` returns
`sqlite/too-large` when a row is too large for the reply budget. Any application
that selects a larger row must paginate it or request fewer bytes. No
application source change is required for the containment to take effect.

## Rollback

Before merging, retain the current runtime binary and deployment record. To
roll back after merge, rebuild from the pre-merge commit and restore the
recorded binary; no database or application schema change is involved.

## Remaining limits

- The allocator still fail-stops on a genuine OOM; this fix prevents the known
  SQLite reply path from reaching it.
- The cap is policy: server 16,384 B, constrained 3,616 B. A legitimate row
  beyond the cap must be paginated.
- Independent acceptance has not yet been run on this integration candidate.
