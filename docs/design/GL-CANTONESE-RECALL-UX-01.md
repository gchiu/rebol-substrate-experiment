# GL-CANTONESE-RECALL-UX-01 — recall reveal playback

Date: 2026-12-08
Scope: application and web only. No lesson content, runtime, canonical Glon
runtime, frozen S1, production or accounts-staging changes.

Preview build: **`20261208-recall-ux-01`**
Preview: **https://160.30.240.168:9466/student/** (`canto` / `test`)
Patch: **`patches/gl-recall-ux-01.patch`**

---

## 1. Corrected behaviour

A recall reveal now:

1. Announces the answer.
2. Starts the complete resolved Cantonese answer exactly once.
3. Does this independently of the general **Auto-play audio** setting.
4. Does not start before reveal.
5. Leaves a prominent **↺ Replay** control in the answer row.
6. Shows a meaningful status if the recording cannot play.
7. Stops when the card changes; unrelated renders do not replay it.

The audio resource remains resolved from the existing lexicon and audio
manifest. No lesson card was rewritten and no redundant audio reference was
added.

## 2. Presentation fixes

- Duplicate English is suppressed when the recall prompt and the revealed
  translation are identical. Both fields remain in the lesson source.
- The replay control is now a labelled pill, **↺ Replay**, not an unlabelled
  circular arrow.
- A **Mute audio** setting was added. It is persisted as
  `glon-audio-muted`; while muted, recall autoplay and manual playback are
  suppressed and the status explains how to re-enable sound. The replay
  control remains visible.
- If an answer has no playable resource, the row still exposes a **Try again**
  control and a visible “Audio unavailable for this answer” message.
- General slide autoplay is limited to one playback per card, so settings or
  layout renders cannot repeat it.

## 3. Implementation

`web/host.js`:

- one-shot `pendingRecallReveal` set only by a user reveal;
- `playRecallAnswerOnce()` restarts the resolved answer deterministically;
- `hideDuplicateEnglish()` hides the second rendering without deleting source
  data;
- `ensureReplayControl()` adds the labelled replay control to playable rows;
- `audioMuted` is read from local storage and checked before playback;
- playback failures set `audioState = "idle"` and report
  “Audio failed to play — use Replay to try again”;
- navigation clears the pending reveal and resets audio through the existing
  `route()` path.

`web/preview.html`:

- adds the **Mute audio** preference.

`web/style.css`:

- labelled pill styling for `.replay-audio`;
- `.duplicate-english-hidden`;
- `.audio-error`.

## 4. Browser verification

Verified with actual `HTMLMediaElement.play()` instrumentation, `currentTime`,
`ended`, `duration`, `readyState` and status text. Passing `play()` invocation
alone was not treated as success.

Tested cards:

```text
Beginner       fsi-02-day-06, slide 3, “What's your surname?”
               answer 你姓咩呀？, fsi-02-01-p1.wav, 1.944667 s

Intermediate   fsi-original-25-day-01, slide 14
               answer 雖然我好忙，但係我每日都練習廣東話。, fsi25-s01.wav, 4.805958 s
```

Results:

```text
Before reveal                         0 play calls
Autoplay disabled, after reveal       1 play call, completed to duration
Autoplay enabled, after reveal        1 play call, no double playback
Beginner desktop                      currentTime 0.43 → 1.944667, ended=true
Beginner mobile (iPhone 13)           currentTime 0.46 → 1.944667, ended=true
Intermediate desktop                  currentTime 0.46 → 4.805958, ended=true
Intermediate mobile                   currentTime 0.46 → 4.805958, ended=true
Replay                                second play call, restarts at 0
Duplicate English                     hidden after reveal
Unrelated settings render             play calls unchanged (1 → 1)
Next card while replaying             currentAudio.paused = true
Mute preference                       reveal 0 calls; status explains mute
Unmute + Replay                       plays normally
Blocked audio request                 play rejected; replay visible;
                                      status “Audio failed to play — use
                                      Replay to try again”
```

The same reveal/replay/completion test passed through Caddy on
`https://127.0.0.1:9466` with the service worker enabled and build
`20261208-recall-ux-01`.

## 5. Patch order and installation

Apply after the SRS6 application patches:

```sh
patch -p1 < integrations/glon-languages-card-lessons/patches/gl-recall-ux-01.patch
```

It applies to:

```text
web/host.js
web/preview.html
web/style.css
```

The educational preview was updated in place and the build string was bumped
to invalidate the service-worker cache. Accounts staging on `9456` and
production were not touched.

## 6. Next coordinated release

This correction changes shared lesson-player behaviour. It should be included
in the next coordinated application release after SRS6 acceptance, with the
SRS6 persistence/browser suite re-run. It was not installed on `9456` during
this work.
