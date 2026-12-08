# GL-CARD-SRS-AUDIT — why twelve lessons produce 388 due reviews

> **Historical audit.** The duplicate identities described here were corrected
> in `GL-SRS-CORRECTION-REPORT.md`; the new course-scoped set is 67 items /
> 201 due states. This file records the pre-correction cause.

Date: 2026-12-07
Build: **`20261207-content05`** staging
Scope: investigation only. The scheduling algorithm and review UI were not
changed.

Reproduction: a fresh profile, all 12 lessons completed in order, then one
normal student-page load so `reconcileReviewEnrollment` runs.

Raw result: `/var/tmp/srs-reconciled.json` and
`/var/tmp/srs-audit-c05-profile.json`.

---

## 1. The 388 in one sentence

The 388 are **two modalities (reading + listening) × 194 lesson-specific SRS
identities**. Each identity is a `lessonId:lex:<lexId>` key, and every key is
created due immediately.

```text
194 keys × 2 modalities = 388 due review cards
```

## 2. Composition

| Measure | Count |
|---|---:|
| Unique lexical words across the course | **42** |
| Unique complete expressions | **26** |
| Lesson-specific lexical identities | **136** |
| Lesson-specific complete-expression identities | **58** |
| Total lesson-specific SRS identities | **194** |
| Reading states | **194** |
| Listening states | **194** |
| Recall states | **0** |
| Character states | **0** |
| **Total due states** | **388** |

The 42 unique words are taught in more than one lesson, but the key includes
the lesson ID. That creates **94 extra per-lesson word identities** beyond the
42 unique words. The 26 complete expressions occur in **58 lesson-specific
identities** (32 extra copies). The two modalities double the count.

## 3. Why the count reaches 388

There are two enrolment passes:

1. `completeLesson()` enrols each token in the lesson metadata for reading and
   listening. That produces **134 keys × 2 = 268 states**.
2. On the next student-page load, `reconcileReviewEnrollment()` reads
   `lexicon.lessons` alignments and adds tokens missing from lesson metadata.
   The new sentence alignments add **60 keys × 2 = 120 states**.

```text
268 + 120 = 388
```

No recall states are created because card lessons do not emit
`data-review-lex` elements; `reviewLex` is empty. No character modality is
enrolled.

A secondary issue is visible in the composition: **58 of the 194 keys are
synthetic whole-expression keys** such as `w:我姓陳。` rather than real lexicon
words. They are enrolled as reading/listening items by `completeLesson()`
because the parser's token list includes the synthetic sentence token. They
have no useful standalone reading/gloss. The 42 real lexical words account for
the other 136 keys after alignment reconciliation.

## 4. Duplicates across lessons

There are **28 real words** with more than one lesson identity and **18 repeated expressions**. The same word is therefore reviewed in several lessons under different keys.

### Real words

| Word | Lesson identities | Lessons |
|---|---:|---|
| 我 | 11 | fsi-01-day-02, fsi-01-day-03, fsi-01-day-04, fsi-01-day-05, fsi-01-day-06, fsi-02-day-01, fsi-02-day-02, fsi-02-day-03, fsi-02-day-04, fsi-02-day-05, fsi-02-day-06 |
| 姓 | 8 | fsi-01-day-02, fsi-01-day-03, fsi-01-day-04, fsi-01-day-06, fsi-02-day-01, fsi-02-day-02, fsi-02-day-03, fsi-02-day-06 |
| 陳 | 8 | fsi-01-day-02, fsi-01-day-03, fsi-01-day-04, fsi-01-day-06, fsi-02-day-01, fsi-02-day-02, fsi-02-day-03, fsi-02-day-06 |
| 你 | 7 | fsi-01-day-01, fsi-02-day-01, fsi-02-day-02, fsi-02-day-03, fsi-02-day-04, fsi-02-day-05, fsi-02-day-06 |
| 你好 | 6 | fsi-01-day-01, fsi-01-day-02, fsi-01-day-03, fsi-01-day-05, fsi-01-day-06, fsi-02-day-01 |
| 係 | 6 | fsi-01-day-04, fsi-01-day-06, fsi-02-day-03, fsi-02-day-04, fsi-02-day-05, fsi-02-day-06 |
| 呀 | 6 | fsi-02-day-01, fsi-02-day-02, fsi-02-day-03, fsi-02-day-04, fsi-02-day-05, fsi-02-day-06 |
| 早晨 | 5 | fsi-01-day-01, fsi-01-day-02, fsi-01-day-03, fsi-01-day-06, fsi-02-day-06 |
| 黃先生 | 5 | fsi-01-day-03, fsi-01-day-04, fsi-01-day-06, fsi-02-day-03, fsi-02-day-06 |
| 再見 | 4 | fsi-01-day-01, fsi-01-day-02, fsi-01-day-06, fsi-02-day-06 |
| 叫 | 4 | fsi-02-day-02, fsi-02-day-03, fsi-02-day-04, fsi-02-day-06 |
| 咩名 | 4 | fsi-02-day-02, fsi-02-day-03, fsi-02-day-04, fsi-02-day-06 |
| 李太 | 4 | fsi-01-day-03, fsi-01-day-04, fsi-01-day-05, fsi-01-day-06 |
| 陳先生 | 4 | fsi-01-day-03, fsi-01-day-04, fsi-01-day-05, fsi-01-day-06 |
| 陳小姐 | 4 | fsi-01-day-03, fsi-01-day-04, fsi-01-day-06, fsi-02-day-03 |
| 咩 | 3 | fsi-02-day-01, fsi-02-day-02, fsi-02-day-06 |
| 唔係 | 3 | fsi-01-day-04, fsi-01-day-05, fsi-01-day-06 |
| 唔緊要 | 3 | fsi-01-day-05, fsi-01-day-06, fsi-02-day-06 |
| 對唔住 | 3 | fsi-01-day-05, fsi-01-day-06, fsi-02-day-06 |
| 小明 | 3 | fsi-02-day-02, fsi-02-day-03, fsi-02-day-06 |
| 紐西蘭人 | 3 | fsi-02-day-04, fsi-02-day-05, fsi-02-day-06 |
| 趙 | 3 | fsi-01-day-02, fsi-01-day-06, fsi-02-day-01 |
| 邊度 | 3 | fsi-02-day-04, fsi-02-day-05, fsi-02-day-06 |
| 邊度人 | 3 | fsi-02-day-04, fsi-02-day-05, fsi-02-day-06 |
| 黃 | 3 | fsi-01-day-02, fsi-01-day-04, fsi-02-day-01 |
| 住喺 | 2 | fsi-02-day-05, fsi-02-day-06 |
| 佢 | 2 | fsi-02-day-03, fsi-02-day-06 |
| 惠靈頓 | 2 | fsi-02-day-05, fsi-02-day-06 |

### Complete expressions

| Expression | Lesson identities | Lessons |
|---|---:|---|
| 我姓陳。 | 6 | fsi-01-day-02, fsi-01-day-03, fsi-01-day-06, fsi-02-day-01, fsi-02-day-02, fsi-02-day-06 |
| 你叫咩名呀？ | 4 | fsi-02-day-02, fsi-02-day-03, fsi-02-day-04, fsi-02-day-06 |
| 你係邊度人呀？ | 3 | fsi-02-day-04, fsi-02-day-05, fsi-02-day-06 |
| 你姓咩呀？ | 3 | fsi-02-day-01, fsi-02-day-02, fsi-02-day-06 |
| 我係紐西蘭人。 | 3 | fsi-02-day-04, fsi-02-day-05, fsi-02-day-06 |
| 我係陳小姐。 | 3 | fsi-01-day-04, fsi-01-day-06, fsi-02-day-03 |
| 我叫小明。 | 3 | fsi-02-day-02, fsi-02-day-03, fsi-02-day-06 |
| 我唔係李太。 | 3 | fsi-01-day-04, fsi-01-day-05, fsi-01-day-06 |
| 我姓趙。 | 3 | fsi-01-day-02, fsi-01-day-06, fsi-02-day-01 |
| 我姓黃。 | 3 | fsi-01-day-02, fsi-01-day-04, fsi-02-day-01 |
| 你住喺邊度呀？ | 2 | fsi-02-day-05, fsi-02-day-06 |
| 佢係黃先生。 | 2 | fsi-02-day-03, fsi-02-day-06 |
| 佢叫小明。 | 2 | fsi-02-day-03, fsi-02-day-06 |
| 佢姓陳。 | 2 | fsi-02-day-03, fsi-02-day-06 |
| 我住喺惠靈頓。 | 2 | fsi-02-day-05, fsi-02-day-06 |
| 我係黃先生。 | 2 | fsi-01-day-04, fsi-01-day-06 |
| 李太，早晨。 | 2 | fsi-01-day-03, fsi-01-day-06 |
| 陳先生，你好。 | 2 | fsi-01-day-03, fsi-01-day-06 |

Each identity is still enrolled twice (reading + listening), so a duplicated word contributes two or more cards per additional lesson.

## 5. Initial due-date distribution

All 388 states are created with `due = now`. In the reproduced run:

```text
epoch day 20794 (2026-12-07): 388 due
later days:                    0
```

So completing the 12 lessons in one session produces a **388-card queue
immediately**, with no spreading by `dailyNew` or any review cap. If lessons are
completed on separate days, each lesson's enrolled states are due on that
lesson's completion day; the reconciliation pass creates its additional states
on the next page load.

## 6. Estimated workload

At a conservative 5–10 seconds per review card:

```text
388 cards × 5 s  ≈ 32 minutes
388 cards × 10 s ≈ 65 minutes
```

With the current SM-2 policy and all items rated **Good** (2), the first review
has interval 1 day, the second interval 6 days, then 15, 37, …; the initial
burst repeats on day 1 and then on day 7. The queue is therefore **388 cards on
the completion day and again on the next day**, followed by large review days
rather than a smooth daily load. Rating Hard keeps the interval at 1 day; Again
also returns the item the next day.

This report intentionally does not endorse a scheduling change. It records the
current workload and the two causes of the 388: two modalities per
lesson-specific identity, plus reconciliation of sentence-alignment tokens
(and 58 synthetic expression keys).

## 7. Files involved

```text
web/student/app.js          completeLesson(), reconcileReviewEnrollment(), startReview()
web/student/learner.js      itemKey(), itemState(), dueItems()
web/student/scheduler.glon  SM-2 policy
web/lexicon.json            words + lessons alignment token sets
```
