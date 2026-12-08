# Character data used by the active curriculum

This directory preserves the character-exploration data files for every unique
CJK character used by the 26 active lesson bundles (`fsi-01-day-01` …
`fsi-original-25-day-01`). The live application reads the same files from
`web/characters/data/<CODEPOINT>.json`; each file is copied here unchanged so
the corrected resources are versioned in Git.

## Provenance

- Stroke outlines and medians: **hanzi-writer-data 2.0.1**, the packaged
  **Make Me a Hanzi** graphics (Arphic Public License).
- Radicals, stroke counts and the Cantonese readings checked here:
  **Unicode Unihan** (Unicode License).
- Mandarin readings, decompositions and etymological notes: **Make Me a Hanzi**
  dictionary data (Unicode License).
- No etymology, mnemonic, decomposition or stroke path was written by hand.
  Where a source has no entry, the corresponding field stays `null` or empty.

## Deliberate exceptions

`佢` (U+4F62), `喺` (U+55BA), `啲` (U+5572), `咗` (U+5497) and `哋` (U+54CB)
are absent from Make Me a Hanzi / hanzi-writer-data 2.0.1. Their files therefore
keep `strokeData: false` with empty `strokes`/`medians`; the character panel
shows its explicit "stroke data unavailable" fallback with the Unihan radical,
stroke count and readings rather than inventing geometry. Unihan `kRSUnicode`
supplies the radicals (`亻`, `口`, `口`, `口`, `口`) and `kTotalStrokes`
confirms 6, 12, 11, 8 and 9 strokes.

Contextual Cantonese readings follow the lesson lexicon where they differ from
the Unihan default, for example 名 `meng2` (name), 呀 `aa3` (particle) and 生
`saang1` (in 先生). These are deliberate, not data defects.

The files here match the published `web/characters/data` set; when the
curriculum changes, add the missing files and rerun the CantoFont character
collection described in the integration README.

`makemeahanzi-graphics.txt` lists every character for which the Make Me a Hanzi
graphics source has stroke geometry. `tools/validate-content.py` uses it to
distinguish “no source stroke data” (an allowed, explicit fallback) from
“source data exists but the deployed drawing is missing” (a publication error).
