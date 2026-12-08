# GL-CANTONESE-FSI16-01 — FSI original Lesson 16, Session 1

Date: 2026-12-08
Scope: one intermediate lesson and its resources. No application code,
interpreter, presentation, server configuration or production change.

Build label: **`20261208-fsi16-01` (prepared, not published)**
Staging copy: **`/var/tmp/glon-fsi-fsi16-stage`**
Integrated accounts staging (`:9456`) and production were not changed.

---

## 1. Chapter and numbering

The chapter is adapted from the original **FSI Cantonese Basic Course, Volume
2, Lesson 16**.

| Item | Value |
|---|---|
| Chapter title | **FSI 16 — Talking about past activities** |
| FSI source lesson | Volume 2, Lesson 16 |
| Glon curriculum unit | `unit-fsi-original-16` |
| Daily chapter position | Chapter 5 (computed from curriculum order) |
| Lesson | `fsi-original-16-day-01` |
| Lesson label | **Session 1** |

The FSI source number is kept in the chapter title and in curriculum metadata
(`sourceCourse`, `sourceLessonNumber`). It is not used as the daily Glon lesson
number. The daily chapter number comes from the chapter’s position in the
curriculum; the lesson label is `Session 1`.

The chapter is marked `level: intermediate`, `entryPoint: true` and
`intendedEntryFrom: Mango Cantonese completion`. The existing 24 beginner
lessons are unchanged; the curriculum now has 25 lessons in five chapters.

Only this first session has been prepared. No later sessions or placeholder
lessons were generated.

## 2. Lesson

`fsi-original-16-day-01.glon` — “What did you do yesterday?”

```text
cards        41
introduce    19
listen        6
recall       10
explain       5
build         1
```

Target-bearing cards: 36, all with Jyutping. Recall cards: 10, all with
complete answer audio.

The lesson teaches past-time expressions with 琴日, 今日 and 聽日, asks where
someone went and what they did, and practises 過海, 屋企, 打麻雀, 打牌,
睇戲, 睇電視 and 游水. It includes the point that Cantonese can use the
ordinary verb form with 琴日 without adding 咗 merely because the activity is
past.

## 3. Contextual readings

All 13 supplied readings match the lexicon. **No reading disagreements.**

```text
琴日 kam4 jat6     今日 gam1 jat6     聽日 ting1 jat6
過海 gwo3 hoi2     做 zou6           咩嘢 me1 je5
屋企 uk1 kei2      打麻雀 daa2 maa4 zoek3
打牌 daa2 paai2    睇戲 tai2 hei3     睇電視 tai2 din6 si6
游水 jau4 seoi2    咗 zo2
```

Notes:

- `聽日` is `ting1 jat6` (tomorrow), distinct from `聽` `teng1` (to hear).
- `咗` is `zo2`; the lesson explains it but deliberately does not require it
  for a past-time sentence.
- The new compound `過海` uses `gwo3` “to cross”, distinct from the existing
  comparative-marker entry `w:過`.

New entries:

```text
w:琴日  w:過海  w:做  w:咩嘢  w:做咩嘢  w:喺屋企
w:打麻雀  w:打牌  w:睇戲  w:睇電視  w:游水
```

`喺屋企` is an explicit lexical chunk so the build card
`["我" "琴日" "喺屋企" "打麻雀"]` resolves each tile.

Twenty-two phrase alignments were added for the sentence cards.

## 4. Audio

Nineteen TTS clips were generated through the existing Azure pipeline:

```text
word-kam4-jat6              word-gwo3-hoi2
word-zou6                   word-me1-je5
word-zou6-me1-je5           word-hai2-uk1-kei2
word-daa2-maa4-zoek3        word-daa2-paai2
word-tai2-hei3              word-tai2-din6-si6
word-jau4-seoi2

fsi16-s01 你琴日去邊度呀？
fsi16-s02 我琴日過海。
fsi16-s03 你琴日做咩嘢呀？
fsi16-s04 我琴日喺屋企打麻雀。
fsi16-s05 我琴日去睇戲。
fsi16-s06 我琴日喺屋企睇電視。
fsi16-s07 我琴日去游水。
fsi16-s08 我聽日去游水。
```

Existing clips were reused for 今日, 聽日, 屋企, 咗, 去, 喺, 我, 你,
邊度 and 呀. Audio binaries remain in the staging `web/audio` directory and
are not versioned in Git, as in previous passes.

## 5. Character resources and font

The 25 active lesson bundles use **93 unique CJK characters**. Ten character
files were created for this lesson:

```text
做 嘢 戲 打 游 牌 琴 視 雀 麻
```

`咗` (U+5497) had an empty radical; Unihan `kRSUnicode` supplies 口 and
`kTotalStrokes` confirms 8 strokes. It remains metadata-only, like 佢, 喺 and
啲, because Make Me a Hanzi / hanzi-writer-data 2.0.1 has no stroke geometry
for it.

This pass also completed the versioned active character set: **35 active
character files were absent from Git** after the previous content pass, even
though they existed in staging. All 93 active files are now committed,
including the 10 new Lesson 16 files and `咗`.

The CantoFont subset was rebuilt for the new characters:

```text
chars       589
glyphs      595
bytes       347,620
sha256      77e8880c6f1c56eebe44273d0a11bc1b6e778aa28755c25bb82ee24284f3f98a
```

The unpublished stage’s `web/style.css` font cache token was not bumped;
publication must update the `?v=` token.

## 6. Validation

Command:

```sh
cd /var/tmp/glon-fsi-fsi16-stage
python3 tools/validate-content.py --content web \
  --source-index tools/makemeahanzi-graphics.txt \
  --base-url http://127.0.0.1:9948
```

Result:

```text
lessons: 25  cards: 661  audio: 161  characters: 93
findings: 8  errors: 0
      8  missing_source_data
```

The eight informational findings are expected:

```text
4 character_decomposition_missing
4 character_source_geometry_absent   (佢, 喺, 啲, 咗)
```

The HTTP run used a temporary loopback static server rooted at the prepared
`web/` directory. Every character, audio, bundle, lexicon and manifest URL
resolved with **0 errors**; the server was stopped afterwards. No staging or
production listener was used.

Lesson audit:

```text
cards                            41
target-bearing cards             36
target-bearing with Jyutping     36
recall cards                      10
recall cards with complete audio  10
```

The validator prints the copied application shell’s build token
(`20261208-srs5`). The content pass itself is labelled `20261208-fsi16-01`;
it has not been deployed, so no application cache version was bumped.

## 7. Preserved in Git

- `lessons/fsi-original-16/fsi-original-16-day-01.glon`
- `lessons/fsi-original-16/README.md` (source numbering and scope)
- `curriculum/clean-curriculum.json` and `data/curriculum-additions.json`
  (Chapter 5 / `unit-fsi-original-16`, 25-lesson curriculum)
- `data/lexicon-additions.json` (11 new entries and 22 alignments)
- `data/fsi16-01-corrections.json` (this pass’s record)
- `characters/data/` (all 93 active character files, including 35 previously
  unversioned active files)
- `tools/canto-font-chars.txt` and `tools/canto-font-subset.sha256`

## 8. Not changed

- No application code, interpreter, presentation, service worker or server
  configuration.
- The integrated accounts staging application at `:9456`, its database and the
  concurrent persistence review were not touched.
- Nothing was published to production.
- Remaining FSI Lesson 16 sessions were not generated.
