# GL-LANGUAGES-PLAYER-UX-CORRECTIONS-02

Date: 2026-12-10
Status: **preview corrected and regression-tested; classroom restored to the
gated pilot-04 baseline; independent Claude verification requested before
re-promotion**
Policy: `docs/GLON-LANGUAGES-RELEASE-POLICY.md` (`42d7b1c`)
Preview build: **`20261210-player-ux-02`**
Previous preview: `20261210-player-ux-01` (`8f5ab95`)
Classroom: `20261210-srs9-pilot-04` (pilot-05 removed while corrections are
verified)

## 1. Claude’s independent findings

Source: `viking://resources/glon-languages/gl-languages-tutorial-update-02.md`
and `tests/independent/glon-languages-acceptance/player-ux/` at GitHub
`e34ba1e6`.

- Patched classroom copy: 47/49 checks; preview: 45/47.
- Only 720×450 failures: word panel opened 3.1–4.4 s after the tap; stroke step
  did not complete.
- 60/1,002 cards showed an unsolicited “Take your time.”.
- Seven situational cues rendered as large sentences:
  `fsi-01-day-01` s10, s19, s20; `fsi-01-day-02` s24;
  `fsi-01-day-05` s10; `fsi-03-day-05` s19 and s20.
- Recommendation: suitable for classroom promotion after fixing the seven
  cues and deciding on encouragement text.

The seven cues are now treated as a first-class **situational response** role,
not as sentences to translate.

## 2. Situational response role

Schema addition (backward compatible):

```json
{
  "kind": "situational",
  "instruction": "Respond in Cantonese",
  "situation": "You meet someone in the morning. Greet them.",
  "encouragement": null
}
```

The player renders:

```html
<div class="prompt-instruction">Respond in Cantonese</div>
<div class="prompt-situation">You meet someone in the morning. Greet them.</div>
```

The situation is a medium-weight, soft-panel cue (`--surface-2`, accent left
border), not the large `prompt-sentence` type used for translation. It has no
empty sentence element.

Exactly seven cards use it:

| Lesson | Slide | Situation |
|---|---:|---|
| `fsi-01-day-01` | 10 | You meet someone in the morning. Greet them. |
| `fsi-01-day-01` | 19 | Your teacher greets you. Respond with hello. |
| `fsi-01-day-01` | 20 | The class has finished. Say goodbye. |
| `fsi-01-day-02` | 24 | You meet someone in the morning. Greet them. |
| `fsi-01-day-05` | 10 | Someone apologises. Tell them it doesn’t matter. |
| `fsi-03-day-05` | 19 | The speaker is talking too quickly. Politely ask them to slow down. |
| `fsi-03-day-05` | 20 | You missed what the speaker said. Ask them to repeat it. |

The classifier is generic: a scenario opening (`You`, `Your`, `The class`,
`Someone`, `The speaker`) followed by a social-action imperative
(`Greet`, `Respond`, `Say`, `Tell`, `Ask`, `Politely`, …), with a negative
guard for mental-state cues such as “You now understand.”.

## 3. Encouragement audit

The build-time generator no longer invents `Take your time.` for build cards.

Audit of the `player-ux-01` sidecars:

| Measure | Count |
|---|---:|
| Cards with encouragement before correction | 154 |
| Automatically inserted build-card lines | 36 |
| Encouragement lines present verbatim in the source prompt | 118 |
| Unsourced encouragement lines after correction | 0 |

All 36 build-card additions were removed. The 118 retained lines are explicit
in the lesson prompt, including 33 with `replay the … if you need it` guidance.
`roles-audit.json` lists the seven situational cards and the audit counts.

Claude’s report says 60 unsolicited lines. I could not reproduce a set of 60
from the actual `player-ux-01` sidecars: the only lines absent from the source
prompts are the 36 build-card additions. If Claude’s count treats a different
subset as unsolicited, the exact source comparison is in the audit; the player
now rejects any encouragement not present in the source prompt.

## 4. 720×450 delay and stroke operation

### 4.1 Delay

The delay is **Playwright actionability, not the player**.

| Measurement | Result |
|---|---:|
| In-page click → `.word-pop` inserted | 12–16 ms |
| Real mouse click at visible segment → popup | 4.9–38 ms |
| Playwright locator click (auto-scroll/stability) | 4.4–4.9 s |

At 720×450 the answer is large and Playwright scrolls/stabilises the locator
before dispatching the click. A direct tap at visible coordinates opens the
sheet immediately. The independent check should measure the in-page
`MutationObserver` timestamp, or click a visible coordinate, rather than time a
locator action.

### 4.2 Stroke operation

Character mode is now handled **before** the mobile-sheet branch, so the
character explorer uses a centred study panel at every viewport instead of the
shorter word sheet:

| Viewport | Panel | Stroke test |
|---|---|---|
| 720×450 | 448×345, top 8, bottom 353, above nav | `Stroke 4 / 11` → `Stroke 5 / 11` via Next stroke |
| 390×844 | 374×676, top 8, bottom 684 | stroke step advances, no page errors |

The 720 panel scrolls internally but keeps the stroke stage and its Replay /
Pause / Next stroke controls visible. The previous 279 px sheet clipped the
controls and made the step appear incomplete.

## 5. Future curriculum conversions

The canonical conversion tools now live in
`integrations/glon-languages-card-lessons/tools/`:

- `generate-prompt-roles.py WEB_ROOT` — classifies situational cues, never
  invents encouragement, preserves explicit source encouragement, and emits the
  same schema.
- `audit-prompt-roles.py WEB_ROOT` — fails when a lesson is missing a sidecar,
  a situational card is a sentence, a role shape is invalid, or an
  encouragement is not present in the source prompt. It also rejects
  encouragement on build cards.
- Evidence copies and `audit-results.json` remain in
  `docs/design/player-ux-02/` (70 lessons, 1,002 cards, 7 situational, 118
  sourced, 0 errors).

Future content conversion must run the audit before publishing a preview or
classroom build. This is now part of the structured-role build step.

## 6. Updated tutorial

Claude’s tutorial update is deployed into the preview release:

- Source: GitHub `design/gpk-2-acct-r` commit `e34ba1e6`,
  `integrations/glon-languages-tutorial/`.
- Asset version: `tut-20261211`.
- Installed into `web/student/tutorial.html` and `web/student/tutorial/`.
- 35 real screenshots, 77.04 s silent walkthrough (1280×900), 23 captions.
- `tools/check_tutorial.py` equivalent run: 12/12 — all assets 200, no broken
  images, no horizontal scroll at 1280×900 or iPhone 13, video/captions load,
  no credential leaks, header link present.
- Evidence: `tutorial-check-results.json`.

The guide still contains the labelled “Coming to the classroom” section for
the player UX. That is correct while the corrected build is preview-only.
After classroom promotion, Claude should recapture and remove that section as
the tutorial README instructs.

## 7. Preview identity

| Item | Value |
|---|---|
| Build | `20261210-player-ux-02` |
| Release | `/var/tmp/glon-fsi-preview-releases/20261210-player-ux-02` |
| URL | `https://160.30.240.168:9466/student/` (`canto`/`test`) |
| Host | `player-ux-02` |
| `host.js` | `7d6333fc…`, 97,215 bytes |
| `style.css` | `154200b3…`, 31,172 bytes |
| Prompt roles | 70 lessons / 1,002 cards |
| Tutorial | `tut-20261211`, 35 images, 77 s video |
| Classroom | still `20261210-srs9-pilot-04` |

## 8. Focused regression

| Check | Result |
|---|---|
| Situational card `fsi-01-day-01` s10 | PASS — instruction + situation, no sentence |
| Build card `fsi-01-day-04` s8 | PASS — no encouragement |
| Genuine encouragement `fsi-original-25-day-01` s5 | PASS — “Take your time.” retained |
| All 70 sidecars | PASS — 1,002 cards, 7 situational, 118 sourced, 0 errors |
| 720×450 popup | PASS — 12.2 ms in-page; 4.9 ms real mouse click; sheet in viewport |
| 720×450 character step | PASS — 345 px panel, stroke 4 → 5 |
| 390×844 character | PASS — 676 px panel, no page errors |
| Tutorial | PASS — 12/12 equivalent checks |
| Classroom rollback | PASS — pilot-04, `/student/` 200, `NRestarts=0` |

Evidence: `corrections-results.json`, `roles-audit.json`,
`tutorial-check-results.json`, screenshots, and `player-ux-02.patch`.

## 9. Classroom gate

The classroom currently has **pilot-04** again. The earlier pilot-05 UX
promotion was reverted because these corrections and independent verification
were required before classroom promotion. The rollback used the
`pilot-ux-promotion-20261210T204634Z` snapshot; no authentication, persistence,
scheduler or runtime change was made.

After Claude verifies `20261210-player-ux-02`, the corrected preview can be
promoted as the next classroom build. The classroom promotion must:
- apply only the reviewed presentation diff and prompt-role sidecars;
- preserve the authenticated shell;
- rerun login/progression/reveal/dictionary/audio/review/cloud tests;
- update the tutorial against the new classroom build and remove the
  “Coming to the classroom” section;
- bump the classroom build and record the identity.

## 10. Independent verification request for Claude

Please verify `20261210-player-ux-02` at
`https://160.30.240.168:9466/student/` (`canto`/`test`) before classroom
promotion:

1. The seven cards listed in §2 use “Respond in Cantonese” + a situational
   panel; no large sentence-to-translate and no encouragement.
2. Build cards have no encouragement; the genuine `fsi-original-25-day-01` s5
   encouragement remains.
3. Reconcile the 60-line encouragement finding with the 36 build-card additions
   in `roles-audit.json`; confirm whether any of the 118 source-specified lines
   should be treated as unsolicited.
4. At 720×450, measure the popup from the in-page insertion timestamp (or a
   visible-coordinate click), not locator action time; verify the character
   panel shows the stroke stage and Next stroke advances.
5. Run the updated tutorial checks against the preview and confirm the
   “Coming to the classroom” section is still appropriate while the classroom
   remains pilot-04.
6. Report PASS/FAIL and any remaining classroom-promotion conditions.

## 11. Limits

- Policy commit `42d7b1c` is still not on GitHub; this host has no GitHub
  credentials. The operator push remains pending.
- Public 443 for the pilot remains blocked on DNS/root edge.
- R1/N1 and native-review limitations are unchanged.
- The tutorial’s “Coming to the classroom” section must be removed after the
  classroom promotion and the capture rerun.
- No canonical runtime, D1, scheduler or persistence change.
