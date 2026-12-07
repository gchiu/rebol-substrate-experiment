# FSI Week 1 lesson implementation report

Date: 2026-12-07
Application: `/home/graham/glon-languages`
Content authority: `/home/graham/glon-cantonese-fsi-01-week-01.md`
Status: **six draft lessons staged for teacher review. Not published. No live
curriculum or learner-progress change. No application-code change.**

---

## 1. What was implemented

Six draft lessons were created in the existing authoring store:

```text
data/publishing/lessons/fsi-01-01/draft.json
data/publishing/lessons/fsi-01-02/draft.json
data/publishing/lessons/fsi-01-03/draft.json
data/publishing/lessons/fsi-01-04/draft.json
data/publishing/lessons/fsi-01-05/draft.json
data/publishing/lessons/fsi-01-06/draft.json
```

Each draft contains:

- the existing `glon-lesson-spec` v1 specification for the primary sentence;
- the authoring-UI lesson object;
- all additional target phrases for the session in the lesson conversation;
- token, grammar, chunk and substitution data;
- generated sentence, word and chunk audio IDs;
- teacher notes describing teacher-led activities.

A draft chapter was added to `data/publishing/units.json`:

```text
id:          fsi-01-week-01
title:       FSI Week 1 — Greetings & names
mainUnitId:  main-1
number:      0
status:      preview
```

`number: 0` is the ordering declaration for “first in the beginner pathway.”
The live curriculum was not changed, so learners do not see the chapter yet.

A teacher-review package was written to:

```text
data/publishing/review/fsi-01-week-01/
```

It contains:

- six preview/publish-ready progressive bundles;
- a classroom-only model-dialogue bundle;
- `curriculum.pending.json` with the new chapter inserted first in `main-1`;
- `audio-review.json` listing every new recording and text;
- `README.md` with the review checklist and unsupported activities.

---

## 2. What consumed the development time

The data-only authoring step itself is small. The time went into the following:

### 2.1 The existing compiler is not a server-side importer

`tools/authoring/schema.py` validates and stores specs. It does not compile a
`.glon` bundle.

The existing compiler is the browser code:

```text
web/author/progressive-lib.js
web/author/lib/emit-min.glon
web/author/lib/progressive-engine.glon
```

The publish endpoint expects the already-compiled bundle string. There is no
existing server endpoint that accepts a spec and returns a compiled bundle.
The existing compiler was used through Node; no new compiler or framework was
created.

### 2.2 One spec = one target phrase

The existing progressive compiler builds one progressive lesson from one
`phrase` object. The supplied content is six sessions with 31 target utterances
and a six-line dialogue.

Mapping the content to the existing engine therefore required:

- choosing one primary production target per session;
- representing the other target utterances as lesson conversation phrases and
  substitutions;
- keeping listening discrimination, role-play and tone identification as
  teacher-led activities.

Supporting multiple auto-assessed target phrases per published lesson would be
an engine change, which was out of scope.

### 2.3 Audio generation and verification

109 new recordings were generated through the existing Azure speech path and
synced through the existing audio manifest. Every clip is marked
`approved: false` and still requires teacher/native-speaker verification,
especially the tone examples.

### 2.4 Placement is not supported by the publisher

The existing publisher appends a new chapter to the end of the curriculum.
`number: 0` records the intended position, and `curriculum.pending.json` inserts
the chapter first, but the live curriculum was left unchanged. Reordering or
using the pending curriculum is a publication-time step.

### 2.5 Staging and safety

The live curriculum, lexicon and learner progress were backed up before any
content was added. A staging copy was created for teacher/learner checks. This
is verification work, not application development.

---

## 3. Application code changes

**None.**

Not modified:

```text
tools/authoring/*.py
web/author/*
web/student/*
web/preview.html
web/author/lib/*
web/lib/*
web/*.glon bundles used by the engine
runtime/server code
schema
compiler
```

Data changed or added:

```text
data/publishing/lessons/fsi-01-01 ... fsi-01-06
data/publishing/units.json
data/publishing/content/audio/manifest.json
data/publishing/content/audio/*.wav (new clips)
web/audio/manifest.json
web/audio/*.wav (new clips)
data/publishing/review/fsi-01-week-01/
```

Unchanged:

```text
data/publishing/content/student/curriculum.json   hash unchanged
web/student/curriculum.json                       hash unchanged
web/lexicon.json                                  hash unchanged
existing published lessons
existing learner progress
```

The one-off data builder is `/var/tmp/fsi_build_data.py`; it is not part of the
application.

Backup of the pre-change state:

```text
/var/tmp/glon-fsi-backup-20261207T014952Z
```

---

## 4. Exact existing machine-readable format

Supply exactly one `glon-lesson-spec` v1 object per lesson.

Required top-level keys:

```json
{
  "format": "glon-lesson-spec",
  "version": 1,
  "lesson": {},
  "phrase": {}
}
```

Optional keys:

- `proposal` — authoring metadata;
- `lexicon` — proposals for genuinely new words only.

Required `lesson` fields:

```json
{
  "id": "fsi-01-02",
  "title": "My surname is…",
  "objective": "Give a surname and change it to another person's name.",
  "lang": "yue",
  "profileId": "en-yue"
}
```

Required `phrase` fields:

```json
{
  "id": 1,
  "speaker": "A",
  "target": "我姓陳。",
  "english": "My surname is Chan.",
  "literalEnglish": "I surname 陳.",
  "jyutping": "ngo5 sing3 can4",
  "audio": "",
  "policy": [3, 2, 2, 3],
  "tokens": [],
  "grammar": [],
  "chunks": [],
  "substitutions": [],
  "criticalThinking": []
}
```

Token shape:

```json
{
  "surface": "陳",
  "lexId": "w:陳",
  "segment": 3,
  "reading": "can4",
  "gloss": "Chan (surname)",
  "pos": "proper-noun",
  "audio": "",
  "role": ""
}
```

Punctuation token:

```json
{
  "surface": "。",
  "lexId": "",
  "segment": 99,
  "reading": "",
  "gloss": "",
  "pos": "punctuation",
  "audio": "",
  "role": "punctuation"
}
```

Grammar shape:

```json
{
  "roles": ["subject", "verb", "surname"],
  "note": "我姓 + surname states the speaker's surname.",
  "tokens": [0, 1, 2]
}
```

Chunk shape:

```json
{
  "prompt": "surname",
  "note": "Add the surname.",
  "tokens": [2],
  "audio": ""
}
```

Substitution shape:

```json
{
  "prompt": "My surname is Wong.",
  "note": "Substitute only the surname.",
  "replace": 2,
  "count": 1,
  "with": [],
  "answer": []
}
```

Lexicon proposal shape:

```json
{
  "id": "w:陳",
  "traditional": "陳",
  "simplified": "陳",
  "jyutping": "can4",
  "gloss": "Chan (surname)",
  "pos": "proper-noun",
  "audio": "",
  "characters": []
}
```

Constraints:

- `tokens[*].surface` must concatenate exactly to `phrase.target`.
- `phrase.jyutping` is the full-sentence pronunciation.
- Punctuation uses `segment: 99`, empty `lexId` and empty `audio`.
- Substitution `answer` must be a complete sentence, not only the replacement
  fragment.
- `audio` may be `""`; the existing audio planner fills it.
- Existing words use their existing `w:` IDs. New words get stable `w:` IDs
  and a `lexicon` proposal.
- One object describes one target phrase.

Store path when writing directly:

```text
data/publishing/lessons/<lesson-id>/draft.json
```

Envelope:

```json
{
  "meta": {},
  "lesson": {},
  "spec": {}
}
```

The `spec` object is the machine-readable specification ChatGPT should supply.
The existing authoring UI applies it and the existing compiler builds the
bundle.

---

## 5. Complete valid example

The exact saved spec for `fsi-01-02` follows. It passes the existing validator.
The audio IDs shown exist in the current pack; for new content they may be
left as empty strings.

```json
{
  "format": "glon-lesson-spec",
  "version": 1,
  "proposal": {
    "source": "teacher-content-authority",
    "model": "fsi-01-week-01",
    "confidence": "teacher-review",
    "notes": "Adapted from the supplied FSI Week 1 pedagogical specification. Teacher approval is required before publication.",
    "schema": "glon-lesson-spec",
    "schemaVersion": 1
  },
  "lesson": {
    "id": "fsi-01-02",
    "title": "My surname is…",
    "objective": "Give a surname and change it to another person's name.",
    "lang": "yue",
    "profileId": "en-yue",
    "approval": "draft"
  },
  "phrase": {
    "id": 1,
    "speaker": "A",
    "target": "我姓陳。",
    "english": "My surname is Chan.",
    "literalEnglish": "I surname 陳.",
    "jyutping": "ngo5 sing3 can4",
    "audio": "fsi-01-02-p1",
    "tokens": [
      {
        "surface": "我",
        "lexId": "w:我",
        "segment": 1,
        "reading": "ngo5",
        "gloss": "I; me",
        "pos": "pronoun",
        "audio": "word-ngo5",
        "role": ""
      },
      {
        "surface": "姓",
        "lexId": "w:姓",
        "segment": 2,
        "reading": "sing3",
        "gloss": "to have the surname",
        "pos": "verb",
        "audio": "word-sing3",
        "role": ""
      },
      {
        "surface": "陳",
        "lexId": "w:陳",
        "segment": 3,
        "reading": "can4",
        "gloss": "Chan (surname)",
        "pos": "proper-noun",
        "audio": "word-can4",
        "role": ""
      },
      {
        "surface": "。",
        "lexId": "",
        "segment": 99,
        "reading": "",
        "gloss": "",
        "pos": "punctuation",
        "audio": "",
        "role": "punctuation"
      }
    ],
    "grammar": [
      {
        "roles": [
          "subject",
          "verb",
          "surname"
        ],
        "note": "我姓 + surname states the speaker's surname.",
        "tokens": [
          0,
          1,
          2
        ]
      }
    ],
    "chunks": [
      {
        "prompt": "subject",
        "note": "Add I.",
        "tokens": [
          0
        ],
        "audio": "fsi-01-02-p1-chunk-1"
      },
      {
        "prompt": "verb",
        "note": "Add have the surname.",
        "tokens": [
          1
        ],
        "audio": "fsi-01-02-p1-chunk-2"
      },
      {
        "prompt": "surname",
        "note": "Add the surname.",
        "tokens": [
          2
        ],
        "audio": "fsi-01-02-p1-chunk-3"
      }
    ],
    "substitutions": [
      {
        "prompt": "My surname is Wong.",
        "note": "Substitute only the surname.",
        "replace": 2,
        "count": 1,
        "with": [
          {
            "surface": "黃",
            "lexId": "w:黃",
            "segment": 3,
            "reading": "wong4",
            "gloss": "Wong (surname)",
            "pos": "proper-noun",
            "audio": "",
            "role": ""
          }
        ],
        "answer": [
          {
            "surface": "我",
            "lexId": "w:我",
            "segment": 1,
            "reading": "ngo5",
            "gloss": "I; me",
            "pos": "pronoun",
            "audio": "word-ngo5",
            "role": ""
          },
          {
            "surface": "姓",
            "lexId": "w:姓",
            "segment": 2,
            "reading": "sing3",
            "gloss": "to have the surname",
            "pos": "verb",
            "audio": "word-sing3",
            "role": ""
          },
          {
            "surface": "黃",
            "lexId": "w:黃",
            "segment": 3,
            "reading": "wong4",
            "gloss": "Wong (surname)",
            "pos": "proper-noun",
            "audio": "word-wong4",
            "role": ""
          },
          {
            "surface": "。",
            "lexId": "",
            "segment": 99,
            "reading": "",
            "gloss": "",
            "pos": "punctuation",
            "audio": "",
            "role": "punctuation"
          }
        ]
      },
      {
        "prompt": "My surname is Chiu.",
        "note": "Substitute only the surname.",
        "replace": 2,
        "count": 1,
        "with": [
          {
            "surface": "趙",
            "lexId": "w:趙",
            "segment": 3,
            "reading": "ziu6",
            "gloss": "Chiu / Zhao (surname)",
            "pos": "proper-noun",
            "audio": "",
            "role": ""
          }
        ],
        "answer": [
          {
            "surface": "我",
            "lexId": "w:我",
            "segment": 1,
            "reading": "ngo5",
            "gloss": "I; me",
            "pos": "pronoun",
            "audio": "word-ngo5",
            "role": ""
          },
          {
            "surface": "姓",
            "lexId": "w:姓",
            "segment": 2,
            "reading": "sing3",
            "gloss": "to have the surname",
            "pos": "verb",
            "audio": "word-sing3",
            "role": ""
          },
          {
            "surface": "趙",
            "lexId": "w:趙",
            "segment": 3,
            "reading": "ziu6",
            "gloss": "Chiu / Zhao (surname)",
            "pos": "proper-noun",
            "audio": "word-ziu6",
            "role": ""
          },
          {
            "surface": "。",
            "lexId": "",
            "segment": 99,
            "reading": "",
            "gloss": "",
            "pos": "punctuation",
            "audio": "",
            "role": "punctuation"
          }
        ]
      }
    ],
    "criticalThinking": [
      "Use your own surname in oral practice. Which part of 我姓陳 changes?"
    ],
    "sequence": [],
    "policy": [
      3,
      2,
      2,
      3
    ]
  },
  "lexicon": [
    {
      "id": "w:姓",
      "traditional": "姓",
      "simplified": "姓",
      "jyutping": "sing3",
      "gloss": "to have the surname",
      "pos": "verb",
      "audio": "word-sing3",
      "characters": []
    },
    {
      "id": "w:趙",
      "traditional": "趙",
      "simplified": "趙",
      "jyutping": "ziu6",
      "gloss": "Chiu / Zhao (surname)",
      "pos": "proper-noun",
      "audio": "word-ziu6",
      "characters": []
    },
    {
      "id": "w:陳",
      "traditional": "陳",
      "simplified": "陳",
      "jyutping": "can4",
      "gloss": "Chan (surname)",
      "pos": "proper-noun",
      "audio": "word-can4",
      "characters": []
    },
    {
      "id": "w:黃",
      "traditional": "黃",
      "simplified": "黃",
      "jyutping": "wong4",
      "gloss": "Wong (surname)",
      "pos": "proper-noun",
      "audio": "word-wong4",
      "characters": []
    }
  ]
}
```

---

## 6. Current verification state

Completed:

- six drafts saved in the existing authoring store;
- authoring API lists `fsi-01-01` through `fsi-01-06` as `draft/draft`;
- draft chapter `fsi-01-week-01` exists with `number: 0`;
- 109 new audio clips generated and present in the manifest;
- all spec audio IDs resolve to manifest entries and files;
- all six specs pass `tools/authoring/schema.py` with no errors;
- six progressive bundles were built with the existing compiler and contain
  `valid: = block-len progressive 28`;
- a classroom dialogue bundle was built with the existing legacy engine;
- review package and pending first-position curriculum written;
- staging static server, authoring server and Caddy respond on
  `9445`/`9447`/`9446`;
- `/student/`, `/author/`, the staging curriculum and the authoring lessons API
  return `200`;
- live curriculum and lexicon hashes unchanged.

Not yet completed:

- teacher browser review of the staged drafts;
- learner browser completion of session 1, its review, and session 2;
- classroom presentation of the model dialogue;
- teacher/native-speaker verification of all generated audio, especially the
  six tone examples;
- approval and publication (deliberately not performed).

---

## 7. Remaining blockers and limitations

1. **Multi-phrase lessons are not auto-assessed.** The existing progressive
   engine compiles one target phrase per lesson. Additional phrases are stored
   in the lesson conversation and remain teacher-led. Adding multi-phrase
   assessment would require an engine change.
2. **The publisher appends new chapters.** `number: 0` and
   `curriculum.pending.json` record the intended first position, but the live
   curriculum was not modified. Publication must insert/reorder the chapter
   first.
3. **Audio is unapproved.** Generated clips must be verified before
   publication. Tone examples require particular care.
4. **Full browser acceptance is pending.** The staging environment is running
   and API/static checks pass; the teacher and learner browser passes remain to
   be completed.
5. **No application-code changes were made.** No new schema, compiler or import
   framework was added.

---

## 8. Files and paths

Live authoring drafts:

```text
/home/graham/glon-languages/data/publishing/lessons/fsi-01-01/draft.json
...
/home/graham/glon-languages/data/publishing/lessons/fsi-01-06/draft.json
```

Draft chapter:

```text
/home/graham/glon-languages/data/publishing/units.json
```

Teacher review package:

```text
/home/graham/glon-languages/data/publishing/review/fsi-01-week-01/
```

Staging environment:

```text
/var/tmp/glon-fsi-stage
https://127.0.0.1:9446  (Caddy, teacher:test / canto:test)
```

Backup:

```text
/var/tmp/glon-fsi-backup-20261207T014952Z
```

No production deployment, curriculum publication or learner-progress change
was made.
