# FSI Week 1 — ordered-card interpreter integration report

Date: 2026-12-07
Application: `/home/graham/glon-languages`
Staging tree: `/var/tmp/glon-fsi-stage`
Status: **staging integration complete. Production unchanged.**

---

## 1. Acceptance result

The ordered-card interpreter is integrated into the normal student application.

- One complete multi-sentence FSI lesson is available through the normal
  student pathway: **FSI Week 1 — Morning greetings and names**.
- A second card lesson was added by changing only lesson data:
  **FSI Week 1 — Surnames**.
- No progressive metadata was fabricated.
- No progressive compilation is required.
- Metadata (slides, goals, SRS tokens, audio references) is derived directly
  from the lesson cards.
- Existing progressive lessons still open.
- Learner progress, SRS, character exploration and audio controls were
  exercised in the real student interface.

No application or production content was changed outside the staging tree.

---

## 2. Architecture

### 2.1 Shared interpreter

```text
/var/tmp/glon-fsi-stage/web/bundles/cards/card-engine.glon
```

This is loaded once per card lesson, after the existing:

```text
web/bundles/cards/emit-min.glon
web/bundles/cards/progressive-engine.glon
```

The progressive engine file is unchanged. The card engine overrides only
`route` and `do-event`, and reuses existing render helpers:

- `e-token`
- `e-audio-value`
- `e-quiz-buttons`
- `e-continue`
- `emit-clear`
- `emit-text`
- `emit-int`
- `emit-finish`

### 2.2 Separate lesson data

Lesson data is a separate file:

```text
web/bundles/card-fsi-week1.glon
web/bundles/card-fsi-week1-b.glon
```

The shared interpreter is not copied into the lesson data.

### 2.3 Host integration

`web/host.js` detects a card lesson from the bundle containing
`cards: reduce [`.

It then loads the shared card libraries once, before loading the lesson data:

```js
const CARD_LIBS = [
  "bundles/cards/emit-min.glon",
  "bundles/cards/progressive-engine.glon",
  "bundles/cards/card-engine.glon",
];
```

Existing bundle lessons do not match the marker and continue to load their own
engines exactly as before.

### 2.4 Student metadata from cards

`web/student/app.js` now has a `parseCards` path.

It reads:

- `lesson-title`
- `lesson-objective`
- the ordered `cards: reduce [...]` block
- each instruction: `introduce`, `listen`, `recall`, `explain`, `build`,
  `character`, `review`

It derives:

- goal title and objective;
- one slide label per card for the existing goals screen and slide navigator;
- SRS tokens from card targets and build-token lists;
- readings, glosses and word audio from the existing lexicon;
- explicit sentence audio from the card;
- `totalSlides` and resume/navigation metadata.

No `progressive` block is required.

### 2.5 Automatic lexical/audio resolution

`web/host.js` now resolves:

- a lexicon ID or surface text to a lexicon word;
- a lexicon ID or surface text to its audio resource when no explicit audio ID
  is supplied.

Explicit audio IDs still win. This means authors can write:

```glon
introduce "早晨" "Good morning." "w:cm-80" "canto-first-greeting-1"
```

or omit the explicit audio where the lexicon supplies it.

Ordered-card instructions use the existing lexicon/audio data. No new schema or
database was added.

---

## 3. Complete FSI lesson source

```glon
lesson-title: "FSI Week 1 — Morning greetings and names"
lesson-objective: "Greet someone, give your surname, and correct a mistaken identity."
cards: reduce [
  introduce "早晨" "Good morning." "w:cm-80" "canto-first-greeting-1"
  listen "你好" "Hello." "fsi-01-01-1"
  recall "Good morning." "早晨" "Good morning." "canto-first-greeting-1"
  explain "早晨 is a morning greeting. 你好 is a general hello."
  build ["我" "係" "陳小姐"] "我係陳小姐。" "I am Miss Chan." "fsi-01-04-p4"
  recall "I am Miss Chan." "我係陳小姐。" "I am Miss Chan." "fsi-01-04-p4"
  build ["我" "唔" "係" "李太" "我" "姓" "陳"] "我唔係李太，我姓陳。" "I am not Mrs Lee; my surname is Chan." "fsi-01-04-p1"
  explain "Use 唔 before 係 to correct an identity; then give the correct surname."
  build ["對唔住" "我" "唔" "係" "李太"] "對唔住，我唔係李太。" "Sorry, I am not Mrs Lee." "fsi-01-05-p3"
  character "早晨" "w:cm-80"
  recall "Goodbye." "再見" "Goodbye." "fsi-01-01-p3"
]
```

The second lesson used the same interpreter with a different block:

```glon
lesson-title: "FSI Week 1 — Surnames"
lesson-objective: "Give your surname and substitute a different surname."
cards: reduce [
  introduce "我姓陳。" "My surname is Chan." "" "fsi-01-02-p1"
  listen "我姓陳。" "My surname is Chan." "fsi-01-02-p1"
  recall "My surname is Chan." "我姓陳。" "My surname is Chan." "fsi-01-02-p1"
  explain "我姓 + surname states your surname."
  build ["我" "姓" "黃"] "我姓黃。" "My surname is Wong." "fsi-01-02-p2"
]
```

No interpreter or application code changed between the two lessons.

---

## 4. Changes

### 4.1 Application code

`web/host.js`:

- **+28 lines, -1 line**.
- card library loading;
- lexicon/audio reference resolver;
- `showWord` and `playAudio` use the resolver.

`web/student/app.js`:

- **+97 lines**.
- `parseCards`;
- card branch in `parseLessonMeta`;
- `await ensureReviewLexicon()` before card metadata parsing.

### 4.2 New shared Glon

```text
web/bundles/cards/card-engine.glon   245 lines
```

### 4.3 Lesson data

```text
web/bundles/card-fsi-week1.glon       15 lines
web/bundles/card-fsi-week1-b.glon      9 lines
```

### 4.4 Data

- 9 lexicon entries added in staging for the FSI surnames, titles, 你好, 再見,
  對唔住 and 唔緊要.
- Two card lessons added to the staging FSI chapter:
  - `fsi-01-cards`
  - `fsi-01-cards-b`

The staging build version was bumped from `20261204-54` to
`20261207-cards` so the service worker fetches the new student application.

No production curriculum, lexicon, account, server or runtime file was
changed.

---

## 5. Browser verification

Verified through the normal student interface:

```text
https://127.0.0.1:9446/student/
```

with staging student basic auth `canto` / `test`.

### 5.1 Pathway

- FSI Week 1 is the first chapter.
- The new card lesson appears first in the chapter.
- Goals screen shows the card-derived title, objective, conversational goals,
  grammar goals and **12 slides** (goals + 11 cards).
- Slide navigator labels are derived from the cards:
  Introduce, Listen, Recall, Explain, Build, Character, Recall.

### 5.2 Complete lesson

| Card | Activity | Result |
|---|---|---|
| 1 | introduce 早晨 | target, English, audio, Continue |
| 2 | listen 你好 | audio first, reveal |
| 3 | recall Good morning → 早晨 | prompt, reveal |
| 4 | explain greetings | explanation |
| 5 | build 我係陳小姐。 | word chips, reveal |
| 6 | recall I am Miss Chan → 我係陳小姐。 | prompt, reveal |
| 7 | build 我唔係李太，我姓陳。 | word chips, reveal |
| 8 | explain 唔 + 係 correction | explanation |
| 9 | build 對唔住，我唔係李太。 | word chips, reveal |
| 10 | character 早晨 | existing character popover with 早/晨 stroke controls |
| 11 | recall Goodbye → 再見 | prompt, reveal |

Completion card shown.

### 5.3 Progress and SRS

- Lesson progress saved as completed.
- SRS items enrolled from the card-derived tokens.
- Review tab opened with due cards.
- Review card shown; “I remembered” rating recorded.
- After page reload, completion and SRS state were restored.

### 5.4 Compatibility

- Existing progressive lesson `fsi-01-01` still opens and renders after the card
  lesson.
- No browser page errors.

### 5.5 Second data-only lesson

`fsi-01-cards-b` opened through the same student interface with its own goals,
five cards and first introduce card 我姓陳。 No code change was made between
the two lessons.

---

## 6. Limits and notes

1. **Card authoring is line-oriented.** Each instruction is one line in the
   `cards: reduce [...]` block. This keeps the parser small and the lesson data
   human-readable.
2. **Sentence-level SRS** uses the whole target when no token list is supplied.
   `build` cards supply word-level tokens for SRS.
3. **Explicit sentence audio is still preferred** where a recording exists.
   Word audio resolves automatically from the lexicon.
4. **Cloud account sync was not re-tested** in this staging copy. Account code
   was not changed; the existing local learner profile and SRS path was
   verified. The account integration path remains untouched.
5. **Audio controls were rendered and wired** to the existing manifest/player;
   audible playback was not asserted in headless Chromium.
6. **No production deployment.** All changes are in `/var/tmp/glon-fsi-stage`.

---

## 7. Files and evidence

Staging application changes:

```text
/var/tmp/glon-fsi-stage/web/host.js
/var/tmp/glon-fsi-stage/web/student/app.js
```

Shared engine and lesson data:

```text
/var/tmp/glon-fsi-stage/web/bundles/cards/emit-min.glon
/var/tmp/glon-fsi-stage/web/bundles/cards/progressive-engine.glon
/var/tmp/glon-fsi-stage/web/bundles/cards/card-engine.glon
/var/tmp/glon-fsi-stage/web/bundles/card-fsi-week1.glon
/var/tmp/glon-fsi-stage/web/bundles/card-fsi-week1-b.glon
```

Screenshots:

```text
/var/tmp/fsi-card-student-complete.png
/var/tmp/fsi-card-student-pathway.png
/var/tmp/fsi-card-lesson2.png
```

Verification logs:

```text
/var/tmp/fsi-card-student-check-sw.log
/var/tmp/fsi-card-student-check.log
```

Backup of the original staging application files:

```text
/var/tmp/glon-fsi-stage-backup-20261207T033420Z
```

No production deployment or production curriculum change was made.
