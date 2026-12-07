# GL-CANTONESE-CONTENT-AUDIT-2026-12-07 — exhaustive production audit

> **Pre-correction record.** This audit describes build `20261207-content04`.
> The two systematic causes were corrected in build `20261207-content05`; see
> `GL-CARD-RESOURCE-CORRECTION-REPORT.md` for the corrected staging result.

Date: 2026-12-07  
Production: **https://canto.tungjung.nz/student/**, build **20261207-content04**  
Scope: **12 active lessons, 296 authored cards**. Read-only audit. No content, player, or deployment change was made.
## 1. What was checked
The audit parses every authored card with the same line grammar and resolution rules as `student/app.js`/`host.js`, then exercises the same card in the production player. It checks every card, not a sample:
- lexical reference and target/build-token resolution;
- Jyutping availability after the card is revealed;
- required audio resolution, recording text, WAV integrity and browser playback metadata;
- character metadata for every taught character;
- Make Me a Hanzi source-stroke availability and the deployed drawing resource;
- every audio/character/core URL through the production host with the exact version query the player builds;
- rendered recall-answer audio and console/page errors in the production player.
Artifacts:
- `GL-CANTONESE-CONTENT-AUDIT-2026-12-07-CARDS.md` — full 296-card ledger.
- `GL-CANTONESE-CONTENT-AUDIT-2026-12-07-RESOURCES.md` — full 82-audio/43-character inventory.
- `tools/validate-content.py` — the reusable gate.
- Raw logs: `/var/tmp/content-audit.json`, `/var/tmp/browser-audit.jsonl`, `/var/tmp/audio-preload-audit.json`, `/var/tmp/char-render-audit.json`, `/var/tmp/content-audit.out`.
## 2. Result
All 12 lessons opened and all **296 cards** were traversed to completion in production. **166 cards pass; 130 cards have at least one failure.** The validator reports 194 error findings because one card can fail more than one check (lexical data and/or rendered audio).

| Dimension | Result | Failures |
|---|---:|---:|
| Lesson/card traversal | 296/296 cards complete | 0 |
| Lexical word for target/build token | 174/296 cards | 122 cards (26 phrase strings) |
| Jyutping on target-bearing cards | 135/257 | 122 |
| Introduce/listen required audio | 120/120 cards resolved, text matched | 0 |
| Recall answer audio | 38/110 correct | 53 wrong token + 19 no audio |
| Audio files | 82/82 WAV valid, HTTP 200, byte-identical, browser metadata loaded | 0 |
| Character files/metadata | 43/43 present | 0 (2 expected source limits) |
| Source stroke geometry | 41/41 source-backed characters deployed exactly | 0 |
| Character drawing in player | 41/41 rendered SVG; 14/14 character cards opened | 0 |
| Production URLs | 82 audio + 43 characters + 12 bundles + 5 core resources | 0 |
| Browser console/page errors | 0 | 0 |

The five requested cause classes resolve as follows:

| Cause | Finding |
|---|---|
| 1. Missing source data | **122 cards / 26 phrase strings** have no lexicon phrase entry (no Jyutping, gloss, per-character entries or character popup). **佢/喺** have no Make Me a Hanzi stroke geometry; their metadata fallback is expected. |
| 2. Missing deployed resource | **0.** Every required audio file, character file, lesson bundle, core asset and font was present and byte-identical over production HTTPS. |
| 3. Incorrect reference | The 122 phrase cards cause the player to construct synthetic `w:<sentence>` references. No authored explicit lexId is invalid (including `w:好:hou2`); no introduce/listen recording has the wrong text. |
| 4. Defective resource resolution | **0** for deployed resources. All 82 audio values resolve to the intended manifest entry and all 43 character URLs resolve. |
| 5. Defective player behaviour | **72/110 recall cards**: 53 play a shorter token’s recording instead of the full answer; 19 play no answer audio. Full-target recordings exist for all 110 recall targets. |

## 3. Per-lesson result

| Lesson | Cards | Missing Jyutping | Recall wrong audio | Recall no audio |
|---|---:|---:|---:|---:|
| fsi-01-day-01 | 21 | 0 | 2 | 0 |
| fsi-01-day-02 | 26 | 9 | 5 | 0 |
| fsi-01-day-03 | 27 | 6 | 8 | 0 |
| fsi-01-day-04 | 27 | 14 | 5 | 0 |
| fsi-01-day-05 | 21 | 6 | 2 | 1 |
| fsi-01-day-06 | 27 | 10 | 2 | 2 |
| fsi-02-day-01 | 18 | 10 | 4 | 0 |
| fsi-02-day-02 | 24 | 11 | 7 | 0 |
| fsi-02-day-03 | 23 | 15 | 6 | 2 |
| fsi-02-day-04 | 26 | 10 | 5 | 0 |
| fsi-02-day-05 | 27 | 12 | 7 | 0 |
| fsi-02-day-06 | 29 | 19 | 0 | 14 |
| **Total** | **296** | **122** | **53** | **19** |

## 4. Cause 1 — the phrase lexicon is missing
**122 cards across 26 distinct target strings have no exact lexicon word.** They are introduce/listen/recall sentence cards. `resolveToken` in `student/app.js` falls back to `w:<surface>` when no word exists; `ensureCardJyutping` then finds no word and renders no Jyutping. Opening the word shows “Lexical data not available for this word” and no character buttons (verified in production for 我姓陳。).
This is missing source data, not a missing deployed resource: the cards, audio and character files are all present. The authoring format gives sentence cards an empty `lex` field and there is no sentence-level lexicon entry or token alignment for them.
Card counts by phrase:

| Phrase | Cards | Kinds | Lessons |
|---|---:|---|---|
| 你姓咩呀？ | 11 | introduce 1, listen 3, recall 7 | fsi-02-day-01, fsi-02-day-02, fsi-02-day-06 |
| 我姓陳。 | 11 | introduce 1, listen 1, recall 9 | fsi-01-day-02, fsi-01-day-03, fsi-01-day-06, fsi-02-day-01, fsi-02-day-02, fsi-02-day-06 |
| 你係邊度人呀？ | 9 | introduce 1, listen 2, recall 6 | fsi-02-day-04, fsi-02-day-05, fsi-02-day-06 |
| 你叫咩名呀？ | 9 | introduce 1, listen 2, recall 6 | fsi-02-day-02, fsi-02-day-03, fsi-02-day-04, fsi-02-day-06 |
| 你住喺邊度呀？ | 7 | introduce 1, listen 2, recall 4 | fsi-02-day-05, fsi-02-day-06 |
| 我係陳小姐。 | 6 | introduce 1, listen 2, recall 3 | fsi-01-day-04, fsi-01-day-06, fsi-02-day-03 |
| 我叫小明。 | 6 | introduce 1, listen 1, recall 4 | fsi-02-day-02, fsi-02-day-03, fsi-02-day-06 |
| 我唔係李太。 | 6 | introduce 1, listen 2, recall 3 | fsi-01-day-04, fsi-01-day-05, fsi-01-day-06 |
| 佢係黃先生。 | 5 | introduce 1, listen 1, recall 3 | fsi-02-day-03, fsi-02-day-06 |
| 我係紐西蘭人。 | 5 | introduce 1, listen 1, recall 3 | fsi-02-day-04, fsi-02-day-05, fsi-02-day-06 |
| 佢叫小明。 | 4 | introduce 1, listen 1, recall 2 | fsi-02-day-03, fsi-02-day-06 |
| 佢姓陳。 | 4 | introduce 1, listen 1, recall 2 | fsi-02-day-03, fsi-02-day-06 |
| 我住喺惠靈頓。 | 4 | introduce 1, listen 1, recall 2 | fsi-02-day-05, fsi-02-day-06 |
| 我姓黃。 | 4 | introduce 1, recall 3 | fsi-01-day-02, fsi-01-day-04, fsi-02-day-01 |
| 李太，早晨。 | 4 | introduce 1, listen 2, recall 1 | fsi-01-day-03, fsi-01-day-06 |
| 陳先生，你好。 | 4 | introduce 1, listen 1, recall 2 | fsi-01-day-03, fsi-01-day-06 |
| 對唔住，我唔係李太。 | 3 | introduce 1, listen 1, recall 1 | fsi-01-day-05 |
| 我係黃先生。 | 3 | introduce 1, recall 2 | fsi-01-day-04, fsi-01-day-06 |
| 我唔係李太，我姓陳。 | 3 | introduce 1, listen 1, recall 1 | fsi-01-day-04 |
| 我姓趙。 | 3 | introduce 1, recall 2 | fsi-01-day-02, fsi-01-day-06, fsi-02-day-01 |
| 佢叫咩名呀？ | 2 | introduce 1, recall 1 | fsi-02-day-03 |
| 對唔住，陳先生。 | 2 | introduce 1, recall 1 | fsi-01-day-05 |
| 我住喺奧克蘭。 | 2 | introduce 1, recall 1 | fsi-02-day-05 |
| 我係香港人。 | 2 | introduce 1, recall 1 | fsi-02-day-04 |
| 我唔係陳先生。 | 2 | introduce 1, recall 1 | fsi-01-day-04 |
| 我姓趙 | 1 | recall 1 | fsi-01-day-02 |

Impact by card kind: introduce 25/67 lack Jyutping, listen 25/53, recall 72/110. Build cards (13/13) and character cards (14/14) keep Jyutping because their tokens resolve to words; explain cards do not require it.
The earlier content checks only required a lexicon word for targets without sentence punctuation (`if not re.search(r"[，。！？、；：]", target)`), which is why this gap survived content 03 and 04 publication.
## 5. Cause 5 — recall answer audio selection
Of 110 recall cards, 38 play the correct full-target recording, **53 play a shorter token**, and **19 play nothing**. The full-target recording resolves for all 110 recall targets, so this is not missing audio.
Cause: `card-recall` does not render the card’s own `audio` field. After reveal, `ensureAnswerAudio` scans `lessonMeta.tokens` and takes the **first token with audio whose surface is a substring of the target**, only then trying an exact match. Tokens are de-duplicated in first-seen order, so a one-character token (`你`, `我`, `係`, `先生`) introduced earlier wins before the full phrase token. In 19 cards the recall appears before any token with audio exists, so no button is added at all.
All 72 affected recall cards:

| Lesson | Slide | Target | Rendered | Recording | Expected full-target audio | Jyutping shown |
|---|---:|---|---|---|---|---|
| fsi-01-day-01 | 6 | 你好 | “你” | `word-nei5` | `fsi-01-01-1` | yes |
| fsi-01-day-01 | 19 | 你好 | “你” | `word-nei5` | `fsi-01-01-1` | yes |
| fsi-01-day-02 | 13 | 我姓陳。 | “我” | `word-ngo5` | `fsi-01-02-p1` | no |
| fsi-01-day-02 | 20 | 我姓黃。 | “我” | `word-ngo5` | `fsi-01-02-p2` | no |
| fsi-01-day-02 | 21 | 我姓趙 | “我” | `word-ngo5` | `我姓趙` | no |
| fsi-01-day-02 | 22 | 我姓陳。 | “我” | `word-ngo5` | `fsi-01-02-p1` | no |
| fsi-01-day-02 | 25 | 我姓陳。 | “我” | `word-ngo5` | `fsi-01-02-p1` | no |
| fsi-01-day-03 | 7 | 陳先生 | “先生” | `word-cm-120` | `陳先生` | yes |
| fsi-01-day-03 | 9 | 黃先生 | “先生” | `word-cm-120` | `黃先生` | yes |
| fsi-01-day-03 | 13 | 陳小姐 | “小姐” | `word-siu2-ze2` | `陳小姐` | yes |
| fsi-01-day-03 | 19 | 李太 | “李” | `word-lei5` | `李太` | yes |
| fsi-01-day-03 | 20 | 陳先生 | “先生” | `word-cm-120` | `陳先生` | yes |
| fsi-01-day-03 | 21 | 陳小姐 | “小姐” | `word-siu2-ze2` | `陳小姐` | yes |
| fsi-01-day-03 | 24 | 陳先生，你好。 | “先生” | `word-cm-120` | `陳先生，你好。` | no |
| fsi-01-day-03 | 26 | 李太，早晨。 | “早晨” | `canto-first-greeting-1` | `李太，早晨。` | no |
| fsi-01-day-04 | 9 | 我係陳小姐。 | “陳小姐” | `word-can4-siu2-ze2` | `fsi-01-04-p4` | no |
| fsi-01-day-04 | 11 | 我係黃先生。 | “係” | `word-hai6` | `我係黃先生。` | no |
| fsi-01-day-04 | 19 | 我唔係李太。 | “係” | `word-hai6` | `我唔係李太。` | no |
| fsi-01-day-04 | 21 | 我唔係陳先生。 | “係” | `word-hai6` | `我唔係陳先生。` | no |
| fsi-01-day-04 | 24 | 我唔係李太，我姓陳。 | “係” | `word-hai6` | `fsi-01-04-p1` | no |
| fsi-01-day-05 | 2 | 我唔係李太。 | none | none | `我唔係李太。` | no |
| fsi-01-day-05 | 13 | 對唔住，我唔係李太。 | “對唔住” | `word-deoi3-m4-zyu6` | `fsi-01-05-p3` | no |
| fsi-01-day-05 | 15 | 對唔住，陳先生。 | “對唔住” | `word-deoi3-m4-zyu6` | `對唔住，陳先生。` | no |
| fsi-01-day-06 | 3 | 陳先生，你好。 | none | none | `陳先生，你好。` | no |
| fsi-01-day-06 | 4 | 我係黃先生。 | none | none | `我係黃先生。` | no |
| fsi-01-day-06 | 10 | 我唔係李太。 | “李太” | `word-lei5-taai3` | `我唔係李太。` | no |
| fsi-01-day-06 | 11 | 我係陳小姐。 | “陳小姐” | `word-can4-siu2-ze2` | `fsi-01-04-p4` | no |
| fsi-02-day-01 | 10 | 你姓咩呀？ | “咩” | `word-cm-51` | `你姓咩呀？` | no |
| fsi-02-day-01 | 13 | 我姓趙。 | “姓” | `word-sing3` | `fsi-01-02-p3` | no |
| fsi-02-day-01 | 14 | 你姓咩呀？ | “咩” | `word-cm-51` | `你姓咩呀？` | no |
| fsi-02-day-01 | 17 | 你姓咩呀？ | “咩” | `word-cm-51` | `你姓咩呀？` | no |
| fsi-02-day-02 | 1 | 你姓咩呀？ | “你” | `word-nei5` | `你姓咩呀？` | no |
| fsi-02-day-02 | 11 | 你叫咩名呀？ | “叫” | `word-cm-111` | `你叫咩名呀？` | no |
| fsi-02-day-02 | 16 | 我叫小明。 | “叫” | `word-cm-111` | `我叫小明。` | no |
| fsi-02-day-02 | 18 | 我姓陳。 | “我” | `word-ngo5` | `fsi-01-02-p1` | no |
| fsi-02-day-02 | 19 | 我叫小明。 | “叫” | `word-cm-111` | `我叫小明。` | no |
| fsi-02-day-02 | 20 | 你姓咩呀？ | “你” | `word-nei5` | `你姓咩呀？` | no |
| fsi-02-day-02 | 21 | 你叫咩名呀？ | “叫” | `word-cm-111` | `你叫咩名呀？` | no |
| fsi-02-day-03 | 1 | 你叫咩名呀？ | none | none | `你叫咩名呀？` | no |
| fsi-02-day-03 | 2 | 我叫小明。 | none | none | `我叫小明。` | no |
| fsi-02-day-03 | 10 | 佢姓陳。 | “佢” | `word-cm-104` | `佢姓陳。` | no |
| fsi-02-day-03 | 13 | 佢叫小明。 | “佢” | `word-cm-104` | `佢叫小明。` | no |
| fsi-02-day-03 | 16 | 佢係黃先生。 | “佢” | `word-cm-104` | `佢係黃先生。` | no |
| fsi-02-day-03 | 18 | 佢叫咩名呀？ | “佢” | `word-cm-104` | `佢叫咩名呀？` | no |
| fsi-02-day-03 | 20 | 我係陳小姐。 | “陳” | `word-can4` | `fsi-01-04-p4` | no |
| fsi-02-day-03 | 21 | 佢係黃先生。 | “佢” | `word-cm-104` | `佢係黃先生。` | no |
| fsi-02-day-04 | 1 | 你叫咩名呀？ | “你” | `word-nei5` | `你叫咩名呀？` | no |
| fsi-02-day-04 | 17 | 你係邊度人呀？ | “人” | `word-jan4` | `你係邊度人呀？` | no |
| fsi-02-day-04 | 21 | 我係紐西蘭人。 | “人” | `word-jan4` | `我係紐西蘭人。` | no |
| fsi-02-day-04 | 23 | 我係香港人。 | “人” | `word-jan4` | `我係香港人。` | no |
| fsi-02-day-04 | 24 | 你係邊度人呀？ | “人” | `word-jan4` | `你係邊度人呀？` | no |
| fsi-02-day-05 | 1 | 你係邊度人呀？ | “你” | `word-nei5` | `你係邊度人呀？` | no |
| fsi-02-day-05 | 2 | 我係紐西蘭人。 | “我” | `word-ngo5` | `我係紐西蘭人。` | no |
| fsi-02-day-05 | 16 | 你住喺邊度呀？ | “住” | `word-zyu6` | `你住喺邊度呀？` | no |
| fsi-02-day-05 | 20 | 我住喺惠靈頓。 | “住” | `word-zyu6` | `我住喺惠靈頓。` | no |
| fsi-02-day-05 | 22 | 我住喺奧克蘭。 | “住” | `word-zyu6` | `我住喺奧克蘭。` | no |
| fsi-02-day-05 | 23 | 你係邊度人呀？ | “你” | `word-nei5` | `你係邊度人呀？` | no |
| fsi-02-day-05 | 24 | 你住喺邊度呀？ | “住” | `word-zyu6` | `你住喺邊度呀？` | no |
| fsi-02-day-06 | 3 | 你姓咩呀？ | none | none | `你姓咩呀？` | no |
| fsi-02-day-06 | 5 | 你叫咩名呀？ | none | none | `你叫咩名呀？` | no |
| fsi-02-day-06 | 6 | 我叫小明。 | none | none | `我叫小明。` | no |
| fsi-02-day-06 | 7 | 你係邊度人呀？ | none | none | `你係邊度人呀？` | no |
| fsi-02-day-06 | 8 | 我係紐西蘭人。 | none | none | `我係紐西蘭人。` | no |
| fsi-02-day-06 | 9 | 你住喺邊度呀？ | none | none | `你住喺邊度呀？` | no |
| fsi-02-day-06 | 10 | 我住喺惠靈頓。 | none | none | `我住喺惠靈頓。` | no |
| fsi-02-day-06 | 17 | 佢叫小明。 | none | none | `佢叫小明。` | no |
| fsi-02-day-06 | 18 | 佢係黃先生。 | none | none | `佢係黃先生。` | no |
| fsi-02-day-06 | 19 | 佢姓陳。 | none | none | `佢姓陳。` | no |
| fsi-02-day-06 | 24 | 你姓咩呀？ | none | none | `你姓咩呀？` | no |
| fsi-02-day-06 | 25 | 你叫咩名呀？ | none | none | `你叫咩名呀？` | no |
| fsi-02-day-06 | 26 | 你係邊度人呀？ | none | none | `你係邊度人呀？` | no |
| fsi-02-day-06 | 27 | 你住喺邊度呀？ | none | none | `你住喺邊度呀？` | no |

Representative production evidence: `你好` plays `word-nei5` (“你”) instead of `fsi-01-01-1`; `我姓陳。` plays `word-ngo5` (“我”) instead of `fsi-01-02-p1`; `陳先生` plays `word-cm-120` (“先生”); `我係陳小姐。` plays `word-hai6` (“係”).
## 6. Audio, characters and URLs that do pass
- **Audio:** 82 unique recordings referenced by the lessons. All 82 are readable PCM WAVs, return HTTP 200 with `audio/wav`, are byte-identical to the deployed file, and load browser metadata with duration > 0. The 120 introduce/listen cards all resolve to the intended recording with matching text. Full inventory: `GL-CANTONESE-CONTENT-AUDIT-2026-12-07-RESOURCES.md`.
- **Characters:** 43 unique CJK characters are taught. All 43 metadata files exist and return HTTP 200. 41 have Make Me a Hanzi geometry; all 41 match the source strokes and medians exactly and render an SVG through Hanzi Writer. 佢 and 喺 have no source stroke geometry; they keep the metadata fallback (radical, stroke count, readings) and are the only two non-drawing characters. 14/14 character cards opened their word popup and character panel without error. Full inventory in the resources file.
- **URLs:** 82 audio URLs, 43 character URLs, 12 lesson bundles, `lexicon.json`, `audio/manifest.json`, `student/curriculum.json`, the Hanzi Writer vendor script and the CantoFont file all returned 200 at the exact production URL with the browser’s version query. No 404, stale hash or wrong content-type was found.
- **Player stability:** all 296 cards traversed; no page errors and no console errors.
## 7. Exhaustive card ledger
Every card, including passes, is listed in `GL-CANTONESE-CONTENT-AUDIT-2026-12-07-CARDS.md`. The 130 failing cards are exactly: the 122 cards with no phrase lexicon entry and 8 additional recall cards whose target word exists but whose rendered answer audio is a shorter token.
## 8. Reusable publication gate
`tools/validate-content.py` is now the deterministic check. It performs the same lexical/audio resolution as the application, audits every card, every resulting local file and every production URL, and exits non-zero on any error:
```sh
python3 integrations/glon-languages-card-lessons/tools/validate-content.py \
  --content /path/to/web \
  --base-url https://canto.tungjung.nz \
  --auth user:password \
  --source-graphics /path/to/makemeahanzi/graphics.txt \
  --json /tmp/content-audit.json
```
It classifies findings into the five requested causes, prints per-lesson counts and writes a complete per-card JSON ledger. The integration README now makes a non-zero exit a publication blocker. The current production content **correctly fails** this gate with 194 errors until the phrase-lexicon and recall-selection causes are addressed.
## 9. Causes and required follow-up (not applied)
1. **Phrase content (source data):** add the 26 phrase entries (or equivalent per-phrase token/lexical alignment) with Jyutping, per-character entries and audio. That fixes the missing Jyutping and restores character exploration from sentence cards. It is a content-data change, not a player change.
2. **Recall selection (player behaviour):** do not choose a token by substring. Prefer the card’s own `audio`/target (or an exact token match) before any shorter token. This is a player change and needs separate approval; it was not made in this audit.
3. **Publication gate:** run `validate-content.py` before every publish and archive its JSON output with the release. The gate now catches punctuation-bearing sentence targets and recall answer selection that the previous checks missed.
No individual missing resource was patched in this task. The only code added is the standalone validator; no player, application, lesson, lexicon or audio file was changed.
