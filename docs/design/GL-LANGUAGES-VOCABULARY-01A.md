# GL-LANGUAGES-VOCABULARY-01A — teacher evaluation package

> **Deployment URL update (2026-12-14):** browser-facing development/evaluation URLs follow standing policy §1.1 of `docs/GLON-LANGUAGES-RELEASE-POLICY.md` — only trusted HTTPS on `https://preview.canto.tungjung.nz/experimental/vocabulary-01/...`; raw IPs and non-standard ports are internal loopback backends, not teacher/student URLs. `learn.tungjung.nz` is production-only.

> Build `20261214-vocab-01c` includes the 01B slide 39 correction/audit and
> the 01C constructed-answer Jyutping/validation fixes; see
> `GL-LANGUAGES-VOCABULARY-01B.md` and `GL-LANGUAGES-VOCABULARY-01C.md`.
> URLs below remain unchanged.

Date: 2026-12-14
Branch: `vocabulary-01`
Build / course release id: `20261214-vocab-01a`
Status: **prepared for human educational evaluation; no other lessons converted.**
Runtime, SQLite classroom, live pilot-10 classroom and shared preview unchanged.

## 1. Evaluation access

Separate authenticated HTTPS preview:

```text
Evaluation landing page:
  https://preview.canto.tungjung.nz/experimental/vocabulary-01/evaluation/

Direct revised lesson (normal track, 61 cards):
  https://preview.canto.tungjung.nz/experimental/vocabulary-01/student/?lesson=fsi-original-25-day-01&track=normal

Direct revised lesson (fast track, 53 cards):
  https://preview.canto.tungjung.nz/experimental/vocabulary-01/student/?lesson=fsi-original-25-day-01&track=fast
```

Authentication uses the existing preview basic-auth account (`canto`, same
credential already used for the preview; requests without credentials return
HTTP 401). Per standing policy §1.1 the browser-facing origin is the
operator-owned trusted HTTPS root on `preview.canto.tungjung.nz`, which routes
`/experimental/vocabulary-01/` to the loopback preview backend; raw IPs/high
ports are internal only.

The landing page provides the two direct lesson buttons, the missing-audio
word table, the selected word list, the lesson sequence and the review focus.

### Isolation

Only `/var/tmp/glon-fsi-vocab-01-preview` and its Caddy process were changed:

| Service | Port | PID before/after | Status |
|---|---|---|---|
| Shared intermediate preview (`20261210-player-ux-02`) | 9466 | 1214254 | unchanged |
| Pilot-10 Caddy | 9470 | 2960927 | unchanged |
| Pilot-10 backend (`glon-o2`, SQLite accounts) | 9476 | 2960926 | unchanged |
| Vocabulary evaluation internal backend | 9481 (loopback only) | replaced | separate copy, internal backend for the trusted preview path; not a teacher/student URL |

`/var/tmp/glon-fsi-preview-current` still points to
`/var/tmp/glon-fsi-preview-releases/20261210-player-ux-02`. Pilot-10 database
and classroom files were not written. No other lessons were converted.

## 2. Evaluation UX changes in the isolated preview copy

Changes are captured cumulatively from the base preview release in
`integrations/glon-languages-card-lessons/vocabulary/player-vocab-01a.patch`
(apply from the preview release root with `patch -p2`):

- **Landing page** `evaluation/index.html` lists the eight words missing
  isolated audio and provides direct normal/fast lesson links.
- **Direct lesson links** in `student/app.js` parse `?lesson=<id>&track=normal`
  or `?track=fast`, set the chosen track, open the lesson goals screen, and
  preserve normal pathway behaviour when no parameters are present.
- **Straightforward track switching**:
  - a persistent in-lesson **Track** switch appears at the upper right of the
    lesson stage with `Normal · all words` and `Fast · skip familiar` buttons;
  - choosing a track saves the choice, updates the pathway selector and reopens
    the same lesson with that track's bundle/content id;
  - normal/fast still share curriculum id `fsi-original-25-day-01`, word
    lexIds, SRS keys, sentence cards and progress key.
- **Version bump** to `20261214-vocab-01a` across preview versioned assets so
  service-worker/browser caches do not show stale 01 assets.
- Caddy configuration for the separate preview is archived at
  `integrations/glon-languages-card-lessons/vocabulary/evaluation/Caddyfile`.

Evaluation screenshots are in `docs/design/vocabulary-01a/`:
`evaluation-landing.png`, `lesson-normal-track-switch.png`,
`lesson-fast-track-switch.png`.

## 3. Eight words missing isolated audio

All eight occur in the lesson material but have no isolated word recording in
the preview audio manifest. They remain in the gloss-only explanation bank and
are not taught as audio-backed word cards.

| Traditional Chinese | Jyutping | English meaning |
|---|---|---|
| 勤力 | kan4 lik6 | hard-working |
| 讀書 | duk6 syu1 | to study; to read |
| 畢唔到業 | bat6 m4 dou2 jip6 | cannot graduate |
| 結咗婚 | git3 zo2 fan1 | got married |
| 好多 | hou2 do1 | many; a lot |
| 怕 | paa3 | afraid |
| 每晚 | mui5 maan5 | every evening |
| 三年 | saam1 nin4 | three years |

FSI 25 Session 1 uses the source form 畢唔到業; older source spelling
唔畢得業 is the same item.

## 4. Sectional / incremental lesson loading investigation

Question: could the full 78-card lesson (the original 15-word,
three-cards-per-word design) be delivered in sections instead of increasing
WASM memory capacity, without runtime changes?

### 4.1 Root cause of the 78-card failure

The failure is **not** WASM memory capacity. It is the Glon parser's
per-block limit in `r0_s1_runtime.c`:

```c
/* A block (and a top-level program) holds at most 511 cells. */
#define PB_ROOM(k) if (n + (k) > 511) { parse_fail_set(R0S1_PARSE_TOO_LARGE); ... }
```

The lesson's `cards: reduce [ ... ]` is one flat block. Each quoted string
adds 2 cells, a word adds 1 cell and a nested `[ ... ]` adds 1 cell. The
original 78-card bundle's card block is **572 cells**, over the 511-cell cap,
so `glon_load` rejects the whole source with `rc=-2` (`too_large`) before any
course card runs. Raising WASM memory capacity would **not** lift this
source-parser block cap; only a runtime parser change would.

Measured against the actual preview `glon.wasm` with its libraries loaded:

| Bundle | Cards | Calculated card-block cells | `glon_load` |
|---|---:|---:|---|
| Full 78-card original design | 78 | 572 | `-2` |
| Prefix of 68 cards | 68 | 506 | `0` (loads, routes 1/68) |
| Prefix of 69 cards | 69 | 515 | `-2` (first failure) |
| Section 1 — new words + phrase builds | 50 | 400 | `0` (routes 1/50) |
| Section 2 — original sentence cards + Drill 12 build | 28 | 172 | `0` (routes 1/28) |

The threshold matches the parser cap: 68 cards / 506 cells loads, 69 cards /
515 cells fails.

### 4.2 Sectional delivery without runtime changes: YES

Natural split used for the experiment:

- **Section 1 — New words (50 cards):** opening explanation, vocabulary
  overview, 15 words × (`introduce` + `listen` + `recall`) = 45 cards,
  gloss-only bank, and two phrase builds.
- **Section 2 — Sentences (28 cards):** original cards 2–28 plus the added
  Drill 12 full-sentence build.

Verified with no runtime/WASM/C changes:

1. **Fresh host per section (simplest):** the existing unmodified preview
   host/player loaded and completed section 1 (50 cards) and then, in a fresh
   page/runtime, section 2 (28 cards) — 78 cards total, no console or runtime
   errors. (`tools/test_sectional_browser.js` → `SECTIONAL_BROWSER_OK`.)
2. **Incremental `glon_load` in the same WASM instance:** `glon_load(section1)`
   returns 0 and completes 50 cards; calling `glon_load(section2)` in the same
   instance returns 0 and routes the second section; because card-engine
   globals such as `completed` persist, the existing `restart` event is needed
   to reset to Card 1/28, after which the second section completes normally.
   (`tools/test_sectional_loading.js` → `SECTIONAL_LOADING_OK`.)

### 4.3 What sectional delivery would still require (player JS only)

The current preview `host.js` boots one bundle per iframe document. Delivering
the 78-card lesson as one seamless lesson would require player-side JS
orchestration, **not** runtime or SQLite changes:

- section list/content ids in curriculum or lesson metadata;
- loading the next section bundle either by navigating the iframe to a fresh
  section document (recommended: full runtime reset) or by a host-side
  `glon_load` + `restart` call;
- per-section narration/prompt-role/lexicon sidecars or section-keyed content;
- accumulating completion tokens/review words across sections and marking the
  parent lesson complete only after the last section;
- a section transition/continue affordance and section-aware progress display.

The 61-card normal / 53-card fast prototype used for teacher evaluation fits
in the current player as single bundles and does not need this orchestration.
Raising WASM memory is neither necessary nor sufficient for the full 78-card
single-bundle design; sectional delivery is feasible without runtime changes.

Reproduce the investigation:

```sh
python3 integrations/glon-languages-card-lessons/tools/build_sectional_experiment.py \
  --out /tmp/vocab-01a-sections
LD_LIBRARY_PATH=/var/tmp/acct-r4-browser-libs/root/usr/lib/x86_64-linux-gnu \
  node integrations/glon-languages-card-lessons/tools/test_sectional_loading.js
LD_LIBRARY_PATH=/var/tmp/acct-r4-browser-libs/root/usr/lib/x86_64-linux-gnu \
NODE_PATH=/var/tmp/pw/node_modules \
  node integrations/glon-languages-card-lessons/tools/test_sectional_browser.js
```

## 5. Verification runs

All tests ran on 2026-12-14 against the isolated HTTPS preview.

- `tools/test_evaluation_access.js`: `EVAL_UI_OK`
  - landing page has 8 audio-gap rows with Traditional/Jyutping/English;
  - normal direct link opens FSI 25 Session 1 with `lessonId=fsi-original-25-day-01`, Card 1/61;
  - in-lesson track switch to Fast reloads `lessonId=fsi-original-25-day-01-fast`, Card 1/53, and updates the selector;
  - switching back restores normal, Card 1/61;
  - direct fast link opens fast track Card 1/53;
  - no runtime console errors/warnings.
- `tools/test_vocabulary_preview.js`: `VOCAB_ACCEPT_OK` (re-run on 01a)
  - word audio, word-level alignment/popover Practice, 14-word SRS enrollment,
    reading/listening/recall review cards, fast-track skipping, shared
    progress key, preserved unrelated progress and profile isolation all still
    pass.
- `tools/test_sectional_loading.js`: `SECTIONAL_LOADING_OK`
- `tools/test_sectional_browser.js`: `SECTIONAL_BROWSER_OK`
- HTTP checks: unauthenticated `https://preview.canto.tungjung.nz/experimental/vocabulary-01/evaluation/` → 401;
  authenticated → 200.

## 6. Human evaluation

No further curriculum conversion should happen until Graham and the Cantonese
teacher have evaluated this lesson and recorded decisions on the 14-word
selection, 4 familiar skips, two-card `New word` → `Recall` cadence, phrase
build placement, and the eight missing-audio words.
