# GL-SRS-CORRECTION — consolidated review, migration and integrated staging

Date: 2026-12-08
Staging build: **`20261208-srs3`**
Integrated staging: **https://160.30.240.168:9456/student/** (student basic auth
`canto` / `test`; teacher basic auth `teacher` / `test`)
Also: **https://127.0.0.1:9456/student/**; student-only content staging remains
**https://127.0.0.1:9446/student/** (`canto` / `test`).
Production remains **`20261207-content04`** and was not published.

---

## 1. SRS identity and migration

Learning identity is now course-scoped, not lesson-scoped:

```text
lexical item:  <courseId>:lex:<lexId>
expression:    <courseId>:expr:<normalized target>
```

Repeated encounters with the same word or expression reuse the same states;
different lexIds still preserve different contextual readings and meanings.

Migration is versioned (`srsIdentityVersion = 2`) and idempotent:

- every old `lessonId:lex:…` key is mapped to its course-scoped key;
- synthetic `w:<sentence>` keys map to `expr:<normalized sentence>`;
- duplicate modality states are merged by highest completed repetitions
  (tie: interval, then history), **not by summing**;
- histories are rewritten to the canonical key and exact duplicate events are
  removed once;
- no state is reset and no duplicate history is counted as extra mastery.

After migration the actionable course set is:

```text
42 unique lexical words × (reading + listening + recall)
+ 25 normalized expressions × (reading + listening)
= 176 learning items
```

The source contains 26 authored expression strings; `我姓趙` and `我姓趙。`
normalize to one expression identity.

Reading and listening remain separate. Recall is a separate modality and uses
the existing recall review branch (English gloss → Chinese word).

## 2. Daily workload

`startReview()` now enforces an initial session limit of **30 cards or 5
minutes**, whichever comes first. Rated items disappear from the due queue by
normal SM-2 scheduling; unrated items remain due for the next session.

Verified with 35 lexical items × 3 modalities:

```text
Review session complete after 30 cards.
75 review items remain due.
Start another session
```

The scheduler was not changed. All 388 old duplicate states are migrated into
the course-wide set rather than duplicated; the initial 176-item queue is
approximately six sessions at the 30-card cap.

## 3. Review resource resolution and presentation

- Review content now uses the same lexicon + audio manifest data as lessons.
- Audio is resolved from the manifest to `audio/<file>.wav` with the exact
  generation query; no per-lesson explicit audio references are required.
- The old `../audio/<resourceId>.wav` construction is gone.
- A missing recording is skipped **without creating a history entry or failed
  answer**; the session reports the missing resource and preserves the item for
  later.
- Review cards use the lesson presentation classes: large `.target`, `.jyutping`,
  audio controls, concealed answer block and Show-answer/rating actions.
- Reading, listening and production-recall cards were exercised together in an
  integrated staging session with no blocked cards.

## 4. Build-activity corrections

- The learner now sees **✓ Correct order** or **Not quite — remove a tile and
  adjust the order**.
- The attempted arrangement is retained in a `Your attempt` block when the
  correct answer is revealed.
- The redundant small word-bank/prompt line is hidden after reveal.
- Shuffle varies on each render/attempt through an incrementing render serial.
- Build slides no longer expose their Chinese target in the slide navigator
  preview.

Verified on a correct and a wrong completed build:

```text
Correct:  ✓ Correct order.  Your attempt retained; bank hidden.
Wrong:    Not quite — remove a tile and adjust the order.
```

## 5. Cloud synchronization

The account adapter now stores course-scoped SRS items in a reserved
`__course__` sync row, independent of lesson progress rows. The existing
teacher progress/backup routes are unaffected.

Verified both ways:

1. Local profile with course-wide items uploaded to `/api/lesson?lesson=__course__`.
2. A fresh browser with only the account session restored the same canonical
   items and history from the server.

No duplicate lesson IDs were created and learner history survived.

## 6. Publication validation and integrated staging

`sync_content()` still invokes `tools/validate-content.py` automatically. The
integrated content validates with **0 errors** and four informational source
limits (佢/喺 no source geometry/decomposition).

Teacher boundary on the external staging URL:

| Request | Result |
|---|---|
| Student basic auth → `/api/teacher/progress` | **401** |
| Student + forged `X-Glon-Teacher: 1` | **401** |
| Teacher basic auth → `/api/teacher/progress` | **200** |
| Teacher basic auth → `/classroom/` | **200** |
| Teacher create | **503** — deliberately closed |

The legacy one-request teacher creator was the source of the production
machine fail-stop: it entered SQLite from inside the `sec/scrypt` bridge
callback. The route is now closed at Caddy and the server before it can halt;
teacher progress and backup remain enabled. Production teacher creation must
not be enabled until a bridge-safe two-phase creator is implemented.

## 7. Verification summary

| Check | Result |
|---|---|
| Validator against integrated content | **exit 0**, 0 errors |
| Review modalities | reading, listening, recall all seen |
| Review with missing audio | skipped; item remains due; no history entry |
| 30-card cap | **30/30**, 75 remain due |
| Duplicate migration | 42 words / 25 normalized expressions canonical; histories merged |
| Cloud upload/restore fresh browser | passed |
| Build correct/wrong feedback and attempt retention | passed |
| Build slide navigator Chinese preview | hidden |
| External staging URL | **200** |
| Browser errors in review/build tests | **0** |

## 8. Scope

No lesson content, Glon runtime, compiler, scheduler or account schema was
changed. The only source changes are the student SRS/cloud adapter, review
styles, build-player corrections, staging Caddy hardening and the already
automated content validator.
