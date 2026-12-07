# GL-CURRICULUM-CLEANUP report

Date: 2026-12-07
Staging application: `/var/tmp/glon-fsi-stage`
Status: **staging only. Production unchanged. No application code changed.**

Git commit: `b59dc2f`

---

## 1. Archive before cleanup

Pre-cleanup archive:

```text
/var/tmp/glon-fsi-stage/archive/GL-CURRICULUM-CLEANUP-20261207T041915Z/
/var/tmp/glon-fsi-stage/archive/GL-CURRICULUM-CLEANUP-20261207T041915Z.tar.gz
```

It contains:

- old active curriculum (`web/student/curriculum.json`);
- old content curriculum;
- `data/publishing/units.json`;
- all lesson drafts (`data/publishing/lessons`);
- all authoring specs (`web/author/specs`);
- all old lesson bundles (`web/bundles`, 176 files);
- review packages;
- lexicon and audio manifest;
- authoring cache/usage;
- `SHA256SUMS`.

The archive and its manifest are preserved in Git under:

```text
integrations/glon-languages-card-lessons/archive/pre-cleanup/
```

The old experimental card lessons were moved from the active `lessons/`
directory into the archive, not deleted:

```text
archive/pre-cleanup/lessons/card-fsi-week1.glon
archive/pre-cleanup/lessons/card-fsi-week1-b.glon
```

---

## 2. Clean active curriculum

The active staging student curriculum now contains exactly:

```text
Main Unit 1 — Cantonese Foundations
Chapter 1 — Greetings and introductions
Lesson 1  — Hello and goodbye
```

Active file:

```text
/var/tmp/glon-fsi-stage/web/student/curriculum.json
```

Git-preserved copy:

```text
integrations/glon-languages-card-lessons/curriculum/clean-curriculum.json
```

No other chapters or lessons are referenced by the active curriculum.

The old bundles and drafts remain on disk and in Git history/archive; they are
not deleted.

---

## 3. Lesson retained and corrected

Only `fsi-01-day-01.glon` is active.

Its character instruction was corrected from:

```glon
character "你好" ""
```

to:

```glon
character "你好" "w:你好"
```

No other lesson content changed. No additional lessons or slides were
generated.

The 15 authored cards remain:

introduce, explain, listen, recall, introduce, listen, recall, introduce,
listen, recall, recall, recall, character, character, review.

---

## 4. Preserved resources and progress

Not modified:

- `web/lexicon.json` — complete lexicon and CantoMem vocabulary;
- `web/audio/manifest.json` and audio recordings;
- `web/characters/*` — character resources;
- learner profiles and existing progress;
- account database and account code;
- application code, interpreter, presentation, SRS and server.

Browser check with a profile carrying old `fsi-01-01` progress and review state:

- old `lessonProgress['fsi-01-01']` still present with completed state;
- old review item retained in `legacyReviewItems` by the existing migration;
- history retained;
- nothing deleted.

---

## 5. Browser verification

Verified at:

```text
https://127.0.0.1:9446/student/
```

with staging basic auth `canto` / `test`.

Results:

- exactly one main unit: **Cantonese Foundations**;
- exactly one chapter: **Greetings and introductions**;
- exactly one active lesson: `fsi-01-day-01` — **Hello and goodbye**;
- no old lesson buttons or old FSI card lessons visible;
- lesson goals screen shows the clean title and 16 slides (goals + 15 cards);
- card 13 character `你好` is now lexically linked and opens the existing
  character popover;
- card 14 character `早晨` still opens the existing character popover;
- no browser page errors.

Screenshot:

```text
/var/tmp/fsi-clean-pathway.png
```

Verification log:

```text
/var/tmp/fsi-clean-pathway-check.log
```

Earlier full card check:

```text
/var/tmp/fsi-day01-check.log
```

---

## 6. Application changes

**0 lines.**

Only:
- staging curriculum data;
- lesson data;
- archive files;
- Git-preserved curriculum/lesson/archive.

No application code, presentation, interpreter, SRS, accounts or server change
was made. No production deployment was performed.
