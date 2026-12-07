# Ordered-card lesson integration

This directory preserves the staging implementation of the ordered-card lesson
interpreter in version control.

Contents:

```text
AUTHORING.md                  authoring reference for ChatGPT
card-engine.glon              shared card interpreter
lessons/card-fsi-week1.glon   complete multi-sentence FSI card lesson
lessons/card-fsi-week1-b.glon data-only second lesson
patches/host.js.patch              base card library loading + lexicon/audio resolution
patches/student-app.patch          base card metadata parsing and instruction parser
patches/accounts-host.js.patch     same host changes against the accounts staging app
patches/accounts-student-app.patch card changes against the accounts-enabled app
patches/presentation-host.js.patch    presentation fixes on top of the card host
patches/presentation-style.css.patch  display-mode, overflow and popup fixes
patches/presentation-card-engine.patch card render classes, listening feedback and instructions
data/lexicon-additions.json   FSI lexical entries added in staging
data/curriculum-additions.json  clean active chapter entries
curriculum/clean-curriculum.json full clean student curriculum
archive/pre-cleanup/          pre-cleanup curriculum, lessons, bundles and manifest
```

The interpreter reuses the existing `emit-min.glon` and
`progressive-engine.glon` files unchanged. The lesson data is separate from the
shared interpreter.

---

## Staging installation

Apply to the staging application tree (not production):

1. Copy the shared engine and lessons:

   ```sh
   mkdir -p web/bundles/cards
   cp card-engine.glon web/bundles/cards/card-engine.glon
   cp lessons/card-fsi-week1.glon web/bundles/
   cp lessons/card-fsi-week1-b.glon web/bundles/
   cp web/author/lib/emit-min.glon web/bundles/cards/emit-min.glon
   cp web/author/lib/progressive-engine.glon web/bundles/cards/progressive-engine.glon
   ```

2. Apply the application patches from the application root:

   ```sh
   # Base application:
   patch -p1 < integrations/glon-languages-card-lessons/patches/host.js.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/student-app.patch
   ```

   Apply the presentation fixes after the card patches:

   ```sh
   patch -p1 < integrations/glon-languages-card-lessons/patches/presentation-host.js.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/presentation-style.css.patch
   ```

   If the existing accounts integration is already applied, use:

   ```sh
   patch -p1 < integrations/glon-languages-card-lessons/patches/accounts-host.js.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/accounts-student-app.patch
   ```

3. Merge the lexical additions (`data/lexicon-additions.json`) and use
   `curriculum/clean-curriculum.json` as the complete active student
   curriculum. The pre-cleanup curriculum and lesson material are archived in
   `archive/pre-cleanup/`.

4. If the existing accounts integration is present, keep its `cloud.js` script
   and its `Cloud.start()`/`__GLON_COURSE_ID` additions. The card patches apply
   to the same `student/app.js`; the accounts checks remain unchanged.

5. Bump the static build version in `web/version.js` and in the versioned HTML/JS
   references so the service worker fetches the new student application.

6. Restart only the staging services.

---

## Staging verification

### Card lesson in the normal student interface

- FSI Week 1 is the first chapter.
- `fsi-01-cards` is first and has 12 slides: goals + 11 cards.
- All 11 cards rendered: introduce, listen, recall, explain, build, recall,
  build, explain, build, character, recall.
- Lesson completed; progress persisted.
- SRS items enrolled; review card displayed and rated.
- Reload restored completion and SRS state.
- Existing progressive lesson `fsi-01-01` still opened unchanged.

### Cloud account synchronisation

Verified with the existing ACCT-R4 staging accounts integration:

- student `carduser` signed in through the existing cloud panel;
- completed `fsi-01-cards`;
- server row:
  - `lesson: fsi-01-cards`
  - `completed: 1`
  - `last_slide: 11`
  - `version: 3`
  - `state.items` contains the card-derived SRS items, including
    `fsi-01-cards:lex:w:cm-80` and `fsi-01-cards:lex:w:你好`;
- a second browser signed in as the same student and restored completion plus
  12 SRS items;
- no browser page errors.

Log:

```text
/var/tmp/fsi-card-cloud-check.log
```

### Actual audio playback

The existing audio path was verified with the card lesson:

```text
src:         https://127.0.0.1:9446/audio/canto-first-greeting-1.wav?v=...
paused:      false
currentTime: 1.472611
duration:    1.82
readyState:  4
error:       null
```

So the card instruction renders and plays the existing recording, not only an
audio button.

---

## Caveats

- The card parser is line-oriented: one instruction per line.
- `build` tokens have automatic surface-based lexical/audio resolution; there
  is no per-token explicit override in the instruction. Use a distinct surface
  or add the lexical entry when necessary.
- Sentence-level `introduce`/`listen`/`recall` use the whole target as one SRS
  item unless a `build` token list is supplied.
- No production change was made.
