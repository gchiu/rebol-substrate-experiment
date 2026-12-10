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
