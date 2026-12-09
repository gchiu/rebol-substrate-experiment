# Lesson viewport and goals-screen layout correction

Date: 2026-12-10
Task: GL-CANTONESE-MOBILE-LAYOUT-FIX-01
Build: `20261210-layout-fix-01`
Preview: https://160.30.240.168:9466/student/
Status: deployed to the educational preview; content, narration, persistence,
runtime and frozen S1 unchanged.

## Reported defect

On the lesson goals screen, the content occupied only the upper half of the
viewport, leaving a large empty area below. The Start button required
scrolling. The same problem appeared on desktop as well as Android.

## Root cause

`showGoalsScreen()` hides the lesson stage by adding the class `hidden` to
`#glon-root`:

```js
const root = document.getElementById("glon-root");
if (root) root.classList.add("hidden");
```

`web/style.css` defined `[hidden]` (the HTML attribute) and a few
component-specific `.goals-screen.hidden`, `.slide-drawer.hidden` and
`.drawer-backdrop.hidden` rules, but it had **no generic `.hidden` class rule**.
`#glon-root` therefore remained `display:flex` with `flex:1`.

The lesson body is a flex column. With both the goals screen and the empty
stage set to `flex:1`, the two children split the remaining height roughly
50/50:

| 390×844 measurement | Old build |
|---|---|
| Goals screen | 396 px (top 68, bottom 464) |
| Empty stage (`#glon-root`) | 380 px (top 464, bottom 844) |
| Goals card | 512 px (overflows the 396 px goals screen) |
| Start button | top 530, bottom 575 — below the visible goals area |

That empty 380 px stage is the "large unused area below". The goals card
overflowed its half-height container, so Start was below the fold and required
scrolling.

A second, independent issue was the use of `100vh`: on mobile browsers with a
dynamic address bar, `100vh` can be taller than the actually visible viewport.
The old teaching-card rule also used `min-height: calc(100vh - 6.1rem)`, which
made the page depend on a brittle chrome-height calculation.

## Correction

### 1. Shared hidden state

Added a generic rule next to `[hidden]`:

```css
.hidden { display: none !important; }
```

The goals screen now gets the full remaining height, and the stage is actually
removed from layout while goals are shown.

### 2. Goals screen: full height, one scroller, fixed action

`host.js` now wraps the hero and goal lists in `.goals-body`; the actions stay
outside that scroller:

```html
<div class="goals-card">
  <div class="goals-body">…hero and goal lists…</div>
  <div class="goals-actions"><button id="goals-start">Start</button></div>
</div>
```

CSS:

```css
.goals-screen { flex:1 1 auto; min-height:0; overflow:hidden;
  display:flex; justify-content:center; align-items:stretch; }
.goals-card { height:100%; max-height:100%; min-height:0;
  display:flex; flex-direction:column; overflow:hidden; }
.goals-body { flex:1 1 auto; min-height:0; overflow:auto;
  overscroll-behavior:contain; justify-content:safe center; }
.goals-actions { flex:0 0 auto; position:sticky; bottom:0; background:#fff; }
```

Only `.goals-body` scrolls. Start is always in the card's bottom action row.
`justify-content:safe center` centres short goal lists without clipping the top
when the list is taller than the viewport.

### 3. Teaching slides: content scrolls, navigation stays visible

```css
.lesson-page { height:100vh; height:100dvh; overflow:hidden; }
.lesson-page .stage { flex:1 1 auto; min-height:0; overflow:hidden; }
.lesson-page .card { height:100%; min-height:0; display:flex;
  flex-direction:column; overflow:hidden; }
.lesson-page .card .card-main { flex:1 1 auto; min-height:0; overflow:auto;
  justify-content:safe center; }
.lesson-page .card .nav { flex:0 0 auto; margin-top:0; background:var(--surface); }
```

The old `min-height: calc(100vh - 6.1rem)` and the mobile
`min-height: calc(100vh - 5.7rem)` overrides were removed. Back and Continue
now live outside the scrolling content and remain visible. The completion
screen's only action (`Start again`) is sticky at the bottom of its content
area.

### 4. Dynamic viewport height

`body` and `.lesson-page` use `height:100vh` followed by `height:100dvh`.
Browsers without `dvh` keep the `vh` fallback; browsers with a dynamic address
bar use the actually visible height.

### 5. Version bump

All static asset references were bumped from `20261208-fsi25-reference-01` to
`20261210-layout-fix-01` in `version.js`, `sw.js`, `index.html`,
`preview.html`, `student/index.html` and the CantoFont URL.

## Measured result

### Goals screen (fixed)

| Viewport | Goals height | Goals-body scroll | Start button |
|---|---:|---|---|
| 390×844 Android portrait | 776 px | 676 / 676 | 778–823, visible |
| 844×390 Android landscape | 322 px | 195 / 250 | 309–354, visible |
| 390×500 short viewport | 432 px | 332 / 428 | 434–479, visible |
| 1440×900 desktop | 832 px | 705 / 705 | 819–864, visible |
| 1024×600 desktop short | 532 px | 405 / 405 | 519–564, visible |

`#glon-root` is `display:none` and height 0 in every goals case. Pages do not
scroll: `documentElement.scrollHeight === clientHeight`.

### Teaching slides (fixed)

| Viewport | Card height | Content scroll | Nav |
|---|---:|---|---|
| 390×844 | 776 px | 679 / 679 | 773–833, visible |
| 844×390 | 322 px | 207 / 250 | 308–374, visible |
| 390×500 | 432 px | 335 / 338 | 429–489, visible |
| 1440×900 | 832 px | 702 / 702 | 818–884, visible |

Content scrolls only when it exceeds the available area; navigation does not.

### Card types

All seven ordered-card types were exercised across portrait, landscape, short
and desktop viewports:

| Type | Cards checked | Nav off-screen |
|---|---:|---:|
| introduce / explain (base card) | 10 | 0 |
| listen | 4 | 0 |
| recall | 18 | 0 |
| build | 6 | 0 |
| character | 2 | 0 |
| review | 4 viewport runs | 0 |
| completion | 4 viewport runs | action visible |

The completion screen has no `.nav`; its `Start again` action is sticky and
remained visible at 390×500 and 844×390. The review card was loaded from a
temporary bundle and tested at 390×500, 844×390, 390×844 and 1440×900.

Device-descriptor runs also passed:

| Device | Start visible | Nav visible |
|---|---|---|
| iPhone 13 (390×664) | yes | yes |
| Pixel 5 (393×727) | yes | yes |
| iPad Mini (768×1024) | yes | yes |

## Validation

- `validate-content.py`: 50 lessons, 1,681 cards, 447 audio, 403 characters,
  **0 errors**, 34 informational findings (the existing character
  decomposition / absent source-geometry notes).
- Deployed build verified by `deploy-educational-preview.sh`:
  `20261210-layout-fix-01`, 50 lessons, served hashes match.
- Live preview checked with `canto:test` at 390×844, 844×390, 1440×900 and
  390×500. No page errors.
- Trusted hostname verification was skipped because `PREVIEW_TRUST_AUTH` was
  not supplied; its 401 authentication behaviour is unchanged.

## Files changed

- `web/style.css` — hidden state, goals layout, stage/card viewport, dynamic
  height, completion action, versioned font URL.
- `web/host.js` — wraps goals content in `.goals-body` (markup only).
- `web/version.js`, `web/sw.js`, `web/index.html`, `web/preview.html`,
  `web/student/index.html` — build/version references.
- Patch record:
  `integrations/glon-languages-card-lessons/patches/gl-lesson-viewport-01.patch`.

No lesson bundle, narration sidecar, audio, lexicon, progress record, Glon
runtime or frozen S1 file was changed.

## Remaining checks

- Physical Android and iPhone smoke test is still recommended. The automated
  runs used headless Chromium with Playwright device descriptors and viewport
  emulation; WebKit/Safari was not available in this environment.
- If a browser has an old service-worker cache, one hard reload may be needed
  after the build bump.
- The trusted hostname still requires credentials for an end-to-end
  verification; authentication was deliberately left unchanged.
