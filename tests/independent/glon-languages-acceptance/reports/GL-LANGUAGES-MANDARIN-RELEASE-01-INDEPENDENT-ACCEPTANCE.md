# GL-LANGUAGES-MANDARIN-RELEASE-01 — independent acceptance

**Date:** 2026-12-18/19 · **Reviewer:** Claude (independent of DeepSeek, the implementer)
**Candidate:** `mandarin-release-01` at `8e8d1666e04a6fa8a25d0339594d36a9ee51503e`, on top of the deployed
`b211937d`. Fetched from DeepSeek's VPS repository as bundle `mandarin-release-01 ^b211937d`, sha256 `a8622948…`.
**Build:** `20261218-mandarin-release-01` (Mandarin edition only; root stays `20261216-srs9-pilot-12`).

## Verdict

**Technical content and upgrade path: ACCEPT.** The 48-lesson edition, the upgrade from the four-lesson edition
in a real returning browser, progress preservation, course separation, audio, and the normal deployment and
rollback all pass.

**Deployment: NOT YET.** Interrupted-operation recovery (`recover-mandarin-content-01.sh`) fails in 6 of 10 kill
points. Two of those failures leave students without the right edition while reporting success or failure
misleadingly (D3, R4; see §6).

- The windows are narrow (between two `rename` calls, or between a rename and a marker write). The normal path
  is sound.
- But this procedure exists for those moments, and for Pilot-12 the operator treated interrupted-deployment
  recovery (F3) as release-blocking.
- The fixes are confined to `recover()` and the marker order, and my harness re-runs all ten cases unattended
  in about 20 minutes.

**Recommendation:** deploy after DeepSeek corrects §6 R-M1–R-M4 and the ten cases pass on re-test.

**Native-speaker and teaching review is outstanding and not part of this verdict** (§9).

## 1. Method and environment

- **Stack.** The existing Pilot-12 stack script (`pilot12/p12stack.sh`) built a new isolated stack,
  `~/.cache/agent-tmp/mr01.sVfv` on the VPS:
  - real copies of the live app (`9253d0c3`, the deployed TEACHER-UI-01 app) and of the live web tree (330 MB);
  - a synthetic database;
  - its own Caddy edge with the live teacher-header rules.

  The earlier isolated stack had been retired on 2026-12-18 with operator approval, so the same tools were
  reused on a new directory.
- **Production was only read:** the copy, and the candidate's read-only preflight (§8).
- **Synthetic students:**
  - `mrA`: English class plus a Mandarin supplementary grant, like the two genuine Mandarin students;
  - `mrB`: English class only.
- **Browser.** One local Chromium at a time, with a **persistent profile**, through a fixed `http://localhost`
  proxy (a secure context) and an SSH tunnel. The real service worker installs, works offline and later meets
  the new build, exactly as a returning student's browser would.
- **Process notes:**
  - Two early harness errors were corrected, and their runs are kept in the logs: a random proxy port changed
    the origin between runs, and the Mandarin offline-unlock step was missing.
  - All checks below are from the corrected harness.
  - The first invocation of the `rolledback` phase printed no output (cause not captured); the immediate rerun
    passed and is the one reported.

| Tool (in `mandarin-release-01/`) | What it checks |
|---|---|
| `mr_static.py` | Candidate contents against the production copy |
| `mr_api.py pre/post` | Synthetic students, access control, server rows before and after |
| `mr_browser.py pre/presnap/post/rolledback` | The real browser upgrade |
| `mr_snap.py` | Whole-tree snapshot (sha256, inode, link count) and comparison |
| `mr_interrupt.py` | Ten kill points in DeepSeek's own `apply()`/`rollback()`, then DeepSeek's `recover` |

## 2. Content: 27/27 (`mr_static.py`)

- **Candidate checksums.** `SHA256SUMS` verifies all 152 files, and no file is unlisted.
- **Contents.** The candidate holds only edition content (48 bundles, 48 narration sidecars, 48 prompt-role
  files, curriculum, lexicon, audio manifest, deploy-meta) and the 4 build-metadata files. It has no app,
  runtime, root, English, teacher or tutorial file.
- **Beginner lessons preserved.**
  - The 12 bundle, narration and prompt-role files of `mandarin-01…04-day-01` are byte-identical to production.
  - The beginner unit (id, main unit, lessons, order, titles, labels) is unchanged.
  - The course id `yue-for-mandarin-01` and edition path are unchanged.
- **Curriculum.** 48 unique lesson ids in 2 main units and 7 units. The 44 intermediate ids follow
  `mandarin-intermediate-25…30-day-0N`, and every lesson has all three files.
- **Audio manifest.**
  - 253 → 2,531 entries, with unique resource ids and file names.
  - All 253 existing entries are unchanged as whole objects.
  - Every entry resolves: 1,335 Mandarin narration entries (from production or committed source, size-checked)
    and 1,196 shared Cantonese entries (1,195 in root audio, plus the edition-only clip `ee42b548…`).
  - Narration sidecars reference only manifest resources.
- **Metadata.** `version.js`, `sw.js`, `preview.html` and `student/index.html` equal production with only
  `20261216-srs9-pilot-12` → `20261218-mandarin-release-01`. Root `version.js` stays on Pilot-12.

## 3. Deployment, scope and disk (DeepSeek's wrapper on the stack copy)

- **Preflight and apply.** The preflight dry run reported `MANDARIN_CONTENT_PREFLIGHT_OK`. `--apply` took
  **67.5 s**; almost all of that is staging, and the live edition is untouched until one directory swap.
- **Smoke.** `MANDARIN_CONTENT_SMOKE_OK`, run against the stack's own backend (`DEPLOY_PORT` set explicitly;
  see §7, note N4).
- **Scope (whole-tree snapshots, `mr_snap.py`).**
  - 8 files changed and 2,410 added, all inside `web/courses/mandarin/`.
  - Nothing outside the edition changed. Every English and root file, `classroom/teacher.html`,
    `classroom/progress.html`, `app9457.glon` and the database are byte-identical, with the same inodes.
  - The only other effect is that 1,115 root audio files gained a link, exactly the new sharing.
- **Audio sharing.**
  - 1,195 shared Cantonese recordings are the **same inode** as root `web/audio/`.
  - All 1,335 narration files and all 152 installed candidate files have link count 1.
  - `fsi25c-s-7eb64cceb6.wav` exists only in the edition: root `/audio/…` returns 404, and the edition path
    returns 200 and decodes (4.53 s).
- **Disk.** The filesystem lost **54.6 MB** (54,599,680 B, including the 2,410 new directory entries and the
  backup). DeepSeek estimated 51.8 MB (49.4 MiB). Plan for about 55 MB per deployment, plus about 0.6 MB per
  retained backup.
- **Caching.** Every changed file is served with `Cache-Control: no-cache, no-store, must-revalidate,
  private, max-age=0`, so no restart is needed.

## 4. Real browser upgrade: 4 + 2 + 22 + 4 checks

### Before the upgrade (beginner edition, `mr_browser.py pre` 9/9, `presnap` 2/2)

- Both service workers controlled their pages, and `mrA` signed in. The beginner edition showed exactly the 4
  lessons (40 cards each).
- `mandarin-02-day-01` was studied online and synced.
- The student then went offline. The edition loaded from the service worker and was unlocked with the password
  (the Pilot-09 offline-unlock behaviour). `mandarin-03-day-01` was studied, leaving **41 unsynced local rows**.
- Saved state: resume positions `02` → card 23/40 and `03` → card 8/40, plus local progress for 4 lessons.
  The cache was `glon-path-courses_mandarin-20261216-srs9-pilot-12`.

### After the upgrade (same profile, `mr_browser.py post` 22/23 in the final run)

- **Service worker.**
  - The returning browser moved to `glon-path-courses_mandarin-20261218-mandarin-release-01`, and the old
    Mandarin cache was **removed**.
  - The root cache `glon-static-20261216-srs9-pilot-12` was untouched.
- **Local progress kept.**
  - All 4 lessons' local progress was kept and none regressed. Review history was kept.
  - **The student resumed exactly where they had stopped** (02 → 23/40, 03 → 8/40). This held although the
    in-lesson `glon-adaptive:<build>:…` keys still carry the old build id.
- **Offline rows upload.** The 41 offline rows uploaded after the upgrade (first run). In the final run the
  queue was larger (about 120 rows from re-opening all 48 lessons). It drained completely in 73 s, measured
  separately, but not within the 240 s window during that run; the only failing check was this timing.
- **Curriculum.** 2 main units: the beginner unit is the 4 original lessons, the intermediate unit 44.
- **All 48 lessons open** in the player and show a card. The beginner card counts are unchanged.
- **Narration and Cantonese audio.** An intermediate card shows a Chinese target and the Mandarin narration
  bar. Its play buttons fetched Mandarin narration MP3s and the Cantonese WAV (all 200). Narration, a shared
  Cantonese recording and the edition-only clip all **decode as audio** (2.66 s, 1.82 s, 4.53 s).
- **A full intermediate lesson** (`mandarin-intermediate-26-day-01`, 78 steps) played to the end, synced and
  recorded locally under the Mandarin course.
- **Offline after the upgrade.** The edition unlocks, lists 48 lessons and reopens a studied intermediate
  lesson.
- **English.** `/student/` still loads on the Pilot-12 build. Local English and Mandarin progress stay
  separate.

### Server (`mr_api.py` pre 9/9, post 8/8)

- The other 8 synthetic students' rows are unchanged.
- `mrA`'s English row keeps its progress. The real English app re-saved my API-created row (version and state
  format only).
- The earlier Mandarin rows were kept and none regressed. 48 Mandarin lessons and 83 review rows are stored
  under `yue-for-mandarin-01`.
- No `mandarin-*` lesson is stored under the English course id, for any student.
- **Course separation in sync:** English sync has no Mandarin lesson, and Mandarin sync no English lesson.
- **Access control unchanged.** `mrB` (no grant) gets 403 on Mandarin sync and save, before and after the
  upgrade, including for an intermediate lesson. Database integrity `ok`.

### Rollback, browser (`rolledback` 4/4)

The same browser returns to the beginner cache and shows the 4 beginner lessons; local beginner progress is
present.

## 5. Normal rollback and re-deployment

- **Rollback.** The dry run is a plan only, and `--apply` takes **5.2 s**.
- **Restored tree.** All **5,609 web files are byte-identical** to before the deployment, with the same file
  set. Every root audio link count is back to its original value. The app is unchanged.
- **Clean-up.** The backup is kept and no temporary directory remains.
- **Re-deployment.** A fresh `--apply` after the rollback succeeds (smoke OK).

## 6. Interrupted-operation recovery: 4/10 (`mr_interrupt.py`) — release-blocking

**Method.** Each case ran on a production-like copy: immutable assets hard-linked, every mutable file
independent. DeepSeek's `apply()` or `rollback()` was killed with `os._exit(137)` at an exact point, so no
`except` or `finally` handler ran, as with a power loss. DeepSeek's `recover-mandarin-content-01.sh --apply`
then ran, and the edition was classified against the before and after snapshots.

| Case | Edition after the kill | After `recover` | Result |
|---|---|---|---|
| D1 killed while staging | beginner | beginner, clean; preflight passes again | PASS |
| D2 after the `staged` marker | beginner | beginner, clean | PASS |
| **D3 between the two renames** | **absent** | **still absent**, exit 0 "deploy-staging-cleaned", marker removed; beginner tree left in `.mandarin-pre-*` | **FAIL — Mandarin course missing, reported as recovered** |
| D4 after both renames | release, not yet verified | release left live and unverified, reported as "staging cleaned"; old tree left | FAIL |
| D5 after the `swapped` marker | release | beginner restored, clean | PASS |
| D6 before removing the old tree | release | release verified; old tree left | FAIL (minor) |
| R1 rollback killed while staging | release | release, clean | PASS |
| R2 after the `swapping` marker | release | exit 1 "unrecoverable state" although nothing was swapped; marker and stage left | FAIL (fails safe, manual work) |
| R3 between the two renames | absent | release restored, marker removed, then **exit 1** (checks the release against the beginner baseline) | FAIL (misreports) |
| **R4 after both renames (rollback complete)** | **beginner** | **release put back live**, exit 1, beginner tree left in `.mandarin-broken-*` | **FAIL — undoes a completed rollback** |

**Causes, from `mandarin_content_release.py`:**

- **R-M1.** `apply()` writes `staged` *before* `rename(edition → old)`, and the next marker (`swapped`) comes
  only after both renames. `recover()` treats `staging`/`staged` as "live untouched" and does not look at
  `oldTemp`. A kill between or after the renames therefore loses or hides the old tree.
  - **Fix:** write a `swapping` marker before the first rename. In recovery, decide from what exists:
    `oldTemp` present and `edition` absent → rename `oldTemp` back.
- **R-M2.** Rollback recovery assumes `oldTemp` is the tree to restore, and validates against the *beginner*
  baseline. But in a rollback, `oldTemp` is the *release* and `stage` is the beginner. It also returns
  "unrecoverable" when nothing has been renamed yet, and removes the marker *before* validating.
  - **Fix:** recover by direction. Stage present with old absent → rollback not started, so drop the stage and
    keep the release. Edition absent → complete the rollback from the stage (or restore the release). Edition
    is beginner and old present → rollback completed, so remove old. Validate against the matching reference
    (baseline or the record's release hashes), and remove the marker only after validation succeeds.
- **R-M3.** After the `verified` state, recovery does not remove a leftover `.mandarin-pre-*` (D6).
- **R-M4.** Recovery messages must say what is now live (beginner or release, verified or not), so the
  operator is never told "staging cleaned" while an unverified release is live (D4).

**Exposure.** Leftover `.mandarin-*` directories are **not served** (a probe returned 404), so the stray
directories cost disk and clarity, not privacy. Each holds a full edition tree, up to about 100 MB, until
someone removes it by hand.

## 7. Further findings (none caused by this release)

- **P1 — pre-existing in production: `/courses/mandarin/script-map.json` returns 404.**
  - The edition's `host.js` fetches `script-map.json` relative to the edition, but the edition build never
    copied it; the root has one (200). Live production returns 404 today, and every lesson opening logs it
    (49 times in the final run).
  - DeepSeek's own browser test filters this exact 404 out of its error check instead of reporting it.
  - **Fix:** content-only. Include `script-map.json` in the edition; this release could carry it.
- **P2 — pre-existing: the English app tries to upload a Mandarin lesson under the English course.**
  - Opening `/student/` as a student with Mandarin access sends
    `PUT /api/lesson?lesson=mandarin-01-day-01&course=cantonese-foundations`. The server correctly refuses it
    (400 `invalid state structure`), so nothing is stored under the wrong course (0 such rows).
  - Reproduced on the **rolled-back beginner edition**, so it is existing Pilot-12 behaviour, affecting the two
    genuine students with Mandarin access.
  - The Mandarin page then showed `云端：4 项被拒绝的保存已隔离` ("4 rejected saves quarantined"). I
    established that one of these is the refused cross-course upload, but not what the other three were.
  - For DeepSeek to investigate in the client (`cloud.js`), separately from this content release.
- **N1 — sync throughput.** The client uploads about 2 rows per second. One completed intermediate lesson
  produces about 80 review rows (about 40 s); opening many lessons queues more. The queue always drained in
  testing, with 409 "stale lesson version" conflicts resolved by the sync protocol. This is information, not a
  release defect.
- **N2 — shared audio is identified by name, not content.** Names like `fsi-01-01-1.wav` are not
  content-addressed, and the manifest records size only. Sharing by hard link (80 links today, 1,195 after
  this release) is safe as long as root audio files are **never rewritten in place**; replacing by rename is
  safe.
  - **Standing condition:** treat `web/audio/*` as immutable. Optionally make shared audio read-only, or add
  sha256 to the manifest.
- **N3 — DeepSeek's service-worker test did not exercise a real upgrade.** It opened a fresh browser on the new
  build and created an "old" cache by hand. §4 above tested a browser that installed the beginner edition, held
  unsynced offline progress, and then met the new build.
- **N4 — rehearsal pitfall.** `deploy-mandarin-content-01.sh` defaults `DEPLOY_PORT` to the live 9455 and runs
  smoke whenever the production unit is active, even when `DEPLOY_ROOT` points to a test copy. A rehearsal that
  forgets `DEPLOY_PORT` would smoke-test the live site against the copy, fail, and automatically roll back the
  copy. Production files are never touched. Suggest: require `DEPLOY_PORT` whenever `DEPLOY_ROOT` is not the
  production root.

## 8. Production state (read-only)

- DeepSeek's preflight, which I confirmed performs no writes, run against
  `/var/tmp/glon-card-accounts-stage`, reports `MANDARIN_CONTENT_PREFLIGHT_OK`. Live production still matches
  the 1,102-file baseline the candidate was built from.
- No marker was written, and the edition directory's modification time is unchanged.
- The service is unaffected: main PID 5584, NRestarts 0.

## 9. Outside technical acceptance (outstanding)

- **Native-speaker review.** All 1,196 shared Cantonese recordings are still `approved: false` (verified in the
  manifest). The 1,335 Mandarin TTS narration clips (`zh-CN-XiaoxiaoNeural`) and the Mandarin explanations
  have not had native review. Prototype items relinked from the preview also need review.
- **Teaching quality and student evaluation feedback** are outstanding before wider use.
- **Operational.** After any deployment, supplementary Mandarin access continues through the teacher
  interface. No grants change.

## 10. Disk and retention

- **Test environment** (`~/.cache/agent-tmp/mr01.sVfv`): about 1.0 GB.
  - 148 MB `repo` (the candidate's `git archive`);
  - 330 MB `stage` (the production copy) plus about 110 MB from two deployments and their backups;
  - 418 MB `int/` (ten interruption cases).
- **VPS free:** 11.3 GB. The stack is stopped and kept, so DeepSeek's recovery fix can be re-tested
  (`mr_interrupt.py` in about 20 minutes, `mr_browser.py` if `recover` changes anything else).
- **Locally:** 63 MB of Chromium profiles and logs in the scratchpad.
- **Retirement** will be requested after the re-test.

## 11. Evidence

`mandarin-release-01/evidence/` contains:

- `vps/`: static, API, apply, rollback, re-deploy and interruption logs, the snapshot comparison and the backup
  listing;
- `browser/`: all browser runs including the corrected harness errors, and the pre-upgrade state.

No credentials are included; the scan found no synthetic or production password.
