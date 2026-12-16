# GL-LANGUAGES-MANDARIN-03 — integrated Mandarin edition in the Pilot-12 account application

Date: 2026-12-16
Branch: `class-enrolment-01`
Status: **implemented in the isolated Pilot-12 candidate and preview; verified.**
Final acceptance preparation (dependency removal, password-change wording,
retained fixtures and G13 tutorial checklist) is recorded in
`docs/design/GL-LANGUAGES-PILOT12-FINAL-ACCEPTANCE-PREP.md`.
No production/live deployment, live database change, runtime/S1 change, new S1
primitive or Mandarin beginner-curriculum expansion.**

Predecessors: `docs/design/GL-LANGUAGES-CLASS-ENROLMENT-01.md`,
`GL-LANGUAGES-CLASS-ENROLMENT-01A.md`, `GL-LANGUAGES-MANDARIN-01.md`,
`GL-LANGUAGES-MANDARIN-01A.md`, `GL-LANGUAGES-MANDARIN-02.md`.
Evidence: `docs/design/class-enrolment-01/evidence/` (`mandarin-browser.txt`,
`mandarin-edition.txt`, screenshots, updated regression logs/JSON).

## 1. Scope and design

The existing four Mandarin-instruction Cantonese lessons (160 cards, 46 target
expressions, 173 accepted Mandarin narration MP3s and shared Cantonese target
recordings) are now served by the real Pilot-12 application at
`/courses/mandarin/`. There is no separate account server and no simulated
edition page:

- the same account service, session cookie, CSRF/password handling, per-course
  `student_lessons`/SRS storage, supplementary grants and cloud client are used;
- `/api/session` already exposes primary `enrolment` plus active
  `supplementaryCourses`; the English page lists a teacher-authorised
  Simplified link to `/courses/mandarin/` and the Mandarin page links back to
  the primary English edition, navigating by the shared account session without
  signing in again;
- the Mandarin page uses `window.__GLON_COURSE_ID = yue-for-mandarin-01`, so
  progress, SRS, pending uploads and offline records remain keyed under
  `yue-for-mandarin-01` and never merge with `cantonese-foundations`;
- the candidate retains build string `20261216-srs9-pilot-12` and the approved
  course id/path `yue-for-mandarin-01` → `/courses/mandarin/`.

## 2. Actual edition shell and shared assets

New integrated builder:
`integrations/glon-languages-card-lessons/tools/build_mandarin_edition.py`.

It derives/validates the four existing lesson sources, narration sidecars and
audio manifest against the target web root, then builds only the small mutable
edition shell under `web/courses/mandarin/`:

- `student/index.html` (new Simplified-Chinese template
  `integrations/glon-languages/student/mandarin-index.html` with account badge
  and cloud slot), localized `student/app.js`, localized `student/cloud.js`,
  shared account-scoped `learner.js`, `scheduler.js`/`scheduler.glon`,
  `style.css` and curriculum JSON;
- `preview.html`, localized `host.js` (accepted narration/settings/replay and
  character-explorer UI), localized card-engine/progressive-engine and the
  four real `bundles/mandarin-0*-day-01.glon` lesson bundles;
- `lexicon.json`, `narration/*.json`, `prompt-roles/*.json`,
  `audio/manifest.json`, `deploy-meta.json`, root redirect `index.html`;
- path-scoped `sw.js` (cache prefix `glon-path-courses_mandarin-<build>`,
  API responses excluded, Range/206-safe audio caching) and `register-sw.js`
  registering `/courses/mandarin/sw.js`; the root English service-worker
  registration/cache remains separate;
- `version.js` keeps the Pilot-12 asset build version and `glonVer` URLs.

Immutable assets are shared, never copied wholesale:

- WASM (`glon.wasm`, `glon-constrained.wasm`), `libs/`, `fonts/`,
  `characters/` and the 80 required shared Cantonese recordings are hard-linked
  from the target web root into the edition (856 files, ~37.6 MiB represented
  by shared links with no duplicated data blocks);
- the 173 accepted Mandarin narration MP3s are copied from the existing
  repository source under
  `integrations/glon-languages-card-lessons/mandarin/audio/narration/` and
  verified by manifest filename/size (9,780 KiB actual data);
- all mutable edition files are new independent files (`st_nlink == 1`); the
  builder and deploy script check this via `scripts/glon_mutable_isolation.py`;
- the candidate overlay stores only the 33 mutable/metadata shell files
  (`docs/design/class-enrolment-01/candidate/web/courses/mandarin/`, ~1.2 MiB
  including JSON metadata) and deliberately excludes immutable audio
  MP3/WAV, fonts, characters, libs and WASM; `audio/manifest.json` is the only
  file in the candidate `audio/` directory.

The deploy script installs only the shared immutable links and accepted
narration audio into the staged candidate shell using
`build_mandarin_edition.py --install-assets-only`; the preview root is built by
the same builder.

## 3. Simplified-Chinese student/account UI

The Mandarin student edition localizes account, progress, authentication,
password and error messages in Simplified Chinese while retaining the accepted
Simplified lesson UI:

- cloud/account panel: `云账户`, `用户名`, `密码`, `登录`, `退出登录`,
  `账户设置`, `修改密码`, `修改临时密码`, `已登录：…`, `已授权课程：…`,
  `主修班级：…`, `补充自学：…`, `云端保存等待中`, `已同步`, `已保存到你的账户`;
- login/password validation and server errors: `用户名或密码不正确`,
  `请先登录`, `未分配该课程`, `尚未分配班级`, `当前密码不正确`,
  `两次输入的新密码不一致`, `新密码必须为 8–128 字节`, etc.;
- locked/mismatch/unassigned/offline states: `登录后学习`, `尚未分配班级`,
  `课程版本`, `已退出登录`, `离线`, `重新联网后进度将同步`, `请重新登录后继续`;
- lesson player: accepted `教学旁白` / `重听全部` / `↺ 重听粤语`,
  `普通话讲解`, `粤语示范`, `深色模式`, `显示答案`, `完成本课`, Chinese
  character-explorer labels/status text and Chinese error fallbacks;
- known course/class display labels are localized in the Mandarin cloud client
  (`普通话使用者学粤语`, `粤语基础（英语课堂）`, `英语（默认）`); the server's
  existing English course identifiers/titles remain unchanged for API and
  teacher-dashboard compatibility.

English primary progress, one-course simplicity for primary-only students, the
no-selector supplementary design, account-scoped local profiles and shared
device privacy are unchanged.

## 4. Verification results

| Suite | Result | Evidence |
|---|---|---|
| Integrated Mandarin edition static acceptance (final preparation) | **71/71 PASS**, `CLASS_MANDARIN_EDITION_OK` | `mandarin-edition.txt` |
| Integrated Mandarin browser acceptance (real `/courses/mandarin/`, real lessons/audio/narration, account, offline, revoke/regrant, privacy, password/temp recovery, SW cache, forced-change wording) | **201/201 PASS**, `CLASS_MANDARIN_BROWSER_OK checks=201` | `mandarin-browser.txt`, `mandarin-home-account-zh.png`, `mandarin-lesson-1-complete-zh.png` |
| Parent class-enrolment API acceptance | **124/124 PASS**, `CLASS_ENROLMENT_ACCEPT_OK` | `acceptance.txt` |
| Supplementary API acceptance | **72/72 PASS**, `CLASS_ENROLMENT_SUPPLEMENTARY_ACCEPT_OK` | `supplementary.txt` |
| Extended deploy/rollback rehearsal (incl. revoked-supplementary read refusal, real edition install/removal, guards, re-deploy) | **70/70 PASS**, `CLASS_ENROLMENT_ROLLBACK_REHEARSAL_OK` | `rollback-rehearsal.txt` |
| Isolation checks (final preparation) | **19/19 PASS**, `CLASS_ENROLMENT_ISOLATION_OK`; full preview `problems: []`, 450 mutable independent, 5,065 immutable (4,891 shared) | `isolation.txt`, `isolation-preview.json` |
| Parent browser acceptance | **49/49 PASS**, `CLASS_ENROLMENT_BROWSER_OK checks=49` | `browser.txt` |
| Supplementary browser acceptance | **31/31 PASS**, `CLASS_ENROLMENT_SUPPLEMENTARY_BROWSER_OK checks=31` | `supplementary-browser.txt` |
| Shared-device privacy P1–P7 | **26/26 PASS**, `CLASS_ENROLMENT_PRIVACY_OK` | `privacy.txt` |
| Pilot-11 API regression | **72/72 PASS**, `ACCOUNT_MANAGEMENT_API_OK` | `pilot11-acceptance.txt` |
| Pilot-11 atomicity/CAS resilience | **89/89 PASS**, `ACCOUNT_MANAGEMENT_RESILIENCE_OK` | `pilot11-resilience.txt` |
| Frozen S1 | OK unchanged | `frozen-s1.txt` |
| Deploy preflight dry run | preflight ok, dry run nothing changed | `deploy-preflight.txt` |

Key integrated browser acceptance details (`mandarin-browser.js`):

- all 253 manifest audio URLs serve HTTP 200 (80 shared Cantonese + 173
  Mandarin narration); accepted voice/rate/format and counts are checked;
- teacher grants supplementary Mandarin to an English-primary student; the
  English page shows `Authorised courses: 2` and the `/courses/mandarin/` link;
  clicking it opens the real edition without re-login, with Chinese account UI,
  four accepted lesson titles, no English student UI;
- the real lesson 1 completes all 40 cards including three build cards,
  completion screen Chinese, 50 unique Mandarin narration clips loaded, shared
  Cantonese replay (`fsi-01-01-1.wav`) requested with zero new `nar-zh-*`
  requests, dark mode works, and completion/SRS sync under
  `yue-for-mandarin-01` while English progress remains separate/unchanged;
  teacher historical `course=yue-for-mandarin-01` shows the completion;
- navigation back to `/student/` stays signed in; a fresh device on Mandarin
  restores completion/SRS; two devices concurrently sync English and Mandarin
  separately; offline lesson study queues and later uploads Mandarin progress;
- offline pending survives teacher revoke: revoked page shows Chinese lock,
  server read and write return 403 for the revoked course, regrant restores
  server progress and uploads the preserved pending queue only to Mandarin;
- shared-device privacy: signed-out/other-student Mandarin pages hide previous
  lessons/name/progress; wrong password error is Chinese; returning student
  restores own progress;
- self-service password change (Chinese validation/error/status) and teacher
  temporary-password reset (Chinese forced-change panel, hidden lessons)
  preserve the supplementary grant and Mandarin completion/SRS;
- service worker registers at `/courses/mandarin/`, controls the Mandarin
  page, uses path-scoped cache `glon-path-courses_mandarin-20261216-srs9-pilot-12`,
  and cached Mandarin narration + shared Cantonese audio replay offline;
- zero page errors.

## 5. Safe rollback and read-restriction proof

`rollback_rehearsal.py` now additionally verifies:

- after granting and syncing Mandarin supplementary progress, revoking the
  grant denies read/sync and write for `yue-for-mandarin-01` with 403; the
  revoked historical row and preserved progress remain;
- a normal rollback to Pilot-11 **refuses** while revoked supplementary
  history/off-primary progress exists (because Pilot-11 lacks read-side
  `?course=` enforcement and would let the revoked student regain reads);
- a forced rollback with `--allow-supplementary` removes the
  `/courses/mandarin/` static edition path, installs `student_lessons`
  INSERT/UPDATE guards admitting only active primary or supplementary grants,
  revokes affected sessions; re-deploying Pilot-12 removes the guards, restores
  the real Mandarin edition and 403 read/write enforcement.

As before, an explicitly forced `--allow-supplementary` rollback retains the
documented Pilot-11 read-side limitation; the safe default blocks it.

## 6. Storage measurements and service state

Measured 2026-12-16 on the isolated preview:

- `/var/tmp/glon-class-enrolment-01-preview/web/courses/mandarin` incremental
  independent storage: **10,844 KiB (~10.6 MiB)** (`script shell/metadata
  976 KiB` + `173 Mandarin narration MP3 copies 9,780 KiB` + directory blocks
  88 KiB). The 856 shared immutable links represent ~37.6 MiB of assets that
  are not duplicated on disk.
- Whole preview web subtree increased by **10,884 KiB (~10.6 MiB)** versus the
  retained Pilot-11 preview web subtree (327,292 KiB vs 316,408 KiB), matching
  the edition measurement; candidate overlay adds ~1.2 MiB in Git.
- Isolation check: 450 mutable files independent (`st_nlink == 1`, no mutable
  symlinks/shared inodes), 5,060 immutable entries, 4,886 immutable entries
  shared via hardlinks, 0 problems.
- `df -h /`: 25G used / 40G (65%); `df -h /tmp`: 210M / 987M (22%). No old
  artefact deletion, live DB/service change, runtime/S1 change or complete web
  tree duplication.

## 7. Limits and readiness

- Ready for independent acceptance of Pilot-12 including integrated Mandarin
  edition, shared account/sync, Simplified-Chinese student UI, supplementary
  navigation and rollback read safeguards.
- No production/live deployment was performed; live staging remains the exact
  Pilot-11 baseline and preflight dry-run passes.
- Native-speaker pedagogical review of the existing Mandarin explanations and
  recordings remains required as recorded in MAR-02; no beginner curriculum
  was expanded.
- OpenViking access was restored via the local MCP endpoint
  (`http://127.0.0.1:1934/mcp`) and the OpenCode remote MCP config was
  repaired/backed up; this milestone and final acceptance preparation are
  recorded under `viking://resources/glon-languages/` as
  `gl-languages-mandarin-03.md` and
  `gl-languages-pilot12-final-acceptance-prep.md`, alongside updated
  class-enrolment reports. Local Git reports and evidence remain
  authoritative.

## 8. Reproduce

```sh
make class-enrolment-01-test
# integrated Mandarin browser suite with isolated preview 9498/9499 running:
LD_LIBRARY_PATH=/var/tmp/acct-r4-browser-libs/root/usr/lib/x86_64-linux-gnu \
NODE_PATH=/var/tmp/pw/node_modules \
CLASS_PREVIEW_BASE=https://127.0.0.1:9499 \
CLASS_PREVIEW_TEACHER_FILE=/var/tmp/glon-class-enrolment-01-preview/private-teacher.txt \
CLASS_MANDARIN_EVIDENCE=docs/design/class-enrolment-01/evidence \
node tests/class-enrolment-01/mandarin_browser.js
# rebuild the isolated preview edition (shares immutable assets via hardlinks):
python3 integrations/glon-languages-card-lessons/tools/build_mandarin_edition.py \
  --web-root /var/tmp/glon-class-enrolment-01-preview/web
```
