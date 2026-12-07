# FSI Week 1 — ordered-card lesson dialect feasibility report

Date: 2026-12-07
Application: `/home/graham/glon-languages`
Status: **investigation only. No implementation. No files changed in the application.**

---

## 1. Feasibility verdict

A small ordered-card lesson dialect is feasible without changing:

- S1;
- the HTTPS server;
- accounts;
- production curriculum;
- existing lesson engine files.

The existing player shell is already generic at the right boundary:

- `preview.html` / `host.js` load a `.glon` bundle;
- they call the bundle's top-level `route` and `do-event`;
- they provide audio playback, character exploration, recall timer,
  navigation chrome, progress messages, completion messages and SRS/account
  completion messages.

A new bundle can therefore define its own `cards` block and a small
`route`/`do-event` dispatcher. The existing progressive engine file can be
included unchanged, and its helper routines reused, by overriding only the
entry points after it.

The main gaps are not in the player. They are in:

- the authoring/publishing pipeline, which is progressive-only;
- the student shell metadata parser, which only understands progressive and
  legacy shapes;
- the audio planner, which is spec-based rather than card-based.

---

## 2. Smallest implementation required

### 2.1 A new ordered `cards` block

A new Glon block in the existing bundle format. Each card declares an activity
kind and its content. Illustrative shape:

```glon
cards: reduce [
  reduce ['kind "introduce" 'target "你好" 'lexId "w:你好"
          'audio "fsi-01-01-1" 'segments reduce [reduce [1 "你好" "Hello"]]]
  reduce ['kind "introduce" 'target "早晨" 'lexId "w:cm-80"
          'audio "fsi-01-01-p2"]
  reduce ['kind "listen" 'audio "fsi-01-01-1" 'target "你好"]
  reduce ['kind "recall" 'prompt "Good morning" 'answer "早晨"
          'lexId "w:cm-80" 'audio "fsi-01-01-p2"]
  reduce ['kind "explain" 'text "你好 is a conventional greeting."]
  reduce ['kind "build" 'tokens reduce ["我" "姓" "趙"]
          'answer "我姓趙。" 'audio "..."]
  reduce ['kind "character" 'char "趙" 'lexId "w:趙"]
  reduce ['kind "review"]
]
```

This is a bundle-side data shape, not a new runtime.

### 2.2 A small dispatcher

A new `route` / `do-event` state machine over `cards`:

```text
card-index, revealed, completed
route: render cards[card-index]
do-event:
  next       -> card-index += 1, revealed = 0
  prev       -> card-index -= 1, revealed = 0
  reveal     -> revealed = 1
  remembered -> revealed = 1, mark outcome
  restart    -> card-index = 0, revealed = 0
```

Each card kind maps to a small render function. The author controls the card
order; the application controls presentation.

### 2.3 A tiny bundle assembler

The bundle must be assembled as:

```glon
[
  <existing emit-min.glon>
  <progressive metadata block, if keeping the student shell unchanged>
  cards: reduce [ ... ]
  <existing progressive-engine.glon>
  <new route / do-event definitions>
]
```

The existing authoring UI has no serializer for `cards`. The smallest authoring
path is either:

- a small `buildCardBundle(cards, metadata)` function in the existing
  authoring JS; or
- hand-authored `.glon` bundles for a pilot.

This is a small serializer, not a new compiler runtime. It wraps existing
`emit-min.glon` and the existing engine.

### 2.4 Metadata bridge for the current student shell

`student/app.js` `parseLessonMeta` only understands:

- a `progressive: reduce [...]` block; or
- a legacy `lesson: reduce [...]` with `phrases` / `vocab`.

For accounts, navigation, resume and SRS, the new bundle needs one of:

1. **A parallel progressive metadata block** containing tokens and a `sequence`
   whose length matches the card count. The shell then gets goals, slide count,
   resume and SRS tokens without any shell change. The navigator labels are
   approximate because they are derived from progressive codes.
2. **A small `parseCardsMeta` addition to `student/app.js`** to read the
   `cards` block directly. This gives accurate labels but is application code.

The first is the no-shell-change bridge. The second is cleaner but is a small
app change.

### 2.5 Audio and lexicon data

Cards can use existing audio IDs and lexicon IDs.

The host playback and character explorer work if cards emit the existing markup
contract:

```html
data-glon-event="audio-play" data-glon-value="<resource-id>"
data-word-audio="<resource-id>"
data-lex-id="w:..."
data-seg-id="..."
data-char="趙"
```

New audio generation is a tooling gap: `tools/authoring/audio.py` plans audio
from a `glon-lesson-spec` phrase, not from `cards`. Playback and the manifest are
reusable. Generation needs a small card-to-audio list adapter, or authors supply
verified audio IDs.

---

## 3. What can be reused

### 3.1 Host/player shell

`preview.html` and `host.js` are reusable as-is:

- bundle loading;
- `route` / `do-event` dispatch;
- audio playback and slow playback;
- character explorer and stroke data;
- recall timer;
- slide navigator and resume;
- progress messages;
- completion message;
- account/profile completion sync;
- SRS enrollment via `lessonMeta`.

### 3.2 Existing emit helpers

`web/author/lib/emit-min.glon` provides:

```text
emit-clear
emit-text
emit-int
emit-byte
emit-finish
```

The dispatcher can use these directly.

### 3.3 Existing progressive engine helpers

If the bundle includes `progressive-engine.glon` unchanged and then defines a
new `route`/`do-event` after it, these helpers remain available:

- `e-token` / `e-tokens`
- `e-word-card`
- `e-audio-value` / `e-sentence-audio`
- `e-quiz-buttons`
- `e-continue`
- `e-progress` (requires the metadata block)
- `e-complete` (requires the metadata block)
- `e-deferred` (if card tokens are mapped into `pstate`)

The high-level renderers (`e-exposure`, `e-intro`, `e-recall`, `e-grammar`,
`e-chunk`, `e-substitute`) are tied to the progressive plan arrays and sequence
codes. They are reusable only when a card uses the same token/grammar/chunk/
substitution data.

### 3.4 Existing legacy helpers

`lesson-engine.glon` provides:

- `e-segs`
- `e-audio`
- `e-jyut`
- `e-progress`
- `e-practice`

They are reusable for simple phrase cards, but including both engines in one
bundle risks top-level name collisions (`valid`, `route`, `do-event`, `step`,
etc.). Pick one engine to include. The progressive engine has the richer helper
set for a card dispatcher.

### 3.5 Existing audio, character and SRS facilities

Reusable through the host markup contract:

- audio manifest and playback;
- lexicon-based word popovers;
- Hanzi Writer character exploration;
- SRS enrollment from progressive tokens or legacy vocab rows;
- learner accounts and completion sync.

---

## 4. What cannot be reused

### 4.1 Existing `route` / `do-event`

The progressive and legacy entry points are fixed to their own data models:

- progressive: one phrase plus numeric activity codes;
- legacy: one lesson plus ordered phrase cards.

They cannot interpret arbitrary card kinds. The new dispatcher must replace
`route` / `do-event`.

### 4.2 The existing compiler as a card compiler

`web/author/progressive-lib.js` compiles a `glon-lesson-spec` into the
progressive plan.

`lessonToGlon` in `web/author/author.js` compiles legacy phrase lessons.

Neither compiles arbitrary cards. A small card serializer is required. It is
new tooling, not a new runtime.

### 4.3 The current server authoring/publish API

`tools/authoring/publishing.py`:

- `save_draft` requires a `glon-lesson-spec`;
- `publish` requires a bundle containing
  `valid: = block-len progressive 28`.

A card-dialect bundle will be rejected by the current publish endpoint. For a
pilot, the bundle can be placed in `web/bundles` and added to curriculum
manually, as older legacy bundles were. A proper authoring flow needs a small
serializer plus a publish-path extension.

### 4.4 The shell's arbitrary-card metadata

`student/app.js` `parseLessonMeta` only knows progressive and legacy shapes. It
cannot derive:

- accurate slide labels from arbitrary card kinds;
- SRS tokens from arbitrary cards;
- slide count for resume/navigation.

The workarounds are the parallel progressive metadata block or a small
`parseCardsMeta` addition. This is the main non-engine integration cost.

### 4.5 The spec-based audio planner

`tools/authoring/audio.py` plans audio from `spec.phrase` tokens/chunks. It does
not read a `cards` block. Playback and the manifest are reusable; generation for
arbitrary cards needs a small adapter or manually supplied audio IDs.

### 4.6 The progressive high-level activity renderers

`e-exposure`, `e-intro`, `e-recall`, `e-grammar`, `e-chunk`, `e-substitute`
assume the progressive plan and sequence codes. They are not general-purpose
card renderers. The low-level helpers (`e-token`, `e-word-card`,
`e-audio-value`, `e-quiz-buttons`, `e-continue`) are reusable; the high-level
ones are not.

---

## 5. Concrete minimal bundle structure

Without changing the existing engine file:

```glon
[
  <emit-min.glon>

  ; Metadata bridge for the current student shell:
  ; tokens + one sequence slot per card.
  progressive: reduce [
    'id "example-cards"
    'lessonId "example-cards"
    'title "Example cards"
    'intro "..."
    'token reduce [ ... ]
    'grammar reduce [ ... ]
    'chunk reduce [ ... ]
    'substitution reduce [ ... ]
    'sequence reduce [ 1 10 20 30 50 60 70 80 ]
    'english "..."
    'jyutping "..."
    'audio "..."
    'closing "..."
    'policy reduce [3 2 2 3]
  ]

  ; The actual ordered lesson dialect:
  cards: reduce [
    reduce ['kind "introduce" 'target "你好" 'lexId "w:你好" 'audio "..." ]
    reduce ['kind "listen" 'audio "..." 'target "你好"]
    reduce ['kind "recall" 'prompt "Good morning" 'answer "早晨"
            'lexId "w:cm-80" 'audio "..." ]
    reduce ['kind "explain" 'text "..." ]
    reduce ['kind "build" 'tokens reduce ["我" "姓" "趙"]
            'answer "我姓趙。" 'audio "..." ]
    reduce ['kind "character" 'char "趙" 'lexId "w:趙" ]
    reduce ['kind "review" ]
  ]

  <progressive-engine.glon>

  ; Override only the entry points. The helper routines remain available.
  card-index: 0
  cards-revealed: 0
  cards-completed: 0

  route: [
    emit-clear
    either cards-completed [
      ; emit a .card.complete card or call e-complete
    ] [
      ; render cards[card-index] using e-token / e-word-card /
      ; e-audio-value / e-quiz-buttons / e-continue
    ]
    emit-finish
  ]

  do-event: [
    ; next / prev / reveal / remembered / restart
    ; update card-index and cards-revealed
  ]
]
```

This is the smallest feasible shape:

- no S1 change;
- no HTTPS change;
- no accounts change;
- no production curriculum change;
- no existing engine file change;
- a new `cards` block and a small dispatcher;
- existing host audio/character/navigation/SRS facilities reused through their
  markup contract;
- a small serializer and metadata bridge are the remaining authoring/publishing
  work.

---

## 6. Recommended minimum path

1. Use a new `cards` block in a `.glon` bundle.
2. Include `emit-min.glon` and `progressive-engine.glon` unchanged.
3. Override `route` and `do-event` with a small card dispatcher.
4. Reuse `e-token`, `e-word-card`, `e-audio-value`, `e-quiz-buttons` and
   `e-continue`.
5. Emit the host's existing `.progress`, `.nav`, `.audio`, `.seg`, `.lex` and
   `.card.complete` markup.
6. Include a parallel progressive metadata block for the current shell's goals,
   slide count and SRS tokens, or add a small `parseCardsMeta` to the student
   app.
7. Add a small bundle serializer to the existing authoring JS.
8. For a pilot, publish by placing the bundle and curriculum entry through the
   existing manual/legacy path; the current server `publish` endpoint is
   progressive-only.

That is the smallest implementation that preserves the existing player, audio,
character explorer, accounts and SRS without altering the protected runtime or
existing lesson engines.

---

## 7. Evidence

Relevant existing files:

```text
web/host.js
web/preview.html
web/student/app.js
web/author/progressive-lib.js
web/author/lib/progressive-engine.glon
web/author/lib/lesson-engine.glon
web/author/author.js
tools/authoring/publishing.py
tools/authoring/audio.py
```

No application files were changed during this investigation.
