# GL-CANTONESE-CARD-PRESENTATION-01 — teaching-slide presentation

Date: 2026-12-09
Preview build: **`20261208-card-presentation-01`**
Preview: **https://160.30.240.168:9466/student/** (`canto` / `test`)

Application commit: **`c97bc28`**
Patch: `integrations/glon-languages-card-lessons/patches/gl-card-presentation-01.patch`

No narration semantics, persistence, runtime or frozen S1 files changed.

---

## 1. Presentation changes

### Chinese-first hierarchy

- Card order is now **Chinese → Jyutping → English → audio**.
- Chinese target size uses `clamp(3rem, 7vw, 6.8rem)`.
- Jyutping is a distinct muted pill.
- English meaning is smaller and muted so it supports rather than dominates the
  Chinese.

### Teaching-slide layout

- Card content is wrapped in `.card-main`.
- `.card-main` fills the space above the navigation and vertically centres
  short teaching content.
- Navigation remains at the bottom of the card and the mobile controls stay
  fully readable.
- Card width increased to 72 rem on desktop; mobile remains fluid.

### Explanations

Existing `explain` content is enhanced at runtime without new card types or
lesson rewrites:

- Chinese runs are wrapped in `.zh` spans with larger type.
- Construction separators such as `+` are highlighted as `.op`.
- `.grammar-note` becomes a distinct panel with responsive padding and
  line-height.
- Long explanations remain left-readable on mobile and centred on desktop.

### Controls

- Narration controls use a rounded panel consistent with the rest of the
  interface.
- **↺ Replay narration** remains visually separate from **Play answer** and
  **Replay answer**.
- Audio, cue, and navigation controls keep their existing semantics.

CantoFont and the annotated/natural display modes are retained unchanged.

## 2. Demonstrated on the 28-card pilot

Measured in Chromium through the preview:

```text
Desktop 1440×900
  Chinese target        100.8 px
  Chinese explanation    33.48 px
  Explanation body       24.8 px
  Main content area      701.7 px high
  Navigation             bottom, 65.8 px high

iPhone 13
  Chinese target         48 px
  Chinese explanation    23 px
  Explanation body       18.4 px
  Main content area     499.3 px high
  Navigation            bottom, 60.2 px high
```

Checks:

- no horizontal overflow on desktop or mobile;
- long explanation card 18 stays inside the viewport and scrolls normally when
  needed;
- header reads **Main Unit 2 · Ch 5 · Pilot** and fits mobile without overflow;
- navigation remains accessible below the content;
- cue and answer controls remain readable on mobile;
- CantoFont remains loaded and annotated/natural modes still work.

## 3. Browser verification

Desktop and iPhone 13:

- all 28 pilot cards render;
- narration, cue, reveal, answer audio and navigation still work;
- long explanations remain readable;
- no page errors or failed requests;
- no horizontal overflow.

Validation:

```text
lessons: 50  cards: 1,679  audio: 459  characters: 403
findings: 34  errors: 0
```

## 4. Boundaries

- Educational preview only.
- No production changes.
- No `9456` engineering acceptance staging changes.
- No canonical runtime or frozen S1 changes.
- No lesson content or narration resources changed by this correction.
- No narration generated for the rest of the curriculum.
