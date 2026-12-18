# GL-LANGUAGES-MANDARIN-RELEASE-01 — corrections re-acceptance (`bb15edc`)

**Date:** 2026-12-19 · **Reviewer:** Claude (independent of DeepSeek, the implementer)
**Candidate:** `mandarin-release-01` at `bb15edcf659b9ff468b1c407d0c4a41f46aea554`, one commit on the
`8e8d1666` I reviewed first (`GL-LANGUAGES-MANDARIN-RELEASE-01-INDEPENDENT-ACCEPTANCE.md`).
**Build:** unchanged, `20261218-mandarin-release-01`.

## Verdict: ACCEPT for deployment, subject to operator approval

| Item in the brief | Result |
|---|---|
| 1. The ten interruption-recovery cases, unchanged | **10/10 PASS** (first round 4/10). D3 and R4, the two serious failures, are fixed. |
| 2. `script-map.json` 404 | **Gone.** Served 200 on beginner and intermediate lessons; a browser run shows no non-API error at all. |
| 3. Shared audio immutable; accepted curriculum preserved | **Yes.** The new guard refuses both kinds of tampering at preflight. The deployed edition equals the accepted one except for `script-map.json` and `deploy-meta.json`. |
| 4. Diagnosis of the four quarantined saves | **Confirmed**, from the server log, the client code and the browser's own stored quarantine list. Kept as a separate milestone. |
| 5. Deployment readiness | **Ready.** The production preflight passes and changes nothing. Commands are in §7. |

Native-speaker review and teaching-quality feedback remain outstanding, exactly as in the first report (§9
there). They are not part of this technical verdict.

## 1. What changed (`git diff 8e8d1666 bb15edc`)

- **Candidate content.** One file was added, `web/courses/mandarin/script-map.json`. It is byte-identical to
  the root `script-map.json` in live production (sha256 `23746a0a…`, 1,673 B), and the baseline now pins that
  hash (`rootScriptMap`). `deploy-meta.json` records the new source commit, and `SHA256SUMS` lists the new
  file. **None of the 48 bundles, narration, prompt roles, curriculum, lexicon or audio manifest changed.**
- **`mandarin_content_release.py`:**
  - `recover()` was rewritten to decide from what exists on disk (R-M1–R-M4);
  - new `swapping` (deploy) and `swapped`/`verified` (rollback) markers;
  - shared-audio immutability checks at preflight and a fingerprint check after the swap;
  - `script-map.json` added to validation, the protected-file hashes and the smoke test.
- **`deploy-mandarin-content-01.sh`:** `DEPLOY_PORT` is now required when `DEPLOY_ROOT` is not production
  (N4).
- **Documentation and tests:** DeepSeek's quarantine diagnosis
  (`docs/design/GL-LANGUAGES-CROSS-COURSE-QUARANTINE-01.md`), updated deployment documentation, and DeepSeek's
  own tests and evidence.
- **Not touched:** app, runtime, student or teacher client files. `cloud.js` and `app.js` are byte-identical
  to `b211937d`, which is what runs in production.

## 2. Interruption recovery: 10/10 (`mr_interrupt.py`, unchanged)

Same stack as round one (`~/.cache/agent-tmp/mr01.sVfv`), with its repository replaced by a `git archive` of
`bb15edc` and the stage restored to the beginner edition by the `8e8d166` tool's own rollback.
`mr_interrupt.py` is byte-identical to round one.

| Case | Round 1 (`8e8d166`) | Now (`bb15edc`) |
|---|---|---|
| D1 killed while staging | PASS | PASS → beginner |
| D2 after `staged` | PASS | PASS → beginner |
| **D3 between the renames** | **FAIL: edition missing, exit 0** | **PASS → beginner** (`deploy-restored`) |
| D4 after both renames | FAIL | PASS → beginner |
| D5 after `swapped` | PASS | PASS → beginner |
| D6 before removing the old tree | FAIL (stray tree) | PASS → release, old tree removed |
| R1 rollback staging | PASS | PASS → release |
| R2 after `swapping` | FAIL (exit 1) | PASS → release |
| R3 between the renames | FAIL (exit 1) | PASS → beginner (rollback completed) |
| **R4 after both renames** | **FAIL: release reinstated** | **PASS → beginner** (`rollback-completed`) |

**In every case:**
- `recover --apply` exits 0;
- no marker and no `.mandarin-*` directory remain;
- the result line names what is live (`MANDARIN_CONTENT_RECOVER_LIVE: beginner|release verified=true`);
- where the result is beginner, a follow-up preflight passes again.

**My own artefact in the first attempt.** The first attempt on `bb15edc` recovered every case correctly, but
recorded 10 FAILs. The only "stray directory" in each was `.mandarin-pre-PROBE`, the directory I had created in
the stage in round one to prove that dot-directories are not served. That was my artefact, not DeepSeek's. I
moved it out of the web tree (not deleted; it is now `mr/probe-dir-moved-out`) and re-ran the unchanged
harness. Both runs are in the evidence (`interrupt-bb15-run1-probe.stdout`, `interrupt-bb15.stdout`).

## 3. Normal deployment and rollback on the stack copy

- **Deploy:** the DeepSeek wrapper reported `rc 0` in 68.8 s and `MANDARIN_CONTENT_SMOKE_OK`, with
  `"sharedAudioRootUnchanged": true`. Filesystem use was +54.5 MB (+54.6 MB in round one).
- **Scope** (`mr_snap.py compare`): 8 files changed and 2,411 added, all inside `web/courses/mandarin/`; one
  more file than round one, which is `script-map.json`. The only change outside the edition is that 1,115 root
  audio files gained a link, all shared with the edition. App, database, English, root and teacher pages are
  byte-identical, with the same inodes.
- **Rollback:** `rc 0` in 4.5 s. The 5,609-file web tree is byte-identical to the original production copy.
- **Link counts.** These looked higher after the rollback, because my interruption harness hard-links the same
  immutable files into its case copies. I counted every link from the stage and the case directories: every
  stage file's link count is fully accounted for by those, and no file has fewer links than before. So the
  release leaves no extra hard link behind.
- **N4:** the wrapper now stops with `DEPLOY_PORT is required when DEPLOY_ROOT is not the production root` for
  a rehearsal that forgets the port.
- **Re-deployment:** deploying `bb15edc` again after all this succeeds (`rc 0`).

## 4. `script-map.json`

- `/courses/mandarin/script-map.json` returns 200, the same sha256 as `/script-map.json`. The smoke test now
  checks its schema and its 30 entries.
- **Browser** (`mr_scriptmap.py`; one headless Chromium with a fresh profile, closed afterwards): signed in as
  the synthetic `mrA`, then opened `mandarin-01-day-01`, `mandarin-intermediate-25-day-01` and
  `mandarin-intermediate-30-day-07` (first beginner, first and last intermediate).
  - All three opened.
  - `script-map.json` was requested 3 times and got 200 each time.
  - **No non-API error of any kind** was recorded. In round one there were 49 × 404 for this file.
- **Live production** still returns 404 for `/courses/mandarin/script-map.json` today. It goes away when this
  release is deployed.

## 5. Shared audio immutability and curriculum preservation

- **Curriculum.** The deployed `bb15edc` edition, compared by sha256 with the deployed `8e8d166` edition that
  passed the full browser upgrade acceptance, differs only in `script-map.json` (added) and `deploy-meta.json`.
  The four beginner lessons, the 44 intermediate lessons and all 2,531 manifest entries are unchanged, so round
  one's curriculum and browser results carry over without repeating them.
- **New guard, tested negatively** on scratch copies of the candidate, against a beginner production-like copy,
  with `SHA256SUMS` recomputed so that only the guard can object:

  | Tampering | Result |
  |---|---|
  | none (the real candidate) | `MANDARIN_CONTENT_PREFLIGHT_OK` |
  | a shared entry changed (`word-zoi3-gin3`, `approved` → `true`) | `STOP: shared Cantonese audio is immutable: manifest entry changed for word-zoi3-gin3; replacement requires a new file/resource id and inode` |
  | a new resource id pointing at an existing root file | `STOP: shared Cantonese audio is immutable: replacement must use a new file/inode, not an existing root file: word-zoi3-gin3.wav` |

  Both refusals come at preflight, and no marker is written.
- **After the swap**, `apply()` and `rollback()` now compare a fingerprint of every shared root recording
  (name, inode, size, modification time, sha256) and fail if any changed.
- **Standing condition** (unchanged from round one): `web/audio/*` is never rewritten in place.
- **Approval status.** The guard means that approving recordings later (`approved:true`) needs a new resource id
  or a root manifest update, not an edit of the Mandarin manifest alone. That is the intended immutability.

## 6. The four quarantined saves: diagnosis confirmed; separate milestone

DeepSeek's diagnosis (`GL-LANGUAGES-CROSS-COURSE-QUARANTINE-01.md`) is that all four were **one phantom row
quarantined repeatedly**. I confirmed it three ways:

1. **Server log of my round-one stack** (2,453 requests): the only 400 or 413 API responses in the whole test
   are 5 identical `PUT /api/lesson?lesson=mandarin-01-day-01&course=cantonese-foundations`. Nothing else was
   refused.
2. **The browser's own quarantine list** (`glon-cloud-quarantine-v1`, read from my saved round-one profile):
   every entry is the same key, `cantonese-foundations\u0000mandarin-01-day-01` with
   `error: "invalid state structure"`, each with a new timestamp. The count displayed (4) was taken before the
   fifth refusal.
3. **The client code** (`student/cloud.js`, unchanged since production `b211937d`):
   - `snapshot()` skips only the current course's item keys, and turns every other `xxx:` item key into a
     lesson id of the current course;
   - the 400/413 path appends `{key, error, at}` to the quarantine list with no de-duplication
     (`q.slice(-20)`).

**Impact.**
- No progress was lost and nothing was stored under the wrong course; the server refuses the row.
- The cost is a misleading "rejected saves quarantined" message for students with Mandarin access, which grows
  each time the student moves between the two editions.
- It is pre-existing (it reproduces on the rolled-back beginner edition) and independent of this content-only
  release.
- DeepSeek's proposed five-part fix is reasonable: course-only snapshot, legacy key migration, validation
  before upload, quarantine de-duplication, regression tests. It belongs in its own milestone, as instructed,
  with its own acceptance; it changes shared synchronisation code.

## 7. Deployment readiness

- **Production preflight** with `bb15edc`'s own wrapper against `/var/tmp/glon-card-accounts-stage`:
  `MANDARIN_CONTENT_PREFLIGHT_OK`, `dry run: nothing changed`.
  - Before and after: same edition modification time, no marker, build `20261216-srs9-pilot-12`.
  - `glon-accounts-staging.service` active, MainPID 5584, NRestarts 0.
  - Production still matches the 1,102-file baseline, including the root `script-map.json` hash.
- **No writes in preflight.** I traced its call graph (12 functions): no write, rename, link, delete or
  subprocess call.
- **Smoke test.** The wrapper's default unit is `glon-accounts-staging.service` on port 9455, which is the real
  production unit, so a production deployment runs the smoke test and rolls back automatically if it fails.
- **Disk.** Expected about 55 MB per deployment, plus about 0.6 MB per retained backup. The VPS has 11 GB free.

**Deployment commands**, for after operator approval, on the VPS from a clean tree of `bb15edc`. These follow
DeepSeek's `DEPLOY-ROLLBACK.md` §2–§4:

```bash
REPO=$(mktemp -d ~/.cache/agent-tmp/mr01-deploy.XXXX)
git -C ~/repos/glon-acct-r archive bb15edcf659b9ff468b1c407d0c4a41f46aea554 | tar -x -C "$REPO"
CAND="$REPO/docs/design/mandarin-release-01/candidate"
# preflight (read-only)
bash "$REPO/docs/design/mandarin-release-01/deploy/deploy-mandarin-content-01.sh" "$CAND"
# apply (production root and smoke port are the defaults)
bash "$REPO/docs/design/mandarin-release-01/deploy/deploy-mandarin-content-01.sh" "$CAND" --apply
```

- **Rollback:** `rollback-mandarin-content-01.sh <TS> --apply`, where TS is in `LAST-DEPLOY-mandarin-release-01`.
- **Interrupted operation:** `recover-mandarin-content-01.sh`, then the same with `--apply`.

**After deployment**, I propose a short live check:
- build id and `script-map.json` 200;
- 48 lessons;
- one beginner and one intermediate lesson opening, with no 404;
- the five genuine students' rows unchanged apart from their own activity;
- teacher pages and the English course unchanged;
- service PID unchanged.

## 8. Environment and disk

- **VPS stack:** `~/.cache/agent-tmp/mr01.sVfv` is now **1.7 GB**, of which about 1.2 GB is three runs of ten
  interruption copies. It is stopped and holds `bb15edc` deployed. VPS free: 11 GB (73% used).
- **Other dirs:** the bundle directories `~/.cache/agent-tmp/mr01b.NTiE` and `~/.cache/agent-tmp/mr01c.KHcy`
  (41 MB and 1 MB).
- **Locally:** 63 MB in the scratchpad.
- **Retirement:** all of these can be retired after deployment and live verification. I will ask for approval
  then.

## 9. Evidence

`mandarin-release-01/evidence/corrections-bb15edc/` contains:
- the apply, rollback and re-deploy logs, and the snapshot comparison;
- both interruption runs;
- the browser `script-map` result;
- `checks.txt`: the negative guard tests, the link accounting, the edition comparison, the quarantine evidence
  and the production preflight.

The new tool is `mandarin-release-01/mr_scriptmap.py`. No credentials appear anywhere; synthetic passwords are
read from a mode-600 file outside the repository.
