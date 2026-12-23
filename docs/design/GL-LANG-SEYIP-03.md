# GL-LANG-SEYIP-03 — Private preview and native-speaker recording workflow

Status: deployed to the password-protected development preview on 2026-12-23,
ready for native-speaker participation once Graham arranges access. Branch
`development/glon-languages-seyip-01`, continuing from GL-LANG-SEYIP-02
(`9c7cd6b2`). Not pushed. No runtime, player, HOST or S1 change. The Cantonese
and Mandarin deployments and the Cantonese teacher recorder are unchanged.

## 1. Private three-lesson preview

| | |
|---|---|
| URL | `https://preview.canto.tungjung.nz/experimental/vocabulary-01/taishanese-01/student/` |
| Build | `20261223-seyip-02` (the GL-LANG-SEYIP-02 course, built with the private DLI clips) |
| Lessons | 1 Greetings (56 cards), 2 What is this? (52), 3 School and classroom (55) |
| Access | unchanged: the existing `canto` and `teacher` preview logins |
| Previous build | `20261220-taishanese-dli-08` (Lesson 1 only), moved unchanged out of the web root to `/var/tmp/glon-seyip-preview-backup/taishanese-01-dli-08/`, with `taishanese-01-dli-08.SHA256SUMS` (863 files) |

The build kept the simplified instructions, the one-line lesson aims and the
English narration: five points per lesson, offline Kokoro, inline MP3. The old
silent DLI walkthrough video and the developer scripts in the old directory were
not linked from any page. They are in the private archive and in the backup.

A card whose recording is missing says so in its meaning line ("book. Audio
unavailable"). Its Play button is absent, but the card, the counter and the
navigation all work: every card of every lesson was opened on the live preview.

## 2. Seyip recorder

| | |
|---|---|
| URL | `https://preview.canto.tungjung.nz/experimental/vocabulary-01/seyip-recorder/` |
| Service | user unit `glon-seyip-recorder.service` (enabled), `127.0.0.1:9485` |
| Code | `~/glon-seyip-recorder/app/` (from `seyip/recorder/`) |
| Data | `~/glon-seyip-recorder/data/`, outside every web root |
| Access | the existing `teacher` preview login; `canto` gets 401 |

It is separate from the Cantonese recorder and reuses it where that is possible.
It loads the Cantonese `normalise_recording_wav` unchanged, from a byte-identical
copy of `vocabulary/pronunciation-review/server.py` (SHA-256 `b4d3adde…`, the same
as the running Cantonese service). The browser capture follows the Cantonese
page: Web Audio PCM capture, with a MediaRecorder fallback. The Caddy
header-injection pattern is the same: Caddy strips any client
`X-Glon-Recording-Auth` header and injects its own, and the service answers 403
without it.

Differences from the Cantonese recorder, for Seyip:

- Its own queue (`queue.json`) and storage. Nothing touches the Cantonese
  lexicon, manifest or recordings.
- Words **and** sentences.
- No Jyutping validation. The romanisation is shown as "Romanisation (1962 DLI
  course, proposed)", with a note that it is not Jyutping.
- Characters, romanisation and English are shown. Items with an old DLI clip
  say so ("please record it too, so the whole course is in your voice").
- A "Please check" box shows the item's review questions.
- Record, Listen, Record again, Save, then Listen to the saved take and
  Approve. Re-recording an approved item adds a take that waits for approval;
  earlier takes are kept. Approval names the take number, so a stale approval is
  refused.
- Suggest a correction: characters, romanisation, English and a comment.
  Answers to the five general questions are stored alongside.
- Progress bar and counts, an all-items list with filters, and "next item still
  to record".
- Each take is kept as uploaded (`originals/`, device rate) and normalised
  (`takes/`, 24 kHz mono PCM16, −16 dBFS RMS, −1 dBFS peak). The service never
  overwrites or deletes a take.
- Speaker instructions: `seyip/recorder/INSTRUCTIONS-FOR-QUIN.md`.

Changes to the preview's loopback Caddy (`127.0.0.1:9481`, owned by `graham`):
two new handles, `/seyip-recorder/api/*` and `/seyip-recorder*`, before its
catch-all. It was backed up first to `Caddyfile.bak-20261223-seyip03`, then
validated and reloaded with SIGUSR1: the process (PID 3214692) was not
restarted. The root Caddy is unchanged.

Access matrix after the change (live domain):

| Path | no login | `canto` | `teacher` |
|---|---|---|---|
| `seyip-recorder/`, `seyip-recorder/api/state` | 401 | 401 | 200 |
| `taishanese-01/student/` | 401 | 200 | 200 |
| `evaluation/`, `pronunciation-review/`, `student/` | 401 | — | 200 |
| `pronunciation-review/record.html`, its recording API | 401 | 401 | 200 |
| `seyip-recorder/api/state` with a forged recorder header | 401 | | |
| service on 9485 directly, without the header | 403 | | |

## 3. Recording queue

`tools/make_recording_queue.py` turns the 75-item list into **74 queue items**:
43 words and short expressions, and 31 sentences.

- **Deduplicated:** 好好 (list 4, word) and 好好。 (list 24, sentence) have the
  same characters and the same pronunciation, *ho ho*, and both used the same
  DLI clip. They are one item that keeps both contexts and both lexicon entries.
  Nothing else is identical.
- **Contexts preserved:** items with the same characters but a different
  pronunciation or intonation stay separate, for example 好 (citation form) and
  好好, or 你好嗎？ and 好咧嗎？.
- **Old recordings to replace:** 19 list entries, now 18 items, have a DLI clip.
  They are all in the queue.
- **Lexicon:** every one of the 77 lexicon entries is linked to a queue item.
- **Flagged for the speaker** (26 items), taken from the list's own review notes:

| Flag | Items |
|---|---|
| characters provisional | 該乃 嚀乃 乃乃 簿 (DLI 部) 枱 (DLI 抬) |
| 冇 written where the DLI prints 有 | 冇，嚀一間班房冇先生。 冇，嚀一間屋冇窗。 |
| tone unconfirmed; is this the word | 乜野 |
| two pronunciations | 你 (nī / nei), 見 (kièn / kìng) |
| adapted wording | 該乃係畫報。 (the DLI has the plural) |
| no clean citation-form recording | 好 嗎 我 唔 係唔係 |
| old course marks `*` (meaning unconfirmed; possibly a changed tone) | 簿 枱 畫報 班房 and 10 sentences with them |

No pronunciation was invented, and no Seyip audio was synthesised.

## 4. Recording import procedure

Nothing reaches the lessons automatically. The steps are in
`seyip/recorder/README.md`:

1. `tools/import_seyip_recordings.py --data … --out NEW_DIR --operator NAME`
   copies only **approved** takes into a new private asset directory.
   - It writes a manifest with full provenance: item, list numbers, lexicon
     ids, contexts, the DLI clip replaced, take, recorder, approver, importer,
     times, and the SHA-256 of the take and of the original.
   - Items with an open suggested correction are **held back** unless named in
     `--accept-open-corrections`.
   - Corrections are never applied. They are written to `corrections-open.md`
     for a person to decide.
2. `tools/build_seyip_preview.py --recordings NEW_DIR` builds a new preview.
   In the built copy only, every card whose target text matches points at the
   native recording, its "Audio unavailable" note is dropped, the lexicon audio
   is set, and the changed lessons' narration sidecars are regenerated. Git is
   not changed.
3. Walk the build (`test_seyip_preview.py`), then swap it into the preview as in
   §1.

The historical DLI clips stay in the private archive. The native originals stay
in the recorder's `originals/`. Until the speaker's licence is confirmed, the
import output belongs in `~/glon-artefacts/`, not in public Git.

## 5. Acceptance tests

Every test recording was a generated test tone, recorded under the speaker name
`TEST-DISPOSABLE`. All ran sequentially, one browser at a time.

| Test | Where | Result |
|---|---|---|
| `test_seyip_recorder.py api`: header required, save, invalid uploads refused, approve, re-record after approval, stale approval refused, WAV download, both takes kept, 24 kHz mono, corrections (empty refused, changed fields only), answers, `purge-test` removes only test data | local | `SEYIP_RECORDER_API_OK` (20 checks) |
| `test_seyip_preview.py --private-audio`: 163 cards, counters, no errors, narration on 15 cards, DLI clip plays | live domain | `SEYIP_PREVIEW_OK` |
| `test_seyip_preview.py --mobile`: the same at 390×844, no sideways scrolling | live domain | `SEYIP_PREVIEW_OK` |
| `test_seyip_recorder.py browser`, run with a fake microphone. Steps: open the queue (74), check the label is not Jyutping, open 書 from the list, record, replay, record again, save take 1, record and save take 2, play the saved take, approve take 2, suggest a correction, answer question 1, check progress, use next-to-record. At phone width: no sideways scroll, buttons at least 44 px | local, then live domain | `SEYIP_RECORDER_UI_OK` (19 checks) both times |
| Import without accepting the open test correction | live data | 0 imported, `w-ts-book` held back |
| Import with `--accept-open-corrections w-ts-book`, build with `--recordings` | live data | 1 recording on 2 cards |
| `test_seyip_recorder.py card`: Lesson 2 card 11 (introduce 書) and card 12 (recall), the native recording plays, no "Audio unavailable" | build from live data | `SEYIP_RECORDING_CARD_OK` |
| The same for a sentence item, 該乃係書。, on the build card 31, listen card 38 and recall card 48; then a 163-card walk of that build | local | `SEYIP_RECORDING_CARD_OK`, `SEYIP_PREVIEW_OK` |

Afterwards, `purge-test` removed the 4 test take files and 2 test corrections
from the live store, which is back to 74 to record, 0 corrections. The test
import directories, test builds and test tones were removed on the VPS and
locally.

## 6. Unresolved linguistic questions (for the speaker)

1. Which Seyip variety and town does the speaker use (Taicheng, Doumen, Sun Wui…)?
2. 該乃 / 嚀乃 / 乃乃: the DLI writes them with a mouth radical. Which characters?
3. Lesson 3 answers: the DLI prints 有 where its romanisation says *mò*. Is 冇 right?
4. 簿 / 枱, printed 部 / 抬 in the DLI: which characters?
5. 乜野 *mot-yé*: is this the word, and what is its tone?

Also open: what the DLI `*` marks; 你 *nī/nei* and 見 *kièn/kìng*; the adapted
sentence 該乃係畫報。; citation forms of 好, 嗎, 我, 唔 and 係唔係.

## 7. Technical limitations

- **Access.** The recorder accepts only the existing teacher login, which also
  opens the Cantonese teacher recorder. A Seyip-only login needs the root Caddy,
  which only the operator can change (no sudo for the agent). The steps and
  handles are prepared, not applied, in
  `seyip/recorder/root-caddy-dedicated-login.caddy`.
- **Devices.** Tested in headless Chromium with a fake microphone. A real phone
  or laptop microphone, and Safari on iPhone, are untested. The first session
  with the speaker should include one test item.
- Recordings are capped at 30 s. Capture uses ScriptProcessorNode (deprecated
  but supported), with MediaRecorder as the fallback, as in the Cantonese recorder.
- **Backup.** The recordings exist only in `~/glon-seyip-recorder/data/` on the
  VPS; there is no automatic backup. Copy that directory off the VPS after each
  recording session.
- **Restart after reboot.** The recorder unit restarts itself. The preview's
  loopback Caddy (9481) was already a bare process from 2026-12-14, so after a
  VPS reboot the whole vocabulary preview needs restarting by hand. This
  predates this milestone.
- The seyip `README.md` says Qinn Wing and the brief says Quin Wing. The
  instructions use "Quin".

## 8. Blockers before the speaker starts

1. Graham sends the URLs and a login: today, the teacher login. A dedicated
   login needs the root Caddy step in §7.
2. Written consent and licence for the native recordings (where they may be
   used and published). Until then, import output stays private.

## Files

New:
- `seyip/recorder/`: `index.html`, `seyip_recorder.py`, `queue.json`,
  `README.md`, `INSTRUCTIONS-FOR-QUIN.md`, `root-caddy-dedicated-login.caddy`
- `seyip/tools/`: `make_recording_queue.py`, `import_seyip_recordings.py`,
  `test_seyip_recorder.py`
- this report

Changed:
- `tools/build_seyip_preview.py`: `--recordings`
- `tools/test_seyip_preview.py`: `--mobile`, login from the environment
- `seyip/README.md`

## 9. Addendum: dedicated `quin` login (2026-12-23)

- A random 20-character alphanumeric password (about 119 bits) and its bcrypt
  hash were generated on the VPS into `~/glon-languages/private/.preview-quin-password`
  and `.preview-quin-hash` (mode 0600). Neither was printed, logged or committed.
- **Loopback preview Caddy (done):**
  - `quin` was added to both `/seyip-recorder` handles;
  - a new `/taishanese-01*` handle accepts `canto`, `teacher` and `quin`;
  - backed up to `Caddyfile.bak-20261223-seyip-quin`, validated, reloaded with
    SIGUSR1 (same PID).
- Access checked against the loopback Caddy:

| Path | none | canto | teacher | quin |
|---|---|---|---|---|
| `taishanese-01/student/`, its bundles | 401 | 200 | 200 | 200 |
| `seyip-recorder/`, `seyip-recorder/api/state` | 401 | 401 | 200 | 200 |
| `evaluation/`, `pronunciation-review/`, its decision API, `lexicon.json`, `student/` | 401 | 200 | 200 | 401 |
| `pronunciation-review/record.html`, recording API | 401 | 401 | 200 | 401 |

- The Seyip pages request nothing outside `taishanese-01/` and `seyip-recorder/`:
  44 requests were recorded across the student page, a card in each lesson, the
  tutorial, the evaluation page and the recorder.
- **Root edge (operator, sudo):** `recorder/root_caddy_seyip_login.py` writes a
  candidate root Caddyfile with a marked block of two handles. It copies the
  existing `canto`/`teacher` hashes and refuses to run twice. The commands,
  including backup, validation, SIGUSR1 reload and rollback, are in
  `recorder/root-caddy-dedicated-login.caddy`. The helper was tested on a mock
  root Caddyfile built from the committed vocabulary snippet: `Valid
  configuration`, and the adapted route order puts both Seyip routes before
  `/experimental/vocabulary-01/*`.

### Root edge applied and verified (2026-12-23)

The operator applied the root step: validated, installed, SIGUSR1. MainPID
1181096 was kept, NRestarts=0, active. External results on
`https://preview.canto.tungjung.nz` (status codes only; passwords were read
from the mode-0600 files and not printed):

| Path under `/experimental/vocabulary-01` | none | canto | teacher | quin |
|---|---|---|---|---|
| `taishanese-01/` student, tutorial, evaluation, bundles, audio manifest | 401 | 200 | 200 | 200 |
| `seyip-recorder/`, `seyip-recorder/api/state` | 401 | 401 | 200 | 200 |
| `pronunciation-review/record.html`, `api/recording/state` (Cantonese recorder) | 401 | 401 | 200 | **401** |
| `pronunciation-review/`, `api/state`, `evaluation/`, FSI 25 `student/`, `lexicon.json`, `audio/manifest.json` | 401 | 200 | 200 | **401** |
| shared preview `/student/` (operator-held login) | 401 | 401 | 401 | 401 |

Further checks:
- quin with a forged `X-Glon-Recording-Auth` header on the Cantonese recording API: 401.
- quin POST to the Cantonese recording save and to the pronunciation decision API: 401.
- A wrong password for quin: 401.

Production `learn.tungjung.nz` `/`, `/student/` and `/version.js` return 200
with TLS verified, and `canto.tungjung.nz` still redirects to `/student/`. The
other services are active: `glon-languages`, `glon-authoring`, the Seyip
recorder, accounts staging and the FSI preview.

Browser checks as quin on the live domain:
- `SEYIP_PREVIEW_OK`: all 163 cards, narration on 15, DLI clip plays.
- `SEYIP_RECORDER_UI_OK`: 19 checks.

The test takes and corrections were then purged: the store is back to 74 to
record, 0 corrections, 0 answers.

### Second login prompt: cause and fix (2026-12-23)

**Cause.** The root edge strips `/experimental/vocabulary-01` before proxying to
the loopback Caddy. That Caddy's file server redirects a directory address
without a trailing slash (`…/taishanese-01`, `…/taishanese-01/student`,
`…/taishanese-01/evaluation`, `…/seyip-recorder`) with `Location:
/taishanese-01/…`, which has lost the prefix. The browser then lands on the
shared preview at the site root. Every route on the host uses the same realm
(`Basic realm="restricted"`). The shared preview refuses quin, so the browser
asks for the password again.

A capture of a fresh profile with only quin's login showed this redirect as the
only 401 (217 responses, 58 of them from the service worker). Nothing else left
`taishanese-01/` or `seyip-recorder/`. The service worker is scoped to
`taishanese-01/`, and the pages use inline favicons.

**Fix.** In the loopback Caddy, inside the `/seyip-recorder*` and `/taishanese-01*`
handles only, add `header >Location "^/" "/experimental/vocabulary-01/"`. This
keeps directory redirects under the prefix. Access rules are unchanged.
Backed up to `Caddyfile.bak-20261223-seyip-location`, validated, SIGUSR1.
The other vocabulary-01 routes have the same redirect behaviour for
canto/teacher; that predates this milestone and is not changed here.

**Test.** `tools/test_seyip_auth.py`:
- uses a fresh profile that answers challenges only, never sending the login
  pre-emptively;
- covers the recorder and the three lessons (navigator, settings, audio), the
  tutorial, the About page, every directory with and without its slash, and
  reloads under the service worker;
- fails on any 401, error or request outside the Seyip paths.

**Credential rotation.** While diagnosing, a curl `%{redirect_url}` displayed
quin's password inside the redirect URL, in the session output only (not Git,
OpenViking or files). The password was rotated: the old password and hash were
renamed `*.retired-20261223`, and a new 20-character password and hash were
generated. The loopback Caddy was updated (3 occurrences): the old password is
refused (401) and the new one accepted. The root edge needs the same hash swap
(operator, sudo).

### Final external verification after the rotation (2026-12-23)

The operator swapped the quin hash in the root Caddyfile. MainPID 1181096 was
kept, NRestarts=0. Externally the new password is accepted (200) and the
retired one refused (401). Then, run sequentially as quin on
`https://preview.canto.tungjung.nz`:

- **Access matrix:** identical to the earlier table. quin gets 401 on the
  Cantonese recorder page, its API, POST save and the decision API, including
  with a forged header. canto and teacher are unchanged.
- **Production and services:** production is 200 with TLS verified; all
  services active.
- **`SEYIP_AUTH_OK`:** fresh profile, challenge-only login, 261 responses (67
  by the service worker), no 401. Every no-slash directory address lands on its
  page under the prefix.
- **`SEYIP_PREVIEW_OK`:** 163 cards.
- **`SEYIP_RECORDER_UI_OK`.**

The test takes were purged: 74 to record, 0 corrections, 0 answers.
