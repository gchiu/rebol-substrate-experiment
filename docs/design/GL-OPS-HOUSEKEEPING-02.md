# GL-OPS-HOUSEKEEPING-02 — `/tmp` tmpfs cleanup

Date: 2026-12-10
Scope: development VPS; no SRS8 change, no service restart, no active session
terminated.

## Result

| | Before | After |
|---|---:|---:|
| `/tmp` tmpfs | **899 MB / 92%** | **189 MB / 20%** |
| `/tmp` available | 89 MB | 799 MB |
| `/tmp/opencode` data | 711 MB | 0 (1,260 symlinks) |
| Root filesystem | 26 GB used / 12 GB free (69%) | 27 GB used / 12 GB free (71%) |
| Memory used | 1.5 GiB | 1.3 GiB |
| Memory available | 480 MiB | 673 MiB |
| Swap used | 1.2 GiB | 489 MiB |

`/tmp` is below the 25% target (20%). The root filesystem still has 12 GB
available; the 736 MB archive is disk-backed as intended.

## What `/tmp/opencode` contained

1,260 top-level entries and 46,490 files: historical Glon repositories, Git
worktrees, test/build trees, package roots, browser helper libraries and
measurement logs. No active OpenCode process had a working directory or open
file there (checked `/proc/*/cwd` and `/proc/*/fd`). The OpenCode session store
under `~/.local/share/opencode` was not touched.

The largest entries included `nb` (143 MB), `m12-clean`/`m12-clean2` (69 MB
each), `caddy-test` (53 MB), `issue10-host` (48 MB), `glon-w56` (45 MB),
`issue10-setline`/`issue10-measure` (48/49 MB), `browserlibs`, `dstore`,
`w510-pages-full`, and `android-scroll`.

## Relocation and preservation

Everything was moved to disk-backed:

```text
/var/tmp/opencode-archive-20261210
```

Each original `/tmp/opencode/<name>` is now a **symlink** to the archive, so
existing paths and Git worktrees continue to work. The archive contains:

- 1,260 top-level entries, 46,490 files, about 621 MB apparent / 772 MB on
  disk;
- `INVENTORY.json` with source/archive/file/byte counts and symlink count;
- `GIT-REPOS.json` with Git state for the three worktrees;
- `README.md` with the relocation policy.

Git worktrees retained with unpushed work:

| Worktree | HEAD | Unpushed commits |
|---|---|---:|
| `glon-w56` | `ad1a9d27` | **610** |
| `m12-clean` | `3141e80` | **45** |
| `m12-clean2` | `1146d55` | **45** |

All three remain clean and `git status` works through the symlinked paths.
No unique engineering evidence was deleted; Git-clean copies and historical
logs are preserved in the archive.

## Preserved tmpfs content

The immutable independent acceptance baseline remains at
`/tmp/glon-accept-baseline` (and the repository suite under
`tests/independent/glon-languages-acceptance`). Also retained: the FSI OCR PDF,
the tutorial video, course-release fixtures and the existing `/tmp/opencode`
path symlinks. `/tmp` now has 799 MB free.

## Private disk-backed TMPDIR

Established:

```text
/home/graham/.cache/agent-tmp     (mode 0700, disk-backed)
```

Configured for future sessions through:

- `~/.config/environment.d/90-agent-tmp.conf`:
  `TMPDIR=/home/graham/.cache/agent-tmp`
- `systemctl --user set-environment TMPDIR=/home/graham/.cache/agent-tmp`
- guarded `export TMPDIR` blocks in `~/.bashrc` and `~/.profile`

The currently running OpenCode daemon was not restarted, so its already-running
process retains its old environment; future user units/shells use the
disk-backed directory. Large builds and acceptance tests must explicitly use
`/var/tmp` or `~/scratch` in the current session.

## Policy

Added to `AGENTS.md` under “Housekeeping and backup retention”:

- `/tmp` is a small tmpfs for short-lived scratch only. Large builds, Git
  worktrees and acceptance runs belong under `/var/tmp` or `~/scratch`.
- Before deleting a historical directory, check `/proc/*/cwd` and open files,
  verify Git recoverability (including unpushed commits and worktrees) and
  preserve unique evidence.
- Keep the `/var/tmp/opencode-archive-20261210` archive and its Git worktrees
  until their unpushed commits are exported; do not delete a worktree whose
  `.git` pointer or branch is unique.
- Keep the independent acceptance baseline and repository suite.
- Use `TMPDIR=/home/graham/.cache/agent-tmp` for future agent sessions.
- Recheck `df -h /`, `df -h /tmp`, `free -h` and swap before/after cleanup.

## Verification

- No active service was restarted or modified: accounts staging, FSI preview,
  FSI authoring stage, production, SRS6 test server, Caddy.
- No SRS8 code or data was changed.
- `/tmp` 20%; root 12 GB free; swap usage reduced from 1.2 GiB to 489 MiB.
- Git worktrees `glon-w56`, `m12-clean`, `m12-clean2` still report `git status`
  successfully via `/tmp/opencode/<name>`.
