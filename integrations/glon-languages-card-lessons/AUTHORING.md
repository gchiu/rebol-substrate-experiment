# Ordered-card lesson authoring reference

Target: Glon Languages student application with the ordered-card interpreter.

A lesson is one `.glon` file containing metadata and an ordered `cards` block.
The shared interpreter is loaded by the application; lesson files contain only
data.

```glon
lesson-title: "Short title"
lesson-objective: "One sentence describing the learner outcome."
cards: reduce [
  ; one instruction per line
]
```

Rules:

- One instruction per line.
- Use traditional Chinese in card data by default.
- Source strings cannot contain a literal double quote.
- `cards: reduce [ ... ]` is the complete ordered lesson.
- No progressive block, sequence codes or compiler are required.
- The application derives goals, slide labels, SRS tokens and progress from
  the cards.

---

## Instructions

### `introduce`

```glon
introduce "TARGET" "ENGLISH" "LEX" "AUDIO"
```

- `TARGET` — displayed Chinese/expression. Required.
- `ENGLISH` — meaning. Required; use `""` if not wanted.
- `LEX` — explicit lexicon ID or surface override. Use `""` to resolve
  `TARGET` automatically.
- `AUDIO` — explicit audio resource ID. Use `""` to resolve from the lexicon
  or `TARGET`.

Presentation: target, English, audio controls, Continue.

```glon
introduce "早晨" "Good morning." "w:cm-80" "canto-first-greeting-1"
```

### `listen`

```glon
listen "TARGET" "ENGLISH" "AUDIO"
```

- `TARGET` — answer text revealed after listening.
- `ENGLISH` — meaning.
- `AUDIO` — explicit audio ID, or `""` to resolve from `TARGET`.

Presentation: audio first, hidden text, reveal control.

```glon
listen "你好" "Hello." "fsi-01-01-1"
```

### `recall`

```glon
recall "PROMPT" "TARGET" "ENGLISH" "AUDIO"
```

- `PROMPT` — English/instruction cue shown first.
- `TARGET` — Chinese answer.
- `ENGLISH` — answer meaning.
- `AUDIO` — explicit audio ID, or `""` to resolve from `TARGET`.

Presentation: prompt, reveal answer, audio for the answer.

```glon
recall "Good morning." "早晨" "Good morning." "canto-first-greeting-1"
```

### `explain`

```glon
explain "TEXT"
```

- `TEXT` — explanation shown as a grammar/teaching note.

Presentation: explanation card with Continue.

```glon
explain "早晨 is a morning greeting. 你好 is a general hello."
```

### `build`

```glon
build [ "TOKEN" "TOKEN" ... ] "TARGET" "ENGLISH" "AUDIO"
```

- `TOKEN` block — the words/chunks shown as building chips. Use `[]` only if
  you truly want no chips; normally provide the meaningful pieces.
- `TARGET` — complete answer revealed after the attempt.
- `ENGLISH` — meaning.
- `AUDIO` — explicit sentence audio ID, or `""` to resolve from `TARGET`.

Presentation: word chips, hidden complete sentence, reveal, audio.

Tokens are resolved automatically by surface text for SRS/lexicon. Per-token
explicit IDs are not part of this instruction; use a distinct surface or add
the lexical entry if needed.

```glon
build ["我" "係" "陳小姐"] "我係陳小姐。" "I am Miss Chan." "fsi-01-04-p4"
```

### `character`

```glon
character "TARGET" "LEX"
```

- `TARGET` — character or expression to display.
- `LEX` — explicit lexicon ID or surface; use `""` to resolve `TARGET`.
  The existing word popover supplies character/stroke exploration when the
  lexicon has character data.

Presentation: target plus the existing character exploration popover.

```glon
character "早晨" "w:cm-80"
```

### `review`

```glon
review
```

- No arguments.

Presentation: a review/consolidation card with Continue.

```glon
review
```

---

## Automatic resolution

The application resolves:

- **lexicon**: exact lexicon ID first, otherwise exact traditional or
  simplified surface text;
- **word audio**: the lexicon entry's audio when no explicit audio ID is
  supplied;
- **sentence audio**: explicit `AUDIO` is always preferred; otherwise the
  target/surface is used as the audio reference.

Explicit overrides:

- `introduce` and `character` accept an explicit `LEX`.
- Every audio-bearing instruction accepts an explicit `AUDIO`.
- For a full-sentence `introduce`/`listen`/`recall`, supply the existing
  sentence audio ID when you need accurate sentence-level SRS audio.

If no lexicon/audio match exists, the card still renders; the missing
reading/gloss/audio is simply unavailable. Add a lexicon entry or explicit
resource ID if the lesson requires it.

---

## Complete minimal lesson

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

This file is complete. Supplying another file with the same metadata and a
different `cards` block changes the lesson without code changes.

---

## Installing a lesson without application changes

A lesson is installed entirely as data:

1. Add the `.glon` file under `web/bundles/` using the lesson id as its
   filename (`<lesson-id>.glon`).
2. Add one entry to `web/student/curriculum.json` under the chosen chapter,
   with `id`, `title`, `bundle` and `label`.
3. Add lexicon entries for any new words/characters. Reuse an existing entry
   when the surface and reading match; otherwise add a new entry with its
   Jyutping, gloss, part of speech and audio resource id.
4. Add every explicitly referenced audio resource to
   `web/audio/manifest.json` and the audio directory. Per-word audio is
   resolved from the lexicon; sentence audio is normally explicit.
5. Add or extend character data if the new content uses characters without
   verification data. Missing data degrades the character popover; it does not
   change the lesson flow.
6. Reload the student application. New lesson content does not require
   changing `host.js`, `app.js`, `card-engine.glon`, the interpreter or the
   presentation layer.

The current clean baseline is exactly one lesson:

```text
unit-greetings -> fsi-01-day-01 "Hello and goodbye"
```

in `curriculum/clean-curriculum.json`. Supplying another `.glon` file and a
curriculum entry is enough to make it available; no application code change is
involved.
