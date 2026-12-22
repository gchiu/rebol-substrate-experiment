# Taishanese — historical DLI evaluation sample

Private experimental evaluation sample using the existing Glon Languages
ordered-card player. It does not modify the player/runtime, accounts, shared
preview or either existing Cantonese edition.

## Evaluation URL

```
Student pathway (root redirects here automatically):
https://preview.canto.tungjung.nz/experimental/vocabulary-01/taishanese-01/
https://preview.canto.tungjung.nz/experimental/vocabulary-01/taishanese-01/student/
Evaluation/provenance page:
https://preview.canto.tungjung.nz/experimental/vocabulary-01/taishanese-01/evaluation/
```

On a fresh browser profile the default new learner sees **Main Unit 1 · Historical DLI Taishanese → Greetings and classroom exchange — DLI Lessons 4–6 → Experiment 1 · Greetings and classroom exchange (historical DLI)**. Selecting the lesson opens the existing ordered-card player.

The sample is nested under the existing private `/experimental/vocabulary-01/`
preview route (existing preview basic auth). No root Caddy change was made.

## Contents

- `lesson.glon` — 56-card lesson using the accepted vocabulary-first Cantonese
  pattern: 16 `introduce`/`recall` pairs for component words and grammatical
  chunks, phrase `build` cards, explicit `listen` and spoken `recall` checks,
  question–answer variation and a final practical exchange. No `review` card:
  the existing SRS handles reinforcement. Where audio is unavailable, the card
  simply displays `Audio unavailable`; full provenance and gap evidence remain
  on the evaluation page.
- `lexicon.json` — 26 Taishanese entries: 16 word/chunk entries (including
  `唔該`, also used as a complete expression) and 10 complete-sentence entries.
  The player’s `jyutping` field holds the provisional DLI romanisation for
  display; this is not Jyutping.
- `audio/` — eighteen re-segmented authentic DLI clips as 16-bit stereo
  44.1 kHz WAV (11 complete expressions + 7 sentence-derived component clips),
  `manifest.json` (inline `data:audio/wav;base64` URLs), `clips.json` (source
  ranges, gain, hashes, source context and boundary notes), and source
  provenance.
- `extract_audio.py` — reproducible clip-extraction/normalisation script.
- `build_audio_assets.py` — builds the inline-data manifest and
  `evaluation/audio-data.js` from the corrected WAVs.
- `evaluation/index.html` — private evaluation/provenance page with individual
  players for all eighteen corrected clips, the component extraction review and
  the remaining audio-gap table.
- `index.html` — standalone player page reusing the parent host assets.

## Pronunciation identification

**Historical DLI Taishanese** from *Chinese-Cantonese (Toishan) Basic Course*,
U.S. Army Language School / Defense Language Institute, early 1960s (Volumes I
published February 1962; ERIC ED022176). The exact locality and speaker variety
are **unconfirmed**; this must not be presented as modern Taicheng or a
community standard without native-speaker review.

## Audio provenance and processing

Source audio: Ben’s Cantonese Practice Journal, `Toishanese (台山話) Textbook
Audio`, uploaded September 2010 from DLI cassettes:
`https://ipracticecanto.wordpress.com/toishanese-textbook-audio/`.

Only three lesson MP3s were used (`toisan-v01-l04.mp3`, `toisan-v01-l05.mp3`,
`toisan-v01-l06-and-07.mp3`). The eleven complete expressions were cut at the
DLI listening-section sentence boundaries. Seven additional component clips
were cut from sentence occurrences in the same DLI recordings (using the
repeat-after-me model lines where their syllable boundaries and separation are
cleaner), at natural pause or syllable boundaries established from energy and
formant tracks; no synthetic speech was used. All clips were converted to
16-bit stereo 44.1 kHz WAV, given one constant gain to target about -18 dBFS RMS
with a -1.5 dBFS peak ceiling, and given 10 ms fades at the edges. No EQ,
compression or noise reduction was used. See `audio/clips.json` for exact
source times, gains, hashes and the source context/boundary note for each
sentence-derived component clip.

## Reuse position

The DLI course is a U.S. federal government work likely in the public domain in
the United States, but no official DLI/ERIC public-domain statement was found;
the ERIC cover carries a reproduction permission notice. Third-party
repackagers request attribution and no sale. This sample is a **non-commercial
private evaluation**, attributes the Defense Language Institute / U.S. Army
Language School, does not claim authorship, and is not promoted or published as
open content. Confirm reuse with DLI/ERIC before any broader release.

No runtime code, account system, existing Cantonese edition or shared preview
was modified.

## Authentication path note

All required player assets are self-contained under this directory. Earlier the
player loaded `../style.css` and `../host.js` from `/experimental/vocabulary-01/`
outside the `/taishanese-01/` Basic-auth protection space, and `<audio>`
requests to protected WAV paths triggered additional 401 challenges. All assets
now live under `/taishanese-01/`; all eighteen corrected clips are embedded as
`data:audio/wav;base64` URLs in the experimental manifest and evaluation page,
and every HTML page declares `<link rel="icon" href="data:,">` to suppress
`/favicon.ico` challenges. A visitor authenticates once for the sample prefix;
full lesson, audio, review and evaluation traverse make no additional
authentication requests. The local experimental `student/app.js` copy handles
data-URL review audio; the shared player and preview credentials are unchanged.

## Clip ranges (one authentic instance each)

| Clip | Source | Start–end (s) | Duration |
|---|---|---|---|
| 早晨 | Lesson 4 | 9.25–9.64 | 0.39 s |
| 再見 | Lesson 4 | 35.63–36.00 | 0.37 s |
| 好咧嗎？ | Lesson 5 | 11.77–12.36 | 0.59 s |
| 好好，你呢？ | Lesson 5 | 13.12–14.15 | 1.03 s |
| 好好。 | Lesson 5 | 14.49–15.02 | 0.53 s |
| 你好嗎？ | Lesson 6 | 9.98–10.65 | 0.67 s |
| 我好好。 | Lesson 6 | 12.44–13.17 | 0.73 s |
| 唔該 | Lesson 6 | 55.32–55.61 | 0.29 s |
| 唔使唔該 | Lesson 6 | 56.80–57.78 | 0.98 s |
| 該枝係唔係粉筆？ | Lesson 5 | 16.15–17.15 | 1.00 s |
| 係，該枝係粉筆。 | Lesson 5 | 18.03–19.29 | 1.26 s |
| 咧嗎 (component) | Lesson 5 repeat-after-me line | 56.77–57.23 | 0.46 s |
| 你 (component) | Lesson 5 `好好，你呢？` | 13.61–13.84 | 0.23 s |
| 呢 (component) | Lesson 5 `好好，你呢？` | 13.83–14.18 | 0.35 s |
| 唔使 (component) | Lesson 6 `M-soi M-kol.` | 56.78–57.21 | 0.43 s |
| 該枝 (component) | Lesson 5 repeat-after-me dialogue 7 answer | 110.88–111.17 | 0.29 s |
| 係 (component) | Lesson 5 repeat-after-me dialogue 2 answer | 70.23–70.68 | 0.45 s |
| 粉筆 (component) | Lesson 5 repeat-after-me dialogue 2 answer | 71.23–71.68 | 0.45 s |

## Audio verification correction (唔該 / 唔使唔該)

The earlier draft used 58.90–59.44 s for 唔該 and 61.52–62.20 s for 唔使唔該.
Verification against the printed Lesson 6 Oral Material and the original DLI
recording shows that dialogue 10 (`A: 唔該, 唔該. B: 唔使唔該.`) occurs earlier,
before the English instruction `Repeat after me` at about 58.6–60.2 s. The
script now extracts one complete `m-kol` at 55.32–55.61 s (the first of A's two
printed repetitions) and the full `m-soi m-kol` reply at 56.80–57.78 s.

## Teaching sequence revision

The first 26-card sample repeated each expression four times (introduce, listen,
recall, explain). The intermediate revision moved to the accepted
vocabulary-first pattern. The current 56-card sequence is described below.

## Vocabulary-first revision (2026-12-19, build 20261219-taishanese-dli-05)

The 56-card lesson prepares all component words and grammatical chunks before
any complete sentence that uses them:

- 16 `introduce` -> `recall` pairs: 早晨, 再見, 好, 好好, 咧嗎, 你, 呢, 嗎,
  我, 唔, 唔使, 唔該, 該枝, 係, 係唔係, 粉筆.
- Audio-backed items use authentic DLI clips (早晨, 再見, 好好, 唔該).
- The other 12 components have **no reliable isolated DLI recording**; their
  cards explicitly flag the audio gap and no clip is invented. Pronunciations
  and meanings are verified against the printed DLI vocabulary and dialogue
  (Lesson 4 p.16, Lesson 5 pp.17–19, Lesson 6 pp.20–22). 唔係 (m-haaí) is noted
  in the lesson explanation as the predictable 唔 + 係 form printed in Lesson 5,
  rather than given an invented standalone recording.
- Apart from the formulaic greetings 早晨 and 再見 learned first, complete
  expressions are assembled only after the component pairs: 7 `build` cards,
  2 explicit `listen` checks for the chalk question/answer pair, 2 spoken
  `recall` checks, and a final 7-turn practical exchange; no redundant `review`
  card.
- The single-bundle card block is 502 cells, below the 511-cell parser cap, and
  every string literal is under the parser's 512-byte limit (the two long
  explanations are split across four explanation cards).

## Component audio extraction review (2026-12-20, build 20261220-taishanese-dli-07)

Reviewed the twelve components previously marked missing audio against the
surviving DLI Lesson 4–6 sentence recordings (listening-only and
repeat-after-me sections), using RMS envelopes, wideband spectrograms and LPC
formant tracks to locate syllable/pause boundaries and check pitch. No synthetic
speech or invented isolated recording was used.

Seven components now have authentic sentence-derived clips (included in the
eighteen inline clips and used on both introduce and recall cards):

| Component | Clip id | DLI occurrence / boundary decision |
|---|---|---|
| 咧嗎 | `ts-dli-l05-la-ma` | Lesson 5 repeat line 56.77–57.23 s; cut at the clear /l/ transition after ho; ends in phrase silence. |
| 你 | `ts-dli-l05-you` | Lesson 5 `好好，你呢？` 13.61–13.84 s; flat low-level nī, cut before the nasal onset of ne. |
| 呢 | `ts-dli-l05-ne` | Lesson 5 `好好，你呢？` 13.83–14.18 s; starts at the nasal onset of ne after nī; ends in silence. |
| 唔使 | `ts-dli-l06-m-soi` | Lesson 6 `M-soi M-kol.` 56.78–57.21 s; starts after silence; ends after the complete oi offglide before the next m-kol. |
| 該枝 | `ts-dli-l05-this-piece` | Lesson 5 repeat dialogue 7 answer 110.88–111.17 s; kw'oï and chī separated by a low-energy gap; ends at the chī-to-nasal boundary. |
| 係 | `ts-dli-l05-is` | Lesson 5 repeat dialogue 2 answer 70.23–70.68 s; sentence-initial Haaí between silence and the comma pause. |
| 粉筆 | `ts-dli-l05-chalk` | Lesson 5 repeat dialogue 2 answer 71.23–71.68 s; starts in the clear valley after haaí; wraps complete foon-pit and ends in silence. |

Five components remain genuine gaps and are explicitly marked on their cards,
the lexicon, evaluation page and here as requiring native-speaker recording:

- **好 (`ho`)** — no clean citation-form cut: in `好咧嗎？` the syllable carries
  a question-raised rising pitch (~160→202 Hz in the repeat line), unlike the
  accepted `好好` clips (~147–163 Hz flat), and inside `好好`/`你好嗎？` it is
  continuous with adjacent syllables.
- **嗎 (`mà`)** — phrase-final question particle attached to the preceding
  syllable; it rises in Lesson 5 `好咧嗎？` (~116→128 Hz) but is flat around
  160 Hz in Lesson 6 `你好嗎？`, so question intonation changes its realization
  and a single sentence clip would be misleading as an isolated model.
- **我 (`ngoi`)** — in `我好好。` and `我好好，你呢？` the ngoi diphthong flows
  directly into following ho without a pause or low-energy syllable boundary.
- **唔 (`m`)** — bound syllabic nasal attached to the next syllable in `m-soi`,
  `m-kol` and `m-haaí`; pitch differs with context (~111 Hz in `m-soi` vs
  ~137 Hz in `m-kol`) and it has no independent release.
- **係唔係 (`haaí m-haaí`)** — in the Lesson 5 A-唔-A question the first haaí
  falls (~133–154 Hz) while the second haaí is raised (~184–195 Hz) and the
  chunk is attached to surrounding syllables; no clean, context-neutral
  isolated model is available.

The remaining lessons' sentence recordings do not contain isolated vocabulary
readings for these items. `lesson.glon`, its bundle copy, `lexicon.json`
(`missingAudio` now 5), `evaluation/index.html`, `audio/clips.json`,
`audio/manifest.json` and `evaluation/audio-data.js` were regenerated and the
build id bumped to `20261220-taishanese-dli-07`.

## Presentation simplification (2026-12-20, build 20261220-taishanese-dli-08)

Teaching cards were simplified for learners without changing the vocabulary,
56-card sequence, audio clips or pedagogy:

- The lesson entrance retains one brief historical DLI attribution. Detailed
  provenance, locality caveats, extraction boundaries and audio-gap analysis
  remain on `evaluation/index.html`.
- Repetitive DLI provenance, pronunciation caveats and technical audio-gap
  explanations were removed from teaching cards.
- The five remaining gaps (好, 嗎, 我, 唔, 係唔係) display simply
  `Audio unavailable` on their cards.
- Introduce/recall/build/role-play instructions now use short learner-facing
  wording aligned with the accepted Cantonese lessons.
- All 18 audio clips and 16 introduce/recall vocabulary pairs are unchanged.
  Build id bumped to `20261220-taishanese-dli-08` and the walkthrough video was
  regenerated against this build.

## Shared card navigation (2026-12-19, build 20261219-taishanese-dli-06)

The sample inherits the shared lesson player's direct card URL (`lesson`,
`track`, one-based `card`) and collapsible preview navigator, including the
mobile card-counter panel and dark mode. Example:
`https://preview.canto.tungjung.nz/experimental/vocabulary-01/taishanese-01/student/?lesson=taishanese-dli-01&track=normal&card=20`.
The standalone preview's storage prefix was aligned with the parent path
prefix so lesson metadata and navigator previews load correctly under this
nested experimental path. Content and audio are unchanged.
