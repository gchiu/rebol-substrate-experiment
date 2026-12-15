# GL-LANGUAGES-PILOT-11 — deployment readiness

**Status: ready to deploy once three local commits are pushed and the
operator approves.** Nothing has been deployed. The live classroom still
serves `20261214-srs9-pilot-10`.

| | |
|---|---|
| Date | 2026-12-16 |
| Build | `20261215-srs9-pilot-11` |
| Application | `design/account-management-01a` 53aa9be3, independently accepted (`GL-LANGUAGES-ACCOUNT-MANAGEMENT-01A-INDEPENDENT-ACCEPTANCE.md`, d971fc04) |
| Release update | `account-management-01a` **87c8b523** (local): the deploy installs the tutorial; rollback restriction documented. Candidate app and web files unchanged. |
| Tutorial | `tut-20261216a`, `acct-r/runtime` **9280c0a1** (local) |
| Evidence logs | `acct-r/runtime` **d5f9f5c7** (local) |
| Runtime | unchanged: `glon-o2` 196288e4…, `web.glon` d9437ad3…; SQLite unchanged; frozen S1 untouched |

## 1. Publication

| Ref | GitHub | Local |
|---|---|---|
| `design/account-management-01a` | 53aa9be3 (accepted candidate) | 87c8b523 (+1 release commit) |
| `design/gpk-2-acct-r` | d971fc04 (both acceptance reports, probes) | d5f9f5c7 (+ tutorial, + logs) |
| `design/glon-languages-policy` | 8b199a86 (pilot-10 baseline, merged into 01A) | — |

Deployment builds `SRC` with `git archive` from the two `origin/design/*`
refs, so **both pushes must happen first**.

## 2. Tutorial (release gate G13)

- **New section 2, "Your password":**
  - changing a password in Account settings;
  - the 8–128-byte rule;
  - other devices are signed out after a change;
  - forgetting a password: the teacher's temporary password and the forced
    "Change temporary password" screen, with lessons hidden until the change
    and queued progress restored afterwards;
  - offline devices keep the old password until they reconnect.
- **Elsewhere in the page:** Signing in now mentions Account settings, and
  Quick start step 1 mentions temporary passwords. Both navigation lists
  link the new section, and sections 3–14 are renumbered.
- **Full recapture on pilot-11:** every classroom screenshot and the video,
  on an isolated pilot-11 stack (candidate app and web, Caddy copy, fresh
  database, demo accounts only). This was needed because Account settings
  now appears in the Cloud account panel.
  - New screenshots d34–d38 and m06. The preview screenshot p01 is kept,
    since the preview is unchanged.
  - The video is 89 s with 26 captions, three of them new: changing a
    password, the temporary password, and progress returning.
- **`TESTED-BUILD.json`:** records the pilot-11 file hashes (candidate app
  0c2f97dd…, `cloud.js` 69690f95…, `version.js` eb269885…, runtime),
  hashes for all 47 assets, and these checks:
  - `check_tutorial.py` **12/12**;
  - `tests/tutorial.js` Python port **20/20**;
  - all **33 video frames** reviewed.
- **The guard wasn't weakened:** the leak check flagged the wording
  "password:" followed by a word, so I reworded three sentences rather than
  relax the check.
- **Deployment:** `deploy-pilot11.sh` now requires `SRC/tutorial`, checks it
  is `tut-20261216a` and names pilot-11, and installs it into the new tree
  before the build-string pass, as pilot-10 did. The guide ships with the
  player and is no longer falsely relabelled. Rollback restores pilot-10's
  tree and its tutorial.

G13's pre-deployment conditions are met. It closes with the post-deployment
live tutorial check (§5).

## 3. Rollback restriction (documented in `DEPLOY-ROLLBACK.md`)

While pilot-10 runs after a rollback, **an account awaiting a forced password
change can't sign in at all**:
- the correct temporary password gets 500 "session store failed";
- a wrong password gets 401;
- a pilot-10 teacher reset doesn't help (reset 200, then sign-in 500);
- other students are unaffected, the server stays up, and progress is kept.

The only remedy is to re-deploy pilot-11. The document includes a read-only
query to list the affected accounts before rolling back, so the teacher can
tell those students to wait.

## 4. Rehearsal and preflight

| Check | Result |
|---|---|
| Rehearsal, deploy and rollback with the tutorial (`rollback_rehearsal.py`; isolated `cp -a` copy of live app and web, synthetic database) | **36/36, `PILOT11_ROLLBACK_REHEARSAL_OK`**. Includes "tutorial installed" on deploy and "pilot-10 tutorial restored" on rollback, the guard, re-deploy, and live unchanged. |
| Real preflight against live (`deploy-pilot11.sh SRC`, dry run) | `preflight ok: live 20261214-srs9-pilot-10, candidate 20261215-srs9-pilot-11, 13222 MB free`; live directory listing unchanged; service active |
| Live database, read-only | 5 active (IDs 247, 248, 249, 250, 254), 224 archived, 17 quarantined; no password tables yet; service NRestarts 0 |

## 5. Deployment procedure (after approval)

1. On the VPS, build `SRC` from `origin/design/account-management-01a` and
   `origin/design/gpk-2-acct-r` as `DEPLOY-ROLLBACK.md` describes.
2. Run `deploy-pilot11.sh "$SRC"` (preflight), then
   `deploy-pilot11.sh "$SRC" --apply`. The script:
   - backs up the database with the SQLite backup API and checks integrity;
   - stops the service, swaps by rename and starts it;
   - smoke-tests the build string and the password route.
3. Post-deploy checks, with disposable accounts only:
   - teacher reset → forced change → progress restored;
   - self-service change;
   - P1–P7 privacy;
   - the tutorial (12 + 20 checks, live `TESTED-BUILD.json` = `tut-20261216a`);
   - the five genuine accounts unchanged;
   - quarantine the disposable accounts and close G13.
4. Rollback: `rollback-pilot11.sh <TS>`. The database isn't restored, so
   progress is kept; flagged accounts are guarded (§3).

## 6. Non-blocking items

- **N1:** rollback restriction, as above.
- **N2:** don't adopt the F2 callback containment without a ROLLBACK on
  contained errors.
- **N3:** DeepSeek's tests default to a live-database copy.
- **N4:** a deploy failure after the service stop leaves the classroom down,
  so deploy attended.
- **N5 (new, user interface):** on the forced-change screen, the bottom
  status line says "Signed out — sign in to study" while the badge says
  "Signed in as …". This comes from DeepSeek's `cloud.js` and would be a
  wording fix; the tutorial describes the badge and panel text.
- **Other:**
  - add "Your password" to `tests/tutorial.js`'s required-section list when
    the test is next updated;
  - the uncommitted Chinese caption file for the old video
    (`walkthrough.zh-Hant.vtt`, in another worktree) doesn't match the new
    video, isn't shipped, and needs redoing before any YouTube upload.

## 7. Artefact retirement

- **What was removed:** `/home/graham/.cache/agent-tmp/am01t.0oii`, under
  the AGENTS.md policy and with operator approval.
- **Inventory:** 670,488 KB.
- **Dependency checks:** no unit, port, cwd, open file or Caddy route
  referenced it.
- **Data checks:** all 17 databases synthetic, with 0 live usernames or
  hashes.
- **Preservation:**
  - scripts are in Git;
  - the 8 run logs are in d5f9f5c7, checksums verified against the VPS
    copies.
- **Removal and measurements:** exact path only. `/` went from 66% (13G
  free) to 65% (13,569 MB free); `/tmp` stayed at 22%; swap unchanged.
- **Verified after removal:** live 200 with 0 restarts, teacher 401, preview
  unchanged and listening, OpenCode and OpenViking up.
- **Recorded:** `~/glon-languages/backups/HOUSEKEEPING-20261215.md`.
