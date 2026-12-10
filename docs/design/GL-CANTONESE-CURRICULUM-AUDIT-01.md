# GL-CANTONESE-CURRICULUM-AUDIT-01

Date: 2026-12-10
Release audited: `20261210-audio-prefs-01` (content identical to FSI 30 `20261210-fsi30-complete-02`)
Scope: audit and design only. No learner engine, account system, scheduler or runtime was changed.

## 1. FSI chapters 1–30 against the interactive curriculum

The original course has 30 lessons. The current curriculum has 70 lessons in
12 units.

| FSI lesson | Current unit | Lessons | Status | Notes |
|---:|---|---:|---|---|
| 1 | `unit-greetings` | 6 | **Adapted / partial** | Greetings, names, polite forms. Not a chapter-complete conversion of the source drills and notes. |
| 2 | `unit-meeting-people` | 6 | **Adapted / partial** | Surname, nationality, place of origin. Same limitation. |
| 3 | `unit-speaking-understanding` | 6 | **Adapted / partial** | Speaking and understanding, repair phrases. Same limitation. |
| 4 | `unit-numbers-counting` | 6 | **Adapted / partial** | Numbers, classifiers, prices, telephone numbers. Same limitation. |
| 5–15 | — | 0 | **Missing** | 11 chapters. No bundle, lexicon overlay or unit. |
| 16 | `unit-fsi-original-16` | 1 | **Partial** | One session (“Talking about past activities”). The source chapter has multiple conversations, notes and drills. |
| 17–24 | — | 0 | **Missing** | 8 chapters. No bundle, lexicon overlay or unit. |
| 25 | `unit-fsi-original-25` | 8 | **Complete** | Full conversation, Notes 1–8, Drills 1–13, listening and Say It. |
| 26 | `unit-fsi-original-26` | 8 | **Complete** | Full cook-interview chapter. |
| 27 | `unit-fsi-original-27` | 7 | **Complete** | Full comparison chapter. |
| 28 | `unit-fsi-original-28` | 7 | **Complete** | Full registered-letter chapter. |
| 29 | `unit-fsi-original-29` | 7 | **Complete** | Full accident chapter. |
| 30 | `unit-fsi-original-30` | 7 | **Complete** | Full typhoon chapter; final FSI lesson. |

**Summary:** 6 complete chapters (25–30, 44 sessions), 5 partial/adapted
chapters (1–4 as 24 foundation lessons; 16 as 1 session) and **19 missing
chapters** (5–15, 17–24). In lesson count, 69 of 70 lessons are in a mapped
unit; the remaining lesson is the narration pilot.

The foundation units are not interchangeable with a complete FSI conversion:
they teach selected structures and vocabulary in 6 short sessions each, without
the source’s full Basic Conversation, numbered drills, listening passage and Say
It sequence. Any claim of “FSI 1–4 complete” should be avoided until those
chapters receive the same treatment as 25–30.

## 2. Lexicon audit (1,575 entries)

Measured from `lexicon.json` and the 70 bundles in the audited release.

### Size and shape

| Measure | Value |
|---|---:|
| Entries | 1,575 |
| Unique entry ids | 1,575 |
| Unique traditional surfaces | 1,569 |
| Sentence entries | 629 |
| Lexical entries (word, phrase, character, particle, etc.) | 946 |
| Longest surface | 41 characters |
| Entries with usable audio | 1,452 |
| Entries with empty Jyutping | 0 |

Part-of-speech distribution: 629 sentence, 194 noun, 149 verb, 128 generic
`word`, 123 phrase, 122 character, 57 adjective, 52 adverb, 21 numeral, 18
particle, 16 verb phrase, 14 classifier, 10 conjunction, 9 proper noun, 8
pronoun, 6 interjection, 5 determiner, 5 question, 4 preposition, 2 noun phrase,
1 auxiliary, 1 postposition, 1 prefix.

### Active, receptive and productive

| Category | Entries | Definition used |
|---|---:|---|
| Active | 1,535 | Surface occurs in at least one current bundle (card, token, explanation or narration). |
| Inactive | 40 | No current bundle uses the surface. |
| Productive | 718 | Surface is a recall/build target or a build token. |
| Receptive | 817 | Active only through explanation, narration or listening text. |

The 40 inactive entries include 練習廣東話, 出去, 星期六, 星期五, 生果, 脆,
咖喱, 雙手, 袋, 少啲, 瞓唔着, 瞓得好. Many still carry `used: true`, so that flag
is stale and should not be used as an activity signal. 味道, 種, 語言 and 掃埋
are marked used but occur in no current bundle.

There are 724 unique production targets and 988 production cards (979 recall, 9
build). All 724 production targets resolve to audio. 45 production targets have
no lexicon entry and rely on manifest text-keyed resources; they therefore have
no word-level Jyutping/character record.

### Duplicates and defects

Five surfaces have more than one entry:

| Surface | Entries | Assessment |
|---|---|---|
| 好 | `w:好:hou2` adjective, `w:好:hou3` verb | Legitimate homograph; keep both with explicit sense labels. |
| 點 | `w:點` verb “order”, `w:點:clock` classifier, `w:點:how` adverb | Legitimate three-way homograph. |
| 美國 | `w:cm-103`, `w:美國` | True duplicate; same reading and gloss. |
| 附近 | `w:cm-134`, `w:附近` | True duplicate; same reading. |
| 郵局 | `w:cm-144`, `w:郵局` | Duplicate with a **reading conflict**: `jau4 guk6` versus `jau4 guk2`. |

Other data issues:

- 掃 in 掃埋 has an empty character Jyutping in its `characters` array.
- 道, 種 and 言 have no character files, but their words are inactive.
- No active word has an empty Jyutping.
- The `used` flag is not reliable (40 inactive entries, several marked used).
- 519 of 3,201 audio manifest entries have no `kind`; this does not break the
  player but weakens audio reporting.

### Historical and source-era vocabulary

These are taught as source usage and should carry a contemporary gloss or
alternative where the register has moved: 電報, 電報局, 長途電話, 圖章, 鎖匙,
櫃桶, 收尾, 銀錢, 寫字樓, 風球, 掛號信, 手續, 戲院, 馬來亞, 越南. They are not
errors; they are a register decision recorded in the native review register.

### SRS eligibility

Every one of the 724 unique production targets is expression-keyed and has
audio, so the whole productive set is eligible for SRS. The 817 receptive
entries are suitable for recognition-only review but are not currently enrolled
by production. A future receptive deck should use the same expression key and a
separate modality so it cannot inflate the productive schedule.

## 3. Cumulative grammar inventory

The narration sidecars record grammar goals for 45 lessons and 86 goal strings
(with repetition). Grouping those with the chapter coverage maps gives the
following cumulative inventory. “Ch” refers to the FSI source chapter.

| # | Construction | Function | Ch |
|---:|---|---|---|
| 1 | 係 / 唔係 | identity and negation | 1–2 |
| 2 | 姓 / 叫 / 係…人 | names, surnames, origin | 1–2 |
| 3 | 住喺 + place | residence | 2 |
| 4 | 識 / 唔識 + verb | ability | 3 |
| 5 | 聽得明 / 聽唔明 | potential complement | 3 |
| 6 | 幾多 / 幾 + classifier | quantity and price | 4 |
| 7 | classifier + noun | counting | 4 |
| 8 | 太…喇 | excess | 4, 25 |
| 9 | 有冇 / 係唔係 | yes-no questions | 1–4 |
| 10 | 咩 / 邊度 / 幾時 / 點解 | question words | 1–4, 25 |
| 11 | 先 / 就 / 至 | sequence and arrival | 16, 25 |
| 12 | 咗 | perfective aspect | 16, 25 |
| 13 | 過 | experiential aspect | 16, 25, 27 |
| 14 | 緊 / 住 | progressive and continuous | 25, 30 |
| 15 | 得 / 唔得 | permission and possibility | 25 |
| 16 | V + 得 + complement | manner/degree complement | 25, 27 |
| 17 | 好 + VP + 啦 | friendly advice | 25 |
| 18 | 唔好… / 如果唔係 | warning and alternative | 25 |
| 19 | 雖然…但係 | concession | 25 |
| 20 | 仲係 / 有時 | persistence and frequency | 25 |
| 21 | 以為 / 仲以為…添 | mistaken belief, surprise | 25 |
| 22 | duplicated syllable + 哋 | softened adjective | 25 |
| 23 | Adj + 過頭 | excessive degree | 25, 30 |
| 24 | 一…就 | immediate sequence | 28 |
| 25 | 只要…就 | sufficient condition | 28 |
| 26 | 除咗…之外 | exception/addition | 28 |
| 27 | 除非…先 | necessary condition | 28 |
| 28 | 不如…啦 | better alternative | 28, 30 |
| 29 | 將 + object + verb | object fronting | 28 |
| 30 | 俾 + agent + verb | passive/affected | 28, 29 |
| 31 | 要 + person + verb | make/cause someone | 29 |
| 32 | 吖嘛 | assumption check / obvious reason | 29 |
| 33 | place + 喺 + V vs V + body part | location vs body part | 29 |
| 34 | 喺 X 同 Y 之間 / X 同 Y 之間有 | between | 29 |
| 35 | 離 X | distance from | 29 |
| 36 | 近 vs 近住 | adjective vs verb “near” | 29 |
| 37 | 越嚟越 + Adj | increasing degree | 30 |
| 38 | 越 + V + 越 + Adj | the more… the more | 30 |
| 39 | 約 / 約好 | appointment | 30 |
| 40 | 對 + object + Adj | attitude/evaluation toward | 30 |
| 41 | 連埋 | including, and | 30 |
| 42 | 連 X 都 / 都冇 | even, not even | 30 |
| 43 | 㗎喇噃 | good-natured protest | 30 |
| 44 | 啫…都係 | even so, still | 30 |
| 45 | 雖然…但係 (full form) | although | 30 |
| 46 | V-得切 / V-唔切 | time enough / not enough | 30 |

FSI 1–4 have no grammar-goal metadata in their narration sidecars, so rows 1–10
are reconstructed from the lesson titles and current cards, not from a complete
source note set. That metadata gap is itself an audit finding.

## 4. Cumulative revision opportunities

These are proposed modules that deliberately combine chapters rather than
rehearse one lesson. Each should be a short “revision” bundle with new
sentences, not a replay of source cards.

| Set | Combines | Task shape |
|---|---|---|
| R1 Market arithmetic | 4, 25, 26 | Hear prices, ask 幾多, use classifiers, respond 太貴喇 / 平啲得唔得 |
| R2 Letter, phone, message | 27, 28 | Decide 只要/除非/不如, report a past 咗/過 event, leave a message |
| R3 Accident report | 28, 29 | Use 俾 passive, 撞親, 好彩, 離/近住 and sequence 頭先/收尾 |
| R4 Typhoon plan | 29, 30 | Combine 如果…就, 越嚟越, 對…有益, 不如…啦, 雖然…但係 |
| R5 Schedule repair | 16, 25, 30 | Move an appointment with 先/就/至, 約好, 改期, 趕唔切 |
| R6 Two-city comparison | 27, 30 | Compare cost/weather/transport with 過, 一樣, 冇咁, 越嚟越 |
| R7 Advice chain | 25, 28, 30 | Give three pieces of advice using 好…啦, 唔好, 除非, 不如 |
| R8 Story retell | all | Listen to a 60–90 second story and retell it with a constrained target list |

Each set should have 12–18 cards: 3–4 listening, 4–6 controlled production,
4–6 independent production, 1 self-assessment. The model answers are hidden
until reveal.

## 5. Comprehensible-input passages

Five proposals, predominantly previously taught vocabulary. New items are
listed with glosses and should be pre-taught or glossed in the margin. Each
passage is followed by three comprehension questions and two language notices.

### P1 — A normal day (foundation + 25)

> 我姓陳，叫小明。我住喺香港。我識講少少廣東話，但係人講得快嘅時候，我聽唔明。我每日朝早八點返工，下晝五點放工。放工之後，我有時去買生果，有時返屋企食飯。

New: none. Questions: Where does he live? What time does he start work? What
does he sometimes do after work? Notices: 但係 clause; 人講得快 as a
complement.

### P2 — At the market (4, 25, 26)

> 今日星期六，我同媽媽去街市。蘋果三文一斤，香蕉兩文一斤。我哋買咗兩斤蘋果同一斤香蕉，一共五文。媽媽問我：「夠唔夠？」我話：「夠喇，唔該。」

New: 蘋果 (apple), 香蕉 (banana) — both are common and can be glossed.
Questions: How much are apples? What did they buy? How much altogether?
Notices: 一斤 classifier; 咗; 夠唔夠.

### P3 — A letter from an old friend (27, 28)

> 我上個禮拜寄咗封信俾陳先生，但係佢仲未回信。我打過一次電話，佢唔喺屋企。今日我收到佢嘅電報，話聽日會嚟香港。我好開心。

New: none (電報 is source-era and already taught in 28). Questions: When did
the writer post the letter? Why could they not speak to Mr Chan? What did the
telegram say? Notices: 寄…俾; 仲未; 打過.

### P4 — The fall (29)

> 尋日我喺街度跌親，隻腳好痛。好彩冇斷骨。醫生話我要休息兩日，唔好行咁多。今日我已經好返好多，可以自己食藥。

New: 休息 (rest) — gloss. Questions: Where did the fall happen? What did the
doctor say? How is the writer today? Notices: 跌親; 好彩; 好返.

### P5 — Typhoon day (30)

> 打緊風，外面好大風。我本來想出去買嘢，但係媽媽話唔好，因為一轉八號風球就冇車。我哋留喺屋企食飯，聽收音機。夜晚風細咗，我先去瞓。

New: 外面 (outside), 留 (stay) — gloss. Questions: Why can they not go out?
What did they do at home? When did the writer go to bed? Notices: 一…就;
越/細咗; 先.

Each passage should be 60–90 seconds of audio, with a “listen once without
text, then read” sequence and a Cantonese-only replay.

## 6. Independent construction exercises

These tasks must not be answerable by matching a memorised source sentence.

### E1 — Unseen substitution

Pattern: 如果 ____，就 ____。 Cues: 落雨 / 唔去游水; 冇車 / 行路返工;
太貴 / 買第二樣. The student supplies both clauses; the model answer is one
possible answer, not the only one.

### E2 — Situation response

Eight situations, each with a 20-second preparation and a 45-second response:

1. A friend invites you to dinner but you are busy; decline and suggest another day.
2. You are at a market and the price is too high; ask for a lower price.
3. You saw an accident; report who was hurt and where.
4. A typhoon is coming; tell a visitor what to do.
5. You lost your key; explain the problem and ask for help.
6. You need to change an appointment; give a reason and a new time.
7. Someone says there is no danger; disagree politely.
8. You are asked why you are learning Cantonese; give a two-sentence answer.

### E3 — Information gap

Two students each hold half of a timetable (train/ferry/film). They must ask
for the missing times and prices and then state a plan. This tests question
forms, numbers and 先/就/至 without a model dialogue.

### E4 — Transformation chain

Give a base sentence and require three transformations, each from a different
chapter: e.g. add 咗, add 越嚟越, then turn it into a 雖然…但係 sentence. The
student must keep the meaning coherent.

### E5 — Retell with constraints

Play a 60-second story. The student retells it using at least six of ten listed
targets (e.g. 尋日, 跌親, 好彩, 醫院, 已經, 好返, 但係, 因為, 所以, 下次).
This tests generation, not sentence recall.

### Rubric (all independent tasks)

| Criterion | 0 | 1 | 2 | 3 |
|---|---|---|---|---|
| Communicative success | no message | fragment | understandable with effort | clear and appropriate |
| Grammar | no control | one pattern | mostly correct | accurate and flexible |
| Vocabulary | wrong/absent | limited | adequate | precise and varied |
| Pronunciation/fluency | unintelligible | halting | understandable | natural pace |

Pass = 8/12 with no criterion at 0. A native reviewer should sample 10% of
responses for calibration.

## 7. Native-speaker review consolidation

The register currently contains **78 numbered items** plus 5 unnumbered
lexicon-word entries (咁, 中文, 問, 身份證, 冇所謂).

| Section | Items |
|---|---:|
| 1. 咁 gam2/gam3 | 8 |
| 2. Particles and aspect | 2 |
| 3. 有啲 and reduplication | 4 |
| 4. Comparison | 6 |
| 5. 好 + verb + 啦 | 4 |
| 6. FSI 26 vocabulary and grammar | 12 |
| 7. FSI 28 patterns and vocabulary | 18 |
| 9. FSI 29 accident and distance | 12 |
| 10. FSI 30 typhoon, degree and concession | 12 |
| 8. Lexicon word entries (unnumbered) | 5 |

Outstanding TTS approval:

- **3,201 audio entries, 0 approved.**
- 1,350 narration clips, 435 sentence clips, 832 word clips, 519 untyped
  entries, 62 chunk clips, 3 sequence clips.
- Approval must be per clip (pronunciation, tone, naturalness), not per lesson.
  A practical workflow is: native reviewer samples every sentence and word
  entry, marks `approved: true` with reviewer/date in the manifest, and leaves
  narration pending until the wording is final.

Consolidation actions:

1. Keep one register file; add a stable item id and a status column
   (`open`, `answered`, `changed`, `accepted`).
2. Link every item to a card, lexicon entry or audio resource id (the existing
   tables mostly do this).
3. Separate **pronunciation** questions from **usage/register** questions.
4. Record TTS approval per resource, not per chapter.
5. Close the 5 unnumbered lexicon-word rows into the numbered sequence at the
   next register revision.

## 8. Placement assessment

A 40-item, 35-minute placement test, auto-scored where possible and
native-scored for production.

| Section | Items | What it measures |
|---|---:|---|
| A. Listening | 10 | Hear a short prompt, choose the meaning or the correct response. |
| B. Reading | 10 | Read a sentence with Jyutping and choose the meaning or the missing word. |
| C. Grammar | 8 | Choose the correct particle/pattern or transform a sentence. |
| D. Production | 12 | Say or write a response to a situation; scored with the rubric in §6. |

Sample items:

1. Listening: 你住喺邊度呀？ → choose “Where do you live?” / “Where are you from?”
2. Reading: 我聽日唔得閒。 → “I am not free tomorrow.”
3. Grammar: 我＿＿去過日本。 (a) 冇 (b) 未 (c) 唔 → (b) 未.
4. Production: Ask a shopkeeper for the price of two apples.

Score bands and entry points:

| Score | Entry point |
|---:|---|
| 0–10 | Foundation unit 1 (`unit-greetings`) |
| 11–18 | Foundation unit 3 or FSI 16 |
| 19–26 | FSI 25 |
| 27–33 | FSI 27 |
| 34–40 | FSI 29 or FSI 30 |

The production section should be double-scored by a native reviewer for the
first 50 candidates to calibrate the bands. A candidate who scores high on
listening/reading but low on production enters one chapter earlier and receives
a production-heavy revision set.

## 9. Roadmap

| Phase | Work | Why | Indicative effort |
|---|---|---|---|
| 0 | Data hygiene: merge 美國/附近/郵局 duplicates, resolve 郵局 guk6/guk2, fix 掃 Jyutping, refresh `used`, remove/annotate 40 inactive entries | Trustworthy inventory before adding content | 1–2 days |
| 1 | Complete FSI 5–15 (11 chapters, 6–8 sessions each) | The largest curriculum gap; foundational structures | 3–5 months |
| 2 | Complete FSI 16 (remaining sessions) and FSI 17–24 (8 chapters) | Closes the source sequence to 30 | 3–5 months |
| 3 | Revision modules R1–R8 and passages P1–P5 | Cumulative retrieval and comprehensible input | 3–4 weeks |
| 4 | Placement test and entry-point routing | Allows experienced learners to skip foundations | 1–2 weeks |
| 5 | Native review and TTS approval | Release quality | ongoing |
| 6 | Decide whether FSI 1–4 foundation units become full conversions or remain an adapted entry course | Removes the “partial” ambiguity | 1 week design |

Target state: 30 complete FSI chapters plus 8 revision modules and a placement
test, roughly 110–120 lessons and 2,500–3,000 cards. The current release is
70 lessons / 1,629 cards / 1,575 lexicon entries / 792 used audio resources /
565 used characters.

## 10. Findings that need action before expansion

1. **19 missing chapters** dominate the gap; FSI 5–15 first.
2. **FSI 16 is one session**, not a conversion.
3. **FSI 1–4 are adapted**, not complete.
4. **40 inactive lexicon entries** and a stale `used` flag distort vocabulary
   counts.
5. **5 duplicate surfaces**, one with a reading conflict (郵局).
6. **45 production targets lack lexicon entries**, so they have no word-level
   Jyutping/character record even though their audio resolves.
7. **Native review is 78 items deep and 0 of 3,201 clips are approved.**
8. Grammar-goal metadata is missing for the 24 foundation lessons.

No learner data, account, scheduler or runtime change is proposed in this
audit.
