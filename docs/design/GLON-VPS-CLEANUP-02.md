# GLON-VPS-CLEANUP-02 — VPS disk utilisation and artefact retention audit

Date: 2026-12-15 (UTC)
Status: **approved Phases 1 and 2 executed on 2026-12-15; Phase 3 explicitly
NOT undertaken.** The original audit/proposal is retained below as the approved
inventory; execution results, actual recovery, skipped items and outstanding
requirements are in section 8.

## 1. Executive summary

- Root filesystem `/dev/sda1` is 40G, **36G used (94%), 2.4G available**.
- `/tmp` is a 987M tmpfs, 213M used (22%), not on the root filesystem.
- Memory: 1.9GiB total, ~1.3GiB used, ~0.6GiB available; swap 1.4GiB used.
- Inode use is low (25%).
- No deleted-but-open files were found in `/proc/*/fd` (0 files).
- The audit found **~13.74 GiB (14.75 GB decimal)** of candidate space in
  Phase 1 + Phase 2, excluding database backups and live data:
  - **Phase 1 — Safe to remove: 6.72 GiB (6,881.4 MiB)**
  - **Phase 2 — Archive or publish before removal: 7.02 GiB (7,186.4 MiB)**
  - Optional Phase 3 (only web subtrees inside old account backups, preserving
    every DB/app/log): another **1.53 GiB (1,569.9 MiB)**.
- If Phase 1 + Phase 2 are approved and executed, root usage should drop from
  ~36G to ~22–23G (~56–58% of 40G) with ~17–18G free. The exact result will
  be verified before and after each batch.
- **No clean-up item includes the live pilot-10 classroom/database, genuine
  student data, current previews, production rollback roots, OpenViking,
  active sessions, or protected OpenCode/independent-acceptance work.**

## 2. Live/active dependency map (must remain)

| Path | Size | Why it is active/depended on |
|---|---:|---|
| `/var/tmp/glon-card-accounts-stage` | ~3.9G | Live accounts service `glon-accounts-staging.service` (9455) and Caddy `glon-accounts-caddy.service` (9456); live web, genuine DB, backups, candidate-pilot-10 (9470/9476 active). Live DB SHA-256 `5f30000f…`, mtime 2026-12-14 08:07:21. |
| `/var/tmp/glon-card-accounts-stage/candidate-pilot-10` | 323M | Active staging candidate backend 9476 and Caddy 9470. |
| `/var/tmp/glon-account-management-01-preview` | 311M | Current account-management 01A preview on loopback 9496/9497 (Caddy pid 3403390, Glon pid 3403389). |
| `/var/tmp/glon-srs9-runtime` | 940K | Runtime binary `glon-o2` and `web.glon` used by live, candidate, preview and tests. |
| `/var/tmp/glon-fsi-vocab-01-preview` | 307M | Current vocabulary/pronunciation preview, Caddy 9481 and Python server 9482. |
| `/var/tmp/glon-fsi-stage` | 210M | Active FSI authoring/test stack (Glon 9445, Caddy 9446, Python 9447); referenced by live classroom Caddy `/api/authoring/*`. |
| `/var/tmp/glon-fsi-intermediate-preview` | 116K | Active transient Caddy unit `glon-fsi-preview.service` on 9466; references `/var/tmp/glon-fsi-preview-current`. |
| `/var/tmp/glon-fsi-preview-current` → `/var/tmp/glon-fsi-preview-releases/20261210-fsi28-complete-01` | — | Active preview content; releases retained by AGENTS.md. |
| `/var/tmp/glon-fsi-preview-releases` | 3.2G | Retained FSI preview release/rollback set per AGENTS.md. |
| `/var/tmp/glon-fsi25-complete` | 240M | Retained FSI25 milestone per AGENTS.md. |
| `/var/tmp/glon-prod-release-20261207T185932Z` | 114M | Active production rollback/service root (port 8482, PID 957752). |
| `/var/tmp/glon-servernew2` | 164K | Active production service IO/DB directory (PID 957752). |
| `/home/graham/glon-languages` | 2.0G | Active production website/data/private DB/11 retained web backups/backups. |
| `/var/tmp/fb5` | 136M | Active Firebird 5.0.4 server PID 2799384 (port 3051) runs its binary from here. |
| `/var/tmp/glon-firebird-wire-02` | 62M | Active `python3 /tmp/fbproxy.py` cwd (PID 2802608, port 3052) and active Firebird worktree branch. |
| `/tmp/fbproxy.py` | 2.5K | Running helper script PID 2802608. |
| `/home/graham/scratch/claude-srs9.uYZu` | 6.7M | Active monitor PID 1439314 (`sh monitor.sh`, log updating). |
| `/home/graham/.local/share/opencode` | ~191M | Active OpenCode database/WAL/snapshots for current session (`opencode.db` 147M + WAL 17.8M at audit); do not remove. |
| `/home/graham/.local/share/opencode/opencode.db` | 154M (sparse/apparent 148M) | Current OpenCode session store; active process PID 3227680/700083. |
| `/home/graham/.cache/opencode` | 11M | Active `opencode-pty` binary and runtime cache (PID 3227884). |
| `/home/graham/.config/opencode` | 64M | Active OpenCode runtime dependencies. |
| `/home/graham/.nvm/versions/node/v24.22.3` | 1.7G | Active Node/OpenCode/Claude toolchain; active opencode binary path. |
| `/home/graham/.cache/ms-playwright/chromium-1255`, `chromium_headless_shell-1255`, `ffmpeg-1013` | 414M+282M+5M | Current Playwright 1.65.2 chromium runtime used by tests. |
| `/tmp/glon-accept-baseline` | 46M | Protected independent acceptance baseline worktree per AGENTS.md. |
| `/var/tmp/opencode-archive-20261210` | 736M | Protected archive per AGENTS.md until all unpushed commits are exported. |
| Active detached/orphan test server `/var/tmp/acct-mgmt-smoke-ob_tackk` | 400K | PID 3305751 cwd `/var/tmp/acct-mgmt-smoke-ob_tackk/io`, port 9494. Not a disk target; review/stop separately only with approval. |

Active user units: `glon-accounts-caddy.service`, `glon-accounts-staging.service`,
`glon-fsi-preview.service`. Root Caddy runs as PID 1181096 (`/etc/caddy/Caddyfile`;
not read/edited). No root service, Caddy config, database or file was changed.

## 3. Phase 1 — Class 1: Safe to remove (estimated 6.72 GiB)

These candidates have no unique source/records, no live process/cwd/service/
Caddy dependency, and are reproducible or regenerable. Sizes are `du -sk`
allocated blocks converted with 1 MiB = 1024 KiB (not apparent size).

| Exact path | Size | Purpose / last use | Dependency check | Published / reproducible | Recover (MiB) |
|---|---:|---|---|---|---:|
| `/var/tmp/emsdk` | 1,459.0 MiB | Old Emscripten SDK 3.1.69 checkout (not current pinned 6.0.9; docs target `~/emsdk`); mtime 2026-12-03 | No process cwd/maps, service or Caddy route | Upstream `emsdk` commit `471fcfa`; clean tracked tree; ignored downloads reproducible via emsdk install/activate. No unique project source | 1,459.0 |
| `/home/graham/.cache/ms-playwright/chromium-1148` | 549.0 MiB | Old Playwright 1.49 Chromium (revision 1148); mtime 2026-11-30 | No running browser; `.links` refers only to archived Playwright under protected `/tmp/opencode/android-scroll` | Browser binary reproducible from Playwright CDN; current tests use 1255 retained | 549.0 |
| `/home/graham/.cache/ms-playwright/chromium_headless_shell-1148` | 308.1 MiB | Old Playwright 1.49 headless shell; mtime 2026-11-30 | Same as above | Reproducible; current 1255 retained | 308.1 |
| `/home/graham/.cache/ms-playwright/ffmpeg-1010` | 4.9 MiB | Old Playwright ffmpeg; mtime 2026-11-30 | None | Reproducible; current `ffmpeg-1013` retained | 4.9 |
| `/home/graham/.cache/ms-playwright/webkit-2388` | 255.4 MiB | WebKit browser bundle from Playwright install; mtime 2026-12-11 | No repo test launches WebKit; no process | Reproducible from Playwright; not referenced by current tests (only chromium) | 255.4 |
| `/var/tmp/fb-src` | 187.6 MiB | Upstream Firebird source clone used for research (mtime 2026-12-12); active runtime uses `/var/tmp/fb5` and `wire-02` | No process cwd/maps; no service/Caddy | Clean upstream `FirebirdSQL/firebird` clone at `master`; all refs remote-contained; no unique commits | 187.6 |
| `/home/graham/repos/glon-worlds-clean` | 434.5 MiB | Full clean clone of `rebol-substrate-experiment` at `development/glon-worlds-w5.10`; mtime 2026-12-03 | No process cwd/service/Caddy; no worktrees | `git status` clean; all local refs reachable from `origin/development/glon-worlds-w5.10`; reproducible clone | 434.5 |
| `/home/graham/scratch/gpk1-r0.mu8iW6` | 433.9 MiB | Temporary gpk1 checkout/clone (mtime 2026-12-10, branch `main`, only 332 worktree deletions, no modified/untracked content) | No process cwd/service/Caddy | All commits reachable from `origin/main`; source preserved on GitHub; reproducible clone. Unique blocks are its 401.8M pack | 433.9 |
| `/home/graham/.nvm/versions/node/v24.22.3/lib/node_modules/@opencode/cli/node_modules/@opencode/cli-linux-x64-baseline-musl` | 261.4 MiB | Unused OpenCode optional platform payload (musl baseline) | Not active; active opencode uses `cli-linux-x64` hardlinked to `bin/opencode.exe` | Reinstallable from npm; no unique source/data | 261.4 |
| `/home/graham/.nvm/versions/node/v24.22.3/lib/node_modules/@opencode/cli/node_modules/@opencode/cli-linux-x64-musl` | 261.4 MiB | Unused OpenCode optional platform payload (musl) | Same | Reinstallable from npm | 261.4 |
| `/home/graham/.nvm/versions/node/v24.22.3/lib/node_modules/@opencode/cli/node_modules/@opencode/cli-linux-x64-baseline` | 262.5 MiB | Unused OpenCode optional platform payload (baseline) | Same | Reinstallable from npm | 262.5 |
| `/home/graham/.npm` | 66.0 MiB | npm/npx package cache and `_npx` installs | No service/process depends; npx Playwright 1.65.2 is also installed at `/var/tmp/pw` and cache is regenerable | Package cache, regenerable | 66.0 |
| `/home/graham/.cache/pip` | 20.0 MiB | pip HTTP cache | None | Regenerable cache | 20.0 |
| `/var/cache/apt` | 91.9 MiB | APT binary/package index cache (`pkgcache.bin`, `srcpkgcache.bin`; archives dir nearly empty) | System cache; no service depends on cached files | Regenerated by apt/apt-cache | 91.9 |
| `/var/lib/apt/lists` | 92.7 MiB | APT package lists | System package metadata | Regenerated by `apt update`; reproducible from configured repos | 92.7 |
| `/var/log/journal/35ed23d6e4fb440d9297d7ae03fcdec2/system@03900fc1123d463193f56530bb1b64eb-0000000000000001-000661542ed012a0.journal` | 24.0 MiB apparent | Archived system journal from 2026-12-06 | Not active; current `system.journal`/`user-1000.journal` retained | Regenerable log; keep recent active journal | 24.0 (allocated) |
| `/var/log/journal/83fb8e33163b4313bac3472e42704f91/system.journal` | 8.0 MiB apparent | Old July journal (mtime 2026-07-07) | Not active | Regenerable log; preserve current journal | 8.0 (allocated) |
| `/home/graham/git-backups/glon-worlds-integration-2026-11-30.bundle` | 382.6 MiB | Duplicate historical bundle; Nov 30 | No process/service | `list-heads` has the same 105 commit/tag entries as retained sibling `rebol-substrate-experiment-2026-11-30.bundle` (difference only pseudo HEAD/worktree labels); all objects exist in retained repos/remote refs. Retain one bundle | 382.6 |
| `/home/graham/.wine` | 771.4 MiB | Standard Wine prefix (DLLs/programs only; no project files >5M; mtime 2026-12-03) | No process, no repo Makefile/test/doc reference to `.wine` or Wine Windows workflow | Wine prefix can be recreated with `wineboot`/package if Windows testing resumes; no unique source/records | 771.4 |
| Clean published worktrees in `/home/graham/repos` (detailed below) | 611.5 MiB | Old clean worktree checkouts; last commits Nov 28–Dec 1 (no dirty files) | No process cwd (except excluded `glon-worlds-w3`); no service/Caddy | All clean and HEAD reachable from origin remote refs; remove with `git worktree remove` (branches/objects remain in main repos) | 611.5 |
| Clean published worktrees in `/var/tmp` (detailed below) | 395.1 MiB | Completed runtime/tcp/buffer/issue10/acct-r4 checkouts; last use Dec 6–13 | No process cwd/service/Caddy; Firebird active server uses `wire-02`, not these | All clean and HEAD reachable from remote or documented bundle; see row details | 395.1 |
| `/var/tmp/glon-p10-rehearsal.vfMu` + `.hqGA` | 7.3 MiB unique (apparent 309.7 MiB each) | Dec-14 pilot-10 deploy rehearsal trees; hardlinked to live stage web | No process/service | Rehearsal copies; only 3.5 + 3.8 MiB unique blocks after retained hardlinks; documented in pilot-10 report | 7.3 |

**Clean published worktrees — `/home/graham/repos` (use `git worktree remove`):**
`glon-acct-canonical` 48,832 KiB / 47.7 MiB; `glon-c2-view` 49,960 / 48.8;
`glon-c3-1` 56,292 / 55.0; `glon-http-hang` 45,372 / 44.3;
`glon-site-cap` 50,112 / 48.9; `glon-worlds-h1` 45,428 / 44.4;
`glon-worlds-integration` 50,252 / 49.1; `glon-worlds-pwa` 50,212 / 49.0;
`glon-worlds-pwa1` 45,432 / 44.4; `glon-worlds-static-shell` 45,596 / 44.5;
`glon-worlds-w5.7a` 47,508 / 46.4; `glon-worlds-w5.7b` 45,684 / 44.6;
`glon-worlds-w561-pwa` 45,456 / 44.4. Total **626,136 KiB = 611.5 MiB**.
All are clean; their head commits are reachable from `origin/*` refs. Keep
`/home/graham/repos/glon-worlds-w3` (50M) because it is an active shell cwd
(PID 27946).

**Clean published worktrees — `/var/tmp` (use `git worktree remove`):**
`acct-r4-bundle-worktree` 75,584 KiB / 73.8 MiB (`origin/archive/acct-r4-provisional`);
`glon-buf-review` 49,664 / 48.5 (HEAD `9afbbba` published; untracked `glon-o2`
2.7M is a reproducible compiled binary); `glon-issue10` 66,332 / 64.8
(`origin/pr/issue10-unbound`); `glon-runtime-http-containment` 49,700 / 48.5
(`origin/fix/runtime-http-failure-containment`);
`glon-runtime-integration-candidate` 49,884 / 48.7
(`origin/integration/runtime-sqlite-reply-containment`);
`glon-tcp-bin-integration` 50,164 / 49.0 (`origin/integration/tcp-bin-03a`);
`glon-firebird-crypto-01` 63,216 / 61.7 (exact commit `8bf9c16` is
`refs/heads/design/firebird-crypto-01` on GitHub). Total **404,544 KiB = 395.1 MiB**.

**Small `/tmp` safe cache only (tmpfs, not root):** `/tmp/.bun-1000-*`
(`.so`/`.node`, Nov 28, 34.7M total, no open fd/process) and
`/tmp/node-compile-cache` 2.7M are regenerable safe removals (~37.4M), but do
not reduce `/dev/sda1` usage. Keep `/tmp/glon-accept-baseline`, `/tmp/opencode`
(active symlinks to archive), `/tmp/fbproxy.py` (active), and other `/tmp`
evidence unless separately reviewed.

**Hardlink note:** `/home/graham/repos/glon-host-import` and
`/home/graham/scratch/gpk1-lineage.C6uYKs` report ~429M/421M independently, but
their 400M Git packs have multiple hard links shared with the retained
`/home/graham/repos/rebol-substrate-experiment`; their truly unique blocks are
only ~8.6M and ~1.4M respectively. They are therefore **not** meaningful
large-space candidates and are retained. The old Playwright/browser copies are
separate inodes (not hard-linked).

## 4. Phase 2 — Class 2: Archive or publish before removal (estimated 7.02 GiB)

These must not be deleted until the indicated small records/patches/branches
are archived or published. In many cases only a large static web subtree is
removed; genuine databases, apps and logs are retained in place.

| Exact path | Size | Purpose / last use | Dependency check | Archive/publish requirement | Recover (MiB) |
|---|---:|---|---|---|---:|
| `/var/tmp/pw-browsers` | 699.8 MiB | Duplicate current Playwright 1255 Chromium/headless browser tree; mtime Dec 9 | No process/browser running; `tests/srs7/README.md:31` still documents `PLAYWRIGHT_BROWSERS_PATH=/var/tmp/pw-browsers` | Update/document tests to use `~/.cache/ms-playwright` (same revision already there), confirm no suite needs this path, then remove; browser reproducible | 699.8 |
| `/var/tmp/w510-ci-fix` | 435.8 MiB | Full Git clone/worktree-like copy of glon-worlds W5.10, mtime Dec 3; contains untracked `fib-timing` ELF 212K | No process/service/Caddy; origin is local `file:///home/graham/repos/glon-worlds-base` | Head commit reachable from retained glon-worlds-base/GitHub `origin/development/glon-worlds-w5.10`; archive/hash or verify `fib-timing` build artifact then remove; reproducible clone | 435.8 |
| `/var/tmp/patchtest` | 211.1 MiB | Static `web/` tree from Dec-8/9 patch experiment | No process/service/Caddy | Archive any unique web diff/manifest; source/rules live in Git/design records; then remove static copy | 211.1 |
| `/var/tmp/accessible-patchtest` | 211.1 MiB | Static `web/` tree from accessibility patch experiment | Same | Same | 211.1 |
| `/var/tmp/selective-patchtest` | 239.3 MiB | Static `web/` tree from selective replay experiment | Same | Same | 239.3 |
| `/var/tmp/glon-selective-replay` | 239.3 MiB | Static `web/` tree from selective replay experiment | Same | Same | 239.3 |
| `/var/tmp/acct-r4-languages-staging` | 135.0 MiB | Dec-6 ACCT-R4 staging tree (web 132M + synthetic 45K DB/app/log) | No active process/Caddy | Archive non-web app/DB/log/manifest; web reproducible from recorded release; remove web/old staging copy | 135.0 |
| `/var/tmp/acct-r4-languages-staging2` | 135.1 MiB | Second Dec-6 ACCT-R4 staging tree | Same | Same | 135.1 |
| `/var/tmp/acct-r4-stage-verify-20261207T010243Z` | 135.0 MiB | Dec-7 stage verification tree | Same | Same | 135.0 |
| `/var/tmp/acct-r4-release-verify-20261207T010243Z` | 135.7 MiB | Dec-7 release verification tree | Same | Same | 135.7 |
| `/var/tmp/glon-languages-acct-r4-canonical-stage` | 135.0 MiB | Dec-7 canonical staging tree | Same | Same | 135.0 |
| `/var/tmp/glon-languages-acct-r4-pilot-stage` | 135.1 MiB | Dec-7 pilot staging tree | Same | Same | 135.1 |
| `/var/tmp/glon-languages-acct-r4-patchcheck` | 135.0 MiB | Dec-7 patch-check tree | Same | Same | 135.0 |
| `/var/tmp/acct-r4-rollback-rehearsal` | 212.4 MiB | Dec-7 rollback rehearsal tree (`old` 136M, `backup` 76M) | Same | Archive rehearsal log/DB/manifests; source in Git/ACCT-R4 report; remove copy | 212.4 |
| `/var/tmp/acct-r4-bundle-check` | 25.6 MiB | Dec-6 bundle verification copy | Same | Archive manifest/log; remove | 25.6 |
| `/var/tmp/acct-r4-jsdom` | 37.9 MiB | Dec-8 old jsdom browser-test environment | No process | Reinstallable npm/test dependency; remove after confirming no active suite uses this path | 37.9 |
| `/var/tmp/glon-srs9-deploy-20261210T125312Z` | 319.4 MiB | Dec-10 SRS9 deploy snapshot: web 310M + app/Caddyfile/version | No active process/Caddy | Archive app/Caddyfile/manifest; compare/hash web against retained releases; remove web snapshot | 319.4 |
| `/var/tmp/glon-player-ux` | 326.0 MiB | Dec-10 player-UX preview web 306M + `shots` 2.8M + tutorial backup 17M; docs `player-ux-0{1,2}/generate-prompt-roles.py` default argument references `.../web` | No active process/service/Caddy | Update documented default path/archive screenshots/tutorial backup/manifests; preserve `shots`/evidence as needed; remove web copy | 326.0 |
| `/var/tmp/glon-srs9-stage/web` | 117.8 MiB | Static web inside Dec-10 SRS9 test stage (parent also has genuine DB copy) | No process; parent has DB/backups/logs | Keep all DB/backups/logs; archive/hash web; remove web only | 117.8 |
| `/var/tmp/glon-srs9-segtest/web` | 117.8 MiB | Static web inside duplicate SRS9 segment test stage | Same | Same | 117.8 |
| `/var/tmp/glon-srs6-runtime-test/web` | 117.8 MiB | Static web in Dec-9 SRS6 runtime test tree (private DB 282K retained) | No process | Archive/test DB/logs; web reproducible from SRS6 build/records; remove web | 117.8 |
| `/var/tmp/glon-card-accounts-stage/candidate-pilot-06/web` | 305.9 MiB | Pilot-06 old candidate web tree (parent also contains genuine DB copies) | No active process (pilot-06 retired) | Keep parent DB/app/bundle/logs; archive/hash web; update `docs/design/pilot-06/CANDIDATE.md` path if needed; remove web | 305.9 |
| `/var/tmp/glon-card-accounts-stage/candidate-pilot-07/web` | 305.9 MiB | Pilot-07 old candidate web tree | Same | Same | 305.9 |
| `/var/tmp/glon-card-accounts-stage/candidate-pilot-08/web` | 306.0 MiB | Pilot-08 old candidate web tree | Same | Same | 306.0 |
| `/var/tmp/glon-card-accounts-stage/candidate-pilot-09/web` | 306.0 MiB | Pilot-09 old candidate web tree | Same | Same | 306.0 |
| Scratch old verification/evidence copies (list below) | 683.6 MiB | Dec-8–13 test/verification/runtime copies; some contain unique logs/DB copies | No active process/cwd except retained `claude-srs9.uYZu` monitor | Archive logs/scripts/DB evidence to reports/OpenViking; remove large copied build/web trees; do not remove active monitor | 683.6 |
| Unpushed/dirty worktrees (list below) | 1,022.0 MiB | Completed experiment worktrees with local-only commits, dirty edits or untracked reports | No active process/cwd | Bundle/push local branches; save patches/untracked files; then remove checkouts (`git worktree remove`), retaining main repos | 1,022.0 |

### Phase 2 detail — Scratch copies

Preserve active `/home/graham/scratch/claude-srs9.uYZu` (6.7M) and small
`claude-srs7-app` (248K); candidate archive-then-remove paths:

`claude-a41-verify.ClTL` 49,732 KiB / 48.6 MiB; `claude-appver.eso9` 120,736
/ 117.9; `claude-contain.6kFQ` 101,776 / 99.4; `claude-srs7-o2.WqPi` 49,552 /
48.4; `gl-ops-2.mjBY` 121,144 / 118.3; `glon-runtime-281a3d49` 49,724 / 48.6;
`glon-runtime-a4133ff6` 49,724 / 48.6; `glon-runtime-a4133ff6-o2` 49,548 /
48.4; `claude-srs8-evidence-20261210T094006Z` 19,072 / 18.6;
`claude-pilot06-candidate-db-20261211T002509Z` 26,656 / 26.0;
`/home/graham/.cache/agent-tmp/buf02bench.Aqbl` 62,300 / 60.8. Total **699,964
KiB = 683.6 MiB**.

Also in `~/.cache/agent-tmp`: `am01t.0oii` (314M, Dec-15 independent
acceptance work containing probe scripts/DB snapshots) and `am01.IvA4` (7.4M
bundle) are **Retain** pending independent-acceptance/owner confirmation;
`pilot10.1kP8` 216K, `tut10.ci83` 3.2M, `p10src.tqlB` 3.4M are small deploy
snapshots (can archive then remove).

### Phase 2 detail — Unpushed/dirty worktrees

Home (`/home/graham/repos/...`): `glon-io-continuation` 45,940 KiB (15
modified/untracked); `glon-native-io-bench` 44,880; `glon-review-b` 44,852;
`glon-host-1c` 47,756; `glon-worlds-dp1` 47,852; `glon-worlds-dp2` 45,264;
`glon-worlds-dp3` 55,364; `glon-worlds-dp4` 45,292; `glon-worlds-ra1` 53,260;
`glon-worlds-w5.7.2` 46,048; `glon-worlds-w5.7.3` 46,128;
`glon-worlds-w5.7.3-hotfix` 46,184; `glon-worlds-w5.7.4` 46,140 (10 modified);
`glon-worlds-w5.7c` 45,744 (13 modified/untracked); `glon-worlds-w5.7d` 45,760
(13); `glon-worlds-w5.7e` 48,788 (untracked report); `glon-worlds-w5.7f`
48,776; `/var/tmp/glon-firebird-wire-01` 61,212; `/var/tmp/glon-tcp-01`
65,684; `/var/tmp/glon-tcp-03a` 63,124; `/var/tmp/glon-issue10-ci-fix` 52,520
(4 local commits beyond origin; bundle `/var/tmp/glon-issue10-ci-repair-v2.bundle`
26M exists). Total **1,046,568 KiB = 1,022.0 MiB**.

`glon-host-import` worktree branches are local-only (not contained in current
GitHub remote refs); `wire-01` has no corresponding remote branch; `tcp-03a`
has no verified published ref; preserve via bundle/push or archive patches
before removing checkouts. Main repos stay.

### Optional Phase 3 — Backup web subtrees only (1.53 GiB)

Do **not** touch `accounts.db`, app/log/metadata files or folder structure.
If more space is needed after Phase 1+2, these static `web/` subtrees inside
old pre-deploy backups are candidates only after SHA-256 comparison against
retained release/web backups and an archive manifest:

- `backups/pilot-ux-promotion-20261210T202516Z/web` 327,028 KiB / 319.4 MiB
- `backups/pilot-ux-promotion-20261210T204634Z/web` 327,028 / 319.4
- `backups/pilot06-pre-deploy-20261211T012724Z/web` 327,028 / 319.4
- `backups/pilot08-pre-deploy-20261211T185027Z/web` 313,264 / 305.9
- `backups/pilot09-pre-deploy-20261212T045738Z/web` 313,264 / 305.9

Total **1,607,612 KiB = 1,569.9 MiB (1.53 GiB)**. Their sibling `accounts.db`
files are genuine student snapshots and remain untouched.

## 5. Database copies and backups — all Class 3 Retain

Read-only SQLite inspection confirmed these are genuine/historical student
account and progress snapshots, not disposable test junk. Preserve all DBs,
WAL/SHM, app code, logs and manifests:

- Live `/var/tmp/glon-card-accounts-stage/private-card-accounts/accounts.db`
  27.4MB, hash `5f30000f…`, 5 active / 224 archived / 17 quarantined / 17,804
  lesson rows (counts from prior read-only baseline; live file untouched).
- `backups/accounts-pre-pilot10-20261214T080718Z.db` 27.4M: 5 active, 224
  archived, 8 quarantined, 17,764 lessons.
- `backups/pilot09-pre-deploy-20261212T045738Z/accounts.db` 27.3M: 5 active,
  224 archived; `pilot08-pre-deploy/accounts.db` 27.3M; `pilot06-pre-deploy/
  accounts.db` 27.3M; `pilot-ux-promotion-*/accounts.db` 27.3M each;
  `pre-account-cleanup` 27.3M; `pre-enrolment*` 27.3M each; `regression-
  dataset` 27.3M; `pre-srs9` 19.4M; `accounts-pre-repair*` 19.4–20.0M;
  `accounts-pre-srs8` 9.0M; early 155K–545K DBs. All Retain.
- `candidate-pilot-06/accounts.db` 27.3M and `candidate-pilot-06/private-
  card-accounts/accounts.db` 27.3M; pilot-07/08/09 `private-card-accounts/
  accounts.db` 27.3–27.4M; pilot-10 active 172K (5 active/234 quarantined,
  26 lessons): Retain DBs while optional web cleanup above preserves them.
- `/var/tmp/glon-srs9-stage/private-card-accounts/accounts.db` 19.4M and
  `glon-srs9-segtest/private-card-accounts/accounts.db` 19.4M (158 active,
  7,060 lessons); `/var/tmp/glon-srs9-test/pre-repair.db` 19.5M and
  `private/accounts.db` 19.7M (158 active, 7,480 lessons); their web subtrees
  are Phase 2 candidates but DB/backups/logs must remain.
- `~/glon-languages/private/accounts.db` 45K active production DB;
  `/var/tmp/glon-servernew2/io/accounts.db` 45K active production service DB;
  `~/glon-languages/backups/gl-languages-20261207T190716Z/private/accounts*.db`
  45K; all Retain.
- `~/glon-languages` entire 2.0G (active web/data, 11 `web.bak-*` per
  HOUSEKEEPING-20261210.md, backups, teacher recordings/pronunciation data):
  Retain. Its `backups/` contains unique archives and old DB/content backups;
  not proposed for deletion.
- No destructive SQLite copy deletion or DB restore is proposed.

## 6. Other requested audit areas

### `/var/tmp` completed experiments and protected roots

- **Retain protected:** `/var/tmp/glon-card-accounts-stage` (live),
  `glon-fsi-preview-releases` (3.2G), `glon-fsi-stage` (210M active),
  `glon-fsi-intermediate-preview` (116K active), `glon-fsi-vocab-01-preview`
  (307M active), `glon-account-management-01-preview` (311M active),
  `glon-srs6-build` (121M, protected), `glon-srs7-build` (224K, protected),
  `glon-srs8-build/srs7-rollback` (292K, protected),
  `glon-servernew2`/`glon-prod-release-20261207T185932Z` (production active),
  `glon-fsi25-complete` (240M), `glon-srs9-runtime` (940K),
  `opencode-archive-20261210` (736M protected), `glon-firebird-wire-02`
  (62M active), `fb5` (136M active).
- **Class 2 experiment worktrees:** firebird wire-01 (59.8M), tcp-01 (64.1M),
  tcp-03a (61.6M), issue10-ci-fix (51.3M) — see Phase 2 detail.
- **Class 1 published worktrees:** runtime-http-containment (48.5M),
  runtime-integration-candidate (48.7M), tcp-bin-integration (49.0M),
  issue10 (64.8M), firebird-crypto-01 (61.7M), buf-review (48.5M).
- Small completed research notes/deps (`glon-firebird-research` 1.5M,
  `fbc-deps` 1.7M, `fb-research` 3.2M, `pyfb` 0.9M, `tcp03-deps` 11.1M,
  `glon-buf02-review` 0.05M) are negligible; retain or fold into archive.
- `glon-srs9-test` (38M) contains unique test scripts/logs plus genuine DB
  copies; retain DB/scripts, can archive small test files; not counted in
  recovery total.

### `/tmp`

Total 213M on tmpfs: 46M `/tmp/glon-accept-baseline` (protected independent
baseline), 10M `/tmp/opencode` (active current scratch/symlinks to protected
archive), ~157M other temporary files/dirs. Largest non-protected: `/tmp/
fsi-v2.pdf` 13.8M (413-page PDF, archive/publish before removal), `/tmp/.bun-
1000-*` 34.7M regenerable (safe remove), `/tmp/tut.mp4` 4.8M (verify/archive
against published tutorial), `/tmp/glon-course-release-*` dirs 3.1M+4.9M+4.9M
(old release copies; archive/publish if unique), `/tmp/lexicon-pron-backup.json`
2.6M (pronunciation decision backup; retain/verify), `/tmp/node-compile-cache`
2.7M regenerable, and many old qa/proof logs. `/tmp` is tmpfs; safe cleanup
~37M + archive-before-remove maybe ~30M, but **root recovery is 0 from /tmp**.
Keep `/tmp/fbproxy.py` (active), `/tmp/glon-accept-baseline`, `/tmp/opencode`.

### OpenCode storage / `~/.local/share`

- `/home/graham/.local/share/opencode` ~191M total: 154M DB + 18M WAL + 24M
  snapshot + 1.4M logs + shell/tool output. Active current session; Retain.
  No old database archive is proposed; do not delete while OpenCode runs.
- `/home/graham/.local/state/opencode` 116K active runtime state; Retain.
- `/home/graham/.cache/opencode` 11M active PTY/runtime; Retain.
- `/home/graham/.config/opencode` 64M node_modules for active OpenCode; Retain.
- `/home/graham/.local/share` other items: `~/.local/bin` 50M (Caddy active
  binary 51.9M alone? wait directory 50M; active), `opentui` 2M, etc.; Retain.
- OpenViking resources are preserved; no OpenViking data is in the removal
  inventory.

### Browser automation environments

- Keep current `~/.cache/ms-playwright/chromium-1255` (413.6M),
  `chromium_headless_shell-1255` (281.1M), `ffmpeg-1013` (5.1M).
- Remove old/unreferenced `chromium-1148`/headless-1148/ffmpeg-1010/webkit-2388
  (1,117.4M) as Phase 1; consolidate `/var/tmp/pw-browsers` (699.8M duplicate)
  after updating tests/srs7 README.
- `/tmp/opencode/android-scroll` is a protected symlink to archived old
  Playwright 1.49 (`playwright-core` 1.49.0); if that archive later needs a
  browser, revision 1148 can be reinstalled from Playwright CDN; no unique
  source is in the browser binaries.

### Redundant binaries/build artefacts

- OpenCode unused optional platform binaries listed in Phase 1 (~785M).
- `~/.nvm/@anthropic-ai/claude-code` 393M: one package with a single 402M
  binary hard-linked at two paths; no active process currently but this is an
  installed user CLI. **Retain** unless owner confirms Claude CLI is unused;
  not counted in recovery total. Reproducible via npm if later removed.
- `~/.local/bin/caddy` 52M active; retain. `/home/graham/glon-languages/bin`
  1.5M active; retain. Runtime binaries in `/var/tmp/glon-srs9-runtime`,
  `/var/tmp/glon-rollback-bin`, `/var/tmp/glon-srs6-build`, production paths:
  retain.
- `/home/graham/repos/glon-host-import` and
  `/home/graham/scratch/gpk1-lineage.C6uYKs` share large Git packs via hard
  links with retained `rebol-substrate-experiment`; removing them frees only
  ~8.6M/~1.4M, so retain them while that repo stays.

### Git repositories and worktrees

Audit found 37 `.git` directories and 57 worktree/repo entries. Main active
repos `glon-acct-r` (494M, active branch/unpublished work), `glon-worlds-base`
(425M, main repo for issue10 worktrees and local branches), `rebol-
substrate-experiment` (445M, shared pack/main repo), `glon-host-import`
(unique ~8.6M due shared hardlinked pack; local-only branches) are retained.
Clean published worktrees are Phase 1; unpushed/dirty worktrees are Phase 2
with bundle/patch archive. Full worktree list is in the Phase 1/2 tables.

### Package caches and system logs

`~/.npm` 66M, `~/.cache/pip` 20M, `/var/cache/apt` 92M, `/var/lib/apt/lists`
93M, and old journal entries ~32M allocated are Phase 1 regenerable caches/logs
(Keep active `system.journal`/`user-1000.journal` and recent apt package
state). Other `/var/log` files are small (largest 292K lastlog, 230K dpkg.log);
`/var/cache` otherwise ~2M. No `/var/log` audit change is needed beyond old
journal vacuum.

### Deleted files held open

`/proc/*/fd` scan found **0** deleted-but-open files. No space is recoverable by
restarting a process to release unlinked files. If approved cleanup stops any
service later, recheck `df` and open fds then.

## 7. Consolidated cleanup proposal for approval

Approve **one combined inventory** (no per-file approval needed):

**Batch 1 — Safe immediate cleanup (Phase 1, ~6.72 GiB):** remove the Phase 1
paths in section 3 (Emscripten, old Playwright/WebKit, `glon-worlds-clean`,
`gpk1-r0`, unused OpenCode platform payloads, package/APT/journal caches,
duplicate Git bundle, `.wine`, clean published worktrees via
`git worktree remove`, and hardlink-aware rehearsal dirs). Recheck no process
cwd/fd dependency immediately before each removal; use exact paths only; never
use wildcard deletion on active roots.

**Batch 2 — Archive/publish then remove (Phase 2, ~7.02 GiB):** for each Phase
2 row, first export/publish the named small evidence/branches/patches and write
manifests/hashes; preserve every `accounts.db` and app/log data; then remove
only the listed old staging/web/experiment/worktree paths. In particular:
- publish/bundle local-only worktree branches, save dirty patches/untracked
  reports, then `git worktree remove` the listed worktrees (keep main repos);
- keep `glon-card-accounts-stage/backups/*/accounts.db`, `candidate-pilot-0*/`
  DB/app/log/bundle files, and all live/database directories untouched;
- update documented paths for `tests/srs7/README.md`, `player-ux-0*/generate-
  prompt-roles.py`, and `docs/design/pilot-06/CANDIDATE.md` when their old
  static snapshots are removed.

**Optional Batch 3 — backup web subtrees only (Phase 3, ~1.53 GiB):** only if
needed after Batch 1+2, after SHA-256 comparison and archive manifest, remove
only the five `backups/*/web` directories listed in section 4 while retaining
all sibling DB/app/log files.

Combined Phase 1 + Phase 2 estimate **~13.74 GiB** (well above the 10 GB target
with ~3.7 GiB margin); including optional Phase 3 ~15.27 GiB. Expected root
filesystem after Phase 1+2: ~22–23G used (~56–58%), ~17–18G free. Actual recovery
will be measured and recorded after each batch with before/after `df -h`,
`df -h /tmp`, `free -h`, swap, service status, database backup integrity and
live DB hash checks. No deletion will occur before this inventory is approved.


## 8. Execution record — 2026-12-15

Approval: Phases 1 and 2 approved, with safeguards: Phase 1 first and measured;
retain WebKit for Safari testing; confirm pinned Emscripten; verify OpenCode;
verify publication/preservation/reproducibility before each Phase 2 removal;
do not remove dirty/unpublished worktrees before preserving their unique
contents; use `git worktree remove`; exact paths only; preserve live/student/
production data; no Phase 3; no large redundant archives on the VPS.

### 8.1 Actual disk recovery

- Before cleanup: `/dev/sda1` 40G, **37,804,179,456 bytes used (36G, 94%)**,
  2,424,234,624 bytes available (2.4G).
- After Phase 1: 32,644,395,008 bytes used (31G, 82%), 7,654,019,072 available.
  **Phase 1 actual recovery: 5,159,784,448 bytes = 5.16 GB decimal / 4.805 GiB.**
- After Phase 2: **26,073,788,416 bytes used (25G, 65%)**,
  14,224,625,664 bytes available (14G). `/tmp` tmpfs 209M/987M used (22%).
  **Phase 2 actual recovery: 6,570,606,592 bytes = 6.57 GB decimal / 6.119 GiB.**
- **Total actual recovery: 11,730,391,040 bytes = 11.73 GB decimal / 10.925 GiB.**
  Target of at least 10 GB recovered.
- No service, Caddy, systemd unit, database or live file was stopped/edited.
  Live DB unchanged: SHA-256
  `5f30000ff5cc548db350e5b89efd8b0afd489ae7e433beb277374d3ff7766ed6`,
  mtime 2026-12-14 08:07:21, size 27,353,088.

### 8.2 Phase 1 removed (exact approved paths only)

Removed with exact `rm -rf -- <path>` (or `git worktree remove` for linked
worktrees):

- `/home/graham/.cache/ms-playwright/chromium-1148` (562,172 KiB),
  `chromium_headless_shell-1148` (315,512 KiB), `ffmpeg-1010` (5,016 KiB).
- `/var/tmp/fb-src` (192,088 KiB).
- `/home/graham/repos/glon-worlds-clean` (444,904 KiB).
- `/home/graham/scratch/gpk1-r0.mu8iW6` (444,348 KiB; only deletions, commits
  published on origin/main).
- Unused OpenCode optional payloads: `@opencode/cli-linux-x64-baseline-musl`
  (267,680 KiB), `cli-linux-x64-musl` (267,680 KiB), `cli-linux-x64-baseline`
  (268,848 KiB). Kept `cli-linux-x64` and `bin/opencode.exe` hard link.
- `/home/graham/.npm` (67,544 KiB), `/home/graham/.cache/pip` (20,432 KiB).
- Duplicate bundle `/home/graham/git-backups/glon-worlds-integration-2026-11-30.bundle`
  (391,776 KiB); retained sibling `rebol-substrate-experiment-2026-11-30.bundle`.
- `/home/graham/.wine` (789,936 KiB).
- `/var/tmp/glon-p10-rehearsal.vfMu` 317,188 KiB apparent and
  `glon-p10-rehearsal.hqGA` 317,460 KiB apparent (only ~7.3 MiB unique;
  mostly hard links into retained live stage).
- `/tmp/.bun-1000-71b650bef1b3e52c.node`, `.bun-1000-73b412e2ff3bc470.so`,
  `.bun-1000-89812e6e6a68aaeb.so`, `.bun-1000-c37e6ad65dd70039.so`,
  `/tmp/node-compile-cache` (tmpfs only).
- 18 clean published worktrees via `git worktree remove`:
  `glon-acct-canonical` (48,832 KiB), `glon-c2-view` (49,960),
  `glon-c3-1` (56,292), `glon-http-hang` (45,372), `glon-site-cap` (50,112),
  `glon-worlds-h1` (45,428), `glon-worlds-integration` (50,252),
  `glon-worlds-pwa` (50,212), `glon-worlds-pwa1` (45,432),
  `glon-worlds-static-shell` (45,596), `glon-worlds-w5.7a` (47,508),
  `glon-worlds-w5.7b` (45,684), `glon-worlds-w561-pwa` (45,456),
  `/var/tmp/glon-issue10` (66,332),
  `/var/tmp/glon-runtime-http-containment` (49,700),
  `/var/tmp/glon-runtime-integration-candidate` (49,884),
  `/var/tmp/glon-tcp-bin-integration` (50,164),
  `/var/tmp/glon-firebird-crypto-01` (63,216).
- `/var/tmp/acct-r4-bundle-worktree` (75,584 KiB, clean full clone of retained
  `/home/graham/acct-r4-provisional.bundle` named in `.git/config` and
  published refs; exact path removal).

Full Phase 1 log: evidence `phase1-removal.log`. Nominal log sum includes
hardlink-apparent rehearsal bytes; df measurement above is authoritative.

### 8.3 Phase 2 removed after verification/preservation

Publication/reproducibility checks:

- 20 static web targets (4 patch/selective experiments, 7 ACCT-R4 staging
  copies, SRS9 deploy/SRS9 stage/segtest web, SRS6 runtime test web, 4 old
  candidate web trees, player-UX web) were SHA-256 compared against 69,143
  unique files (5.77 GB) in retained website backups/web, FSI previews/FSI25,
  live stage/candidate-10/web, account-management preview and SRS6 build web.
- **Only 230 unique files (13,535,596 bytes = 12.91 MiB total) were found not
  present in retained roots**. They were copied with exact relative paths and verified SHA-256 to
  `/var/tmp/glon-cleanup-02-evidence/unique-web/<name>/` with per-target
  `SHA256SUMS` and `web-unique-full.json`. No full duplicate web trees were
  archived.
- 7 ACCT-R4 staging trees: all 54 non-web files (1.46 MB: apps, synthetic 45K
  DBs, deploy/manifests/logs/bin) copied and hash-verified to
  `evidence/acct-r4-nonweb/` before exact path removal.
- `acct-r4-jsdom`: 231 scripts/source/package-lock files (608 KB) preserved in
  `evidence/acct-r4-jsdom/`; `node_modules` reproducible from package-lock.
- `w510-ci-fix`: HEAD `ead5164` verified reachable from retained
  `origin/development/glon-worlds-w5.10`; untracked `fib-timing` ELF (211,880
  bytes, SHA-256 `30c830de…`) preserved at `evidence/w510-ci-fix/fib-timing`.
- `glon-player-ux/web`: 0 unique files vs retained roots; `shots` and
  `tutorial.bak-...` retained in parent. Doc scripts `player-ux-0{1,2}/
  generate-prompt-roles.py` updated to require an explicit writable web root;
  `tests/srs7/README.md` browser env path updated to `$HOME/.cache/ms-playwright`.
- 21 worktrees verified/preserved then removed with `git worktree remove`:
  - 5 dirty worktrees: binary patches (`git diff --binary HEAD`) verified with
    `git apply --check --reverse`; untracked files copied and hash-verified into
    `evidence/worktree-untracked/`; then `git worktree remove --force`:
    `glon-io-continuation` (45,940 KiB, 15 changes, patch 15,421 bytes),
    `glon-worlds-w5.7c` (45,744, 13 changes), `glon-worlds-w5.7d` (45,760,
    13), `glon-worlds-w5.7e` (48,788, 1 untracked report),
    `glon-worlds-w5.7.4` (46,140, 10 changes, patch 81,523 bytes).
  - 16 clean local-only/unpublished-branch worktrees verified HEAD retained in
    their main repo branch and removed via `git worktree remove`:
    `glon-native-io-bench` (44,880 KiB), `glon-review-b` (44,852),
    `glon-host-1c` (47,756), `glon-worlds-dp1` (47,852),
    `glon-worlds-dp2` (45,264), `glon-worlds-dp3` (55,364),
    `glon-worlds-dp4` (45,292), `glon-worlds-ra1` (53,260),
    `glon-worlds-w5.7.2` (46,048), `glon-worlds-w5.7.3` (46,128),
    `glon-worlds-w5.7.3-hotfix` (46,184), `glon-worlds-w5.7f` (48,776),
    `/var/tmp/glon-firebird-wire-01` (61,212), `/var/tmp/glon-tcp-01` (65,684),
    `/var/tmp/glon-tcp-03a` (63,124), `/var/tmp/glon-issue10-ci-fix` (52,520).
    Branch/HEAD/main-repo mapping and preservation status:
    `evidence/worktree-preservation.tsv`; patches/untracked text also copied
    into Git under `docs/design/glon-vps-cleanup-02-evidence/`.
- Exact paths removed with logged KiB sizes (`evidence/removal-log.txt`):
  `/var/tmp/pw-browsers` 716,616 KiB; `/var/tmp/w510-ci-fix` 446,268 KiB;
  `/var/tmp/acct-r4-bundle-check` 26,236 KiB (bare mirror of retained
  `/home/graham/acct-r4-provisional.bundle`, refs published origin);
  `/var/tmp/acct-r4-jsdom` 38,816 KiB; `/var/tmp/patchtest` 216,128 KiB;
  `/var/tmp/accessible-patchtest` 216,132 KiB;
  `/var/tmp/selective-patchtest` 245,020 KiB;
  `/var/tmp/glon-selective-replay` 245,024 KiB;
  `/var/tmp/acct-r4-languages-staging` 138,236 KiB;
  `/var/tmp/acct-r4-languages-staging2` 138,360 KiB;
  `/var/tmp/acct-r4-stage-verify-20261207T010243Z` 138,212 KiB;
  `/var/tmp/acct-r4-release-verify-20261207T010243Z` 138,968 KiB;
  `/var/tmp/glon-languages-acct-r4-canonical-stage` 138,308 KiB;
  `/var/tmp/glon-languages-acct-r4-pilot-stage` 138,304 KiB;
  `/var/tmp/glon-languages-acct-r4-patchcheck` 138,216 KiB;
  `/var/tmp/glon-srs9-deploy-20261210T125312Z/web` 327,000 KiB;
  `/var/tmp/glon-player-ux/web` 313,252 KiB;
  `/var/tmp/glon-srs9-stage/web` 120,660 KiB;
  `/var/tmp/glon-srs9-segtest/web` 120,664 KiB;
  `/var/tmp/glon-srs6-runtime-test/web` 120,640 KiB;
  `/var/tmp/glon-card-accounts-stage/candidate-pilot-06/web` 313,264 KiB;
  `-07/web` 313,268 KiB; `-08/web` 313,356 KiB; `-09/web` 313,300 KiB.
- Parent preservation verified: candidate-pilot-06..09 DBs/apps/logs/bundles,
  SRS9 stage/segtest DBs/backups/logs, SRS6 runtime-test DB, SRS9 deploy
  app/Caddyfile/version, player-UX shots/tutorial backups all remain.

Schema/source preservation: no unique web content was found outside retained
roots except the 230 files archived/verified above. All worktree branches and
commits remain in retained main repositories; dirty changes are in Git evidence.

### 8.4 Skipped items (retained; outstanding requirements)

- **WebKit** `/home/graham/.cache/ms-playwright/webkit-2388` (255.4 MiB):
  retained intentionally for Safari compatibility testing, per safeguard.
- **Emscripten** `/var/tmp/emsdk` (1,459 MiB): retained because only Emscripten
  **3.1.69** is present (`emcc --version` verified usable); the documented
  pinned **6.0.9** toolchain was not found anywhere. Outstanding requirement:
  install/confirm pinned 6.0.9 elsewhere before retiring this old 3.1.69 tree.
- **Root-owned caches/logs** `/var/cache/apt` (91.9 MiB),
  `/var/lib/apt/lists` (92.7 MiB), archived journal
  `/var/log/journal/35ed23d6e4fb440d9297d7ae03fcdec2/system@03900fc1123d463193f56530bb1b64eb-0000000000000001-000661542ed012a0.journal`
  (24M) and `/var/log/journal/83fb8e33163b4313bac3472e42704f91/system.journal`
  (8M): user `graham` has no write permission and non-interactive sudo is
  unavailable. Operator/root action required if desired.
- **Dirty worktree** `/var/tmp/glon-buf-review` (48.5 MiB): contains untracked
  `glon-o2` (130,152 bytes, SHA-256 `3b769309f6a07f4c91789585c991828715f0a89ab9d00244c1ae6db1192710a3`).
  Retained pending explicit reproducibility/archive verification; no source
  was deleted. Outstanding: verify/archive binary then `git worktree remove`.
- **Rollback rehearsal** `/var/tmp/acct-r4-rollback-rehearsal` (212.4 MiB):
  retained; contains `backup/web.tar.gz` (79.7 MB, unique SHA-256
  `846d84a0…`) and old web/bin/scripts not fully hash-verified against retained
  roots. Outstanding: archive/verify before future retirement.
- **Scratch old verification copies (683.6 MiB) not removed**: preservation/
  reproducibility audit not completed for these:
  `/home/graham/scratch/claude-a41-verify.ClTL` (48.6 MiB),
  `claude-appver.eso9` (117.9 MiB; contains `app.patch`, `cloud.js.patch`,
  `learner.js.patch`, `app.js.patch` + old web tree),
  `claude-contain.6kFQ` (99.4 MiB), `claude-srs7-o2.WqPi` (48.4 MiB),
  `gl-ops-2.mjBY` (118.3 MiB), `glon-runtime-281a3d49` (48.6 MiB),
  `glon-runtime-a4133ff6` (48.6 MiB), `glon-runtime-a4133ff6-o2` (48.4 MiB),
  `/home/graham/.cache/agent-tmp/buf02bench.Aqbl` (60.8 MiB).
  Source commits for runtime copies exist in retained Git (`a4133ff6`, tag
  `gl-srs5-runtime-281a3d49`), but build/log/evidence uniqueness needs explicit
  archive verification. These are now documented skipped items, not forgotten
  deletion candidates.
- **Genuine DB evidence retained (do not retire):**
  `/home/graham/scratch/claude-srs8-evidence-20261210T094006Z/accounts-before-quarantine.db`
  (19.4M; 158 active/7060 lessons snapshot) and
  `/home/graham/scratch/claude-pilot06-candidate-db-20261211T002509Z/accounts.db`
  (27.3M; genuine account snapshot). Also all stage/site DB backups retained.
- **Phase 3 explicitly not undertaken:** 5 pre-deploy `backups/*/web` subtrees
  (1.53 GiB) under `/var/tmp/glon-card-accounts-stage/backups` remain untouched
  together with their sibling DBs/apps/logs.

### 8.5 Post-cleanup service and record verification

All checks performed after Phase 1 and again after Phase 2:

| Check | Result |
|---|---|
| Disk `/`, `/tmp` | `/` 25G used/40G (65%), 14G avail; `/tmp` 209M/987M (22%); no deleted-open files found. |
| Live Cantonese classroom | Public `https://learn.tungjung.nz/student/` HTTP 200; loopback backend 9455 `/api/session` 200 `{"student":null}`; DB hash unchanged; service/Caddy PIDs unchanged. |
| Teacher dashboard | `learn.tungjung.nz/classroom/progress.html` unauthenticated 401 (auth boundary); live backend `/classroom/progress.html` with internal teacher header 200; `/api/teacher/progress` 200, 5 active students; pilot-11 preview teacher dashboard with private credential 200. |
| Shared preview | Current shared preview Caddy 9466 (`canto:test`) `/student/` 200; public `preview.canto.tungjung.nz/student/` returns 401 auth challenge (service reachable); production/rollback 8482/8446/8443 200. |
| Vocabulary recording / pronunciation review | Local Caddy 9481 page 200; recording state API 200 `schema=glon-teacher-recording-state` (approved=0, drafts=0); public `preview.canto.tungjung.nz/experimental/vocabulary-01/pronunciation-review/` 200; Python server 9482 listening. |
| Pilot-11 candidate | Preview `/version.js` build `20261215-srs9-pilot-11` 200; `/student/` 200; backend `/api/account/password` 401 login required; preview `/api/session` 200; candidate deploy files and rehearsal report unchanged. |
| OpenCode / OpenViking | `opencode --version` returns `v2.4.2`; active OpenCode service PID 3227680 still listening on 127.0.0.1:49374; OpenCode DB/state untouched; OpenViking read/write verified after cleanup (resource `glon-vps-cleanup-02.md`). |
| Production/FSI | `/var/tmp/glon-prod-release-20261207T185932Z` + `/var/tmp/glon-servernew2` active, `~/glon-languages` active; FSI stage 9445/9446/9447, preview 9466, vocab preview 9481/9482, Firebird 3051/fbproxy 3052 all running. |
| Active worktrees preserved | `/home/graham/repos/glon-worlds-w3` active shell cwd; `/var/tmp/glon-firebird-wire-02` active fbproxy; `/tmp/glon-accept-baseline`; `/tmp/opencode/m12-clean*`; `/tmp/opencode/glon-w56`; `/var/tmp/glon-buf-review` retained. |

### 8.6 Outstanding publication requirements

Commits/patches are preserved locally and in verified evidence, but the
following branches are local-only (not on GitHub remote head) and should be
pushed/published if the operator wants remote reproducibility; no data was
discarded:

- Retained in `glon-host-import` main repo: `experiment/glon-host-1c`,
  `deploy/w5.7-dp1`, `preflight/w5.7-dp2`, `deploy/w5.7-dp3`,
  `preflight/w5.7-dp4`, `release/w5.7-ra1`, `fix/w5.7.2-registration-groups`,
  `feature/w5.7.3-invitations`, `hotfix/w5.7.3-auth-trim`, `w5.7/phase-e`,
  `feature/w5.7.4-admin-ui`, `w5.7/phase-f`.
- Retained in `rebol-substrate-experiment` main repo: `ci/glon-io-continuation`
  (dirty patch saved), `w5.7/phase-c`, `w5.7/phase-d` (dirty patches saved),
  `experiment/native-io-benchmark`, `review/glon-architecture-b`.
- Retained in `glon-acct-r` main repo: `firebird-wire-01`, `tcp-01` (commit
  `b9c7adc` also present in existing `/var/tmp/glon-tcp-03-b9c7adc.bundle`),
  `tcp-03a` (commit `6b21da7`; verify/publish).
- Retained in `glon-worlds-base`: `fix/issue10-native-ci` (local HEAD
  `6cb019e`, 4 commits ahead of origin's ref at audit; existing
  `/var/tmp/glon-issue10-ci-repair-v2.bundle` covers it); remote publication
  needs verification.
- The 230 unique retired-web files, worktree patches/untracked files, ACCT-R4
  non-web records and w510 binary are preserved under
  `/var/tmp/glon-cleanup-02-evidence` (555 files, 17 MiB; manifest SHA-256
  `b4a2cb3323535d585e17bd09c3655b4666518492315064025fd9e178458fb8a8`,
  copied to Git at `docs/design/glon-vps-cleanup-02-evidence/SHA256SUMS`).
  If long-term off-VPS retention is required, archive this small directory
  outside the VPS; it is not a large archive.

### 8.7 Records and policy

- Git evidence: this report, `docs/design/glon-vps-cleanup-02-evidence/`
  (manifest, logs, worktree patches/untracked, evidence README), updated
  `tests/srs7/README.md` and `docs/design/player-ux-0{1,2}/generate-prompt-roles.py`,
  and new standing policy in `AGENTS.md` §“Standing artefact-retirement policy
  for completed engineering milestones (2026-12-15)”.
- VPS backup record: `~/glon-languages/backups/HOUSEKEEPING-20261215.md`.
- OpenViking: resource `glon-vps-cleanup-02.md` updated with execution results.
