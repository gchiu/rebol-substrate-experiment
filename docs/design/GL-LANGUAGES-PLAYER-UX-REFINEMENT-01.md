# Player UX refinement — structured prompts and responsive word details

Date: 2026-12-10
Task: GL-LANGUAGES-PLAYER-UX-REFINEMENT-01
Status: implemented, validated on the curriculum preview, deployed as
`20261210-player-ux-01`
Scope: curriculum preview player only. The accepted student pilot on port 9456,
account persistence, the SRS scheduler and the runtime were not changed.

## 1. Why

Desktop use exposed two presentation defects:

1. Recall and build prompts rendered the whole string — instruction, English
   cue and encouragement — as one large bold paragraph. For example
   `Say: Although I am sleepy, I cannot get to sleep. Take your time.` gave the
   instruction the same visual weight as the sentence the learner must produce.
2. The dictionary/word popup was a fixed 288 px panel placed below the answer.
   On 1024×768 and 768×1024 it overlapped the navigation bar by 60–66 px, had no
   close button, and could only be dismissed by moving the pointer or pressing
   Escape. On narrow viewports it was pushed to the top of the screen rather
   than becoming a usable sheet.

## 2. Structured prompt roles

### 2.1 Data, not runtime string matching

The player no longer interprets English prompt text. Each lesson has a
build-time sidecar:

```json
{
  "schema": "glon-prompt-roles",
  "version": 1,
  "lessonId": "fsi-original-25-day-01",
  "cards": [
    {
      "slide": 5,
      "roles": {
        "instruction": "Say in Cantonese",
        "sentence": "Although I am sleepy, I cannot get to sleep.",
        "encouragement": "Take your time."
      }
    }
  ]
}
```

`web/prompt-roles/<lessonId>.json` is fetched by `loadPromptRoles()` and the
roles are attached to the matching slide in lesson metadata. `applyPromptRoles()`
then renders:

```html
<div class="prompt-instruction">Say in Cantonese</div>
<div class="prompt-sentence">Although I am sleepy, I cannot get to sleep.</div>
<div class="prompt-encouragement">Take your time.</div>
```

The legacy heading (`Recall from the English cue.` / `Build the sentence.`) is
hidden when structured roles are present. A future instructional language only
needs an equivalent sidecar; no player code changes are required.

`generate-prompt-roles.py` is the reference generator. It recognises explicit
cue markers (`Say:`, `Answer:`, `Ask:`, `Reply:`, `Expand:`, `Alter:`,
`Change to …:`), role-play lines, comprehension questions followed by
`Answer in Cantonese.`, `Combine the statements …`, `Change the sentence …`,
plain imperatives, and trailing `Take your time.` variants. Everything else is
treated as an English sentence to say. The heuristics run at build time only.

Coverage of the current 70 lessons / 1,002 production cards:

| Shape | Cards |
|---|---:|
| Instruction + sentence (+ optional encouragement) | 816 |
| Instruction only | 186 |
| Sentence only | 0 |

Instruction-only cards (for example `Answer the question you hear in
Cantonese.` or `Say the number 5.`) use a slightly larger standalone treatment
so the task remains readable, but still keep the muted semibold instruction
role.

### 2.2 Typography

Measured at 1440×900 on the preview:

| Role | Size | Weight | Colour (light) | Contrast |
|---|---:|---:|---|---:|
| Instruction | 18.4 px | 600 | `#5c6878` | 5.33:1 |
| Sentence | 41.6 px | 700 | `#1b2433` | 14.67:1 |
| Encouragement | 17.3 px | 500 | `#5c6878` | 5.33:1 |

Dark theme uses `#9aa8bb` for muted roles (7.64:1) and `#e9eef6` for the
sentence (15.85:1). The sentence keeps the existing large type; instruction and
encouragement are on their own lines with softer weight and colour. The lesson
card maximum width changed from 72 rem to 64 rem to leave usable lateral space
for the word panel on wide desktops.

## 3. Responsive word details

`placeWordPop()` now selects a mode on every open, resize and scroll:

- **Lateral (wide desktop):** when the viewport is at least 1100 px wide and at
  least 180 px of gutter exists beside the expression block, the panel is placed
  in the wider gutter, top-aligned with the answer, never past the navigation
  bar.
- **Anchored (narrow desktop / tablet):** a max 352 px panel is placed above or
  below the expression, whichever has room. Its height is capped by the space
  between the viewport edge and the navigation bar. If neither side has
  comfortable room it uses the remaining viewport and scrolls internally.
- **Bottom sheet (mobile / short viewport):** at ≤700 px width, on coarse
  pointers, or on short viewports (<560 px high and <1000 px wide), the panel
  becomes a full-width sheet above the navigation bar. It is dismissible and
  scrolls internally.
- **Character explorer:** a 448 px study panel centred in the available height.
  The character surface needs more width than a desktop gutter provides, so it
  is deliberately not lateral; it still stops above the navigation bar.

Every mode:

- stays inside the visible viewport;
- keeps its bottom edge above `#glon-root .card .nav`;
- scrolls internally when content exceeds the available height;
- has a visible `×` close button with an accessible label;
- closes on Escape and on a click outside;
- preserves word audio, Jyutping, gloss, character list, stroke animation and
  dictionary links.

The close button is re-created after character mode replaces the panel HTML.

## 4. Validation

All checks were run against the preview build. “Browser zoom” was exercised at
the equivalent CSS viewport: 125% → 1152×720, 150% → 960×600, 200% → 720×450.

### 4.1 Prompt roles

| Check | Result |
|---|---|
| Example `Say: … Take your time.` | instruction / sentence / encouragement rendered on separate lines |
| Instruction-only card | standalone instruction treatment; no empty sentence line |
| Build card | `Build the sentence in Cantonese` + English sentence + encouragement |
| Explain / listen / introduce cards | unchanged |
| All 70 lessons | 1,002 cards have roles; sidecars returned 200 |

### 4.2 Popup containment

Measured with the app's own geometry (viewport, panel, navigation top). The
navigation bar is the bottom card bar; `navOverlap` is the vertical intersection
with it.

| Viewport | Mode | Panel | Position | Nav top | Overlap | Close | Scroll |
|---|---|---|---:|---:|---:|---|---|
| 1440×900 | lateral | 217×417 | 1205,375 | 818 | 0 | yes | yes |
| 1280×800 | anchored | 352×161 | 464,8 | 718 | 0 | yes | yes |
| 1024×768 | anchored | 352×202 | 336,8 | 686 | 0 | yes | yes |
| 820×1180 | anchored | 352×287 | 234,785 | 1098 | 0 | yes | yes |
| 768×1024 | anchored | 352×203 | 208,723 | 953 | 0 | yes | yes |
| 390×844 | bottom sheet | 390×523 | 0,241 | 773 | 0 | yes | yes |
| 1152×720 (125%) | anchored | 352×157 | 400,8 | 638 | 0 | yes | yes |
| 960×600 (150%) | anchored | 352×149 | 304,8 | 518 | 0 | yes | yes |
| 720×450 (200%) | bottom sheet | 720×279 | 0,92 | 379 | 0 | yes | yes |

Character explorer:

| Viewport | Panel | Position | Nav overlap | Internal scroll |
|---|---|---:|---:|---|
| 1440×900 | 448×448 | 496,8 | 0 | no |
| 1024×768 | 448×448 | 288,8 | 0 | no |
| 390×844 | 390×523 | 0,241 | 0 | yes |

Escape and the close button both removed the panel at 1440×900, 1024×768 and
390×844. No page errors were recorded.

### 4.3 Before and after

Pre-change measurements (build `20261210-audio-prefs-01`): fixed 288 px panel,
no close button, no bottom sheet. At 1024×768 it overlapped the navigation bar
by 66 px; at 768×1024 by 60 px. With a CJK font present the taller answer pushed
the old panel to the top of the viewport instead, still without a close control.
After the change, every measured mode had zero navigation overlap and a close
button.

Screenshots are in `docs/design/player-ux-01/screenshots/`. The test container
has no system CJK font, so the screenshot harness injects Noto Sans HK for the
Cantonese glyphs; this changes glyph shapes only, not the measured layout or the
player CSS. `after-example-1440x900.png` is the exact requested instruction /
sentence / encouragement example.

## 5. Deployment

- Release: `/var/tmp/glon-fsi-preview-releases/20261210-player-ux-01`
- Current symlink: `/var/tmp/glon-fsi-preview-current` →
  `20261210-player-ux-01`
- Build: `20261210-player-ux-01`
- Endpoint: `https://160.30.240.168:9466/student/` (preview basic auth
  `canto:test`, self-signed certificate)
- Service: `glon-fsi-preview.service` active; Caddy serves the symlink without a
  restart
- Hashes:
  - `host.js` `5302caa9b1954465a1a3228a06e058c98b3335f430c3f486395a544281e3d1de`
  - `style.css` `bd3a76787ca9c7e0ee118853153f6f140a9c17c9d285e8f8fe98f1b7c1110e93`
  - `student/app.js` `1556d47f56af8be3372765535170757b5b15755cb1327344cbb3934ad00ed4f8`
  - `version.js` `ac12c2fe24bbbdb919cafd0e19dbfc490f6b0f9b03236210f707cb156412fc5e`

Verified after the switch: `version.js` reports `20261210-player-ux-01`;
`prompt-roles/fsi-original-29-day-01.json` returns 200; the example lesson
renders the three roles; the 1440×900 word panel uses the lateral mode with
audio, Jyutping and a close button.

The accepted pilot remains `20261210-srs9-pilot-04` on port 9456 with
`glon-accounts-staging.service` and `glon-accounts-caddy.service` active and
`NRestarts=0`.

## 6. Deliberately unchanged

- `app9457.glon`, account schema, sessions, password handling and teacher routes.
- SRS scheduler and persistence.
- The runtime binary and the accepted student pilot release.
- Lesson content, narration audio and the dictionary/lexicon data.
- Course selection and multilingual features.

## 7. Limits

- Role assignment is a build-time heuristic over English prompts. Unusual card
  wording may receive a generic `Say in Cantonese` instruction. The data model
  allows hand correction without touching the player.
- Lateral mode needs roughly 1350 px of viewport width with the current 64 rem
  card; 1280 px uses the anchored panel.
- The preview endpoint remains an internal, self-signed staging service. Public
  443 for the pilot is a separate, still-blocked deployment item.
- Browser zoom was validated by viewport equivalence, not by changing the
  browser's zoom setting in a headed session.

## 8. Evidence

- `player-ux-01.patch` — exact diff of `host.js`, `style.css`, `student/app.js`
  against `20261210-audio-prefs-01`
- `generate-prompt-roles.py` — reference sidecar generator
- `prompt-roles-example.json` — the lesson used in the prompt screenshots
- `screenshots/before-*` and `screenshots/after-*` — viewport evidence
