# Character data — GL-CHAR-1

Per-character files are loaded only when a learner selects a character.

## Sources and licensing

- Stroke order/outlines: `hanzi-writer-data` 2.0.1, derived from Make Me a Hanzi
  graphics. The graphics are distributed under the **Arphic Public License**
  (`vendor/ARPHICPL.TXT`). This project preserves the unaltered license file.
- Stroke animation runtime: `hanzi-writer` 3.7.3, **MIT** (`vendor/HANZI-WRITER-LICENSE.txt`).
  The minified runtime is loaded on demand from `vendor/hanzi-writer.min.js`.
- Metadata (radical, total strokes, Mandarin/Cantonese readings, variants):
  Make Me a Hanzi dictionary and the Unicode **Unihan** database. Unihan is
  covered by the Unicode License (`vendor/UNICODE-LICENSE.txt`).

## Cantonese coverage audit

`GL-CHAR-1A` checked AnimCJK and Rime Cantonese. AnimCJK (Arphic/LGPL) does not
contain 嚟, 冇, 喺, 㗎, 佢, 咗, 哋, 啲 or 嗰; Rime Cantonese (CC-BY-4.0/ODbL)
is a phonetic input schema and has no stroke geometry. Current published
curriculum coverage: 350 unique characters, 0 missing data files, 9 without
verified stroke geometry: 㗎佢冇咗哋啲喺嗰嚟. See `docs/GL-CHAR-1A.md`.

## Coverage limitation

`hanzi-writer-data` 2.0.1 covers 嘅, 火, 車, 站, 白, 雲, 機, 場. It does not
contain 嚟, 冇 or 喺. For those characters the UI shows verified Unihan metadata
(radical, stroke count, Mandarin/Cantonese readings) but explicitly reports that
verified stroke geometry, decomposition and etymology are unavailable.

No stroke geometry or historical etymology is generated or inferred by the
application or by the LLM. Component/formation notes from Make Me a Hanzi are
presented as structure and as a **Memory aid**, never as a verified historical
etymology; original simple memory aids may be stored in the `mnemonic` field.

## Cache / loading

The character script and a character JSON file are fetched only after the learner
selects a character. None are part of the initial application download. Future
optional AI educational notes belong in a separate cached field (`mnemonic`) and
must be labelled as a **Memory aid**, not as historical etymology.

## Simplified display

Character data is keyed by the character actually displayed. In simplified mode the
popover resolves the traditional character through `web/script-map.json` and loads
that simplified character's own verification data. See `docs/GL-CHAR-2B.md`.
