# GL-CARD-PRESENTATION-FIX report

Date: 2026-12-07
Staging application: `/var/tmp/glon-fsi-stage`
Accounts + cards staging: `/var/tmp/glon-card-accounts-stage`
Status: **staging only. Production unchanged. No lesson content changed.**

Git commit: `b68d35a`

---

## 1. Corrections

### 1. Chinese + Jyutping displays by default without CantoFont

The host now derives Jyutping from the existing lexicon for card targets and
inserts the ordinary `.jyutping` element when it is missing. Default display
mode remains `jyutping`. In this mode the target uses the system font, not
CantoFont.

Verified:

```text
default mode: jyutping
target:       你好
Jyutping:     nei5 hou2
target font:  system-ui (no CantoFont)
target size:  >= 40px
```

### 2. Switching modes removes previous styling

`mode-natural` was missing from the class-removal list. All four mode classes
are now removed before the new one is added.

Verified sequence:

```text
jyutping -> annotated -> natural -> jyutping
```

After returning to Jyutping, `mode-natural` is absent, CantoFont is no longer
applied, and Jyutping is visible again.

### 3. Large readable Chinese in every mode

All display modes now explicitly retain `font-size: var(--target-size)` and the
same line height. Long card targets wrap instead of overflowing.

### 4. Revealed listening and recall answers have audio

The host adds an audio row inside revealed `.answer` blocks for `listen-card`
and `recall-card`, using the existing audio manifest and the lesson metadata
token audio. The listening answer is now wrapped in the same `.answer` structure
as recall.

Verified:

- listening answer: audio row present; actual playback started;
- recall answer: audio row present; actual playback started.

### 5. Learner popups hide internal data

Removed from learner-facing popups:

- internal lexicon IDs (`w:...`);
- `word.note` developer/import notes;
- character source, license and “Structure from Make Me a Hanzi” provenance.

Verified popup text contains no internal ID, `CantoMem`, `operator-authored`,
`import`, `provisional`, `Structure from Make Me a Hanzi` or license text.

### 6. Character instructions match behaviour

The character card now says:

```text
Tap the word, then a character, to see stroke order.
```

This matches the actual two-step interaction.

### 7. Recall countdown

- Removed from listening cards.
- Removed from build cards.
- Kept on recall cards, where it supports spoken-recall pacing.

Verified: listening card `.recall-timer` count `0`; recall card count `1`.

### 8. Listening feedback

Listening cards now use listening-specific controls and outcome copy:

```text
I heard it / Show the text
✓ You heard it. Now say it aloud.
```

They no longer use the generic recall wording.

### 9. Play/Pause and slow playback

- Main Play button shows correct state: Play → Pause → Resume.
- Slow button shows its own state: Slow 0.75× → Pause 0.75× → Resume 0.75×.
- Clicking Slow while playing switches playbackRate to 0.75 without pausing.
- Clicking Slow again pauses.
- Clicking Play while slow switches back to 1×.
- All audio buttons, including revealed-answer audio, follow the shared state.

Verified playback state:

```text
playing at 1×: paused=false, time>0
switch slow:  playbackRate=0.75, paused=false
slow again:   paused=true
```

### 10. Slide numbering, restart, empty goals and overflow

- Content numbering is now `Slide 1 of 15` … `Slide 15 of 15`, not
  `Slide 2 of 16`.
- The goals screen top bar says `Lesson goals`.
- Slide navigator labels Goals separately from content slides.
- Restart from the completed lesson clears the completion latch, returns to
  card 1, and clears the complete card.
- Empty conversational/grammar goal sections are omitted; if both are empty, a
  single lesson-goals fallback is shown.
- Goals grid stacks on narrow screens.
- Settings, word popup and goals panels have bounded height/overflow.
- Long targets wrap.

Verified:

```text
goals top bar:       Lesson goals
card 1 top bar:      Slide 1 of 15 · Introduce
last card:           Slide 15 of 15 · Review
restart:             Slide 1 of 15, no .card.complete
narrow 390px:        no horizontal overflow
```

---

## 2. Browser verification

Script:

```text
/var/tmp/acct-r4-jsdom/fsi-presentation-fix-check.js
```

Result summary:

```text
PASS clean pathway preserved
PASS goals top bar says Lesson goals
PASS goals have no empty headings
PASS card 1 slide numbering 1 of 15
PASS default mode is jyutping
PASS Jyutping displayed by default
PASS Chinese is large in jyutping mode
PASS jyutping mode does not use CantoFont
PASS annotated uses CantoFont
PASS annotated hides Jyutping
PASS natural mode applies
PASS switching back removes natural styling
PASS jyutping mode removes CantoFont after switch
PASS Jyutping visible after mode switch
PASS Play button becomes Pause
PASS audio plays
PASS slow switches playback without pausing
PASS slow button state updates
PASS second slow click pauses
PASS listen card is card 3
PASS no countdown on listening card
PASS listening feedback says heard
PASS revealed listening answer has audio
PASS listening answer audio plays
PASS recall card countdown retained
PASS revealed recall answer has audio
PASS recall answer audio plays
PASS popup hides lexicon ID
PASS popup hides import/provenance notes
PASS character detail hides source/provenance
PASS character card 13
PASS character instruction matches two-step behaviour
PASS review card 15
PASS completion shown
PASS restart button present
PASS restart returns to card 1
PASS restart clears complete card
PASS pathway panel has no horizontal overflow
PASS lesson panel has no horizontal overflow
PASS no browser page errors
```

Log:

```text
/var/tmp/fsi-presentation-fix-check.log
```

Mobile screenshot:

```text
/var/tmp/fsi-presentation-mobile.png
```

Staging URL:

```text
https://160.30.240.168:9446/student/
https://127.0.0.1:9446/student/
```

Credentials: `canto` / `test`

The staging build version was bumped from `20261207-cards` to
`20261207-presentation` so the service worker fetches the corrected assets.

---

## 3. Files changed

Presentation only:

```text
/var/tmp/glon-fsi-stage/web/host.js
/var/tmp/glon-fsi-stage/web/style.css
/var/tmp/glon-fsi-stage/web/bundles/cards/card-engine.glon
```

The card renderer changes are limited to CSS classes, listening answer
structure/feedback copy and the character instruction text. The teaching state
machine, lesson data, SRS, accounts and server were not changed.

Preserved in Git:

```text
integrations/glon-languages-card-lessons/card-engine.glon
integrations/glon-languages-card-lessons/patches/presentation-host.js.patch
integrations/glon-languages-card-lessons/patches/presentation-style.css.patch
integrations/glon-languages-card-lessons/patches/presentation-card-engine.patch
integrations/glon-languages-card-lessons/README.md
```

The accounts staging tree was also updated with the same host/style/card-engine
presentation fixes and build version. Cloud sync logic was not changed.

---

## 4. Limits

- Empty goals were fixed in the goals renderer; the current clean lesson has
  populated goals, so the empty fallback was verified by code path rather than
  by adding an empty lesson (no additional lessons were generated).
- No production deployment was made.
- No lesson content was changed.
