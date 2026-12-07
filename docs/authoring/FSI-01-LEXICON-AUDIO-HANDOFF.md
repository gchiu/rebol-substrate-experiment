# FSI Week 1 — lexicon, character and audio handoff

Date: 2026-12-07
Source: current staging lexicon (`web/lexicon.json`), per-character data
(`web/characters/data/*.json`) and audio manifest (`web/audio/manifest.json`).

This is a factual extract for ChatGPT to correct. No meaning, Jyutping,
structure note or mnemonic has been generated or reinterpreted here. Gaps are
explicit.

## Lexicon word entries

### 你 / 好 / 你好

| Target | Lexicon ID | Jyutping | Gloss | POS | Audio ID |
|---|---|---|---|---|---|
| 你 | `w:你` | `nei5` | you | pronoun | `word-nei5` |
| 好 | `w:好:hou2` | `hou2` | good; well | adjective | `word-hou2` |
| 好 | `w:好:hou3` | `hou3` | to like; be fond of | verb | *(none; note says distinct contextual reading, word audio needs teacher-verified context)* |
| 你好 | `w:你好` | `nei5 hou2` | hello | interjection | `fsi-01-01-1` |

Note on `w:你好`: the current lexicon character array gives both 你 and 好 the
gloss `hello` (whole-word gloss repeated per character), not their standalone
meanings.

### 早 / 晨 / 早晨

| Target | Lexicon ID | Jyutping | Gloss | POS | Audio ID |
|---|---|---|---|---|---|
| 早 | *(no standalone lexicon entry)* | — | — | — | — |
| 晨 | *(no standalone lexicon entry)* | — | — | — | — |
| 早晨 | `w:cm-80` | `zou2 san4` | Morning (Good morning) | word | `word-cm-80` |

Note on `w:cm-80`: the source note is “CantoMem operator-authored import;
per-character gloss provisional.” Its character array gives both 早 and 晨 the
gloss `Morning (Good morning)`.

### 再 / 見 / 再見

| Target | Lexicon ID | Jyutping | Gloss | POS | Audio ID |
|---|---|---|---|---|---|
| 再 | *(no standalone lexicon entry)* | — | — | — | — |
| 見 | *(no standalone lexicon entry)* | — | — | — | — |
| 再見 | `w:再見` | `zoi3 gin3` | goodbye | interjection | `word-zoi3-gin3` |

Note on `w:再見`: the current character array gives both 再 and 見 the gloss
`goodbye`.

## Character data

All six characters have the same source/licence metadata:

- sources: `hanzi-writer-data 2.0.1 (Make Me a Hanzi graphics)`
- license: `Arphic Public License (stroke graphics); Unicode License (Unihan
  metadata)`

No character has a non-null `mnemonic` in the current data.

| Character | Jyutping (character data) | Mandarin | Strokes | Radical | Decomposition | Structure/etymology hint |
|---|---|---|---|---|---|---|
| 你 | `nei5` | `nǐ` | 7 | 亻 | `⿰亻尔` | ideographic: “Pronoun 尔 for a person 亻” |
| 好 | `hou2` | `hǎo` | 6 | 女 | `⿰女子` | ideographic: “A woman 女 with a son 子” |
| 早 | `zou2` | `zǎo` | 6 | 日 | `⿱日十` | ideographic: “The first rays 十 of the sun 日” |
| 晨 | `san4!` | `chén` | 11 | 日 | `⿱日辰` | pictophonetic: semantic 日, phonetic 辰, hint “sun” |
| 再 | `zoi3` | `zài` | 6 | 冂 | `⿱一冉` | pictographic: “Two fish 冉 caught on a line 一” |
| 見 | `gin3` | `jiàn` | 7 | 見 | `⿱目儿` | ideographic: “A man 儿 with the eye 目 emphasized” |

`晨` is recorded as `san4!` in the current character file; the word entry for
早晨 uses `san4`. The exclamation mark is present in the data.

Standalone meanings in the current data:

- 你: `you` (from `w:你`)
- 好: `good; well` (`hou2`) and `to like; be fond of` (`hou3`)
- 早, 晨, 再, 見: **no standalone gloss is present** in the lexicon. Their
  only gloss values are the repeated whole-word glosses from `w:cm-80` and
  `w:再見` shown above.

## Audio resource IDs

| Resource ID | File | Current use | Duration / notes |
|---|---|---|---|
| `word-nei5` | `audio/word-nei5.wav` | 你 word audio | 1.82 s, Azure zh-HK WanLung |
| `word-hou2` | `audio/word-hou2.wav` | 好 (hou2) word audio | 1.82 s |
| `fsi-01-01-1` | `audio/fsi-01-01-1.wav` | 你好 sentence audio | 1.82 s; text `你好！` |
| `word-cm-80` | `audio/word-cm-80.wav` | 早晨 word audio | 1.82 s |
| `canto-first-greeting-1` | `audio/canto-first-greeting-1.wav` | 早晨 sentence audio used by the lesson | 1.82 s; text `早晨！` |
| `fsi-01-01-p3` | `audio/fsi-01-01-p3.wav` | 再見 sentence audio used by the lesson | text `再見！` |
| `word-zoi3-gin3` | `audio/word-zoi3-gin3.wav` | 再見 word audio | 1.85 s |

Missing or unavailable:

- No per-character audio IDs for 你, 好, 早, 晨, 再 or 見.
- No `word-hou3` audio entry for the `hou3` reading of 好.
- 早, 晨, 再 and 見 have no standalone lexicon entries or word audio IDs.

## Current lesson references

`web/bundles/fsi-01-day-01.glon` uses:

- `fsi-01-01-1` for 你好 introduce/listen/recall;
- `canto-first-greeting-1` for 早晨 introduce/listen/recall;
- `fsi-01-01-p3` for 再見 introduce/listen/recall;
- lexicon IDs `w:cm-80` (早晨) and `w:你好` (character card).

All referenced audio files exist in the current audio directory and manifest.
