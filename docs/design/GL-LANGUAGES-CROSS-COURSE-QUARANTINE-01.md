# GL-LANGUAGES-CROSS-COURSE-QUARANTINE-01 — pre-existing cross-course rejected saves / quarantine defect

Date: 2026-12-18
Status: **investigated and recorded as a separate pre-existing client/synchronisation
defect. No shared synchronisation code was changed in
GL-LANGUAGES-MANDARIN-RELEASE-01. The server refuses the bad rows; no
cross-course data is stored. A separate fix is required.**

Found during Claude's independent acceptance of MANDARIN-RELEASE-01 (2026-12-19,
finding P2): the English app attempted
`PUT /api/lesson?lesson=mandarin-01-day-01&course=cantonese-foundations…`
(status 400), and the Mandarin page later displayed
`云端：4 项被拒绝的保存已隔离` (4 rejected saves quarantined). One of the four
was observed; the other three were unidentified.

## Finding: all four are repeated instances of the same cross-course row

The acceptance access log contains **only** one class of API 400/413 upload
response:

- 5 × `400 PUT /api/lesson?lesson=mandarin-01-day-01&course=cantonese-foundations&started=0&completed=0&slide=0&version=0`
- no other 400 or 413 `/api/` responses. The 403 responses are enrolment
  refusals (not quarantined) and the 409 responses are optimistic-version
  conflicts (merged/retried, not quarantined).

The client quarantine list (`glon-cloud-quarantine-v1`) is appended on every
400/413 with `q.push({ key, error, at })` and no de-duplication
(`q.slice(-20)`). Each transition from the Mandarin page back to the English
page causes another rejected upload of the same synthetic key
`cantonese-foundations\u0000mandarin-01-day-01`, adding another duplicate entry
with a new timestamp. Therefore the four displayed quarantined saves are
**four duplicate entries for the same refused cross-course row**
(`key: "cantonese-foundations\u0000mandarin-01-day-01"`,
`error: "invalid state structure"`), not four distinct writes or four pieces of
user progress. (In the separate reproduction below, a profile containing
course-scoped SRS item keys additionally produced phantom rows such as
`cantonese-foundations\u0000yue-for-mandarin-01` and
`yue-for-mandarin-01\u0000mandarin-01-day-01`; these share the same root cause.)

### Reproduction on the isolated Pilot-12 copy

1. Seed a student with the existing API-shaped rows:
   - English `cantonese-foundations / api-en-1` whose state contains legacy
     item key `api-en-1:c1`;
   - Mandarin `yue-for-mandarin-01 / mandarin-01-day-01` whose state contains
     legacy item key `mandarin-01-day-01:c1` and history event with
     `itemKey: "mandarin-01-day-01:c1"` (the shape produced by the existing
     acceptance seeder `p12lib.save` and preserved Pilot-12 rows).
2. Sign in on the Mandarin edition (`/courses/mandarin/student/`) first.
   The Mandarin sync imports the legacy `mandarin-01-day-01:c1` item/history.
3. Visit the English page (`/student/`). The English client queues
   `cantonese-foundations\u0000mandarin-01-day-01` and sends the cross-course
   PUT; the server returns 400 `invalid state structure`; the client adds:
   ```json
   {"key":"cantonese-foundations\u0000mandarin-01-day-01","error":"invalid state structure"}
   ```
   Quarantine count is 1.
4. Re-enter the Mandarin page (the server row restores the legacy item/history),
   then return to English. The same PUT is sent and a second identical
   quarantine entry is pushed (count 2). Repeating the cycle increases the
   count; the acceptance run reached the reported four entries. No other row
   is quarantined.

Separately, reproducing with a profile carrying course-scoped Mandarin item keys
(`yue-for-mandarin-01:lex:…`) and legacy `mandarin-01-day-01:c1` without
matching lesson progress produced three distinct phantom keys:
`yue-for-mandarin-01\u0000mandarin-01-day-01`,
`cantonese-foundations\u0000mandarin-01-day-01`, and
`cantonese-foundations\u0000yue-for-mandarin-01`; all were rejected 400
`invalid state structure`.

## Root cause

All in the shared Pilot-12 client code, unchanged by MANDARIN-RELEASE-01
(`integrations/glon-languages/student/cloud.js` and its localized Mandarin copy
`courses/mandarin/student/cloud.js`, plus the English/Mandarin `app.js` init
ordering):

1. **`snapshot(profiles, profile)` parses lessons from other courses' item
   keys.** The function builds the set of lessons for the current course from
   `courseOf(profile, course, false).lessonProgress`, then loops:
   ```js
   for (const k of Object.keys(profile.items || {})) {
     if (String(k).startsWith(coursePrefix())) continue;
     const i = k.indexOf(":");
     if (i > 0) lessons.add(k.slice(0, i));
   }
   ```
   The test skips current-course items but treats every item key from
   **other** courses (legacy `lessonId:kind:id` keys imported from server rows)
   or a foreign course id (`yue-for-mandarin-01:lex:…`) as a lesson id of the
   **current** course. For each such phantom lesson, `lessonState(profile,
   lesson)` packages matching `profile.items`/`profile.history` entries with
   `lesson: null` because that lesson does not exist in the current course's
   `lessonProgress`.
2. **Client migration/initialisation queues the phantom row.**
   On the English page `Cloud.start()` first merges the English rows and sets
   `previous = snapshot(...)` (which includes the phantom lesson from the
   imported Mandarin item key). `applyAccountView()` then runs
   `migrateProfile()`, which removes non-English item keys from `profile.items`
   and saves the profile. The save triggers `queueChanges()`, whose
   before/after snapshot comparison adds the now-missing phantom key
   `cantonese-foundations\u0000mandarin-01-day-01` to the per-student pending
   queue. `flush()`/`pullMerge()` uploads it with
   `PUT /api/lesson?...lesson=mandarin-01-day-01&course=cantonese-foundations`.
3. **Server correctly refuses it.** The state is invalid for that course/lesson
   (`lesson: null` / foreign lesson), so the server returns 400 and writes
   nothing. The client's permanent-failure path quarantines the key and reports
   it on both editions. Because the Mandarin server row still contains the
   legacy item key, each Mandarin→English visit repeats the cycle and appends a
   duplicate quarantine entry. The Mandarin page can also generate its own
   phantom row from foreign/legacy item keys under the same snapshot logic.
4. **Quarantine display is not de-duplicated**, so repeated rejections of one
   key appear as multiple “rejected saves”.

## Impact and scope

- **No data corruption or cross-course storage:** the server returns 400 and
  both audit snapshots confirm English and Mandarin rows remain separate;
  existing/other students are unchanged.
- **User-visible confusion:** the counter displays 4 quarantined saves for one
  refused synthetic row; the row remains in `glon-cloud-quarantine-v1` and
  repeats whenever a browser cycles between the two editions. Pending counts
  and status text can look alarming even though real English and Mandarin
  progress sync normally.
- **Pre-existing, not caused by MANDARIN-RELEASE-01:** reproduced on the
  rolled-back beginner Pilot-12 edition with the accepted shared
  synchronisation code. It is independent of the content-only edition release
  and of `script-map.json`.

## Proposed separate fix (NOT implemented here)

Per operator instruction, shared synchronisation code is frozen for this
content release. A separate client/synchronisation change should:

1. Replace the `snapshot()` item-key heuristic so a course snapshot only
   contains lessons/objects belonging to that course (`Object.keys(c.lessonProgress)`
   for lesson rows; course-scoped SRS rows via `srsRows(profile)`), never
   parsing another course's or legacy item keys into phantom lesson ids.
2. Migrate legacy `lessonId:kind:id` item keys to course-scoped identities at
   account load (or explicitly ignore them when they do not belong to the
   current course) rather than letting them leak into `snapshot()`.
3. Validate before upload that `lesson` belongs to the current course/course
   row set and that the state has a non-null lesson object where required.
4. De-duplicate quarantine entries by `key` (and optionally cap/display a
   summary) so repeated refusals do not inflate the count.
5. Add browser/API regression tests covering a returning student with legacy
   English/Mandarin item keys, switching editions repeatedly, and asserting
   zero cross-course PUTs and a stable quarantine list.

## Evidence

- Independent acceptance access log analysis:
  `/home/graham/.cache/agent-tmp/mr01.sVfv/access.log` (5 identical
  `PUT lesson=mandarin-01-day-01&course=cantonese-foundations` 400 responses;
  no other 400/413 API upload response). Summary captured at
  `docs/design/mandarin-release-01/evidence/cross-course-quarantine-01.txt`.
- Reproduction outputs: seeded legacy rows on the isolated Pilot-12 stack
  produce `cantonese-foundations\u0000mandarin-01-day-01` / `invalid state
  structure`; repeated Mandarin→English cycles increment the quarantine count
  with identical key entries; adding course-scoped Mandarin item keys produces
  the `yue-for-mandarin-01` phantom variants.
- Code locations: `integrations/glon-languages/student/cloud.js` `snapshot()`
  (and the same function in the localized edition), `queueChanges()`/`flush()`
  quarantine push, `app.js` `migrateProfile()`/`init()` ordering.
