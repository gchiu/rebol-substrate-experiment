# GL-LANGUAGES-AUDIO-PREFERENCES-01

Date: 2026-12-10
Build: `20261210-audio-prefs-01`
Scope: curriculum preview on port 9466 only
Status: **implemented, tested and deployed**

## Inspection before changing anything

The existing player already had three audio settings in `preview.html`:

| Control | Meaning | Default |
|---|---|---|
| `Narrate cards` | all teaching-narration segments, English and target | on |
| `Auto-play audio` | target audio on cards that have no narration (foundation lessons) | off |
| `Mute audio` | suppresses all playback | off |

There was **no** control that separated instruction-language narration from
target-language narration, and no control for automatic answer playback. The
answer played automatically on reveal through `playRecallAnswerOnce`, regardless
of the narration setting. The answer audio is deliberately independent of
`Auto-play audio`, so that the recall reveal always demonstrated the answer.

## Implementation

Three independent, language-independent preferences replace the single
`Narrate cards` control:

| Control | Storage key | Default | Controls |
|---|---|---|---|
| English narration | `glon-narrate-instruction` | on | narration segments whose language is not the lesson target language |
| Target-language narration | `glon-narrate-target` | on | narration segments in `lessonMeta.targetLanguage` |
| Target-language answers | `glon-auto-answer` | on | automatic answer audio on recall reveal |

The logic classifies segments by `segment.lang` versus
`lessonMeta.targetLanguage`. Nothing checks for “Cantonese” or “English” by
name, so the same preferences work for another target language.

Behaviour:

- Automatic narration uses the union of the two narration preferences.
- Manual **Replay all** still includes target-language audio when automatic
  target narration is off, but honours an explicit request to suppress
  instruction-language narration.
- **Replay target language only** and the individual phrase buttons always work.
- The answer Play button always works; only the automatic reveal is suppressed.
- Turning a preference off while the unwanted segment is playing pauses it
  immediately. Turning English narration back on restarts the current card's
  narration.
- Turning target-language answers off pauses an answer that is currently
  playing automatically; a manual answer is left alone.
- Written text is never hidden by these settings. The English text toggle is a
  separate display preference and is unchanged.

The legacy `glon-narration=false` value is migrated once to both narration
preferences off; otherwise all three default on, preserving existing behaviour.

`Auto-play audio without narration` remains as the fallback for foundation
lessons that have no narration plan. It is still off by default, so existing
behaviour is unchanged.

The settings sheet uses the existing checkbox rows, so desktop and mobile use
the same accessible label/checkbox pairs. No audio resources were added or
duplicated.

## Tests

The same script was run against an isolated HTTP copy and against the deployed
preview:

| Check | Result |
|---|---|
| Defaults | all three on |
| Start of replay on a grammar note | English segment first |
| English off while English is playing | active narration paused immediately; `glon-narrate-instruction=false` stored |
| Replay all with English off | starts the target-language segment, not English |
| Target narration off | no automatic target playback; Replay target language and phrase button still play |
| Answer autoplay off | no answer playback on reveal; Play answer still plays |
| Reload | all three states persist |
| Mobile 390×780 | all three checkbox labels visible and clickable in the settings sheet |
| Console | no application errors |
| Validator after deploy | 0 errors, 41 pre-existing warnings, 70 lessons, 1,629 cards |

Tested on isolated `http://127.0.0.1:9470` first, then on
`https://160.30.240.168:9466`.

## Deployment

- Active build: `20261210-audio-prefs-01`, 70 lessons.
- Previous build `20261210-fsi30-complete-02` remains the rollback release.
- Only static preview assets changed. Accounts staging 9456, SRS persistence,
  the scheduler, production and the canonical runtime were not touched.
- The content, lexicon, audio manifest, character data and font are unchanged
  from the FSI 30 release.

## Files

```text
integrations/glon-languages-card-lessons/patches/gl-audio-prefs-host.patch
integrations/glon-languages-card-lessons/patches/gl-audio-prefs-preview.patch
docs/design/GL-LANGUAGES-AUDIO-PREFERENCES-01.md
```
