# GLON-WORKTREE-CLEANUP-AUDIT-01 / CLEANUP-02

Date: 2026-12-14. Scope: 79 worktrees of `rebol-substrate-experiment` under
`/mnt/d/repos/glon-worktrees` (about 26 GB) and `/mnt/d/repos/diagnostics`
(about 4 GB), plus the cookbook cache `glon-cookbook-public/.tools`.
D: had 13 GB free (95% used) at the start.

Removing a worktree with `git worktree remove` deletes only its folder. Branches,
tags and objects stay in the main repository; `git worktree add <path> <branch>`
recreates it. No branch deletion, `git worktree prune`, `git gc` or history
rewrite is part of this plan.

## Unpublished commits

128 commits exist only on D:. 115 belong to six game-track branch tips; the
other 13 are active branches (`web-foundation/01` 4, `experiment/glon-host-1c` 4,
`fix/https-worker-stall-g3a` 2, `io-hardening/01` 1, `fix/issue5-asset-parts` 1,
`review/glon-architecture-review-a` 1), whose worktrees are kept.

Game-track tips, to be published as `archive/<branch>`:

```
glon-game-kit-gk0 e9e126984974c227765cb5807d5f26f163dd6041
glon-gcs13-lighting-probes 58240c1eac711e802aea46b535b99d271340eebc
glon-gcs8-android 3957e29b69797199ba31e39c1c3ee45cb90af905
glon-texture-backend-eval 4c509f7ccd98c0ffcf635aab60ffaf719e852a4f
glon-avp-g6h2-audit a5655086f0dfbad7a854056bca00f6aadbbc9ca1
glon-language-spec 621f093ce904203bf8f1eeb838ca5573685e51dd
```

`glon-game-kit-gk0` contains GVA (`gva-scuttlers-cocoons`, including the verified
c3f895a), GCS-1 to GCS-12, the raylib POC, G6j.3 and the G6k/G6m corridor.

## Publication review of the 115 commits

`rebol-substrate-experiment` is a **public** repository.

- 2,687 added or changed files, 580 MB of new blobs, none over 50 MB
  (largest 3.3 MB). 1,203 PNG, 8 Windows `.exe` (packaged demo builds), 7 WAV.
- Secrets scan of every new text blob (private keys, AWS, GitHub, Slack and
  OpenAI/Anthropic token formats, password/secret/token assignments): **none**.
  The only "token =" matches are grammar rules.
- Author identity: one author, the same name and e-mail as 1,036 already
  published commits.
- Local paths: `/home/graham/.cache/glon-g6d/...` (zig toolchain path in build
  scripts and logs) and `C:\Users\anon_\Downloads\...` (archive provenance).
  Both already appear in the published `glon-avp-g6j2` branch. `MEMORY.md` is an
  engineering log, not personal data. No student, classroom or `tungjung` data.
- Third-party assets, all with recorded provenance and redistributable licences:
  QUOD textures (Daivuk, CC0), Kenney space station (CC0), OpenKTG (licence and
  provenance files included), raylib (licence included), DejaVu fonts
  (Bitstream Vera licence included), Freesound recordings (CC0, and one
  CC BY 4.0 ambient track by Tommaso Motteran with attribution in `SOURCE.txt`).
- Owner-supplied artwork: AI-generated space scenery, and alien and weapon
  reference sheets. The same kinds of asset are already in published
  `glon-avp-g6j2`. Their reference READMEs state they are art direction.
- GCS-7 technique references, each folder with `LICENSE` and `PROVENANCE.md`:
  Freeman's Library (CC0), Material Maker examples (MIT), Tuxalin GLSL (MIT),
  Farbrausch (public domain).

Verdict: no credentials or private information found, and every third-party
asset carries a redistributable licence. Publication is acceptable.

## Preserved unique material

Records folder: `/mnt/d/repos/diagnostics/cleanup-records.xRkk/records`
(215 MB, 899 files, `MANIFEST.sha256` verified). For each worktree in a removal
tier that had anything unique: `HEAD`, `BRANCH`, `uncommitted-source.patch`
(tracked source edits, excluding regenerated `glon.wasm`, `demo.wasm`,
`demo.js`, `live.html`), `untracked/` and `ignored-evidence/`.

- Ignored evidence (screens, Windows captures, logs; 213 MB, in no commit):
  G6d-win, G6i.1-3, G6j, G6j.1, G6j.3, G6k corridor (G6k to G6n2), GCS-8.
- Source edits whose content is in no commit: `r0_s1.h` and `r0_s1_runtime.c`
  in `c3-feasibility/verify-c3-2` and `verify-c3-2b`. The other verification
  patches (c3-2d, c3-3, gv-port p1/p2) contain only content that is committed
  elsewhere; they are kept anyway.
- 45 untracked files (including the gv-port p2 logs and `glon-timing` builds).

## Plan and tiers

| Tier | Worktrees | Size | Precondition |
|---|---|---|---|
| T3 | GCS-1..7, 9, 10, 11, raylib POC, G6j.3, G6k corridor (13) | 9.7 GB | archive push verified |
| T2 | 24 superseded AVP (G5w to G6j.1 except G6f.2, G6j.2) and gui-paint | 8.7 GB | evidence preserved |
| T4 | GCS-8 Android, texture-backend-eval, G6h2-audit | 1.9 GB | archive push verified |
| T5 | 11 detached verification worktrees | 1.5 GB | patches preserved; dirty, see below |
| T1 | cookbook `.tools/glon-eng` | 0.67 GB | not a worktree; needs a folder deletion |
| T6 | 11 completed published diagnostics worktrees | 0.5 GB | none |

Kept: `acct-r`, `tcp-03`, `g3a-fix`, `rc1`; `glon-avp-g6f2`, `glon-avp-g6j2`,
`glon-gva-playable-encounter`, `glon-gcs12-functional-textures`,
`glon-gcs13-lighting-probes`, `glon-game-kit-gk0`, `glon-language-spec`;
host-1/1b/1c, issue5-asset-parts, review-a. All branches and tags.

Obstructions found during execution: T5 worktrees have modified tracked
files, so `git worktree remove` refused them; T1 is not a Git worktree. The
owner approved narrow exceptions for exactly these (force removal of the 11
named T5 worktrees after checksum verification; deletion of
`.tools/glon-eng` only).

## Results (executed 2026-12-14)

Status: **complete.** 63 worktrees removed, all with `git worktree remove`.
D: free space rose from 12,795 MB to **35,247 MB** (+22,452 MB).

| Order | Tier | Removed | Blocked | Free after (MB) | Recovered (MB) |
|---|---|---|---|---|---|
| 1 | T2 superseded AVP and gui-paint | 25 | 0 | 21,519 | 8,724 |
| 2 | T6 completed diagnostics worktrees | 11 | 0 | 22,059 | 539 |
| 3 | T5 verification worktrees (attempt without `--force`) | 0 | 11 | 22,059 | 0 |
| 4 | T5 after owner-approved force exception | 11 | 0 | 23,619 | 1,559 |
| 5 | T1 cookbook `.tools/glon-eng` (owner-approved deletion) | 1 folder | 0 | 23,644 | 25 |
| 6 | T3 game track contained in gk0 | 13 | 0 | 33,327 | 9,682 |
| 7 | T4 remaining game tips | 3 | 0 | 35,247 | 1,920 |

T1 freed 25 MB rather than its apparent 685 MB: it was cloned from the local
repository path, so its object files were hard links into the main repository.
It is rebuilt by `scripts/build-interpreter.sh` at the published pin 935e9f75.

### Verified preservation

- **Archive publication.** The owner pushed the six tips to `archive/*`.
  `git ls-remote origin 'refs/heads/archive/*'` returned exactly the six local
  hashes listed above (6/6 match), and all 115 game-track commits are
  reachable from them. This was checked before T3 and T4.
- **Records folder.** `MANIFEST.sha256` (899 files) passed `sha256sum -c` when
  created and again immediately before the T5 force removal.
- **T5 byte comparison.** Before force removal, each of the 11 worktrees was
  compared with its preserved copy: HEAD, the regenerated source patch
  (byte-identical to the saved `uncommitted-source.patch`), every untracked
  file and every ignored evidence file. 11/11 matched.
- **T1.** Confirmed git-ignored (`.gitignore:1:.tools/`); all 170 of its refs
  exist in the main repository; no stash.
- **After removal.** All 168 local branches and the `glon-vs-alien-v0.1` tag
  remain. Kept worktrees and the records folder are present.

Not done (not authorised): `git worktree prune` of the 28 stale entries,
`git gc`, review of the loose `diagnostics` export folders, WSL compaction.

## Full audit table (before cleanup)

Sizes in MB. unpub = commits not reachable from any GitHub branch tip. mod/untr = modified/untracked files. ign = git-ignored (build, dist, evidence).

| worktree | MB | branch | HEAD | unpub | mod | untr | untr MB | ign MB | last commit | proposal |
|---|---|---|---|---|---|---|---|---|---|---|
| glon-worktrees/glon-game-kit-gk0 | 1134 | glon-game-kit-gk0 | e9e12698 | 106 | 0 | 0 | 0 | 71 | 2026-11-22 docs: park Game Kit at final checkpoint | HOLD: game track tips/baselines (unpublished) |
| glon-worktrees/glon-gva-playable-encounter | 1100 | gva-scuttlers-cocoons | f134b458 | 101 | 0 | 0 | 0 | 61 | 2026-11-21 docs: final GVA-2 click-fix package metrics | HOLD: game track tips/baselines (unpublished) |
| glon-worktrees/glon-gcs12-functional-textures | 1021 | glon-gcs12-functional-textures | 475612aa | 82 | 0 | 0 | 0 | 77 | 2026-11-20 docs: clarify cargo structural finish | HOLD: game track tips/baselines (unpublished) |
| glon-worktrees/glon-gcs13-lighting-probes | 1005 | glon-gcs13-lighting-probes | 58240c1e | 83 | 0 | 0 | 0 | 31 | 2026-11-20 experiment: add bounded startup lighting probes | HOLD: game track tips/baselines (unpublished) |
| glon-worktrees/glon-avp-g6k-corridor | 971 | glon-avp-g6m-forward | ee106b78 | 24 | 0 | 0 | 0 | 294 | 2026-11-18 avp: archive G6N.2 automatic doors and performanc | T3: remove (commits contained in gk0/gva tips) |
| glon-worktrees/glon-gcs11-materials | 899 | glon-gcs11-materials | d17d6553 | 64 | 0 | 0 | 0 | 9 | 2026-11-19 feat: expand industrial materials and cargo light | T3: remove (commits contained in gk0/gva tips) |
| glon-worktrees/glon-gcs8-android | 777 | glon-gcs8-android | 3957e29b | 46 | 0 | 0 | 0 | 27 | 2026-11-19 docs: record GCS-8 Android baseline | T4: remove after bundle/push (unpublished tip) |
| glon-worktrees/glon-gcs10-architecture | 758 | glon-gcs10-architecture | 25b38e27 | 53 | 0 | 0 | 0 | 9 | 2026-11-19 docs: record GCS-10 architecture results | T3: remove (commits contained in gk0/gva tips) |
| glon-worktrees/glon-gcs9-procedural | 755 | glon-gcs9-procedural | d168312d | 51 | 0 | 0 | 0 | 7 | 2026-11-19 docs: correct GCS-9 frozen S1 evidence | T3: remove (commits contained in gk0/gva tips) |
| glon-worktrees/glon-gcs7-material-library | 745 | glon-gcs7-material-library | 4f656ed5 | 44 | 0 | 0 | 0 | 0 | 2026-11-18 docs: record GCS-7 material-library findings | T3: remove (commits contained in gk0/gva tips) |
| glon-worktrees/glon-gcs6-openktg | 735 | glon-gcs6-openktg | 92eaf843 | 42 | 0 | 0 | 0 | 17 | 2026-11-18 docs: finalize GCS-6 matched evidence | T3: remove (commits contained in gk0/gva tips) |
| glon-worktrees/glon-gcs5-texture-graphs | 700 | glon-gcs5-texture-graphs | 476163fa | 39 | 0 | 0 | 0 | 1 | 2026-11-18 docs: record GCS-5 texture-graph findings | T3: remove (commits contained in gk0/gva tips) |
| glon-worktrees/glon-gcs4-procedural-materials | 698 | glon-gcs4-procedural-materials | 2503bf0b | 37 | 0 | 0 | 0 | 3 | 2026-11-18 docs: preserve flat GCS-3 material baseline | T3: remove (commits contained in gk0/gva tips) |
| glon-worktrees/glon-texture-backend-eval | 695 | glon-texture-backend-eval | 4c509f7c | 38 | 0 | 0 | 0 | 0 | 2026-11-18 docs: evaluate Farbrausch texture libraries | T4: remove after bundle/push (unpublished tip) |
| glon-worktrees/glon-gcs1-composition | 683 | glon-gcs1-composition | 39b45b58 | 29 | 0 | 0 | 0 | 5 | 2026-11-18 docs: record GCS-1 component composition findings | T3: remove (commits contained in gk0/gva tips) |
| glon-worktrees/glon-gcs3-multiroom | 682 | glon-gcs3-multiroom | 0a7597b1 | 34 | 0 | 0 | 0 | 3 | 2026-11-18 docs: record GCS-3 spatial composition findings | T3: remove (commits contained in gk0/gva tips) |
| glon-worktrees/glon-avp-g6d-win | 681 | glon-avp-g6d-win | ab9544ea | 0 | 0 | 0 | 0 | 417 | 2026-11-15 Document A-3 entrance fix and evidence | T2: remove (published, superseded) |
| glon-worktrees/glon-gcs2-scene-assembly | 681 | glon-gcs2-scene-assembly | bfa56c72 | 32 | 0 | 0 | 0 | 3 | 2026-11-18 docs: add GCS-2 per-scene screenshot targets | T3: remove (commits contained in gk0/gva tips) |
| glon-worktrees/glon-raylib-host-poc | 678 | glon-raylib-host-poc | 71d20138 | 27 | 0 | 0 | 0 | 1 | 2026-11-18 docs: record raylib component ABI findings | T3: remove (commits contained in gk0/gva tips) |
| glon-worktrees/glon-avp-g6j3-cocoon-experiment | 674 | glon-avp-g6j3-cocoon-experiment | 18d204a4 | 7 | 0 | 0 | 0 | 86 | 2026-11-17 Document G6j.3 cocoon acceptance | T3: remove (commits contained in gk0/gva tips) |
| glon-worktrees/glon-avp-g6j2 | 629 | glon-avp-g6j2 | d3cb23ef | 0 | 0 | 0 | 0 | 42 | 2026-11-16 Record G6j.2 commit identifiers and final Windows | KEEP: accepted baseline / published release source |
| glon-worktrees/glon-avp-g6j1 | 599 | glon-avp-g6j1 | 9879143a | 0 | 0 | 0 | 0 | 26 | 2026-11-16 Remove superseded G6j package links from G6j.1 di | T2: remove (published, superseded) |
| glon-worktrees/glon-avp-g6j | 590 | glon-avp-g6j | a713fb1b | 0 | 0 | 0 | 0 | 25 | 2026-11-16 Remove superseded G6i.3 package links from G6j di | T2: remove (published, superseded) |
| glon-worktrees/glon-avp-g6i3 | 543 | glon-avp-g6i3 | 405f2a1a | 0 | 0 | 0 | 0 | 24 | 2026-11-16 Remove superseded G6i.2 package links from G6i.3  | T2: remove (published, superseded) |
| glon-worktrees/glon-avp-g6i2 | 531 | glon-avp-g6i2 | a3ddac67 | 0 | 0 | 0 | 0 | 23 | 2026-11-16 Remove superseded G6i.1 package links from G6i.2  | T2: remove (published, superseded) |
| glon-worktrees/glon-avp-g6i1 | 491 | glon-avp-g6i1 | abe524e6 | 0 | 0 | 0 | 0 | 30 | 2026-11-16 Record final G6i.1 commit identifiers | T2: remove (published, superseded) |
| glon-worktrees/glon-avp-g6i | 463 | glon-avp-g6i | a7806397 | 0 | 0 | 0 | 0 | 17 | 2026-11-16 Document and package G6i boot title build | T2: remove (published, superseded) |
| glon-worktrees/glon-avp-g6h2 | 455 | glon-avp-g6h2 | 4b942b35 | 0 | 0 | 0 | 0 | 17 | 2026-11-16 Track G6h.2 launcher | T2: remove (published, superseded) |
| glon-worktrees/glon-avp-g6h2-audit | 445 | glon-avp-g6h2-audit | a5655086 | 2 | 0 | 0 | 0 | 6 | 2026-11-16 Record G6I.0 memory and asset audit | T4: remove after bundle/push (unpublished tip) |
| glon-worktrees/glon-avp-g6h1 | 441 | glon-avp-g6h1 | 329e389e | 0 | 0 | 0 | 0 | 17 | 2026-11-16 Track G6h.1 launcher | T2: remove (published, superseded) |
| glon-worktrees/glon-avp-g6h | 429 | glon-avp-g6h | 9967dba7 | 0 | 0 | 0 | 0 | 17 | 2026-11-16 Record G6h per-tick benchmark | T2: remove (published, superseded) |
| glon-worktrees/glon-avp-g6g | 415 | glon-avp-g6g | 57988d2c | 0 | 0 | 0 | 0 | 16 | 2026-11-15 Document G6g jumping and vertical collision | T2: remove (published, superseded) |
| glon-worktrees/glon-avp-g6f4 | 405 | glon-avp-g6f4 | 6b6a1c91 | 0 | 0 | 0 | 0 | 16 | 2026-11-15 Document G6f.4 alien collision fix and traces | T2: remove (published, superseded) |
| glon-worktrees/glon-avp-g6f3 | 405 | glon-avp-g6f3 | 05f18a70 | 0 | 0 | 0 | 0 | 16 | 2026-11-15 Document G6f.3 muzzle-flash correction and eviden | T2: remove (published, superseded) |
| glon-worktrees/glon-avp-g6f2 | 392 | glon-avp-g6f2 | d68ee432 | 0 | 0 | 0 | 0 | 14 | 2026-11-15 Accept G6f.2 as known-good Windows baseline | KEEP: accepted baseline / published release source |
| glon-worktrees/glon-avp-g6f1 | 308 | glon-avp-g6f1 | 72769fc9 | 0 | 0 | 0 | 0 | 14 | 2026-11-15 Correct G6f.1 Linux executable hash | T2: remove (published, superseded) |
| glon-worktrees/glon-avp-g6f | 292 | glon-avp-g6f | 42d41569 | 0 | 0 | 0 | 0 | 14 | 2026-11-15 Document G6f death collapse and corpse verificati | T2: remove (published, superseded) |
| glon-worktrees/glon-avp-g6e | 278 | glon-avp-g6e | 6c608a13 | 0 | 0 | 0 | 0 | 14 | 2026-11-15 Document G6e combat loop and verification | T2: remove (published, superseded) |
| glon-worktrees/glon-avp-g6c | 208 | glon-avp-g6c | 82448b88 | 0 | 0 | 0 | 0 | 5 | 2026-11-15 Document G6c portal and audio latency diagnosis | T2: remove (published, superseded) |
| glon-worktrees/glon-avp-g6b1 | 193 | glon-avp-g6b1 | a9e0a054 | 0 | 0 | 0 | 0 | 5 | 2026-11-15 Document G6b.1 interactive sound fixes and eviden | T2: remove (published, superseded) |
| glon-worktrees/glon-avp-g6b | 193 | glon-avp-g6b | b37f66e4 | 0 | 0 | 0 | 0 | 5 | 2026-11-15 Document G6b sound effects and evidence | T2: remove (published, superseded) |
| glon-worktrees/glon-avp-g6a | 192 | glon-avp-g6a | f816ab5e | 0 | 0 | 0 | 0 | 5 | 2026-11-15 Document G6a Freesound ambience replacement | T2: remove (published, superseded) |
| glon-worktrees/glon-avp-g5z | 189 | glon-avp-g5z | 61686092 | 0 | 0 | 0 | 0 | 5 | 2026-11-15 Document G5z GLON industrial equipment results an | T2: remove (published, superseded) |
| glon-worktrees/glon-avp-g5y | 156 | glon-avp-g5y | 94699ebf | 0 | 0 | 0 | 0 | 5 | 2026-11-15 Document G5y engineering-room detail results and  | T2: remove (published, superseded) |
| diagnostics/c3-feasibility/verify-c3-3 | 142 | DETACHED | f07028fd | 0 | 9 | 6 | 0 | 105 | 2026-11-29 build: 8 MiB stack for the Windows task-runtime t | T5: remove after saving unique files |
| diagnostics/c3-feasibility/verify-c3-2e | 142 | DETACHED | f07028fd | 0 | 4 | 0 | 0 | 105 | 2026-11-29 build: 8 MiB stack for the Windows task-runtime t | T5: remove after saving unique files |
| diagnostics/c3-feasibility/verify-c3-2 | 140 | DETACHED | 0fe61741 | 0 | 10 | 2 | 0 | 104 | 2026-11-28 build: Glon Worlds Native server-stack build foun | T5: remove after saving unique files |
| diagnostics/c3-feasibility/verify-c3-2d | 140 | DETACHED | 0fe61741 | 0 | 12 | 3 | 0 | 103 | 2026-11-28 build: Glon Worlds Native server-stack build foun | T5: remove after saving unique files |
| diagnostics/c3-feasibility/verify-c3-2b | 140 | DETACHED | 0fe61741 | 0 | 10 | 3 | 0 | 103 | 2026-11-28 build: Glon Worlds Native server-stack build foun | T5: remove after saving unique files |
| diagnostics/gv-port/verify-p2 | 140 | DETACHED | 96b77a26 | 0 | 13 | 29 | 0 | 103 | 2026-11-29 view: optional X11 editor and WebKitGTK component | T5: remove after saving unique files |
| diagnostics/c3-feasibility/verify-c3-1 | 139 | DETACHED | 0fe61741 | 0 | 4 | 1 | 0 | 102 | 2026-11-28 build: Glon Worlds Native server-stack build foun | T5: remove after saving unique files |
| diagnostics/gv-port/verify-p1 | 139 | DETACHED | f2916791 | 0 | 11 | 1 | 0 | 103 | 2026-11-28 test: macOS harness portability - no GNU timeout  | T5: remove after saving unique files |
| diagnostics/core-v5/wt | 139 | DETACHED | 47458691 | 0 | 4 | 0 | 0 | 103 | 2026-11-28 build: configuration changes rebuild glon and civ | T5: remove after saving unique files |
| diagnostics/ci-1/wt-1c | 139 | DETACHED | f2916791 | 0 | 4 | 0 | 0 | 103 | 2026-11-28 test: macOS harness portability - no GNU timeout  | T5: remove after saving unique files |
| diagnostics/ci-1/wt | 139 | DETACHED | 47458691 | 0 | 4 | 0 | 0 | 102 | 2026-11-28 build: configuration changes rebuild glon and civ | T5: remove after saving unique files |
| glon-worktrees/glon-avp-g5x2 | 133 | glon-avp-g5x2 | 133d5b00 | 0 | 0 | 0 | 0 | 5 | 2026-11-15 Document G5x2 door texture results and evidence | T2: remove (published, superseded) |
| diagnostics/gv-port/wt | 98 | ci/gv-port-1-windows-demo | 80fd6a01 | 0 | 0 | 0 | 0 | 61 | 2026-11-30 ci: demo package checks system DLLs against Syste | T6: remove (published, completed) |
| glon-worktrees/glon-avp-g5w | 75 | glon-avp-g5w | 53044b61 | 0 | 0 | 0 | 0 | 0 | 2026-11-14 Document G5w machinery texture mapping | T2: remove (published, superseded) |
| diagnostics/gpk-2/rc1 | 61 | release/v0.2.0 | 338de705 | 0 | 0 | 0 | 0 | 4 | 2026-12-05 test: write the M3B genealogy SVG in binary mode  | KEEP: active / RC1 |
| diagnostics/gpk-1/r2/wt | 59 | ci/glon-r2 | 920ae249 | 0 | 0 | 0 | 0 | 23 | 2026-12-01 GPK-1 R2: allocator policy A2, server-https 1,024 | T6: remove (published, completed) |
| diagnostics/gpk-2/acct-r | 57 | web-foundation/01 | 0d8034cc | 4 | 1 | 14 | 0 | 15 | 2026-12-12 docs(design): GLON-SQL-DIALECT-01 proposal — REBO | KEEP: active / RC1 |
| diagnostics/gpk-1/iter/wt | 48 | ci/glon-task-iter-1 | 9707dad7 | 0 | 0 | 0 | 0 | 11 | 2026-12-02 distributions/worlds: record the five-platform an | T6: remove (published, completed) |
| diagnostics/c3-feasibility/wt | 45 | integration/c3-server | f93216a0 | 0 | 0 | 0 | 0 | 9 | 2026-11-29 json/web: JSON J1/J2 and W5.1 web module; server  | T6: remove (published, completed) |
| diagnostics/gpk-1/r3/wt | 45 | ci/glon-r3 | dd8344e8 | 0 | 0 | 0 | 0 | 9 | 2026-12-01 ci: run the GPK-1 WASM validation on ci/glon-r3 a | T6: remove (published, completed) |
| diagnostics/gpk-2/tcp-03 | 45 | io-hardening/01 | 58b17fd2 | 1 | 0 | 0 | 0 | 7 | 2026-12-14 feat(buf): GLON-BUFFER-02 owned buffer handles an | KEEP: active / RC1 |
| diagnostics/glon-host-1c/wt | 44 | experiment/glon-host-1c | 91ae73d2 | 4 | 0 | 0 | 0 | 10 | 2026-11-30 docs: GLON-HOST-1C report (M declaration fix, nat | KEEP (small; unpublished commits) |
| diagnostics/issue5-mem23/wt | 44 | fix/issue5-mem23-allocator | d3a0b8d4 | 0 | 0 | 0 | 0 | 9 | 2026-11-30 docs: record Issue #5 allocator-hint backport mea | T6: remove (published, completed) |
| diagnostics/glon-host-1b/wt | 41 | experiment/glon-host-1b | 34bf5832 | 2 | 0 | 0 | 0 | 7 | 2026-11-30 GLON-HOST-1B: native security replies, HTTP reque | KEEP (small; unpublished commits) |
| diagnostics/glon-host-1/wt | 41 | experiment/glon-host-1 | d9bd4462 | 1 | 0 | 0 | 0 | 7 | 2026-11-30 GLON-HOST-1: native host-data delivery for file a | KEEP (small; unpublished commits) |
| diagnostics/gpk-2/wt | 40 | design/gpk-2-build-config | 949eb274 | 0 | 0 | 0 | 0 | 2 | 2026-12-05 release: v0.2.0-rc.1 metadata draft and licensing | T6: remove (published, completed) |
| diagnostics/gpk-2/stall | 38 | fix/https-worker-stall | 1ca79327 | 0 | 0 | 0 | 0 | 1 | 2026-12-06 docs(help): HTTPS warning describes the configura | T6: remove (published, completed) |
| glon-worktrees/glon-language-spec | 36 | glon-language-spec | 621f093c | 3 | 0 | 4 | 3 | 2 | 2026-11-18 docs: prepare Glon language reference and grammar | KEEP (small; untracked screenshots, unpublished) |
| diagnostics/civetweb-redirect/wt | 36 | fix/civetweb-directory-redirect | 1502a69f | 0 | 0 | 0 | 0 | 0 | 2026-12-04 ci: Linux job for the CivetWeb directory-redirect | T6: remove (published, completed) |
| diagnostics/gpk-1/wasm/wt | 36 | ci/glon-r2-wasm | 4f4f9518 | 0 | 0 | 0 | 0 | 0 | 2026-12-01 ci: GPK-1 WASM validation job (pinned Emscripten  | T6: remove (published, completed) |
| diagnostics/issue5-asset-parts/wt | 35 | fix/issue5-asset-parts | 8b364f6c | 1 | 0 | 0 | 0 | 0 | 2026-11-30 worlds: serve the UI shell as bounded response pa | KEEP (small; unpublished commits) |
| diagnostics/review-a/wt | 34 | review/glon-architecture-review-a | e7aa0cb6 | 1 | 0 | 0 | 0 | 0 | 2026-11-30 docs: GLON Architecture Review A - runtime and na | KEEP (small; unpublished commits) |
| diagnostics/gpk-2/g3a-fix | 33 | fix/https-worker-stall-g3a | a1e055a6 | 2 | 0 | 0 | 0 | 0 | 2026-12-06 docs(gl-ops-1): production readiness measurements | KEEP: active / RC1 |
| glon-worktrees/glon-gui-paint | 33 | glon-gui-paint | 891c7932 | 0 | 0 | 0 | 0 | 1 | 2026-11-13 Add public Glon Paint mandala screenshot | T2: remove (published) |
| diagnostics/gv-tutorial/pages-main | 22 | DETACHED | d10c368f | 0 | 0 | 0 | 0 | 0 | 2026-11-29 Publish the Glon View tutorial to docs/view-tutor | T6: remove (published, completed) |
