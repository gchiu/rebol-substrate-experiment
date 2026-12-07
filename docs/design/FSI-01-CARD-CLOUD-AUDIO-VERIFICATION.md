# FSI Week 1 — card authoring reference, cloud sync and audio verification

Date: 2026-12-07
Staging application: `/var/tmp/glon-fsi-stage` (card-only)
Accounts + cards staging: `/var/tmp/glon-card-accounts-stage`
Status: **staging only. Production unchanged.**

Version-control preservation commit: `db1d6ec`

---

## 1. Authoring reference

The complete, concise authoring reference is:

```text
integrations/glon-languages-card-lessons/AUTHORING.md
docs/design/FSI-01-ORDERED-CARD-AUTHORING-REFERENCE.md
```

Supported instructions:

| Instruction | Arguments |
|---|---|
| `introduce` | `TARGET ENGLISH LEX AUDIO` |
| `listen` | `TARGET ENGLISH AUDIO` |
| `recall` | `PROMPT TARGET ENGLISH AUDIO` |
| `explain` | `TEXT` |
| `build` | `[TOKEN ...] TARGET ENGLISH AUDIO` |
| `character` | `TARGET LEX` |
| `review` | none |

Glon functions have fixed arity. Optional values are supplied as empty strings:

- `introduce "..." "..." "" "..."` resolves the lexical target by surface.
- `introduce "..." "..." "w:cm-80" ""` resolves audio from the lexicon.
- `listen`/`recall`/`build` with empty audio fall back to the target/surface.
- `character "早晨" ""` resolves the word by surface.

Automatic resolution:

- exact lexicon ID first, otherwise exact traditional/simplified surface;
- word audio from the matching lexicon entry;
- explicit audio always wins;
- explicit `LEX` on `introduce`/`character` wins.

The full reference includes one valid example of every instruction and one
complete multi-sentence lesson.

---

## 2. Version-control preservation

Committed implementation:

```text
integrations/glon-languages-card-lessons/
  AUTHORING.md
  card-engine.glon
  lessons/card-fsi-week1.glon
  lessons/card-fsi-week1-b.glon
  patches/host.js.patch
  patches/student-app.patch
  patches/accounts-host.js.patch
  patches/accounts-student-app.patch
  data/lexicon-additions.json
  data/curriculum-additions.json
```

The card engine is separate from lesson data. Existing `emit-min.glon` and
`progressive-engine.glon` are reused unchanged.

Application change size:

- `host.js`: +28 / −1 lines;
- `student/app.js`: +97 lines;
- shared card engine: 245 lines;
- complete FSI lesson data: 15 lines;
- second lesson data: 9 lines.

No progressive metadata or progressive compilation is used.

---

## 3. Cloud account synchronisation verification

Verified using the existing ACCT-R4 staging accounts integration:

- backend on `127.0.0.1:9455`, Caddy on `https://127.0.0.1:9456`;
- student account `carduser` created through the existing teacher API;
- student signed in through the existing cloud panel;
- completed the card lesson `fsi-01-cards`;
- server row returned by `/api/sync?course=cantonese-foundations`:

```text
lesson:     fsi-01-cards
started:    1
completed:  1
last_slide: 11
version:    3
state.items:
  fsi-01-cards:lex:w:cm-80
  fsi-01-cards:lex:w:你好
  ... plus the other card-derived lexical items
```

- a second browser signed in as the same student and restored:
  - completed lesson state;
  - last slide 11;
  - **12 SRS items**.

No browser page errors.

This confirms the existing cloud adapter uploads the card lesson's progress and
SRS state without any change to the accounts implementation.

Verification log:

```text
/var/tmp/fsi-card-cloud-check.log
```

Screenshots:

```text
/var/tmp/fsi-card-cloud-complete.png
/var/tmp/fsi-card-cloud-restore.png
```

---

## 4. Actual audio playback verification

The existing audio path was exercised from the card lesson's first card.

Observed `window.currentAudio` state after pressing Play:

```text
src:         https://127.0.0.1:9446/audio/canto-first-greeting-1.wav?v=2026-12-06T04:26:51Z
paused:      false
currentTime: 1.472611
duration:    1.82
readyState:  4
error:       null
volume:      1
```

So the card instruction actually plays the existing recording; it is not only a
rendered audio button.

Verification script:

```text
/var/tmp/acct-r4-jsdom/fsi-card-audio-play-check.js
```

---

## 5. Normal student-interface verification

The card-only staging application was verified through:

```text
https://127.0.0.1:9446/student/
```

with staging basic auth `canto` / `test`.

- FSI Week 1 is the first chapter.
- Card lesson is first and has 12 slides: goals + 11 cards.
- All 11 cards rendered: introduce, listen, recall, explain, build, recall,
  build, explain, build, character, recall.
- Existing character explorer opened for 早晨.
- Lesson progress and SRS enrolled.
- Review card displayed and rated.
- Reload restored completion and SRS state.
- Existing progressive lesson `fsi-01-01` still opened.
- No page errors.

A second card lesson, `fsi-01-cards-b`, was added by changing only lesson data
and opened through the same interface without code changes.

---

## 6. Limits

1. The card parser is line-oriented: one instruction per line.
2. `build` token lexical/audio resolution is by surface; per-token explicit
   overrides are not part of the instruction.
3. `introduce`/`listen`/`recall` sentence SRS uses the whole target unless a
   `build` token list supplies word-level items.
4. Cloud verification was done in staging only; no production deployment.
5. No production curriculum, account, server or runtime change was made.

---

## 7. Staging paths

Card-only staging:

```text
/var/tmp/glon-fsi-stage
```

Accounts + cards staging:

```text
/var/tmp/glon-card-accounts-stage
```

Application backups:

```text
/var/tmp/glon-fsi-stage-backup-20261207T033420Z
```

Verification logs:

```text
/var/tmp/fsi-card-student-check-sw.log
/var/tmp/fsi-card-student-check.log
/var/tmp/fsi-card-cloud-check.log
```
