# GLON-VPS-CLEANUP-02 — preservation evidence

The full small-evidence directory remains on the VPS at
`/var/tmp/glon-cleanup-02-evidence` (17 MiB, 555 files). Its SHA-256 manifest
is `SHA256SUMS` beside this file (manifest SHA-256
`b4a2cb3323535d585e17bd09c3655b4666518492315064025fd9e178458fb8a8`).

Contents:

- `unique-web/<retired-web-name>/` — only files whose SHA-256 content was not
  found in any retained web/release root during the 69,143-file comparison;
  ~13 MiB unique data (14 MiB allocated including per-target manifests), with per-target `SHA256SUMS`.
- `acct-r4-nonweb/` — 54 non-web files (apps, synthetic DBs, manifests, logs,
  binary) from seven retired ACCT-R4 staging trees, SHA-256 verified.
- `acct-r4-jsdom/` — 231 source/script files + package-lock; `node_modules`
  omitted as reproducible.
- `worktree-patches/`, `worktree-untracked/` — verified binary diffs and
  untracked files from the five dirty worktrees; also copied here into Git.
- `w510-ci-fix/fib-timing` — the only untracked 212K ELF from the retired
  W5.10 clone; source commit published on origin.
- `worktree-preservation.tsv`, `phase1-removal.log`, `removal-log.txt`,
  `web-unique-full.json` — exact preservation/removal records.

No large redundant archive was created. Genuine databases, backups, live
classroom, production rollback roots, current previews, WebKit, OpenCode,
OpenViking and active sessions were not included in this evidence or removed.
