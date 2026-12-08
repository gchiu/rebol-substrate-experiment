# GL-CANTONESE-INTERMEDIATE-01 — FSI 25 upper-intermediate entry

Date: 2026-12-08
Scope: one upper-intermediate lesson, resources and a separate preview.
No application code, teaching functionality, production publication or
integrated-staging change.

Build label: **`20261208-fsi25-01` (prepared, not published)**
Prepared stage: **`/var/tmp/glon-fsi-intermediate-stage`**
Preview: **https://160.30.240.168:9466/student/** — basic auth `canto` / `test`

---

## 1. Separate entry pathway

FSI 25 is a separate main unit, not a chapter appended to the beginner
pathway.

| Item | Value |
|---|---|
| Main unit | **Upper-Intermediate Cantonese** (`main-2`) |
| Chapter title | **FSI 25 — Complex conversational patterns** |
| FSI source | Cantonese Basic Course, Volume 2, Lesson 25 |
| Glon unit | `unit-fsi-original-25` |
| Lesson | `fsi-original-25-day-01` |
| Lesson label | **Session 1** |
| Prerequisites | none |
| Requires completion | no |

The FSI source lesson number 25 is kept in the chapter title and metadata
(`sourceCourse`, `sourceLessonNumber`). It is not used as the daily Glon lesson
number. The chapter is Chapter 1 of the separate upper-intermediate main unit.

The existing beginner main unit and its 25 lessons are unchanged. The
curriculum now has 26 lessons in two main units.

Only Session 1 has been prepared. No later FSI Lesson 25 sessions or
placeholders were generated.

## 2. Lesson

`fsi-original-25-day-01.glon` — “Although... still...”

```text
cards        40
introduce    19
listen        8
recall        7
explain       6
```

Target-bearing cards: 34, all with Jyutping. Recall cards: 7, all with complete
answer audio.

The lesson concentrates on listening and spoken repetition. It teaches
`雖然 … 但係 …` contrast, `仲係` continuation despite difficulty, and the
situations “busy but practising”, “raining but still going out”, “studied for
two years but still not understanding”, and “unwell but still going to work”.

## 3. Readings

All 11 supplied readings match the lexicon. **No reading disagreements.**

```text
雖然 seoi1 jin4     但係 daan6 hai6    仲係 zung6 hai6
忙 mong4            每日 mui5 jat6      練習 lin6 zaap6
落雨 lok6 jyu5      出去 ceot1 heoi3   有時 jau5 si4
舒服 syu1 fuk6      返工 faan1 gung1
```

Notes:

- `但係` and `落雨` already existed with the supplied readings.
- `好` in `我好忙` uses the adverb reading `hou2`, selected explicitly in the
  sentence alignments rather than the `hou3` “to like” entry.
- `仲係` is used for “still / nevertheless” and is not reduced to `仲`.

New entries:

```text
w:雖然  w:仲係  w:忙  w:每日  w:練習  w:練習廣東話
w:出去  w:有時  w:舒服  w:返工  w:學  w:兩年  w:唔舒服
```

Twenty-eight phrase alignments cover the sentence and clause targets.

## 4. Audio

Twenty-six TTS clips were generated through the existing Azure pipeline:

```text
word-seoi1-jin4              word-zung6-hai6
word-mong4                   word-mui5-jat6
word-lin6-zaap6              word-lin6-zaap6-gwong2-dung1-waa2
word-ceot1-heoi3             word-jau5-si4
word-syu1-fuk6               word-faan1-gung1
word-hok6                    word-loeng5-nin4
word-m4-syu1-fuk6

fsi25-s01 雖然我好忙，但係我每日都練習廣東話。
fsi25-s02 我好忙。
fsi25-s03 雖然我好忙
fsi25-s04 我每日都練習廣東話。
fsi25-s05 今日落雨。
fsi25-s06 我哋仲係想出去。
fsi25-s07 雖然今日落雨，但係我哋仲係想出去。
fsi25-s08 我學咗兩年廣東話。
fsi25-s09 有時仲係聽唔明。
fsi25-s10 雖然我學咗兩年廣東話，但係有時仲係聽唔明。
fsi25-s11 佢唔舒服。
fsi25-s12 佢仲係返工。
fsi25-s13 雖然佢唔舒服，但係佢仲係返工。
```

Existing clips were reused for `但係`, `落雨`, `想`, `今日`, `我哋`, `咗`,
`廣東話`, `聽唔明`, `都`, `我`, `好` and `佢`. Audio binaries remain in the
staging `web/audio` directory and are not versioned in Git.

## 5. Character resources and font

The 26 active lesson bundles use **115 unique CJK characters**. Twelve
character files were created for this lesson:

```text
仲 學 工 忙 時 服 每 練 習 舒 返 雖
```

`哋` (U+54CB) had an empty radical; Unihan `kRSUnicode` supplies 口 and
`kTotalStrokes` confirms 9 strokes. It remains metadata-only, joining `佢`,
`喺`, `啲` and `咗` as the five no-geometry exceptions.

This pass also completed the versioned active character set: 22 active files
were absent from Git. All 115 active character files are now committed.

The CantoFont subset was rebuilt:

```text
chars       606
glyphs      612
bytes       359,588
sha256      d524938ecd73641b7eb7800b3e15db64b2e47c22fb4eff11d33e6c3bd530236e
```

The preview’s `web/style.css` font cache token was not bumped; publication must
update the `?v=` token.

## 6. Validation

Command:

```sh
cd /var/tmp/glon-fsi-intermediate-stage
python3 tools/validate-content.py --content web \
  --source-index tools/makemeahanzi-graphics.txt \
  --base-url http://127.0.0.1:9949
```

Result:

```text
lessons: 26  cards: 701  audio: 180  characters: 115
findings: 10  errors: 0
     10  missing_source_data
```

The ten informational findings are expected:

```text
5 character_decomposition_missing
5 character_source_geometry_absent   (佢, 喺, 啲, 咗, 哋)
```

The HTTP run used a temporary loopback static server rooted at the prepared
`web/` directory. Every character, audio, bundle, lexicon and manifest URL
resolved with **0 errors**; the server was stopped afterwards.

Lesson audit:

```text
cards                            40
target-bearing cards             34
target-bearing with Jyutping     34
recall cards                      7
recall cards with complete audio   7
```

## 7. Preview

The preview is a separate Caddy process under the user unit
`glon-fsi-preview.service`, serving a hard-linked copy of the prepared web
root. It does not touch the accounts staging on `:9456`.

```text
URL         https://160.30.240.168:9466/student/
Auth        canto / test
Service     glon-fsi-preview.service
Root        /var/tmp/glon-fsi-intermediate-preview-web
```

The preview curriculum sets `defaultMainUnitId` to `main-2` and opens
`unit-fsi-original-25`, so the new entry chapter is the landing view. The
versioned curriculum keeps `main-1` as its default so the beginner pathway
remains the normal entry. Both main units are available in the preview.

The preview uses a self-signed certificate for `160.30.240.168` and
`127.0.0.1`; the browser will show the usual certificate warning.

## 8. Preserved in Git

- `lessons/fsi-original-25/fsi-original-25-day-01.glon`
- `lessons/fsi-original-25/README.md`
- `curriculum/clean-curriculum.json` and `data/curriculum-additions.json`
  (new `main-2` and `unit-fsi-original-25`; 26 lessons)
- `data/lexicon-additions.json` (13 new entries and 28 alignments)
- `data/fsi25-01-corrections.json`
- all 115 active `characters/data/` files
- `tools/canto-font-chars.txt` and `tools/canto-font-subset.sha256`

## 9. Not changed

- No application code, interpreter, presentation, service worker or teaching
  functionality.
- The integrated accounts staging at `:9456`, its database and the concurrent
  persistence review were not touched.
- Nothing was published to production.
- Remaining FSI Lesson 25 sessions were not generated.
