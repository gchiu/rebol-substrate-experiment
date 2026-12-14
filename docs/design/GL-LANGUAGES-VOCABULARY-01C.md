# GL-LANGUAGES-VOCABULARY-01C — constructed-answer Jyutping audit and validation

> **Deployment URL update (2026-12-14):** browser-facing development/evaluation URLs follow standing policy §1.1 of `docs/GLON-LANGUAGES-RELEASE-POLICY.md` — only trusted HTTPS on `https://preview.canto.tungjung.nz/experimental/vocabulary-01/...`; raw IPs and non-standard ports are internal loopback backends, not teacher/student URLs. `learn.tungjung.nz` is production-only.

> Teacher-facing review facility for the 209 flagged entries:
> `GL-LANGUAGES-PRONUNCIATION-REVIEW-01.md` (build `20261214-vocab-01d`).

Date: 2026-12-14
Branch: `vocabulary-01`
Build / course release id: `20261214-vocab-01c`
Scope: isolated vocabulary preview only; shared preview (9466), live pilot-10
classroom/SQLite (9470/9476), runtime and canonical lesson source unchanged.
No other lessons were converted or modified.

## 1. Reported defect

Normal track slide 50 of 61 (fast track slide 42 of 53) has target:

```text
雖然佢好勤力讀書，但係佢畢唔到業。
```

Before this correction its rendered Jyutping was:

```text
seoi1 jin4 keoi5 hou2 kan4 lik6 syu1 daan6 hai6 keoi5 m4 dou3
```

It omitted **duk6** (讀), **bat1** (畢), **jip6** (業) and used **dou3** for
到. The required reading is:

```text
seoi1 jin4 keoi5 hou2 kan4 lik6 duk6 syu1, daan6 hai6 keoi5 bat1 m4 dou2 jip6.
```

The vocabulary-bank entry for 畢唔到業 also incorrectly listed
`bat6 m4 dou2 jip6` instead of `bat1 m4 dou2 jip6`.

## 2. Pipeline investigation and root cause

The lesson text, English meaning and audio for the constructed answer were
present and correct, but the **word-level alignment generator** introduced the
Jyutping defect:

1. `build_vocabulary_preview.py` tokenizes each target with a greedy
   longest-match dictionary built from non-sentence lexicon entries
   (`build_dictionary()` skips `pos == "sentence"`).
2. Words missing from that word lexicon (`怕`, `讀書`, `畢唔到業`,
   `結咗婚`, `好多`, `每晚`, `三年` had no entries) became `lexId: ""` "other"
   tokens.
3. `alignment_for()` only checked that token surfaces concatenated to the
   target; it did not require every Han character to have a lexicon reading.
   The host decorates `.lex[data-lex-id]` spans and builds card Jyutping from
   those spans, so unlexiconized Han characters were silently omitted from
   Jyutping.
4. `到` in the lexicalized base word `w:到` is `dou3`; in the potential
   complement `畢唔到業` the context reading is `dou2`. There was no compound
   word entry to supply the context reading.
5. Tone data also disagreed across sources: the sentence lexicon entry
   `w:雖然佢好勤力讀書，但係佢畢唔到業。`, the canonical lesson explanation,
   the narration cue, the vocabulary-bank gloss list and the evaluation-page
   table had `bat6`, while the same entry's `characters` array and the
   per-character data had `bat1`. There was no automated cross-check.

## 3. Pipeline fixes

### 3.1 Content records

- Corrected vocabulary-bank entry for 畢唔到業 to `bat1 m4 dou2 jip6` in
  `fsi-original-25-day-01-selection.json` and the evaluation landing page.
- Added preview lexicon word entries with complete character arrays:
  `w:怕` (paa3), `w:讀書` (duk6 syu1), `w:畢唔到業` (bat1 m4 dou2 jip6),
  `w:結咗婚` (git3 zo2 fan1), `w:好多` (hou2 do1), `w:每晚` (mui5 maan5),
  `w:三年` (saam1 nin4), in addition to 01B's `w:練` (lin6).
  No isolated word audio is claimed for these entries (`audio: ""`).
- Updated sentence lexicon entry `w:雖然佢好勤力讀書，但係佢畢唔到業。`
  from `bat6` to `bat1`.
- Added `textCorrections` for the canonical explanation line and narration cue
  `keoi5 … bat6 m4 dou2 jip6.` → `keoi5 … bat1 m4 dou2 jip6.`
- 01B slide 39 correction (`…每日都練習。` + new audio
  `fsi25c-s-7eb64cceb6`) is retained; short-form `練` keeps `w:練` → `lin6`.

### 3.2 Builder fail-fast validation

`build_vocabulary_preview.py` now refuses to build when:

- any Han character in a target has no lexId/lexicon reading;
- a token's surface Han-character count does not equal the syllable count of
  its lexicon word;
- a syllable lacks a valid Cantonese tone number 1-6;
- a word's `characters` list disagrees with its surface characters or its
  `jyutping` syllables;
- the gloss-only vocabulary bank disagrees with the resolved lexicon entry;
- a lexicon update target is missing.

It generates word-level alignment only after all characters are covered and
validated, and resolves gloss-only readings from the lexicon rather than
trusting an unchecked literal. Bundles regenerated at build 01C:

- normal: 61 cards, hash `e45e98d2`
- fast: 53 cards, hash `3a3ff2d1`

### 3.3 Automated Jyutping validator

New tool:
`integrations/glon-languages-card-lessons/tools/validate_jyutping.py`.

It validates:

- alignment existence, target match and token-surface concatenation;
- **missing characters**: every Han character in a target must be covered by a
  token with a lexicon entry and reading;
- **missing syllables / character-to-syllable alignment**: surface character
  count vs syllable count per token and for the whole target;
- **tone syntax**: every syllable must end in tone 1–6;
- **incorrect tone numbers wherever reliable pronunciation data is available**:
  word `characters` arrays vs word Jyutping, sentence lexicon entries vs
  word-level aligned readings, preview `lexiconUpdates`/`lexiconAdditions`, and
  authoring `required_readings` records; contextual sentence tone differences
  are reported as review candidates rather than mislabelled as hard failures;
- English meaning presence and exact sentence-gloss agreement where a sentence
  lexicon entry exists;
- target/word audio manifest text, documented spelling variants, audio file
  presence, and target-language narration text/manifest agreement.

`audit_vocabulary_lesson.py` now delegates to this validator and prints
`AUDIT_OK` only when the prototype lesson is clean. The validator can also run
with `--all-lessons` for the wider curriculum.

## 4. Constructed-answer audit

All 61 normal and 53 fast prototype cards (82 target-bearing cards across the
two tracks) were audited for Chinese characters, Jyutping, English meaning and
audio.

Five normal constructed answers (and their five fast equivalents) had missing
lexicon tokens/Jyutping before this fix:

| Normal / Fast | Target | Missing/wrong before | Fixed reading / result |
|---|---|---|---|
| 48 / 40 | 雖然佢識講廣東話，但係佢好怕講。 | 怕 omitted | `paa3` via `w:怕` |
| 50 / 42 | 雖然佢好勤力讀書，但係佢畢唔到業。 | 讀, 畢, 業 omitted; 到 dou3; sentence entry bat6 | `duk6 syu1 … bat1 m4 dou2 jip6` via `w:讀書`, `w:畢唔到業`; sentence entry corrected |
| 52 / 44 | 雖然佢已經結咗婚，但係佢仲有好多女朋友。 | 結, 婚 omitted | `git3 zo2 fan1` via `w:結咗婚`; `好多` also gets `w:好多` (`hou2 do1`) |
| 54 / 46 | 雖然我學咗三年廣東話，但係有時仲係聽唔明。 | 年 omitted | `saam1 nin4` via `w:三年` |
| 61 / 53 | 雖然我返工好忙，但係我每晚都聽廣東話。 | 每 omitted | `mui5 maan5` via `w:每晚` |

The remaining constructed-answer targets passed the character/reading/English/
audio checks (with 01B's corrected slide 39 reading included). Every target
audio recording exists and its manifest text matches the target; all English
meanings are present and agree with the exact sentence lexicon entries where
present. The only documented audio-text variant remains `瞓唔著`/`瞓唔着`
(`word-fan3-m4-zoek6`), previously accepted as a spelling variant of the same
spoken word.

Audit/validator output on the prototype:

```text
fsi-original-25-day-01: 61 cards audited
fsi-original-25-day-01-fast: 53 cards audited
NOTE ... documented audio variant ...
AUDIT_OK: source text, alignment, lexicon/Jyutping and audio manifest consistent
JYUTPING_VALIDATION_OK
```

## 5. Wider FSI curriculum impact

`validate_jyutping.py --all-lessons` was run across the preview copy's 70
lessons / 1,354 target cards:

- **No missing-character, missing-syllable, character-to-syllable count,
  alignment-surface or tone-syntax errors** were found in the wider lessons
  once the prototype lesson was fixed. The silent-omission defect came from
  this prototype's new word-level tokenizer; existing FSI lessons use
  phrase/sentence-level lexicon entries and do not drop characters.
- The wrong `bat6` was present only in FSI 25 Session 1 records (`bat6` occurs
  once in the source data/lexicon-additions and is now corrected in the
  isolated preview lexicon copy).
- **209 sentence lexicon entries** across the preview have sentence Jyutping
  that differs from their stored base per-character readings. Many are
  legitimate contextual tone changes (for example 餓餓哋 `ngo6 ngo2 dei2`,
  咁 `gam2`, 聽 `teng1`), so these are emitted as review candidates, not hard
  failures; native review remains required where context readings are not
  authoritative.
- Unrelated pre-existing audit findings outside FSI 25-01: 12 missing word-audio
  manifest entries in foundational `fsi-04-day-05/06` (`零二一`, `三五八`,
  `六七九四` audio ids `fsi-04-seq-*`) and one missing alignment for
  `fsi-original-16-day-01` slide 21. They were not modified in this isolated
  vocabulary change.

## 6. Verification

- `tools/test_constructed_answers.js` → `CONSTRUCTED_ANSWERS_OK`:
  - evaluation bank table shows 畢唔到業 `bat1 m4 dou2 jip6`;
  - normal card 31 vocabulary-bank explanation shows
    `畢唔到業 (bat1 m4 dou2 jip6)`;
  - normal slide 50 and fast slide 42 targets render
    `seoi1 jin4 keoi5 hou2 kan4 lik6 duk6 syu1 daan6 hai6 keoi5 bat1 m4 dou2 jip6`
    with audio `fsi25c-s-833d72de75`;
  - slides 48/52/54/61 now include `paa3 gong2`, `git3 zo2 fan1`,
    `saam1 nin4`, `mui5 maan5` respectively.
- `tools/validate_jyutping.py --lesson ...` → `JYUTPING_VALIDATION_OK`.
- `tools/audit_vocabulary_lesson.py` → `AUDIT_OK`.
- `tools/test_vocabulary_correction.js` (01B) and
  `tools/test_vocabulary_preview.js` expected to remain passing on 01C.

Preview remains at the same authenticated HTTPS URLs, now build
`20261214-vocab-01c`:

- `https://preview.canto.tungjung.nz/experimental/vocabulary-01/evaluation/`
- `https://preview.canto.tungjung.nz/experimental/vocabulary-01/student/?lesson=fsi-original-25-day-01&track=normal`
- `https://preview.canto.tungjung.nz/experimental/vocabulary-01/student/?lesson=fsi-original-25-day-01&track=fast`

Cumulative player/deployment patch:
`integrations/glon-languages-card-lessons/vocabulary/player-vocab-01c.patch`.
