# FSI-01 ordered-card presentation — third correction pass

Date: 2026-12-07
Scope: staging student interface only. No lesson content, review authoring,
interpreter, SRS, account, server or production change.

Build: `20261207-presentation3`.

---

## 1. Desktop settings panel at 1280px

### Cause

The panel was fixed at `width: 20rem` (320 px) with 16 px padding, leaving
318 px of client width. Its grid rows sized to their max-content width, driven
by the long display-mode `<select>` labels:

```text
panel          x 944 … 1264   (320 px)
client width   318 px
scroll width   361 px
first row      x 961 … 1290   (329 px)
```

The rows therefore overflowed the panel horizontally. The right-hand
checkboxes and select arrows sat beyond the panel's visible right edge (and
past the 1280 px viewport at x=1290), so they were not clickable without
horizontal scrolling, which was not exposed as an obvious control.

A second, independent dismissal bug surfaced during the interaction check:
turning on **Auto-play audio** calls `postRender()`, which programmatically
clicks the audio button. That synthetic click reached the document listener
and closed the settings panel, hiding the remaining right-hand controls.

### Correction

- Panel width is `24rem`, capped at `calc(100vw - 2rem)`.
- Grid children and labels get `min-width: 0`; selects get
  `min-width: 0; max-width: 100%`.
- The outside-click dismissal ignores programmatic clicks
  (`e.isTrusted === false`), so Auto-play no longer closes the panel.

### Verification at 1280×800

```text
panel          x 880 … 1264   (384 px)
client width   382 px
scroll width   382 px
rows           x 897 … 1247   (inside panel and viewport)
```

Every checkbox, select and the Done button was clicked successfully:
Jyutping, English, Auto-play, Dark mode, display mode, speed and script all
changed and the panel stayed open. At 1280×400 the panel scrolls, the last
control and sticky Done remain reachable, and Done closes it.

## 2. Mobile character exploration scrolling

### Cause

The word-popup placement is re-run on document scroll so a fixed popup follows
its anchor. The listener used capture and did not distinguish the panel's own
scroll container. A finger swipe inside the character panel fired `scroll`
with the panel as target, `placeWordPop()` recomputed the panel's `max-height`
and position, and the browser clamped the panel's `scrollTop` back to 0. The
panel was not reconstructed, but its scroll position was lost on every swipe.

### Correction

The scroll listener now returns early when the event target is the popup or a
descendant:

```js
if (e.target === wordPop || (e.target && wordPop.contains(e.target))) return;
```

Resize still re-fits the panel; page scroll still repositions a word popup.

### Verification with an emulated finger swipe

Viewport 390×844, touch enabled, card 5 character panel:

```text
panel rect        11.48, 393.23 → 378.08, 836     (inside viewport)
scroll height     622 px
client height     441 px
before swipe      scrollTop 0
after swipe       scrollTop 181 (maximum), rect unchanged
marker            "keep" still present (no reconstruction)
after 600 ms      scrollTop 181 (not reset)
attribution       visible at the bottom
back swipe        scrollTop 0; animation controls reachable again
```

No page errors and no renderer crashes.

## Verification and preservation

- Full fix-2 regression harness: 39/39 PASS.
- Settings interaction harness: `/var/tmp/acct-r4-jsdom/fix3-settings-check.js`.
- Mobile swipe harness: `/var/tmp/acct-r4-jsdom/fix3-mobile-scroll-check.js`.
- External HTTPS:
  `https://127.0.0.1:9446/student/` and
  `https://160.30.240.168:9446/student/` both return 200; `/version.js` from
  both reports `20261207-presentation3`.

Preserved as:

```text
patches/fix3-host.js.patch
patches/fix3-style.css.patch
patches/fix3-build.patch
```

Applied after the fix-2 patches, they reproduce the staging files exactly.
The empty Review card is a lesson-authoring issue and was not touched.
