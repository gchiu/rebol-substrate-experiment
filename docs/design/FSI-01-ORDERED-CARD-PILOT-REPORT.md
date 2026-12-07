# FSI Week 1 — ordered-card lesson interpreter pilot report

Date: 2026-12-07
Application: `/home/graham/glon-languages`
Staging tree: `/var/tmp/glon-fsi-stage`
Status: **working staging pilot. No application code changed. No production change.**

---

## 1. Result

A minimal ordered-card interpreter works in the existing lesson player.

- Lesson data: **7 lines per lesson**.
- New pilot interpreter: **202 lines of Glon**.
- Existing application code changed: **0 lines**.
- No compiler, authoring interface, metadata bridge, database change or deployment.
- The interpreter reuses existing presentation helpers and the existing host player.

Two lessons were produced with the same interpreter. Only the `cards` block changed.

Verified in the existing player:

- `card-pilot-01`: five cards, five different activities, rendered and navigated correctly.
- `card-pilot-02`: same interpreter, different `cards` block, also rendered correctly.
- Character exploration worked from the introduce card.
- No browser page errors.

---

## 2. Lesson block 1

```glon
cards: reduce [
  card ["kind" "introduce" "target" "早晨" "english" "Good morning" "lex" "w:cm-80" "audio" "canto-first-greeting-1"]
  card ["kind" "listen" "target" "早晨" "english" "Good morning" "lex" "w:cm-80" "audio" "canto-first-greeting-1"]
  card ["kind" "recall" "prompt" "Good morning" "target" "早晨" "english" "Good morning" "lex" "w:cm-80" "audio" "canto-first-greeting-1"]
  card ["kind" "explain" "text" "早晨 is a morning greeting. 你好 is a general hello."]
  card ["kind" "build" "tokens" reduce ["我" "係" "陳小姐"] "target" "我係陳小姐。" "english" "I am Miss Chan." "audio" "fsi-01-04-p4"]
]
```

## 3. Lesson block 2 — only this data changed

```glon
cards: reduce [
  card ["kind" "introduce" "target" "我姓陳。" "english" "My surname is Chan." "audio" "fsi-01-02-p1"]
  card ["kind" "listen" "target" "我姓陳。" "english" "My surname is Chan." "audio" "fsi-01-02-p1"]
  card ["kind" "recall" "prompt" "My surname is Chan." "target" "我姓陳。" "english" "My surname is Chan." "audio" "fsi-01-02-p1"]
  card ["kind" "explain" "text" "我姓 + surname states your surname."]
  card ["kind" "build" "tokens" reduce ["我" "姓" "黃"] "target" "我姓黃。" "english" "My surname is Wong." "audio" "fsi-01-02-p2"]
]
```

---

## 4. Interpreter

```glon
;; Minimal ordered-card interpreter.
;; Loaded after emit-min.glon and progressive-engine.glon.
;; The existing engine supplies e-token, e-audio-value, e-quiz-buttons,
;; e-continue, emit-text and the shared state words.

card: func [spec] [ reduce spec ]

card-field-loop: func [card key i n] [
  either < i n [
    either str-eq block-at card i key [
      block-at card + i 1
    ] [
      card-field-loop card key + i 2 n
    ]
  ] [ "" ]
]

card-field: func [card key] [
  card-field-loop card key 0 block-len card
]

card-token: func [surface lex] [
  reduce ['surface surface 'lexId lex 'segment 1
          'reading "" 'gloss "" 'pos "" 'audio "" 'recall ""]
]

card-target: func [card] [
  t: card-field card "target"
  l: card-field card "lex"
  emit-text "<div class='target'>"
  either s/length l [ e-token card-token t l ] [ e-token card-token t t ]
  emit-text "</div>"
]

card-english: func [card] [
  e: card-field card "english"
  either s/length e [
    emit-text "<div class='english'>" emit-text e emit-text "</div>"
  ] [ none ]
]

card-audio: func [card] [
  a: card-field card "audio"
  either s/length a [ e-audio-value a ] [ none ]
]

card-tokens-loop: func [ts i n] [
  either < i n [
    emit-text "<span class='chip'>"
    e-token card-token block-at ts i block-at ts i
    emit-text "</span>"
    card-tokens-loop ts + i 1 n
  ] [ none ]
]

card-tokens: func [card] [
  ts: card-field card "tokens"
  card-tokens-loop ts 0 block-len ts
]

card-introduce: func [card] [
  emit-text "<div class='card progressive'>"
  emit-text "<div class='teacher'>New expression</div>"
  card-target card
  card-english card
  card-audio card
  e-continue
  emit-text "</div>"
]

card-listen: func [card] [
  emit-text "<div class='card progressive'>"
  emit-text "<div class='teacher'>Listen first. Then reveal the text.</div>"
  card-audio card
  either revealed [ card-target card card-english card ] [ none ]
  e-quiz-buttons "I heard it" "Show the text"
  emit-text "</div>"
]

card-recall: func [card] [
  emit-text "<div class='card progressive'>"
  emit-text "<div class='teacher'>Recall from the English cue.</div>"
  emit-text "<div class='prompt-en'>"
  emit-text card-field card "prompt"
  emit-text "</div>"
  either revealed [
    emit-text "<div class='answer'>"
    card-target card
    card-english card
    emit-text "</div>"
  ] [ none ]
  e-quiz-buttons "I remembered it" "Show the answer"
  emit-text "</div>"
]

card-explain: func [card] [
  emit-text "<div class='card progressive'>"
  emit-text "<div class='teacher'>Explanation</div>"
  emit-text "<div class='grammar-note'>"
  emit-text card-field card "text"
  emit-text "</div>"
  e-continue
  emit-text "</div>"
]

card-build: func [card] [
  emit-text "<div class='card progressive'>"
  emit-text "<div class='teacher'>Build the sentence.</div>"
  emit-text "<div class='prompt-en'>Use these words:</div>"
  emit-text "<div class='chips'>"
  card-tokens card
  emit-text "</div>"
  either revealed [
    emit-text "<div class='answer'>"
    card-target card
    card-english card
    emit-text "</div>"
  ] [ none ]
  e-quiz-buttons "I said it" "Show the sentence"
  emit-text "</div>"
]

card-unknown: func [card] [
  emit-text "<div class='card progressive'>"
  emit-text "<div class='teacher'>Unknown card: "
  emit-text card-field card "kind"
  emit-text "</div>"
  e-continue
  emit-text "</div>"
]

card-render: func [card] [
  k: card-field card "kind"
  either str-eq k "introduce" [ card-introduce card ] [
    either str-eq k "listen" [ card-listen card ] [
      either str-eq k "recall" [ card-recall card ] [
        either str-eq k "explain" [ card-explain card ] [
          either str-eq k "build" [ card-build card ] [ card-unknown card ]
        ]
      ]
    ]
  ]
]

card-progress: func [] [
  emit-text "<div class='progress' data-label='Card'>Card "
  emit-int + step 1
  emit-text " / "
  emit-int block-len cards
  emit-text "</div>"
]

card-complete: func [] [
  emit-text "<div class='card complete progressive-complete'>"
  emit-text "<h2>Lesson complete</h2><p>You worked through "
  emit-int block-len cards
  emit-text " cards.</p>"
  emit-text "<button class='btn' data-glon-event='restart'>↺ Start again</button>"
  emit-text "</div>"
]

route: [
  emit-clear
  either completed [
    card-complete
  ] [
    card-progress
    card-render block-at cards step
  ]
  emit-finish
]

do-event: [
  emit-clear
  either = current-event 'next [
    either < + step 1 block-len cards [
      step: + step 1
      revealed: 0
      outcome: 0
    ] [
      completed: 1
    ]
  ] [ none ]
  either = current-event 'prev [
    either > step 0 [
      step: - step 1
      revealed: 0
      outcome: 0
      completed: 0
    ] [ none ]
  ] [ none ]
  either = current-event 'reveal [ revealed: 1 outcome: 2 ] [ none ]
  either = current-event 'remembered [ revealed: 1 outcome: 1 ] [ none ]
  either = current-event 'restart [
    step: 0
    revealed: 0
    outcome: 0
    completed: 0
  ] [ none ]
  emit-text "ok"
  emit-finish
]
```

---

## 5. How the pilot bundle is assembled

No compiler was added. The pilot bundle is the existing engine plus the new
interpreter and lesson data:

```text
emit-min.glon contents (comment-stripped, outer wrapper removed)
progressive-engine.glon (unchanged)
card-interpreter.glon
card-lesson-01.glon or card-lesson-02.glon
```

The existing `progressive-engine.glon` is loaded unchanged. The interpreter is
loaded afterwards and overrides only `route` and `do-event`.

A technical detail found during the pilot: the card constructor must reduce its
spec, and nested token blocks must also be built with `reduce`, otherwise the
runtime receives non-managed literal blocks and `block-at` cannot index them.
That is why `card` is:

```glon
card: func [spec] [ reduce spec ]
```

and the build tokens are written as:

```glon
"tokens" reduce ["我" "係" "陳小姐"]
```

No application code was changed to accommodate this; it is part of the pilot
lesson/interpreter source.

---

## 6. Reused existing functions

From `web/author/lib/emit-min.glon`:

- `emit-clear`
- `emit-text`
- `emit-int`
- `emit-finish`

From `web/author/lib/progressive-engine.glon`:

- `e-token`
- `e-audio-value`
- `e-quiz-buttons`
- `e-continue`

From the existing browser host:

- audio buttons and slow playback;
- lexicon-based word popover;
- Hanzi Writer character exploration;
- recall timer;
- navigation and slide progress;
- completion chrome.

The pilot did not reuse the progressive plan/sequence, progressive metadata, or
SRS enrollment. There is no metadata bridge in this pilot.

---

## 7. Browser verification

The pilot was loaded directly through the existing staging player:

```text
https://127.0.0.1:9446/preview.html?lesson=card-pilot-01
https://127.0.0.1:9446/preview.html?lesson=card-pilot-02
```

### Lesson 1

| Card | Activity | Result |
|---|---|---|
| 1 | introduce 早晨 | target, English, audio controls, Continue |
| 2 | listen 早晨 | audio first, hidden text, reveal control |
| 3 | recall “Good morning” → 早晨 | prompt, reveal answer |
| 4 | explain | explanation text, Continue |
| 5 | build 我係陳小姐。 | word chips, reveal sentence |

Reached card 5 / 5.

### Lesson 2

| Card | Activity | Result |
|---|---|---|
| 1 | introduce 我姓陳。 | target, English, audio controls, Continue |
| 2 | listen 我姓陳。 | audio first, hidden text, reveal control |
| 3 | recall “My surname is Chan.” → 我姓陳。 | prompt, reveal answer |
| 4 | explain 我姓 + surname | explanation text, Continue |
| 5 | build 我姓黃。 | word chips, reveal sentence |

Reached card 5 / 5.

### Character exploration

Clicking 早晨 on lesson 1 opened the existing word popover and showed:

- 早 — `zou2`
- 晨 — `san4`
- stroke-order controls for both characters.

### Errors

No browser page errors. The pilot did not attempt SRS/account enrollment
because no metadata bridge was requested.

---

## 8. Limitations

1. **Direct-player only.** The pilot was tested through `preview.html?lesson=...`.
   It is not wired into the student curriculum, authoring UI, or SRS.
2. **No metadata bridge.** The student app’s `parseLessonMeta`, slide
   navigator and SRS enrollment still do not know about the `cards` block.
3. **No production change.** The pilot bundles exist only in the staging tree
   and `/var/tmp`.
4. **Audio was not audibly asserted in headless Chromium.** Audio controls were
   rendered and the existing manifest/player path is used; character exploration
   and navigation were exercised.
5. **Five activity types only:** introduce, listen, recall, explain, build.

---

## 9. Files

Pilot source:

```text
/var/tmp/card-interpreter.glon             202 lines
/var/tmp/card-lesson-01.glon                 7 lines
/var/tmp/card-lesson-02.glon                 7 lines
/var/tmp/card-pilot-01.glon               assembled bundle
/var/tmp/card-pilot-02.glon               assembled bundle
```

Staging bundles:

```text
/var/tmp/glon-fsi-stage/web/bundles/card-pilot-01.glon
/var/tmp/glon-fsi-stage/web/bundles/card-pilot-02.glon
```

Screenshots:

```text
/var/tmp/card-pilot-01.png
/var/tmp/card-pilot-02.png
/var/tmp/card-pilot-character.png
```

No application or production file was changed.
