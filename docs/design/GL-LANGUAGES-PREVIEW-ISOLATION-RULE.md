# GL-LANGUAGES Preview/Deployment Mutable-Inode Isolation Rule

Date: 2026-12-16
Status: standing rule established after the disclosed Pilot-12 `app.js`
hardlink incident.

## Rule

**Share immutable assets only. Mutable application scripts, configuration
files and databases must have independent inodes before modification.**

Concretely, in any preview, candidate, staging or deployment tree:

- A mutable path must be a regular file with `st_nlink == 1` and an inode not
  shared with any live, backup, previous-preview or comparison tree before it
  is edited, replaced in place, or opened for truncating/write mode.
- Mutable paths include HTML, JavaScript, CSS, JSON/curriculum/content
  configuration, `.webmanifest`, `.glon` bundles/scripts, Caddy/systemd/app
  configuration, and all database/state files (`.db`, `-wal`, `-shm`), plus
  any non-asset file not explicitly classified immutable.
- Only immutable static assets may be hard-linked across trees: `audio/`,
  `fonts/`, `characters/`, `libs/`, and `.wav/.mp3/.ogg/.mp4/.webm`,
  `.png/.jpg/.jpeg/.ico/.svg/.gif/.webp`, `.woff/.woff2/.ttf/.otf`, `.wasm`.
- Mutable symlinks are rejected; mutable files must be copied/unlinked before
  modification. Preferred replacement is write-temp-in-same-directory then
  `os.replace()`/`mv`, never truncating a shared inode.
- Databases and runtime state are always mutable and must be copied (e.g.
  SQLite backup API) to a new inode, never hard-linked from live/backups.

## Automated check

`scripts/glon_mutable_isolation.py` implements the rule:

```sh
# dry verification (fails if mutable files share inodes or symlink)
python3 scripts/glon_mutable_isolation.py check NEW_ROOT --compare LIVE_ROOT

# unlink/copy shared mutable files to independent inodes before editing,
# then verify against the live/previous root
python3 scripts/glon_mutable_isolation.py ensure NEW_ROOT --compare LIVE_ROOT
```

`ensure` leaves immutable asset hardlinks intact and replaces only shared
mutable regular files with independent copies. `check` reports mutable and
immutable counts, shared immutable count (# allowed), and every violation.

`docs/design/class-enrolment-01/deploy/deploy-class-enrolment-01.sh` runs
`ensure` on the new web tree before any build-string edit, runs `check` after
edits, and asserts the installed `app9457.glon` has `st_nlink == 1`.
`tests/class-enrolment-01/isolation_check.py` tests both the checker and the
real isolated preview/deploy rehearsal.

## Incident summary

During initial Pilot-12 preview preparation `cp -al` carried an existing
`student/app.js` hardlink into the candidate preview; an in-place preview write
therefore modified the shared inode (also linked by live staging/backups/PREV).
It was detected, original Pilot-11 bytes were reconstructed/restored to the
exact published hash via a new inode, and the live DB/services were not changed.
The deployment preflight now re-verifies the live Pilot-11 baseline hashes.

## Review of existing deployment and preview scripts

Reviewed 2026-12-16:

| Script | Finding | Action |
|---|---|---|
| `docs/design/account-management-01a/deploy/deploy-pilot11.sh` | Builds `NEWWEB` with `cp -al`, replaces changed files with `cp --remove-destination`, and relies on GNU `sed -i` creating a new inode for build-string edits. Other mutable files can remain hardlinked to the live/backup tree. Unchanged historical Pilot-11 deployment script/candidate is left frozen for its published hash identity. | Documented; future deployments use the class-enrolment script's mandatory isolation `ensure`/`check`. |
| `docs/design/class-enrolment-01/deploy/deploy-class-enrolment-01.sh` | Same `cp -al` base pattern in original Pilot-12 script. | Hardened in 01A: `ensure` before any mutable edit, `check` after, independent inode assertion for app. |
| `integrations/glon-languages/install-staging.sh` | Uses `cp -a` of the published web tree into a fresh stage, then patches the independent stage files. | Safe; no hardlink sharing. |
| `integrations/glon-languages-card-lessons/tools/deploy-educational-preview.sh` | Copies with `cp -a` into a fresh temp root before atomic symlink switch. | Safe; no hardlink sharing. |
| `integrations/glon-languages-card-lessons/tools/build_mandarin_preview.py` | Builds a fresh staging dir; shared baseline assets are read-only symlinks, while localized mutable scripts are written as new local files. Some unchanged code files (`learner.js`, `scheduler.js`, `register-sw.js`, `style.css`) remain symlinks to baseline; they are never modified by the builder, but this shares mutable script paths between trees. | Reviewed; current builder writes only new/local files (no in-place edits of shared targets). Future changes that edit these shared scripts must unlink/copy them first and run the isolation checker. |
| `integrations/glon-languages-card-lessons/tools/build_mandarin_edition.py` | GL-LANGUAGES-MANDARIN-03 integrated `/courses/mandarin/` builder: mutable shell files are copied/written as independent inodes; WASM/libs/fonts/characters/shared Cantonese audio are hard-linked immutable assets; accepted Mandarin narration MP3s are copied from the repository source; the builder verifies mutable isolation and deploy runs `--install-assets-only` after `ensure`/before `check`. | Safe under the rule; Mutable shell uses `st_nlink == 1`; immutable hard links only. |
| `integrations/glon-languages-card-lessons/tools/prepare-*-caddy-route.py` | Writes candidate/input output paths with Python `write_text`; output is intended to be a new candidate path, not a hardlink to live config. | Reviewed; operators must use a fresh output path and compare/apply via atomic install as documented in activation runbooks. |
| New isolated preview establishment | Manually copying preview trees with `cp -al` and editing files in place was the source of the incident. | New procedure: after `cp -al`, run `scripts/glon_mutable_isolation.py ensure NEW/web --compare PREV/web`, copy/backup DB via SQLite backup into a new inode, use atomic `os.replace()` for all candidate web replacements/build-string updates, and run `check` before starting services. Current `/var/tmp/glon-class-enrolment-01-preview/web` passes `check` against the retained Pilot-11 backup tree `/var/tmp/glon-card-accounts-stage/web.pre-pilot11-20261215T212126Z`, and its database is compared with the retained synthetic fixture `/var/tmp/glon-pilot12-fixtures/synthetic-pilot12-preview-accounts.db`; missing required references now fail explicitly. |
