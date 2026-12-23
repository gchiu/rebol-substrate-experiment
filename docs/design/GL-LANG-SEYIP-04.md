# GL-LANG-SEYIP-04 — Native-speaker Seyip lessons

Date: 2026-12-24. Branch `development/glon-languages-seyip-01` (parent `b1f47b93`).
Status: **deployed to the private Seyip preview** (build `20261224-seyip-04`); not
public. No runtime, player, HOST or server change. Every Seyip word, character
and pronunciation is still pending the native speaker's review.

## 1. Recordings
- Source: the native speaker's approved takes, read from a verified backup made
  before import (`glon-artefacts/seyip-recordings-backup-20261223T212601Z`, 62 files,
  13 MB; the live data was not touched).
- Imported with the existing `import_seyip_recordings.py`: **28 approved recordings**
  into the private `glon-artefacts/seyip-native-import-20261223T213833Z` (4 MB),
  with provenance, item ids and SHA-256. One saved-but-unapproved take (椅) was left
  out, as the rules require. No open corrections. Originals and normalised takes stay in
  the recorder's store; nothing was changed or re-encoded.
- Not in public Git (written consent and licence are still outstanding). The
  preview inlines them as `data:` URLs behind the preview login, as before.
- Native recordings take priority: the build puts each one on every card with the
  same characters and drops the DLI clip there. The 18 historical DLI clips stay in
  the audio manifest and on the evaluation page, which now says they are kept for
  comparison; the teacher review page also plays them side by side.

## 2. Lessons
Lesson boundaries changed so that the lessons with audio are complete:

| Lesson | Cards | Audio (first import) |
|---|---:|---|
| 1 Greetings and classroom exchange | 60 | native on 48 cards; DLI clip on 5 (再見, 呢); none without audio |
| 2 What is this? | 45 | native for all 7 new words, the 2 review words and 6 listening cards; 13 sentence cards wait for their recordings |
| 3 More classroom things (recordings pending) | 29 | the old Lesson 2 material without recordings: 椅 紙 枱 畫報 聽早 見 and their sentences |
| 4 School and classroom (recordings pending) | 55 | the old Lesson 3, unchanged |

Pattern (accepted vocabulary-first method): aim → each new word introduced and
recalled → `build` cards (the learner orders the words of each sentence) →
listening (audio first, text revealed after) → grammar point → spoken recall,
including substitution sentences made only from words already introduced →
role-play. Lesson 1 gained three listening cards. Lesson 2 now uses only words that
have recordings (書 筆 簿 with 該乃 嚀乃 乃乃 乜野), reviews 係 and 係唔係 with
the Lesson 1 recordings, and listens to single words and a Lesson 1 sentence.
Its role-play closes with 再見 (recorded, DLI) in place of 聽早見 (not yet recorded,
and its words are now in Lesson 3).

One sentence is new: **乃乃係書？ "Which one is the book?"**, a substitution on the
DLI pattern 乃乃係紙？. It is flagged in the lexicon and added to the recording queue.
No other Seyip text was invented; no Seyip speech was synthesised.

## 3. Narration
- Every card of Lessons 1–2 has concise English narration; Lessons 3–4 keep
  section-level narration only (nothing can be heard there yet).
- New word: "Listen to the new word." → **the card's own Seyip recording** → "It
  means … Say it aloud." The Seyip part is a `yue:` segment in the player's existing
  narration plan; the build gives it the recording the card uses (native, else DLI).
  Without a recording the player drops it.
- Recall, build and sentence recall: a generic instruction that never says or plays
  the answer. Listen: instruction, the recording, "reveal the text"; never the meaning.
- 48 English segments, offline Kokoro (af_heart, 0.95×), as before. Kokoro said
  "Taishanese" as "tationese": `make_seyip_narration.py` now synthesises the spoken
  respelling "Tai-shahn-eez" (written text unchanged; recorded as `spoken` in the
  manifest). Whisper small.en: 46/48 exact; the other two differ only in Whisper's
  spelling ("Taishanis", "lesson one").
- Learner controls: the player's existing settings, unchanged. *English narration*
  on/off persists between lessons (`glon-narrate-instruction`), as in the Cantonese
  player. The Seyip segments have their own switch; the card's Play button always
  plays the recording; card audio stops narration and narration stops card audio.

## 4. Tests (all pass)
- `test_seyip_lessons.py` (new). Static, on the build: every card's audio resolves;
  native wherever a native recording exists, never DLI there; each native recording on
  matching characters only; all 28 imported recordings used (78 cards); build tiles join
  to the sentence, are lexicon words and were introduced earlier; every recalled
  sentence was built or is made of introduced words; English narration has no Chinese;
  Seyip narration only on introduce and listen cards, equal to the card, with the
  card's recording; listen narration never says the meaning; 18 DLI clips kept.
  Browser: introduce plays English → native → English with no overlap; recall plays
  no Seyip before reveal and the native answer after; listen hides the text while its
  narration plays the recording; English off persists into Lesson 2 after a reload,
  with the Seyip segment and Play button still playing the native recording; back on
  persists. `SEYIP_LESSONS_OK` on the loopback build and on the live preview (as quin).
- `test_seyip_preview.py`: all 189 cards, desktop and phone (loopback), and desktop
  live as quin: `SEYIP_PREVIEW_OK`.
- `test_seyip_auth.py` live as quin: `SEYIP_AUTH_OK` (no unexpected 401).
- Generated files current: `make_seyip_lessons.py --check`, `make_recording_queue.py
  --check`, committed narration sidecars.

## 5. Deployment (private preview only)
- `/var/tmp/glon-fsi-vocab-01-preview/taishanese-01` replaced by the tested build
  (verified byte-identical); the previous build `20261223-seyip-02` is kept, verified,
  at `/var/tmp/glon-seyip-preview-backup/taishanese-01-seyip-02` (+ `.SHA256SUMS`).
  Cache version bumped to `20261224-seyip-04` so the preview's service worker
  fetches the new lessons.
- Recorder queue: regenerated (75 items; every id unchanged; one added, 乃乃係書？;
  no recorded item's text changed) and ordered by lesson, so the recordings the
  lessons need come first. **Not yet installed**: installing it restarts the
  recorder, and the speaker was recording during this work (47 approved by 22:03 UTC).
  It will be installed when the recorder has been idle.

## 6. Since the import
While this work ran, the speaker approved 19 more items (all five Lesson 2 DLI
sentences, most of Lesson 3, and four Lesson 4 words) and re-recorded 乜野. A second
import with the same tested procedure (backup → import → build → test → swap) will
give Lesson 2 its sentence audio and make Lesson 3 usable.

## 7. Still to record (27, in queue order)
Essential first: **再見, 呢** (Lesson 1 still uses DLI clips for them) and **乃乃係書？**
(new). Then 椅 (take saved, awaiting approval), 聽早見。, and the rest of Lesson 4
(先生 學生 黑板 屋 窗 門 有 冇 有冇 呀 and its 12 sentences).

## 8. Linguistic questions for the speaker
1. 乃乃係書？: is this natural?
2. 該乃 / 嚀乃 / 乃乃: characters (the DLI text adds a mouth radical).
3. 乜野 (what?): is *mot-yé* the form and tone the speaker uses? (The lessons use their second take.)
4. 簿 / 枱 versus the DLI's 部 / 抬.
5. Lesson 4 answers: 冇 (as the DLI romanisation *mò*) versus the printed 有.
6. 咧嗎 and 呢: are the English explanations ("ends a friendly question"; "and you?") right?
7. The speaker's variety and town; written consent and licence for the recordings.
