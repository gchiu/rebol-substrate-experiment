# Independent UI check: player-ux-01 (structured prompts, responsive word panel)

Date: 2026-12-11. Subject: DeepSeek commit 8f5ab95, preview build
`20261210-player-ux-01`. Purpose: decide whether the change can be promoted to
the classroom player (`20261210-srs9-pilot-04`) without touching SRS9
persistence.

`ux_check.py preview` runs against the live preview (local learner profile).
`ux_check.py pilot` runs against a private local copy of the classroom player
with the patch applied, signs in with a disposable account and also checks
saving and restoring. See the docstring for configuration.

## Patch scope

`docs/design/player-ux-01/player-ux-01.patch` touches `host.js`, `style.css`
and `student/app.js` only, plus new `prompt-roles/<lesson>.json` data files.
Against the pilot-04 web tree it applies with `patch -p2`: every hunk applies
except the first `style.css` hunk, which only changes the CantoFont `?v=` build
stamp (a deploy rewrites that anyway). The patched `host.js` is byte-identical
to the preview's. `student/cloud.js`, `learner.js`, `scheduler.js` and
`scheduler.glon` are unchanged. The `app.js` change only loads the prompt-role
sidecar before the narration sidecar.

## Results

| Target | Passed | Failures |
|---|---|---|
| Patched local classroom copy (pilot-04 + patch + 70 sidecars) | 47 / 49 | 720×450 only |
| Live preview `player-ux-01` | 45 / 47 | 720×450 only |

Passed on both:
- prompt-role sidecar present and well formed for all 70 curriculum lessons;
- structured prompts on recall, build and the FSI 25 example; legacy heading
  hidden; sentence 41.6 px / 700, instruction 18.4 px / 600, encouragement
  17.3 px / 500; build tiles still respond;
- word panel at 1440×900 (lateral), 1280×800 (lateral), 1024×768 (anchored),
  768×1024 touch (sheet) and iPhone 13 (sheet): inside the viewport, zero
  overlap with the navigation bar, close button, opens in about 0.3 s, closed
  by Escape, the × button and an outside click; character explorer inside the
  viewport with zero overlap; no page errors.

Pilot copy only: signed in, completed lesson 1, graded 6 review cards
(including one Again), reached `Synced.`; a fresh browser restored 1 of 6
completed and 10 cards due, matching the first browser.

Failures (both targets, minor): at 720×450 (about 200% zoom) the word panel
opened 3.1–4.4 s after the tap instead of about 0.3 s, and the stroke-order
step of the check did not complete. When the panel did open, it was a sheet
inside the viewport with no navigation overlap.

## Content findings in the generated prompt roles

- 60 of 1,002 cards get an encouragement line ("Take your time.") that is not
  in the lesson text; for example every build card in `fsi-01-day-04`.
- 7 situational cues are shown in large type as an English sentence to
  translate. For example `fsi-01-day-01` slide 10 renders "Say in Cantonese" /
  "You meet someone in the morning. Greet them." when the expected answer is
  just 早晨. The others: `fsi-01-day-01` slides 19 and 20, `fsi-01-day-02`
  slide 24, `fsi-01-day-05` slide 10, and two in `fsi-03` (including
  `fsi-03-day-05` slide 20). Five of the seven are in the first chapter of
  Unit 1, where pilot students start.
- Instruction-only cues such as "Say hello." keep a standalone treatment;
  acceptable.

## Recommendation

Suitable for promotion to the classroom without changing SRS9 persistence:
apply the patch (rewriting the build stamp), add the `prompt-roles/` folder and
bump the build. Before or with promotion, hand-correct the seven situational
cues and decide whether added encouragement text is wanted. The 720×450 delay
can follow later.

---

# Independent verification: player-ux-02 (GL-LANGUAGES-PLAYER-UX-CORRECTIONS-02)

Date: 2026-12-11. Subject: DeepSeek 9af1e25 (corrections) and ee444bf
(generator/audit tools) on `integration/glon-languages`, preview build
`20261210-player-ux-02`. Decision: **PASS for classroom UX promotion, with
the conditions below.**

`ux02_check.py preview|pilot` adds the checks for the corrections. The
"pilot" target was run on a local candidate: the checksum-verified
classroom tree with player-ux-01 (as pilot-05) plus `player-ux-02.patch` and
the 70 player-ux-02 sidecars. Its `host.js` (7d6333fc…), `style.css` (apart
from the CantoFont build stamp) and sidecars are byte-identical to the
preview; `cloud.js`, `learner.js`, `scheduler.js`, `scheduler.glon` and
`app9457.glon` are identical to pilot-04.

| Run | Result |
|---|---|
| `ux02_check.py preview` | 32/32 |
| `ux02_check.py pilot` on the candidate | 25/26, plus the 720×450 step rerun with a fresh account 7/7 (the first attempt resumed the signed-in lesson at slide 20, a harness limitation) |
| `ux_check.py preview` | 44/47 |
| `ux_check.py pilot` on the candidate | 47/49; saves reach `Synced.` and a fresh browser restores lesson completion and 10 cards due |
| `check_tutorial.py` on the preview | 12/12 |

## Findings

1. **Situational cards:** all seven (fsi-01-day-01 s10/s19/s20, fsi-01-day-02
   s24, fsi-01-day-05 s10, fsi-03-day-05 s19/s20) render "Respond in Cantonese"
   above the situation in a panel, with no large sentence. Resolved.
2. **Encouragement:** 154 → 118 lines; 36 removed, all on build cards. Build
   cards fsi-01-day-04 s8/s12 show none; fsi-original-25-day-01 s5 keeps its
   source line. Resolved.
3. **60 vs 36:** my earlier 60 counted every encouragement whose text was not
   verbatim in the lesson bundle. 33 of the 118 retained lines also fail a
   verbatim match, because the generator rewrites the source "Take your time;
   replay the statement if you need it." as "Take your time. Replay the
   statement if you need it." After that normalisation all 118 are in the
   source, so none is unsolicited. The earlier 60 = 27 invented build-card
   lines + those 33 reworded source lines. DeepSeek removed 36 build-card
   lines: the 27, plus 9 whose text happens to appear elsewhere in the same
   lesson (so a whole-file match missed them). DeepSeek's audit only checks for
   the substring "Take your time", which is weaker than a per-slide source
   match; acceptable, but worth tightening.
4. **720×450 word panel:** with a real pointer (move, pause, click) or a touch
   tap, the panel is visible within 50 ms in 8 of 8 fresh browsers, and 10–17
   ms after pointerdown in page timing. The 2–4 s delays come from an instant
   automated click as the first action after the reveal: Chromium then
   dispatches pointerup but no click event. That pattern does not occur with a
   real pointer. `ux_check.py` still uses locator clicks and keeps reporting
   these as failures; its three failures (1440×900 2.1 s, 720×450 3.6 s and the
   dependent stroke-order step) are this artefact. Not a player defect.
5. **Character explorer:** a centred panel at every size. At 720×450 it is
   448×345, inside the viewport with no overlap of the navigation; stroke
   stage 188 px; Next stroke visible and advances (5/7 → 6/7). Also passes at
   1440×900 and on an iPhone 13. Resolved.
6. **Tutorial:** the preview serves e34ba1e6 with only the preview build
   number changed. "Coming to the classroom" is accurate while the classroom
   is pilot-04 and must be removed at promotion.

## Conditions for promotion

1. Promote under a new classroom build id (not pilot-04 or pilot-05),
   presentation files only, as above, and record identities and a rollback.
2. Release gate G13: the classroom exposes the tutorial, so it must be
   recaptured against the promoted build and shipped in the same release.
   Suggested order: DeepSeek prepares the new tree, Claude captures from a copy
   and supplies the tutorial, DeepSeek deploys both together.
3. `tests/tutorial.js` (glon-languages) still asserts the December 4–6 guide's
   files; its owner should update it, or the release record should record its
   failure.
4. After deployment: run `ux02_check.py pilot` and the persistence part of
   `ux_check.py pilot` against the classroom with a disposable account.
