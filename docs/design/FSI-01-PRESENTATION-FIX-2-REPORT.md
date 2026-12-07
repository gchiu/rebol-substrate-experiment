# FSI-01 ordered-card presentation — second correction pass

Date: 2026-12-07
Scope: staging student interface only. No lesson content, lexicon meaning,
interpreter, SRS, account, server or production change.

The first pass is recorded in `FSI-01-PRESENTATION-FIX-REPORT.md`. This pass
corrects the ten remaining presentation defects reported against the staging
student interface.

---

## 1. CantoFont actual glyph size

The displayed `VF-Canto-Large_monochrome.ttf` was unusable in Chromium:

- FreeType rejected it for every glyph (`FT_Load_Char` returned error 140), so
  Chromium drew nothing. The 34 MB webfont also made annotated mode unreliable
  in the constrained staging environment (a reload could fail the request with
  `ERR_INSUFFICIENT_RESOURCES` and lose the page).
- Even a hinting-stripped copy rendered the hanzi body at about 33 px at the
  88 px CSS size, because the annotated glyph places (small) hanzi and
  (large) Jyutping inside one em.

Fix:

- `tools/subset-canto-font.py` rebuilds the font without the broken hinting
  and without glyph-id-bound layout tables, keeping the annotated outlines for
  the current content (571 glyphs, 565 characters, ~322 KB).
- `font-display` is `block`, and the display-mode preload uses the target's
  actual size rather than an unrelated 16 px instance.
- Annotated and natural modes scale the target by 2.6, with viewport-width caps
  on mobile, so the hanzi body matches the ordinary target.

Measured in the staging player at a 1280×900 viewport:

```text
base target size             88px
annotated computed size      228.8px
annotated hanzi ink height   79px      (was ~33px)
annotated target width       464px for 你好
mobile (390×844) size        101.4px
mobile horizontal overflow   0px
```

The full source TTF is still ~34 MB and is not committed. Regenerate the
subset when the lexicon or lessons introduce characters outside
`tools/canto-font-chars.txt`.

## 2. Word-popup placement

The popover is now positioned from the expression block itself (`.target`,
`.jyutping`, `.audio`, `.chips`, `.prompt-en`), never from the pointer:

- below the block when there is room, above it otherwise;
- clamped to the viewport with an 8 px margin and a bounded, scrollable height;
- re-fitted after the character panel expands, on resize and on scroll.

Verified: the popup does not overlap the target/Jyutping/audio block at
1280×800, and stays inside 390×844 on mobile.

## 3. Stroke-panel viewport bounds

The character panel keeps its wider layout but is clamped to the viewport
(`max-height` set from the available space, `overflow:auto`). Its two columns
stack on narrow screens. Verified inside 1280×800 and 390×844, including the
animated stroke canvas and controls.

## 4. Settings at 1280×800

- The panel is fixed to the viewport instead of the top bar and uses
  `100dvh` with a fallback.
- A **Done** control is now shown on desktop as well as mobile, and is sticky
  while the rows scroll.

Verified at 1280×800: every label, select and checkbox is inside the viewport.
At 1280×400 the panel scrolls, Done stays visible, and the last control is
reachable by scrolling. Mobile keeps the existing bottom sheet.

## 5. Recall countdown removed

The countdown widget, its render/update/reset code, the `Recall timer` setting
and its CSS are removed. No countdown appears on recall cards and the setting
no longer exists. The control is removed from both lesson shells
(`preview.html` and the standalone `index.html`).

## 6. Restart when reopening a completed lesson

`student/app.js` now passes `meta.completed`. The lesson player ignores the
saved adaptive last-slide for a completed lesson and opens the goals screen
with:

- `You have already completed this lesson.`
- a **Start again** button.

Choosing it clears the adaptive log and returns to card 1.

## 7. Start again click propagation

Navigation/restart renders set a short hover-suppression window and close any
popover. Display-mode and text-size changes do the same, so a reflow under the
pointer cannot open a word popup by itself. Verified: **Start again** leaves no
popup and lands on `Slide 1 of 15`.

## 8. Duplicate answer audio

`ensureAnswerAudio` now skips a card that already owns a sentence player. A
revealed listening answer keeps the single engine audio row; a revealed recall
answer still gains its one row. Verified counts: one `.audio` row and one
`audio-play` control in both cases.

## 9. Goals: duplicates and the home-page button

- Card parsing de-duplicates conversational goals (the same expression appears
  in introduce, listen and recall slides) and grammar goals; the objective is
  never repeated.
- The chapter **Goals** button now loads the chapter's lesson bundles and shows
  the real conversational/grammar goals (plus the completion count), instead
  of re-listing lesson statuses.

Verified: `Hello.` appears once in the lesson goals; the chapter dialog shows
`Greet someone and say goodbye in Cantonese`, with no `Not started` /
`In progress` status rows.

## 10. Make Me a Hanzi attribution and disclaimer

The character panel now shows:

- stroke graphics: Make Me a Hanzi (hanzi-writer-data 2.0.1), Arphic Public
  License (local licence file linked);
- character data: Unicode Unihan (Unicode License, local file linked);
- animation: Hanzi Writer (MIT, local file linked);
- `Memory aids are learning mnemonics, not historical etymology; structure
  notes come from the character data.`

---

## Verification

Harness:

```text
/var/tmp/acct-r4-jsdom/fix2-check.js
```

Log:

```text
/var/tmp/fsi-presentation-fix2-check.log
```

Result:

```text
ALL CHECKS PASSED
```

The harness opens the staging student app, checks the home and lesson goals,
settings at 1280×800 and 1280×400, the recall card, both answer-audio paths,
popup and character-panel geometry, annotated mode (font loaded, scaled size,
no crash), completion and restart, reopening a completed lesson, and the
390×844 mobile layout. No browser page errors and no renderer crashes were
reported in the passing run.

Additional geometry measurement:

```text
/var/tmp/acct-r4-jsdom/annotated-ink.js
```

## Preserved changes

```text
integrations/glon-languages-card-lessons/tools/subset-canto-font.py
integrations/glon-languages-card-lessons/tools/canto-font-chars.txt
integrations/glon-languages-card-lessons/patches/fix2-host.js.patch
integrations/glon-languages-card-lessons/patches/fix2-style.css.patch
integrations/glon-languages-card-lessons/patches/fix2-preview.html.patch
integrations/glon-languages-card-lessons/patches/fix2-student-app.js.patch
integrations/glon-languages-card-lessons/patches/fix2-student-style.css.patch
integrations/glon-languages-card-lessons/patches/fix2-version.patch
integrations/glon-languages-card-lessons/README.md
```

The staged application tree remains `/var/tmp/glon-fsi-stage/web`; the build
version is `20261207-presentation2`. The webfont binary itself is not committed
(it was not committed before either).

## Caveats

- Annotated/natural modes cover the characters in the current lexicon, lesson
  bundles, curriculum, script map and character data. New characters require
  regenerating the character list and the subset.
- The staging browser check cannot render system-font Hanzi (the headless
  environment has no CJK system font); annotated-mode measurements use the
  CantoFont itself, and ordinary-mode Hanzi were not part of this pass.
- No production deployment was made.
