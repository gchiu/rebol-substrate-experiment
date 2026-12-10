# Ordered-card lesson integration

This directory preserves the staging implementation of the ordered-card lesson
interpreter in version control.

Contents:

```text
AUTHORING.md                  authoring reference for ChatGPT
card-engine.glon              shared card interpreter
lessons/fsi-01-day-01.glon   revised Hello and goodbye (content 02)
lessons/fsi-01-day-02.glon   My surname (content 02)
lessons/fsi-01-day-03.glon   Polite forms of address (content 03)
lessons/fsi-01-day-04.glon   Who am I? (content 03)
lessons/fsi-01-day-05.glon   Sorry and never mind (content 03)
lessons/fsi-01-day-06.glon   Your first conversation (content 03)
lessons/fsi-02-day-01.glon   Lesson 1, Meeting people (content 04)
lessons/fsi-02-day-02.glon   Lesson 2, Meeting people (content 04)
lessons/fsi-02-day-03.glon   Lesson 3, Meeting people (content 04)
lessons/fsi-02-day-04.glon   Lesson 4, Meeting people (content 04)
lessons/fsi-02-day-05.glon   Lesson 5, Meeting people (content 04)
lessons/fsi-02-day-06.glon   Lesson 6, Meeting people (content 04)
lessons/fsi-03-day-01.glon   Lesson 1, Speaking and understanding Cantonese (Week 3)
lessons/fsi-03-day-02.glon   Lesson 2, Speaking and understanding Cantonese (Week 3)
lessons/fsi-03-day-03.glon   Lesson 3, Speaking and understanding Cantonese (Week 3)
lessons/fsi-03-day-04.glon   Lesson 4, Speaking and understanding Cantonese (Week 3)
lessons/fsi-03-day-05.glon   Lesson 5, Speaking and understanding Cantonese (Week 3)
lessons/fsi-03-day-06.glon   Lesson 6, Speaking and understanding Cantonese (Week 3)
lessons/fsi-04-day-01.glon   Lesson 1, Numbers, counting and quantities (Week 4)
lessons/fsi-04-day-02.glon   Lesson 2, Numbers, counting and quantities (Week 4)
lessons/fsi-04-day-03.glon   Lesson 3, Numbers, counting and quantities (Week 4)
lessons/fsi-04-day-04.glon   Lesson 4, Numbers, counting and quantities (Week 4)
lessons/fsi-04-day-05.glon   Lesson 5, Numbers, counting and quantities (Week 4)
lessons/fsi-04-day-06.glon   Lesson 6, Numbers, counting and quantities (Week 4)
lessons/fsi-original-16/     FSI original Lesson 16 adaptation (Session 1 only)
lessons/fsi-original-25/     FSI original Lesson 25 complete upper-intermediate chapter (Sessions 1-8)
lessons/fsi-original-26/     FSI original Lesson 26 complete cook-hiring chapter (Sessions 1-8)
lessons/fsi-original-27/     FSI original Lesson 27 complete comparing-languages chapter (Sessions 1-7)
lessons/fsi-original-28/     FSI original Lesson 28 complete registered-letter chapter (Sessions 1-7)
lessons/fsi-original-29/     FSI original Lesson 29 complete road-accident chapter (Sessions 1-7)
lessons/fsi-original-30/     FSI original Lesson 30 complete typhoon chapter (Sessions 1-7)
lessons/narration-pilot/    spoken-narration and oral-response pilot
lessons/card-fsi-week1.glon   archived multi-sentence FSI card lesson
lessons/card-fsi-week1-b.glon archived data-only second lesson
patches/host.js.patch              base card library loading + lexicon/audio resolution
patches/student-app.patch          base card metadata parsing and instruction parser
patches/accounts-host.js.patch     same host changes against the accounts staging app
patches/accounts-student-app.patch card changes against the accounts-enabled app
patches/presentation-host.js.patch    presentation fixes on top of the card host
patches/presentation-style.css.patch  display-mode, overflow and popup fixes
patches/presentation-card-engine.patch card render classes, listening feedback and instructions
patches/fix2-host.js.patch            second presentation pass: font, popup, settings, restart, audio, attribution
patches/fix2-style.css.patch          second presentation pass: annotated size, settings sheet, popup bounds
patches/fix2-preview.html.patch       lesson shells: removes the recall timer control, bumps the build
patches/fix2-student-app.js.patch     de-duplicates goals, chapter goals dialog, completed flag
patches/fix2-student-style.css.patch  chapter goal dialog rows
patches/fix2-version.patch            build/service-worker cache bump
patches/fix3-host.js.patch            settings dismissal + popup scroll preservation
patches/fix3-style.css.patch          desktop settings width/min-width fix
patches/fix3-build.patch              build/service-worker bump to presentation3
patches/gl-card-resource-host.patch   sentence token replacement + exact recall audio fallback
patches/gl-card-resource-card-engine.patch  render the card's own recall answer audio
patches/gl-card-final-host.patch             tile assembly + Traditional-only script fallback
patches/gl-card-final-card-engine.patch      build prompt and complete-answer audio
patches/gl-card-final-preview.patch          hide the Simplified script option
patches/gl-card-final-style.patch             build-tile/assembly styles
patches/gl-card-publish-validation.patch     run the resource gate from sync_content
patches/gl-srs-learner.patch                 course-scoped SRS key helpers
patches/gl-srs-app.patch                     SRS migration/enrolment, review limits and presentation
patches/gl-srs-style.patch                   review presentation styles
patches/gl-srs-cloud.patch                   course-wide __course__ cloud sync row + home panel
patches/gl-student-cloud-slot.patch          cloud panel slot in the home rail
patches/gl-student-cloud-style.patch         home cloud panel styles
patches/gl-teacher-bridge-safe.patch         bridge-safe teacher hash/create + GET students
patches/gl-teacher-progress-page.patch       classroom/progress dashboard + creation form
patches/gl-teacher-progress-link.patch       visible Student progress link
patches/gl-integrated-caddy.patch            external 9456 site address
patches/gl-srs6-learner.js.patch             stable review event ids + history merge
patches/gl-srs6-cloud.js.patch               restore item history arrays + idempotent history merge
patches/gl-srs6-app.js.patch                 migration history merge without duplicate collapse
patches/gl-srs6-app.patch                    server state validation, 8192-byte bound, statement finalization
patches/gl-srs6-version.patch                build/cache bump to 20261208-srs6
patches/gl-recall-ux-01.patch                recall reveal autoplay, replay, mute and duplicate-English fixes
patches/gl-spoken-narration-01.patch           optional narrate directive, ordered sidecar narration and pilot
patches/gl-spoken-narration-02.patch           pilot content/player corrections and narration preloading
patches/gl-spoken-narration-03.patch           full teaching pilot, cue display and answer labels
patches/gl-card-presentation-01.patch         teaching-slide typography, layout and explanation emphasis
tools/subset-canto-font.py    reproducible CantoFont repair/subset builder
tools/canto-font-chars.txt    characters covered by the current CantoFont subset
tools/deploy-educational-preview.sh  shared preview release + served-build verification
tools/validate-content.py     deterministic per-card resource publication gate
data/lexicon-additions.json   FSI lexical entries added in staging
data/curriculum-additions.json  clean active chapter entries
data/content02-corrections.json  content-02 character/lexicon/audio corrections
data/content03-corrections.json  content-03 lexical/audio corrections
data/content04-corrections.json  content-04 lexical/character/audio corrections
data/content05-corrections.json  card resource correction and sentence alignments
data/content06-corrections.json  build activity, script visibility and publish gate
data/week3-corrections.json     Week 3 chapter, lexicon, audio and character record
data/week4-corrections.json     Week 4 chapter, number vocabulary, digit audio and font record
data/fsi16-01-corrections.json  FSI original Lesson 16, Session 1 record
data/fsi25-01-corrections.json  FSI original Lesson 25 Session 1 record
data/fsi25-06-corrections.json  FSI original Lesson 25 source revision record
data/fsi26-corrections.json  FSI original Lesson 26 six-session record
data/fsi27-corrections.json  FSI original Lesson 27 six-session record
data/fsi28-corrections.json  FSI original Lesson 28 six-session record
data/fsi29-corrections.json  FSI original Lesson 29 seven-session record
data/fsi30-corrections.json  FSI original Lesson 30 seven-session record
data/narration-pilot-01.json ordered narration sidecar for the pilot
data/srs-corrections.json       SRS identity, review, cloud and integrated staging record
characters/data/              character-exploration data for the 403 active characters
characters/README.md          provenance and the 佢/喺/啲 stroke-data exceptions
characters/makemeahanzi-graphics.txt  characters with Make Me a Hanzi stroke geometry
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

   Apply the second presentation pass after the first presentation patches:

   ```sh
   patch -p1 < integrations/glon-languages-card-lessons/patches/fix2-host.js.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/fix2-style.css.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/fix2-preview.html.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/fix2-student-app.js.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/fix2-student-style.css.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/fix2-version.patch
   ```

   Apply the third presentation pass after the second:

   ```sh
   patch -p1 < integrations/glon-languages-card-lessons/patches/fix3-host.js.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/fix3-style.css.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/fix3-build.patch
   ```

   Apply the card-resource correction after the presentation patches:

   ```sh
   patch -p1 < integrations/glon-languages-card-lessons/patches/gl-card-resource-host.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/gl-card-resource-card-engine.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/gl-card-final-host.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/gl-card-final-card-engine.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/gl-card-final-preview.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/gl-card-final-style.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/gl-srs-learner.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/gl-srs-app.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/gl-srs-style.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/gl-srs-cloud.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/gl-student-cloud-slot.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/gl-student-cloud-style.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/gl-teacher-bridge-safe.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/gl-teacher-progress-page.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/gl-teacher-progress-link.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/gl-integrated-caddy.patch
   ```

   Apply the srs6 persistence corrections after the srs5 patches:

   ```sh
   patch -p1 < integrations/glon-languages-card-lessons/patches/gl-srs6-learner.js.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/gl-srs6-cloud.js.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/gl-srs6-app.js.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/gl-srs6-app.patch
   patch -p1 < integrations/glon-languages-card-lessons/patches/gl-srs6-version.patch
   ```

   Install the mandatory content gate beside the application tools and apply
   its publication hook:

   ```sh
   cp integrations/glon-languages-card-lessons/tools/validate-content.py tools/validate-content.py
   cp integrations/glon-languages-card-lessons/characters/makemeahanzi-graphics.txt tools/makemeahanzi-graphics.txt
   patch -p1 < integrations/glon-languages-card-lessons/patches/gl-card-publish-validation.patch
   ```

3. Build the CantoFont webfont. The supplied 34 MB CantoMem TTF carries hinting
   bytecode that FreeType rejects for every glyph, so Chromium draws nothing;
   the full-size webfont was also unreliable in the constrained staging
   environment. The builder keeps the annotated outlines for the current
   characters, drops the broken hinting and unused layout tables, and writes a
   ~322 KB file:

   ```sh
   python3 integrations/glon-languages-card-lessons/tools/subset-canto-font.py \
     /path/to/VF-Canto-Large_monochrome.ttf \
     integrations/glon-languages-card-lessons/tools/canto-font-chars.txt \
     web/fonts/VF-Canto-Large_monochrome.ttf
   ```

   `canto-font-chars.txt` is the union of the current lexicon, lesson bundles,
   `student/curriculum.json`, `script-map.json` and the character-data files.
   Regenerate it (same collection used to create the committed list) and rerun
   the builder whenever new lesson content introduces characters outside it.
   The font binary remains uncommitted, as before. `tools/canto-font-subset.sha256`
   records the checksum of the staged output (333,256 bytes for content 04).
   When the subset is rebuilt, bump the `?v=` value on the `@font-face` `src`
   in `web/style.css` so browsers do not reuse the old cached font.

4. Merge the lexical additions (`data/lexicon-additions.json`) and use
   `curriculum/clean-curriculum.json` as the complete active student
   curriculum. The pre-cleanup curriculum and lesson material are archived in
   `archive/pre-cleanup/`.

5. If the existing accounts integration is present, keep its `cloud.js` script
   and its `Cloud.start()`/`__GLON_COURSE_ID` additions. The card patches apply
   to the same `student/app.js`; the accounts checks remain unchanged.

6. Bump the static build version in `web/version.js` and in the versioned HTML/JS
   references so the service worker fetches the new student application. The
   second presentation pass uses `20261207-presentation2`; `fix2-version.patch`
   updates `version.js` and `sw.js`, and `fix2-preview.html.patch` updates the
   lesson player's references. The third pass uses
   `20261207-presentation3`; `fix3-build.patch` updates `version.js`, `sw.js`,
   both lesson shells and `student/index.html`.

7. Restart only the staging services.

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

### Second presentation pass (GL-CARD-PRESENTATION-FIX-2)

Verified in the staging student interface at 1280×800 and 390×844
(`/var/tmp/fsi-presentation-fix2-check.log`):

- CantoFont now renders: the supplied TTF's hinting bytecode was rejected by
  FreeType and the 34 MB file also failed to reload; the rebuilt subset loads
  and the annotated hanzi body measures 79 px at the 88 px target (previously
  about 33 px), with the Jyutping annotation above it.
- Word popups are placed from the target/Jyutping/audio block, below it when
  there is room and above it otherwise, clamped to the viewport.
- The character/stroke panel is clamped to the viewport and scrolls internally.
- Settings controls were intended to be reachable at 1280×800; the third
  pass below corrected horizontal clipping that the initial geometry check
  missed. The short-window case scrolls and keeps a sticky Done button.
  Mobile keeps the bottom sheet.
- The recall countdown and its setting are gone.
- Reopening a completed lesson shows the goals screen with
  "You have already completed this lesson." and a **Start again** button.
- Start again no longer opens the word popup that appears under the pointer
  after the card is replaced.
- A revealed listening answer no longer duplicates the sentence audio row; a
  revealed recall answer still gains one row.
- Lesson and chapter goals are de-duplicated, and the home-page **Goals**
  button shows the chapter's real goals rather than a lesson-status list.
- The character panel credits Make Me a Hanzi / hanzi-writer-data (Arphic
  Public License), Unicode Unihan (Unicode License) and Hanzi Writer (MIT),
  with the mnemonic-versus-etymology disclaimer.

### Third presentation pass (GL-CARD-PRESENTATION-FIX-3)

Verified in the staging student interface at 1280×800 and 390×844:

- The desktop settings panel was 20rem wide, but its rows needed 329 px
  against a 318 px client width: `scrollWidth` was 361, rows reached x=1290
  at a 1280 viewport, and the right-hand checkboxes/select arrows sat outside
  the visible panel. The panel is now 24rem (capped at `100vw - 2rem`) with
  `min-width:0` rows and capped selects; `scrollWidth` equals `clientWidth`
  and every control can be clicked. The auto-play programmatic click no
  longer dismisses the panel (`isTrusted` guard).
- The mobile character/stroke panel reset to the top on scroll because the
  document scroll listener re-ran popup placement for the panel's own scroll.
  Scroll events whose target is inside the popup are now ignored, preserving
  `scrollTop`, panel geometry and content. An emulated touch swipe scrolled to
  the attribution (181 px), kept the panel rect and a DOM marker, and the
  animation controls remained reachable by scrolling back.
- Build `20261207-presentation3`; both `https://127.0.0.1:9446/student/` and
  `https://160.30.240.168:9446/student/` return 200.

---

## Content validation gate

`tools/validate-content.py` is the deterministic publication check. It parses
every authored card, applies the application's lexical alignment and audio
resolution rules, and verifies every resulting local and deployed resource:

```sh
python3 integrations/glon-languages-card-lessons/tools/validate-content.py \
  --content /path/to/web \
  --base-url https://canto.tungjung.nz \
  --auth user:password \
  --source-graphics /path/to/makemeahanzi/graphics.txt \
  --json /tmp/content-audit.json
```

It reports every finding with one of the five causes:

1. `missing_source_data` — no lexicon word/Jyutping/character entry, or no
   source stroke geometry;
2. `missing_deployed_resource` — a file or HTTP resource is absent;
3. `incorrect_reference` — a lexId/audio/text reference is wrong;
4. `defective_resource_resolution` — a resource exists but cannot be resolved
   or does not match the deployed file;
5. `defective_player_behaviour` — the rendered player selects or plays the wrong
   resource.

Only `error` findings fail the gate. `info` findings record expected source
limits such as 佢/喺 having no Make Me a Hanzi stroke geometry. Use
`--insecure` only for a self-signed staging host; never for production.
The JSON output contains the per-card ledger and every finding, so a report is
exhaustive rather than a sample.

The gate is not only documentation. After installation (step 2),
`tools/authoring/publishing.py` runs it automatically at the end of every
content overlay (`sync_content`), so a new lesson cannot be published with
unresolved resources. Set `GLON_CONTENT_BASE_URL`, `GLON_CONTENT_AUTH` and
optionally `GLON_CONTENT_INSECURE` to include HTTP checks; local
lexical/audio/character checks always run. A missing validator is itself a
publication error.

---

## Caveats

- The card parser is line-oriented: one instruction per line.
- `build` tokens have automatic surface-based lexical/audio resolution; there
  is no per-token explicit override in the instruction. Use a distinct surface
  or add the lexical entry when necessary.
- Sentence-level `introduce`/`listen`/`recall` use the whole target as one SRS
  item unless a `build` token list is supplied.
- No production change was made.
