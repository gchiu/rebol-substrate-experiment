# GL-CANTONESE-CONTENT-02 — lesson installation report

Date: 2026-12-07
Scope: staging content only. No application code, interpreter, teaching
instruction or production change.

Build: **`20261207-content02`**
Live site: **https://canto.tungjung.nz/student/**
Staging: **https://127.0.0.1:9446/student/** and
**https://160.30.240.168:9446/student/** (basic auth `canto` / `test`).

Status: both lessons installed, verified and published to production on
2026-12-07. Content-only deployment; application code is unchanged.

---

## 1. Lessons installed

### `fsi-01-day-01` — Hello and goodbye

Replaced with the supplied revised content. The stable lesson ID is unchanged.
21 cards:

```text
你, 好, 你好, explanation, listen 你好, recall 你好,
早晨, explanation, listen 早晨, recall 早晨,
再見, explanation, listen 再見,
character 你好, character 早晨, character 再見,
listen 早晨, recall 早晨, recall 你好, recall 再見,
closing explanation
```

The lesson title and objective are the supplied revised values.

### `fsi-01-day-02` — My surname

Created as `web/bundles/fsi-01-day-02.glon`. 26 cards, exactly as supplied:
greeting recall, 我, 姓, 陳/黃/趙, 我姓陳/黃/趙 introductions, builds, recalls,
two character cards, pattern explanation, review recalls and a goodbye.

Curriculum order:

```text
unit-greetings
  fsi-01-day-01  Hello and goodbye
  fsi-01-day-02  My surname
```

No additional cards were generated.

## 2. Lexical corrections

Per-character glosses were corrected across the existing lexical entries:

```text
你  you
好  good; well, in this context
早  early
晨  morning
再  again
見  see
```

The distinct `hou3` reading of 好 keeps `to like; be fond of`; the correction
applies to the `hou2` contexts. The whole-word glosses are unchanged.

`w:趙` was added because the lesson uses 趙 with `word-ziu6` but the staging
lexicon had no entry:

```json
{
  "id": "w:趙",
  "traditional": "趙",
  "simplified": "趙",
  "jyutping": "ziu6",
  "gloss": "Chiu (surname)",
  "pos": "proper-noun",
  "audio": "word-ziu6",
  "characters": [{"char": "趙", "jyutping": "ziu6", "gloss": "Chiu (surname)"}]
}
```

Character data corrections:

- `晨` reading changed from `san4!` to `san4` in
  `characters/data/6668.json` and in the `canto-fo-8` character array.
- `再` (`518D.json`) unsupported “two fish …” etymology removed; decomposition
  `⿱一冉` and stroke data retained.
- `早` (`65E9.json`) unsupported “first rays …” etymology removed; decomposition
  `⿱日十` and stroke data retained.
- No replacement etymology or mnemonic was invented. The character popovers
  show “Component structure not documented” for 早/再 where the historical
  explanation was removed.

`data/lexicon-additions.json` and
`data/content02-corrections.json` preserve the changed entries.

## 3. Audio validation

Every explicit audio reference was checked against the manifest text and file:

```text
word-nei5      你          exists
word-hou2      好          exists
fsi-01-01-1    你好！       exists
canto-first-greeting-1  早晨！  exists
fsi-01-01-p3   再見！       exists
word-ngo5      我          exists
word-sing3     姓          exists
word-can4      陳          exists
word-wong4     黃          exists
word-ziu6      趙          exists
fsi-01-02-p1   我姓陳。      exists
fsi-01-02-p2   我姓黃。      exists
fsi-01-02-p3   我姓趙。      exists
```

The supplied Lesson 2 leaves three target-audio fields empty for 我姓趙
(`introduce`, `build`, `recall`). The existing `fsi-01-02-p3` recording is
exactly `我姓趙。`; two manifest aliases wire the empty target fallbacks to that
file:

```text
"我姓趙。" -> fsi-01-02-p3
"我姓趙"   -> fsi-01-02-p3
```

No new synthesis was required: all intended sentence and word recordings
already exist and match their text. No audio file was overwritten or
regenerated.

## 4. Verification

Harness: `/var/tmp/acct-r4-jsdom/content02-check.js`
Log: `/var/tmp/fsi-content02-check.log`

Actual browser checks in the staging student app:

- Build `20261207-content02`; curriculum order exactly day-01 then day-02.
- Lesson 1: goals, `Slide 1 of 21`, completion; audio playback for 你, 你好,
  早晨 and 再見; character cards 14–16; 早/晨 popup glosses `early`/`morning`;
  再/見 popup glosses `again`/`see`.
- Lesson 2: `Slide 1 of 26`, completion; audio playback for 我 and 趙; 我姓趙
  audio fallback resolves to `fsi-01-02-p3`; character cards for 我 and 姓.
- Lexicon: corrected per-character glosses, `w:趙`, and 晨 `san4` verified
  from the served `lexicon.json`/character data.
- Character data: 再/早 etymology absent, decomposition retained; 晨 reading
  `san4`.
- Audio manifest aliases and p3 text verified.
- Existing SRS item `fsi-01-day-01:lex:w:你好` remained in the learner profile.
- No browser errors.

All checks passed.

## 5. Preservation and scope

- Stable lesson IDs: `fsi-01-day-01` retained; `fsi-01-day-02` added.
- Existing learner history remains keyed by the stable lesson ID; no progress
  record was deleted.
- Staging lexicon, character data and audio manifest were updated in place;
  all previous lexicon entries, character files and audio files remain.
- Staging `data/publishing/content/student/curriculum.json` and
  `content/bundles/` were updated to match the web preview.
- No application code, ordered-card engine, presentation patch, interpreter or
  production file was changed.

## 6. Production publication

Published to **https://canto.tungjung.nz/student/** on 2026-12-07.

Live build: **`20261207-content02`**. The build string and service-worker
cache version were bumped for invalidation; application files are unchanged
(verified hashes for `host.js`, `student/app.js`, `style.css`,
`student/style.css` and `card-engine.glon` are identical before and after).

Deployed content:

- `web/bundles/fsi-01-day-01.glon` (21 cards, misplaced recall removed)
- `web/bundles/fsi-01-day-02.glon` (26 cards)
- two-lesson curriculum
- corrected lexicon (`w:趙`, per-character glosses)
- `characters/data/6668.json`, `518D.json`, `65E9.json`
- audio manifest aliases for `我姓趙`
- matching `data/publishing/content` files

Pre-deployment backup:

```text
/home/graham/glon-languages/backups/gl-languages-content02-20261207T201229Z/
  web.tar.gz                    72M  (verified)
  publishing-content.tar.gz     23M  (verified)
  SHA256SUMS
```

Live verification: `/var/tmp/fsi-content02-prod-check.log` — 37 PASS, 0 FAIL.
Both lessons opened and completed on the live site; audio, character data,
lexicon corrections and the audio alias were verified. The accounts backend
was not restarted. The existing cloud row for `fsi-01-day-01` remained
`completed: 1`, `last_slide: 15`, version 9; stable lesson IDs and learner
progress are preserved.

Approval: publication was explicitly requested by the operator.
