# GL-CARD-RESOURCE-CORRECTION — recall audio and sentence lexical resolution

Date: 2026-12-07
Build: **`20261207-content05`** (staging only)
Staging: **https://127.0.0.1:9446/student/** and
**https://160.30.240.168:9446/student/** (basic auth `canto` / `test`)
Production remains **`20261207-content04`** pending independent review.

> Build content 06 later added the shared build activity, hid the Simplified
> option and made this validator mandatory in the publication workflow. See
> `GL-CARD-FINAL-CORRECTIONS-REPORT.md`; the recall/alignment results here
> remain valid.

This correction implements the two systematic causes found by
`GL-CANTONESE-CONTENT-AUDIT-2026-12-07.md`. It makes three focused player
edits, adds explicit sentence token alignments, and reruns the exhaustive
validator. No lesson activity, compiler, server, framework or teaching text was
changed.

---

## 1. Recall audio

Changes:

- `card-recall` now renders the card's own `card-audio` row inside the revealed
  answer (`web/bundles/cards/card-engine.glon`).
- `card-audio` already prefers the card's explicit `audio` field and otherwise
  uses the exact card target. An explicit recording is therefore authoritative.
- `ensureAnswerAudio`'s legacy fallback now accepts only an **exact full-target**
  token match. The substring search that could choose `你`, `我`, `係` or
  `先生` instead of the complete answer was removed (`web/host.js`).

Result: no recall card can silently substitute a component-word recording.
All 110 recall cards now render the intended full answer.

## 2. Sentence lexical resolution

No sentence dictionary entries were added and no `w:<sentence>` references are
used after rendering. Instead, the existing `lexicon.lessons` alignment
mechanism now tokenises the 26 sentence targets into their constituent existing
words plus punctuation. 135 card-target alignments are recorded (122 sentence
cards plus the 13 build targets) across 11 lessons.

`decorateLexical` now replaces a card target's synthetic whole-target lex span
when the lesson supplies an alignment and the existing lexId is not a real
lexicon word. Genuine word targets keep their existing binding. The
constituent words supply contextual Jyutping and character exploration from
their existing lexicon entries.

Ambiguity policy: every token has an explicit `lexId` selected from the
existing lexicon. The player does not infer readings, split sentences by
heuristic or guess at missing lexical data. A new character alignment must be
authored; `tools/validate-content.py` fails if a token reference is absent,
lacks Jyutping, or lacks per-character entries.

Examples:

```text
我姓陳。      -> 我 / 姓 / 陳 / 。
你姓咩呀？    -> 你 / 姓 / 咩 / 呀 / ？
你住喺邊度呀？ -> 你 / 住喺 / 邊度 / 呀 / ？
對唔住，我唔係李太。 -> 對唔住 / ， / 我 / 唔係 / 李太 / 。
```

## 3. Validation gate

`integrations/glon-languages-card-lessons/tools/validate-content.py` now
models the corrected player:

- exact full-target recall audio (no component-token resolution);
- explicit `lexicon.lessons` token alignment for sentence cards;
- per-card Jyutping assembled from the resolved words;
- all existing character, audio, WAV, source-geometry and production-URL
  checks.

The integration README makes a non-zero exit a mandatory publication blocker.
The current staging result is **exit 0, 4 informational findings, 0 errors**.
The four informational findings are the two characters without source stroke
geometry (佢, 喺) and their two missing decompositions in the available source
data.

## 4. Acceptance results

Harness and logs:

```text
/var/tmp/acct-r4-jsdom/full-browser-audit-c05.js   /var/tmp/browser-audit-content05.jsonl
/var/tmp/content-audit-content05.out               /var/tmp/content-audit-content05.json
/var/tmp/acct-r4-jsdom/char-render-audit-c05.js    /var/tmp/char-render-audit-c05.json
/var/tmp/acct-r4-jsdom/audio-preload-audit-c05.js  /var/tmp/audio-preload-audit-c05.json
```

| Acceptance requirement | Result |
|---|---|
| All 296 cards pass required resource checks | **296/296**; validator 0 errors |
| All 257 target-bearing cards display correct Jyutping | **257/257**; 0 browser mismatches |
| All 110 recall cards play the intended complete answer | **110/110**; 0 browser mismatches |
| All source-backed character drawings accessible | **41/41** source-backed files match Make Me a Hanzi and render SVG |
| Characters without source stroke geometry documented | 佢 (U+4F62), 喺 (U+55BA); metadata fallback retained |
| No silent substring audio substitutions | 0; recall values equal the full target/explicit recording |
| No fabricated lexical references | 0 unresolved final lex refs; 122 cards resolve through alignment |
| Recall playback (actual clicks) | **12/12** representative lessons played the full answer |
| No browser errors | **0** page errors, **0** console errors |
| All lessons complete | **12/12**, all 296 cards traversed |

Validator detail: 122 alignment-resolved cards, 135 direct-word cards, 39
explain cards with no target resource requirement. Audio: 69 unique
full-target/programmatic recordings used, all HTTP 200, byte-identical and
browser-playable. Character: 43/43 files, 41/41 source geometry exact, 14/14
character cards, sentence-token character popup exercised successfully.
Production URLs checked with the exact version-query construction: 69 audio,
43 characters, 12 bundles, lexicon, audio manifest, curriculum, Hanzi Writer
vendor library and CantoFont all 200.

## 5. No production publication

Production is still build `20261207-content04` with six-plus-six lessons and
the pre-correction player. The corrected build is staged as
`20261207-content05` for independent review; no production file, server
process or account data was changed.

Git records the two player patches, the updated shared card engine, the
sentence alignments and this report:

```text
patches/gl-card-resource-host.patch
patches/gl-card-resource-card-engine.patch
card-engine.glon
data/lexicon-additions.json (lessons alignments)
data/content05-corrections.json
```
