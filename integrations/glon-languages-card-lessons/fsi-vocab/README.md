# FSI vocabulary-first lessons (Cantonese)

Vocabulary-first conversions of the FSI *Cantonese Basic Course* (1970, public
domain, US Government) for the Glon Languages card player, continuing the
curriculum where the existing course stops: the foundation units cover FSI 1-4
and FSI 16 Session 1, and FSI 25-30 are complete. This tree adds FSI 5-15, FSI 16
Sessions 2-7 and FSI 17-24, which completes the course from FSI 1 to FSI 30.

All lessons here are **provisional**: the characters and Jyutping are this
conversion's (the FSI text is in Yale romanisation only), and most expressions
have no recording yet. They go to the classroom only after tutor review.

Design, coverage and test record: `docs/design/GL-LANG-CANTONESE-FSI-VOCAB.md`.

## Layout

| Path | What |
|---|---|
| `plans/fsiNN.py` | One FSI chapter: word table (characters, Jyutping, English, tutor notes) and its sessions, written card by card. |
| `plans/foundation_known.py` | What the learner already knows from the foundation units. |
| `tools/fsivocab.py` | Generator: plans to bundles, lexicon and curriculum overlays, narration text, recording queue. |
| `tools/make_narration.py` | English narration with Kokoro (offline). |
| `tools/check_narration.py` | Whisper check that each narration clip says its text. |
| `tools/make_characters.py` | Stroke and reading files for characters the base course lacks (run where the Unihan and Make Me a Hanzi sources are). |
| `tools/build_preview.py` | Merges the overlay into a copy of a preview tree, for testing. |
| `tools/test_fsi_lessons.py` | Static and browser checks of every card. |
| `overlay/` | Generated: bundles, lexicon and curriculum overlays, narration text, character files. |
| `narration-audio/` | Generated: Kokoro narration mp3s, their manifest and the Whisper record. |
| `recording-queue/` | Generated: one deduplicated list of what the tutor needs to record, and the questions for the tutor. |

## Rules the generator enforces

- A word is introduced (introduce + recall) before any sentence, listening or
  recall card uses it; foundation words and earlier chapters count as known.
- A recall prompt never contains the answer's characters.
- English narration never contains Chinese characters; Cantonese narration
  plays only on introduce and listening cards, and only the card's own clip, so
  narration cannot give an answer away.
- Audio is reused only when an existing Cantonese recording has exactly the
  card's text, or the lexicon entry for that word and reading has one. Characters
  with more than one reading never borrow a clip by text, and narration clips are
  never card audio. Nothing is synthesised in Cantonese: everything else goes to the tutor queue, and a
  listening card without a recording is left out until one exists.
- Each bundle stays under the reader's block limit (500 cells).
- A word already taught is never introduced again as new: the session reviews it
  (`s.review`), or, when the chapter teaches a further meaning, introduces it with
  `new_meaning=True` (narration then says "New meaning."). Set
  `FSI_LIST_REINTRODUCED=1` to list such cases instead of failing.
- Word tables are cumulative: a chapter's table includes the rows of every earlier
  chapter, so a word keeps the reading and gloss it was taught with unless the
  chapter overrides it.
- FSI 16 Session 1 sits after FSI 15 in the course, so its words count as known
  only from chapter 16 on.

## Plans

A plan defines `CHAPTER`, `WORDS` and `sessions(c, Session)`, and either `UNIT` (a new
unit, inserted in main-1 after the units before it) or `EXTENDS` (a unit id whose
lessons it appends to; `plans/fsi16.py` adds Sessions 2-7 to `unit-fsi-original-16`,
whose Session 1 is unchanged).

Tokens in sentences are space-separated. `字|jyut` picks a reading of a
single character, and `詞=lexId` picks a lexicon entry where a word has more than one.
A word used in a sentence must have been taught as that token: split a compound
when a particle comes between its parts (返 咗 工).

## Regenerate and test

```
python3 tools/fsivocab.py --base <preview tree>          # overlay/ and recording-queue/
python3 tools/fsivocab.py --base <preview tree> --check  # fail if committed output is stale
<venv>/python tools/make_narration.py --models <kokoro models>
<venv>/python tools/check_narration.py --models <models> --only-new
python3 tools/make_characters.py --src <char sources> --base <preview tree> --overlay overlay
python3 tools/build_preview.py --base <preview tree> --out <test tree> --build-id <id>
python3 tools/test_fsi_lessons.py <base url> <test tree> [--mobile] [--narration] [--lessons fsi-original-06]
```

The test covers every lesson the overlay adds or extends, in course order.

The base preview tree is the vocabulary-01 preview (`/var/tmp/glon-fsi-vocab-01-preview`
on the VPS), which is only read.
