# GL-CANTONESE-CONTENT-04 — Chapter 2 and character-resource repair

Date: 2026-12-07
Scope: content, character resources, audio and cache-version data only. No
application code, interpreter, teaching instruction, presentation or server
restart.

Build: **`20261207-content04`**
Live site: **https://canto.tungjung.nz/student/**
Staging: **https://127.0.0.1:9446/student/** and
**https://160.30.240.168:9446/student/** (basic auth `canto` / `test`).

Status: Chapter 2 installed, the character database completed for all active
characters, and the 12-lesson curriculum published to production on
2026-12-07.

---

## 1. Curriculum

Chapter 2 — **Meeting people** is a second unit under main unit 1 “Cantonese
Foundations”. Its six lessons keep stable lesson IDs and restart visible
numbering at 1:

| Lesson | Title | Cards |
|---|---|---|
| `fsi-02-day-01` | Lesson 1 | 18 |
| `fsi-02-day-02` | Lesson 2 | 24 |
| `fsi-02-day-03` | Lesson 3 | 23 |
| `fsi-02-day-04` | Lesson 4 | 26 |
| `fsi-02-day-05` | Lesson 5 | 27 |
| `fsi-02-day-06` | Lesson 6 | 29 |

The active curriculum now contains 12 lessons in order (Chapter 1 lessons
1–6, then Chapter 2 lessons 1–6). Chapter 1 content and every existing lesson
ID are unchanged apart from the two character-card metadata fixes described in
§4.

## 2. Lexical data

Required readings are present:

```text
咩 me1        呀 aa3        叫 giu3       名 meng2      小明 siu2 ming4
佢 keoi5      人 jan4       邊度 bin1 dou6
紐西蘭 nau2 sai1 laan4      香港 hoeng1 gong2
住 zyu6       喺 hai2       係 hai6
惠靈頓 wai6 ling4 deon6     奧克蘭 ou3 hak1 laan4
```

New entries: `w:名`, `w:咩名`, `w:小明`, `w:邊度人`, `w:紐西蘭`,
`w:紐西蘭人`, `w:香港人`, `w:住喺`, `w:惠靈頓`.

Existing entries updated contextually: 咩, 呀, 叫, 佢, 人, 邊度, 香港, 住,
喺, 係 and 奧克蘭. Per-character arrays were completed where the individual
character meaning is established; place-name characters carry empty glosses
rather than the whole-place meaning. No etymology or mnemonic was invented.

**Place-name variants reported, not substituted:** the existing 新西蘭
(`w:cm-12`, `san1 sai1 laan4`) and 威靈頓 (`w:cm-7`, `wai1 ling4 deon6`)
entries and recordings are left unchanged. The lessons use separate 紐西蘭
`nau2 sai1 laan4` and 惠靈頓 `wai6 ling4 deon6` entries with new recordings.

**Inherited ambiguity:** 太太 (`w:cm-119`) remains `taai3 taai2`; its reused
recording may realise `taai3 taai3`, as reported in content 03.

## 3. Audio

Twenty-two genuinely missing clips were generated through the existing Azure
pipeline (`tools/authoring/audio.py`):

```text
word-meng2  word-me1-meng2  word-siu2-ming4  word-bin1-dou6-jan4
word-nau2-sai1-laan4  word-nau2-sai1-laan4-jan4  word-hoeng1-gong2-jan4
word-zyu6-hai2  word-wai6-ling4-deon6
fsi-02-01-p1
fsi-02-02-p1  fsi-02-02-p2
fsi-02-03-p1  fsi-02-03-p2  fsi-02-03-p3  fsi-02-03-p4
fsi-02-04-p1  fsi-02-04-p2  fsi-02-04-p3
fsi-02-05-p1  fsi-02-05-p2  fsi-02-05-p3
```

Every empty target audio field in Lessons 7–12 resolves through a manifest
alias pointing at a clip whose text matches the target. Existing recordings
are reused where the expression and contextual pronunciation match.

## 4. Character resources

An audit of the 12 active lesson bundles found **43 unique CJK characters**.
Nine had no character file at all and were imported from the existing Make Me
a Hanzi / hanzi-writer-data 2.0.1 graphics and dictionary sources:

```text
姐 姓 對 小 惠 李 趙 陳 黃
```

The cause of “Character data unavailable” for 姓 was a missing
`web/characters/data/59D3.json`. The same gap affected 姐, 對, 小, 惠, 李, 趙,
陳 and 黃.

Two long-standing characters, 佢 and 喺, are absent from Make Me a Hanzi /
hanzi-writer-data 2.0.1. Their files keep `strokeData: false` with empty
`strokes`/`medians`; Unihan `kRSUnicode` and `kTotalStrokes` supply the
radicals (亻, 口) and confirm 6 and 12 strokes. The panel shows its explicit
stroke-data fallback instead of inventing geometry. No etymology, mnemonic,
decomposition or stroke path was written by hand.

Two Chapter 1 character cards had an empty lexical reference
(`character "我" ""`, `character "姓" ""`, `character "係" ""`,
`character "唔" ""`), so the explorer could not be opened from them. They now
reference the existing lexicon entries. This is a metadata fix only; no card
was added, removed or reordered.

The CantoFont subset was regenerated for the new characters (576 glyphs,
570 characters, 333,256 bytes,
sha256 `c4e0c89ee5251ff7ac8a7d6df14f2117d616dc3cbe39f9ff4d2ceb1ca1cc526c`)
and the `?v=` token was bumped.

## 5. Verification

Harness and logs:

```text
/var/tmp/acct-r4-jsdom/content04-check.js        /var/tmp/fsi-content04-check-final.log
/var/tmp/acct-r4-jsdom/char-verify.js            /var/tmp/fsi-content04-char-verify.log
/var/tmp/acct-r4-jsdom/content04-prod-check.js   /var/tmp/fsi-content04-prod-check.log
/var/tmp/acct-r4-jsdom/content04-prod-char.js    /var/tmp/fsi-content04-prod-char.log
/var/tmp/acct-r4-jsdom/content04-prod-audio.js   /var/tmp/fsi-content04-prod-audio.log
```

Staging: **43 PASS, 0 FAIL**. The 12-lesson order, Chapter 2 title and
numbering 1–6, required readings, character-gloss policy, every card in
Lessons 7–12 (`18/18`, `24/24`, `23/23`, `26/26`, `27/27`, `29/29`), every
audio reference/file and the 11 character-file checks passed. Browser
console/page errors: none.

Character exploration in the browser: 11/11 PASS. The nine imported characters
render stroke animation; 佢 and 喺 render the explicit metadata-only fallback,
not “Character data unavailable”. The four Chapter 1 character cards whose
lexical reference was filled in were also opened on production (我, 姓, 係,
唔): 4/4 PASS.

Production: **45 PASS, 0 FAIL** plus **11/11** character-exploration checks and
six representative real-playback checks. The live 12-lesson curriculum,
Chapter 2 labels, lexicon, all Week 2 cards and audio files were verified at
`https://canto.tungjung.nz/student/`.

## 6. Production publication

Published on 2026-12-07. Pre-publication backup:

```text
/home/graham/glon-languages/backups/gl-languages-content04-20261207T211835Z/
  web.tar.gz                    73M  (verified)
  publishing-content.tar.gz     24M  (verified)
  SHA256SUMS
```

Only content, character data, lexicon, audio, font and cache-version metadata
changed. `host.js`, `student/app.js`, `student/cloud.js`, `register-sw.js`,
`learner.js`, `scheduler.js` and `card-engine.glon` are byte-identical before
and after; the accounts API cache bypass and the `cloud.js` script tag were
preserved. The backend was not restarted.

Preserved: the cloud row `fsi-01-day-01` remains `completed: 1`,
`last_slide: 15`, version 9; stable lesson IDs and earlier progress are
untouched.

Git: content and character resources committed as
`4b95055` (`content(fsi-02): add Chapter 2 lessons and character resources`);
this report and the release tag follow in a documentation commit.
