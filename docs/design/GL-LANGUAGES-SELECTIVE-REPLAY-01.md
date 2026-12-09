# Selective narration replay

Date: 2026-12-10
Task: GL-LANGUAGES-SELECTIVE-REPLAY-01
Build: `20261210-selective-replay-02`
Preview: https://preview.canto.tungjung.nz/student/

## Result

The narration bar now has two replay controls:

- **↺ Replay all** — the complete bilingual narration sequence.
- **↺ Replay Cantonese** — only the target-language segments, in their original
  order.

When a card has more than one target-language narration segment, a compact
numbered group (`▶ 1`, `▶ 2`, …) plays one phrase at a time. The label is
derived from course metadata, so a Mandarin course will show “Replay Mandarin”
and use `cmn` segments without a player change.

## Target-language metadata

- `student/curriculum.json` course now carries `"targetLanguage": "yue"`.
- `student/app.js` reads `COURSE.targetLanguage` and passes
  `targetLanguage` and `targetLanguageLabel` into the lesson metadata sent to
  the player.
- For older curricula without `targetLanguage`, a small multilingual fallback
  maps the course language name (`Cantonese` → `yue`, `Mandarin` → `cmn`,
  `Chinese` → `zh`, `English` → `en`). The player itself does not hardcode
  Cantonese.
- The player filters existing `segment.lang` values against the lesson’s
  target-language code. No audio regeneration or new lesson structure is
  required.

## Behaviour

- Replay all uses the existing queue: English + target-language segments.
- Replay target uses only segments whose `lang` equals the lesson target
  language and which have an `audio` resource.
- Individual phrase buttons use the same queue and audio resources for one
  target-language segment.
- The target controls are hidden when no target-language audio exists.
- The target controls are hidden on cards with only English narration.
- Narration and answer/target audio still never overlap: starting any replay
  pauses current card audio and stops the previous queue.
- Mute, playback rate, cancellation and navigation use the existing narration
  path (`audioMuted`, `stopNarration`, `resetAudio`, `narrationToken`).
- The target-language segments in the narration plan are source statements and
  instructions; the hidden model answer is not part of the narration plan, so
  selective replay cannot reveal it before **Show answer**.
- Controls remain compact: the bar wraps on phones, and the numbered phrase
  buttons are smaller than the two main replay controls.

## Tests

### Beginner narration pilot (`narration-pilot-01`, 30 cards)

- Lesson metadata: `targetLanguage: yue`, label `Cantonese`.
- Narration bar: Replay all, Replay Cantonese, `▶ 1 ▶ 2 ▶ 3`.
- Replay Cantonese queue: three `yue` segments only (`飲`, `緊`, `飲緊`).
- Replay all queue: `en, yue, en, yue, en, yue, en`.
- Individual `▶ 1` queue: one `yue` segment.

### Revised FSI 25 Session 1 (`fsi-original-25-day-01`, 28 cards, slide 9)

- Narration bar: Replay all, Replay Cantonese, `▶ 1 ▶ 2`.
- Replay Cantonese queue: `香港天氣好熱。` and `我唔鍾意游水。` only.
- Replay all queue: `en, yue, yue, en`.
- The combined answer is absent before reveal; **Show answer** reveals the
  answer and Jyutping, and the visible task remains.
- Individual `▶ 1` queue: one `yue` segment.
- Mute: pressing Replay Cantonese while muted leaves narration stopped and
  reports “Audio is muted — enable sound in Settings to listen”.
- Mobile 390×844 and desktop 1440×900: both controls and phrase buttons fit
  within the narration bar.
- A card with only English narration shows only Replay all; no selective
  control is offered.

No page errors were reported. The only browser console messages were the
expected self-signed-certificate warnings from the preview service worker.

## Deployment

- Active root:
  `/var/tmp/glon-fsi-preview-current` →
  `/var/tmp/glon-fsi-preview-releases/20261210-selective-replay-02`.
- Port 9466 serves the build, 52 lessons.
- Trusted hostname serves the same release behind its existing authentication;
  401 without credentials remains unchanged.
- Patch record:
  `integrations/glon-languages-card-lessons/patches/gl-selective-replay-01.patch`.

## Not changed

- Lesson bundles, narration sidecars, audio resources or card types.
- SRS/persistence, accounts staging on 9456, production, canonical runtime or
  frozen S1.
