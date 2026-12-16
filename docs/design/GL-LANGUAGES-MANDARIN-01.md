# GL-LANGUAGES-MANDARIN-01 — 普通话使用者学粤语 (first-lesson prototype)

> **Update 2026-12-16 — GL-LANGUAGES-MANDARIN-02:** the same preview tree now
> contains lessons 1–4 (build `20261216-mandarin-02`, 160 cards, 46 targets,
> 173 Mandarin narration clips, 80 shared Cantonese resources). See
> `docs/design/GL-LANGUAGES-MANDARIN-02.md` for the current four-lesson state.
> The 01/01A details below remain as historical milestone records where not
> superseded.


> **Update 2026-12-16 — GL-LANGUAGES-MANDARIN-01A:** spoken Mandarin
> instructional narration is now included in the same preview tree (build
> `20261216-mandarin-01a`), and the operator root route is active. See
> `docs/design/GL-LANGUAGES-MANDARIN-01A.md` for narration architecture,
> voices, offline/speed/replay verification, storage/cost and updated browser
> evidence. The base-lesson details below remain as the 01 record except
> where superseded by the 01A note.

Date: 2026-12-15
Branch: `mandarin-01`
Build: `20261215-mandarin-01` (updated by 01A to `20261216-mandarin-01a`)
Status: **experimental evaluation lesson; public route active; spoken Mandarin
narration added in 01A.** Runtime, frozen S1, shared preview, vocabulary
preview, production classroom and live databases were not changed.

## 1. Preview URL and current activation status

Browser-facing URL (trusted HTTPS 443, existing preview credentials,
redirects to `/student/`):

```text
https://preview.canto.tungjung.nz/experimental/mandarin-01/
```

The operator root route is active (verified 2026-12-16: authenticated
`https://preview.canto.tungjung.nz/experimental/mandarin-01/` follows to
`/student/` with HTTP 200 over the publicly trusted certificate). The isolated
loopback backend remains on internal `https://127.0.0.1:9483` (configuration
`/var/tmp/glon-fsi-mandarin-01-preview/Caddyfile`); loopback ports are internal
test backends only and are not user-facing URLs.

Committed route artefacts remain in the repository for audit/rollback:

- additive route snippet:
  `integrations/glon-languages-card-lessons/mandarin/evaluation/preview.canto.tungjung.nz.caddy`
- candidate-Caddyfile helper:
  `integrations/glon-languages-card-lessons/tools/prepare-mandarin-caddy-route.py`
- activation/rollback runbook:
  `docs/design/GL-LANGUAGES-MANDARIN-01-ACTIVATION.md`

## 2. What was reused and what was added

The existing ordered-card lesson format, Glon player, reading/audio renderer,
fonts, character data, WASM runtime, scheduler and review model are reused
without runtime or C/S1 changes.

Baseline preview root:
`/var/tmp/glon-fsi-vocab-01-preview` (build `20261214-preview-path-01`).

The Mandarin preview root is `/var/tmp/glon-fsi-mandarin-01-preview`. It
contains only:

| Path | Contents |
|---|---|
| `bundles/mandarin-01-day-01.glon` | 40-card data-only lesson |
| `bundles/cards/card-engine.glon`, `progressive-engine.glon` | Chinese UI label copies; `emit-min.glon` shared symlink |
| `lexicon.json` | small derived 42-entry lexicon with Mandarin glosses, per-character readings and slide token alignments (65.9 KB) |
| `audio/manifest.json` + 42 file symlinks + 50 Mandarin narration MP3s | 01A manifest (92 entries: 42 shared target/word resources + 50 generated `zh-CN` narration clips); target clips are read-only shared references |
| `student/index.html`, `app.js`, `curriculum.json` | Simplified-Chinese learner shell and one-lesson curriculum |
| `preview.html`, `host.js` | Simplified-Chinese lesson player chrome; shared player behaviour preserved |
| `version.js`, `sw.js` | path-scoped storage prefix and service-worker cache for `/experimental/mandarin-01/` |
| `narration/`, `prompt-roles/` | 01A ordered Mandarin+Cantonese narration sidecar (`db74ac31`) and goal/prompt sidecars matched to the lesson hash |
| symlinks | `audio` files, `fonts`, `characters`, `libs`, `glon.wasm`, `glon-constrained.wasm`, `style.css`, `student/style.css`, `learner.js`, `scheduler.js`, `scheduler.glon`, `script-map.json`, `language-profiles.json`, `register-sw.js` |

No English course source, shared preview copy, vocabulary preview copy,
runtime file or production database was modified.

### Minimal UI localisation

The player has no multi-language UI setting, so `tools/build_mandarin_preview.py`
generates isolated copies of `host.js` and `student/app.js` from the baseline
using an explicit list of exact UI-string replacements. The modified
`card-engine.glon` and `progressive-engine.glon` templates are committed under
`integrations/glon-languages-card-lessons/mandarin/ui/`. Interface labels,
buttons, status messages, review prompts, build hints, word popover and
settings are Simplified Chinese. Layout, controls, playback, replay, speed,
dark mode and review behaviour are unchanged from the shared player. The live
English interface is untouched.

The existing lesson dialect uses the `english` card field for the displayed
meaning/explanation; in this edition that field contains Simplified Chinese
explanations and Mandarin equivalents. Target Cantonese remains Traditional
Chinese with Jyutping. The player settings label is renamed `释义与讲解`.

## 3. Lesson content

Source lesson:
`integrations/glon-languages-card-lessons/mandarin/lessons/mandarin-01-day-01.glon`.
Curated metadata/glosses/alignments:
`integrations/glon-languages-card-lessons/mandarin/selection.json`.

40 cards: 4 `explain`, 12 `introduce`, 8 `listen`, 12 `recall`, 3 `build`,
1 `review`.

12 target expressions (all Traditional Cantonese targets with existing shared
audio; instructions/explanations in Simplified Chinese):

| Target | Jyutping | Mandarin meaning | Audio resource |
|---|---|---|---|
| 你好 | nei5 hou2 | 你好 | `你好` (`fsi-01-01-1.wav`) |
| 早晨 | zou2 san4 | 早上好 | `word-cm-80` |
| 唔該 | m4 goi1 | 谢谢（服务/请求）；麻烦你 | `word-m4-goi1` |
| 多謝 | do1 ze6 | 谢谢（礼物/好意） | `word-cm-1` |
| 再見 | zoi3 gin3 | 再见 | `word-zoi3-gin3` |
| 你叫咩名呀？ | nei5 giu3 me1 meng2 aa3 | 你叫什么名字？ | `fsi-02-02-p1` |
| 我叫小明。 | ngo5 giu3 siu2 ming4 | 我叫小明。 | `fsi-02-02-p2` |
| 你係邊度人呀？ | nei5 hai6 bin1 dou6 jan4 aa3 | 你是哪里人？ | `fsi-02-04-p1` |
| 我係香港人。 | ngo5 hai6 hoeng1 gong2 jan4 | 我是香港人。 | `fsi-02-04-p3` |
| 你識唔識講廣東話呀？ | nei5 sik1 m4 sik1 gong2 gwong2 dung1 waa2 aa3 | 你会不会说广东话？ | `你識唔識講廣東話呀？` (`fsi-03-s01.wav`) |
| 我識講少少廣東話。 | ngo5 sik1 gong2 siu2 siu2 gwong2 dung1 waa2 | 我会说一点广东话。 | `我識講少少廣東話。` (`fsi-03-s09.wav`) |
| 我聽唔明。 | ngo5 teng1 m4 ming4 | 我听不懂。 | `我聽唔明。` (`fsi-03-s07.wav`) |

Three substitution variants are practised with existing shared sentence audio:
`佢叫小明。`, `我係紐西蘭人。`, `佢識講少少廣東話。`.

Pedagogy: vocabulary (greetings/thanks/farewell) is introduced with individual
audio before sentence exercises; every target has listening/recognition,
recall, replay/slow control, and three build-card sentence-construction
activities; noun/pronoun substitution is explicit (`我`→`佢`,
`香港人`→`紐西蘭人`, `我`→`佢` in 識講少少廣東話). Simplified-Chinese
explanations emphasise six Cantonese tones vs four Mandarin tones, character
reading differences, colloquial vocabulary, `唔該`/`多謝` usage, `A-唔-A`
questions, sentence-final `呀`, `係/邊度`, `佢` covering he/she/it, and
`聽唔明` word order. There is no Mandarin teaching content.

## 4. Identifiers and collision investigation

- Stable course id: `yue-for-mandarin-01` (distinct from English
  `cantonese-foundations`).
- Lesson id and bundle id: `mandarin-01-day-01` (no collision with `fsi-*`,
  `fsi-original-25-day-01` or existing curriculum lesson ids; searched the
  repository).
- SRS item keys: `yue-for-mandarin-01:lex:<lexId>` (e.g.
  `yue-for-mandarin-01:lex:w:你好`), distinct from
  `cantonese-foundations:lex:w:你好`; test confirmed no cross-course key
  overwrite.
- Browser storage: `version.js` scopes all localStorage keys under
  `glon-scope:experimental_mandarin-01:`, separate from shared `/` and
  `/experimental/vocabulary-01/` (`glon-scope:experimental_vocabulary-01:`).
  Test seeded an unscoped raw key and confirmed it was untouched; scoped
  Mandarin keys contained course progress `yue-for-mandarin-01` and lesson
  `mandarin-01-day-01`.
- Service worker cache scope:
  `https://…/experimental/mandarin-01/` with cache prefix
  `glon-path-experimental_mandarin-01-20261215-mandarin-01`.
- No production account/SQLite/classroom integration was added. The accounts
  app still hardcodes `app/course: "cantonese-foundations"` and was not
  modified. Browser tests used isolated synthetic local profiles only; the
  live `accounts.db`/WAL/SHM timestamps were unchanged (2026-12-07).
- Existing shared-player migration moves non-current-course item keys into
  `legacyReviewItems` when a profile is imported into a different course; the
  test observed the seeded English item was preserved there and not deleted.
  Normal path-scoped storage never mixes the two editions' profiles.

## 5. Validation, readings, audio and missing recordings

Tools:

```sh
python3 integrations/glon-languages-card-lessons/tools/validate_mandarin_lesson.py
python3 integrations/glon-languages-card-lessons/tools/build_mandarin_preview.py \
  --preview-root /var/tmp/glon-fsi-mandarin-01-preview \
  --report integrations/glon-languages-card-lessons/mandarin/validation-report.json
```

`validation-report.json` records: 40 cards, 12 target expressions, 42 lexicon
entries, 35 aligned target-bearing slides, 42 required audio resources and 42
linked audio files, 0 missing; bundle hash `992b4048`; lesson SHA-256
`aaabeb0188e5727cca17d6f6b3e7bca54fbb910dfded53a70fbee577f987d8e9`.

Fail-fast checks cover:

- card count 25–40 and 8–12 introduced target expressions;
- every Han character in every target/lexicon entry is covered by a lexicon
  token; each Jyutping syllable ends in tone 1–6; syllable count equals Han
  character count;
- token surfaces concatenate exactly to every card target;
- every target/chip/lexicon audio id exists in the shared manifest with
  matching text (punctuation-normalised) and its WAV file exists;
- no untranslated English prose in instruction fields; Simplified-Chinese
  marker terms present;
- no new recordings are generated; all 42 clips are symlinked read-only from
  the shared preview.

**Missing recordings:** none among the 42 required lesson/lexicon resources.
No unverified substitute audio was generated. The shared clips retain their
existing prototype provenance (`source: tts`, `approved: false` in the shared
manifest), unchanged.

**Native pedagogical review remains required** for every Simplified-Chinese
explanation, Mandarin–Cantonese comparison, tone description and Jyutping
reading before acceptance, and for the audio recordings' naturalness. This is
an operator/native-speaker gate; no native-speaker sign-off is claimed here.
All 40 cards are the only lesson in this preview; do not expand further before
operator feedback.

## 6. Browser verification evidence

Test: `integrations/glon-languages-card-lessons/tools/test_mandarin_preview.js`.
The pre-activation run used the loopback path fixture (not a browser-facing
URL):

```sh
GLON_MANDARIN_FIXTURE=1 \
GLON_MANDARIN_BASE=https://127.0.0.1:9484/experimental/mandarin-01 \
GLON_MANDARIN_EVIDENCE=docs/design/mandarin-01 \
GLON_MANDARIN_RESULT=docs/design/mandarin-01/browser-test-results.json \
LD_LIBRARY_PATH=/var/tmp/acct-r4-browser-libs/root/usr/lib/x86_64-linux-gnu \
NODE_PATH=/var/tmp/pw/node_modules \
node integrations/glon-languages-card-lessons/tools/test_mandarin_preview.js
```

Result: `MANDARIN_ACCEPT_OK` (see
`docs/design/mandarin-01/browser-test-results.json`):

- Desktop 1280×900: home Simplified Chinese; 40/40 cards walked; 35
  target-bearing cards checked for Traditional target, Jyutping, shared audio
  id and actual audio requests (32 requests); Simplified explanations/tone
  notes; 3 build cards assembled in correct order; word popover shows
  Simplified gloss, Jyutping, character panel, word audio and practice;
  recall/listen reveal labels Chinese; completion screen `完成本课`; lesson
  progress under `yue-for-mandarin-01`/`mandarin-01-day-01`, 24 SRS items,
  71 due review cards, review UI Chinese; seeded unscoped key and existing
  progress preserved; zero console/page errors.
- Mobile 390×844: no horizontal overflow on home or lesson; goals/Start
  visible; card 2 renders 你好 / `nei5 hou2`; word sheet works; dark-mode
  toggle works; zero console errors.
- Service worker registered at
  `.../experimental/mandarin-01/` in the path fixture.
- Screenshots: `docs/design/mandarin-01/*.png` (desktop home, card 2,
  popover, build cards, completion, review; mobile home, card 2, dark
  settings).
- Live checks during the build: public vocabulary preview `200`, shared
  preview auth challenge unchanged, production `/student/` `200`; root,
  shared, vocabulary Caddy and pronunciation API PIDs unchanged
  (`1181096`, `1214254`, `3214692`, `3209616`).

After operator activation, rerun the same test without `GLON_MANDARIN_FIXTURE`
and with `GLON_MANDARIN_BASE=https://preview.canto.tungjung.nz/experimental/mandarin-01`;
the fixture's `ignoreHTTPSErrors` path is not used for the public run, and the
test verifies the trusted certificate path and public service-worker scope.

## 7. Disk usage

Measured 2026-12-15 after the build/tests:

- `df -h /`: 25G used / 40G, 14G available (65%) — unchanged before/after.
- `df -h /tmp`: 209M / 987M (22%).
- `du -sk /var/tmp/glon-fsi-mandarin-01-preview` = **440 KiB** (apparent
  size ~303 KiB; symlinks count only their link entries, shared payloads are
  not duplicated).
- Loopback Caddy log `/var/tmp/glon-fsi-mandarin-01-preview-caddy.log` = 4
  KiB at measurement.
- Shared baseline `/var/tmp/glon-fsi-vocab-01-preview` remains ~313,936 KiB
  (307 MiB); no audio/font/character/WASM copies were made.
- Repository evidence/source is small; screenshots total ~244 KiB.

Incremental preview storage is well under the 50 MB target.

## 8. Lesson-dialect limitations

- The ordered-card dialect has no dedicated explanation/translation field;
  Mandarin explanations live in the existing `english`/display field and the
  card engine's `.english` CSS class, with only its UI label localised.
- There is no multi-language application configuration in the shared player;
  the Mandarin edition is a generated, isolated localisation overlay of player
  scripts rather than a new runtime feature. Deep character-explorer
  metadata/attribution strings, tutorial/classroom views and other shared
  player strings outside the lesson flow remain inherited English (the
  tutorial/classroom links are not included in this one-lesson shell).
- 01A supersedes the original text-only explanation limitation: spoken
  Mandarin narration is now generated for instructions, explanations, prompts
  and feedback using `zh-CN-XiaoxiaoNeural` (see `GL-LANGUAGES-MANDARIN-01A.md`),
  while all Cantonese target audio remains the existing shared recordings.
- The Glon parser's 511-cell block cap still applies to `cards: reduce [...]`;
  this 40-card bundle loads in the frozen runtime, but adding many more cards
  or long explanations would need a content split or an explicitly approved
  parser change. No runtime/capacity change was made.
- No accounts/cloud integration: profiles and SRS are local to the path-scoped
  browser storage only; production account functionality was not added.
- The public root Caddy route is now active (2026-12-16, see §1 and the
  activation runbook); the earlier pre-activation fixture is retained only in
  the activation record.

## 9. Reproduce / source files

- Lesson source: `integrations/glon-languages-card-lessons/mandarin/lessons/mandarin-01-day-01.glon`
- Metadata/selection: `integrations/glon-languages-card-lessons/mandarin/selection.json`
- UI templates/localisation input: `integrations/glon-languages-card-lessons/mandarin/ui/`
- Build script: `integrations/glon-languages-card-lessons/tools/build_mandarin_preview.py`
- Validator: `integrations/glon-languages-card-lessons/tools/validate_mandarin_lesson.py`
- Browser test: `integrations/glon-languages-card-lessons/tools/test_mandarin_preview.js`
- Route helper/snippet: `integrations/glon-languages-card-lessons/tools/prepare-mandarin-caddy-route.py`,
  `integrations/glon-languages-card-lessons/mandarin/evaluation/`
- Activation runbook: `docs/design/GL-LANGUAGES-MANDARIN-01-ACTIVATION.md`
