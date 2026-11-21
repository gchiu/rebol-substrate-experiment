# GVA-2 movement, soundtrack and credits correction

Branch: `gva-scuttlers-cocoons`, from `2fd8c5e`.
No frozen-S1 or memory-map change. No push, merge, tag or deployment.

## 1. Player movement after the adult dies

### Reproduction and diagnosis

The old single-alien victory condition is **not** being triggered by adult
death. A normal four-hit adult kill leaves:

- adult health 0 / state 4 / result 0;
- both scuttlers alive at health 50;
- both cocoons unresolved;
- the dead adult's collision test returning false;
- movement through the dead adult's former position available.

The Glon result does not gate `update_camera_input`, and the native host does
not disable WASD from the result flag. Mouse-look continuing while WASD failed
was consistent with a collision rejection, not an input/result terminal state.

**Verified cause:** the player collision path rejected a candidate move whenever
the destination lay inside a live actor/cocoon radius. If the player was already
overlapping a live collider (remaining scuttlers can close on the player during
the adult fight; fixed cocoon volumes have the same shape), every small WASD
destination remained inside that radius, so both axes were rejected while mouse
look still worked. Dead actors were already skipped; the dead adult was not the
blocker.

### Correction

`gva_circle_blocks` now allows movement when the player is already overlapping
that collider, so the player can escape an overlap. Solid collision on approach
is unchanged. Dead actors remain non-solid. F3 now reports player position,
result, movement mask/permission, active/alive actor counts, unresolved cocoon
state and music state.

### Victory rule

Dormant/alerted/hatching cocoons are **unresolved threats** and block victory.
A cocoon is resolved when it is destroyed (state 4) or when its hatched linked
actor is dead. Victory therefore requires all hostile actors plus both cocoon
threats resolved. This makes the cocoon lifecycle explicit rather than letting
the player win while a dormant egg remains.

### Regression coverage

Linux/Windows tests cover adult-first kill then movement, scuttler-first kill
then movement, cocoon destruction then movement, continuing combat after the
adult death, overlapping-live-collider escape, dead-corps position, dormant
cocoons blocking victory, all-hostile/cocoon victory and restart.

## 2. Original AVP soundtrack identity

Recovered from AVP source and evidence, not substituted:

- Original filename:
  `873687__tommasomotteran__alien-spaceship-interior-ambience-04-sci-fi-engine-hum-electronics.wav`
- Title: "Alien Spaceship Interior Ambience 04 Sci-Fi Engine Hum & Electronics"
- Creator: Tommaso Motteran
- Source: https://freesound.org/people/TommasoMotteran/sounds/873687/
- Licence: Creative Commons Attribution 4.0 (CC BY 4.0),
  https://creativecommons.org/licenses/by/4.0/
- Original source WAV (24-bit stereo, 44.1 kHz, 34.000068 s, 8,997,154 bytes):
  SHA-256 `1280420e42c743f7dd243860a40f91b7324e264b2a3e503bd1893d85d0fd3a1e`
- AVP runtime file `ambient_loop.wav` (16-bit mono, 1,499,403 frames,
  2,998,920 bytes):
  SHA-256 `679a60117ab498983a70afecabc1e38c5081c0678ee4a58cb05dd7496e9aa811`

The recovered AVP implementation played it in `audio_load_layers` via
`audio_load_loop("Freesound 873687 spaceship interior", "ambient_loop.wav",
3.0f, 44100)`. It started at `ambient_volume_pct = 60`; the mixer applied
`(volume/100)^2`, so the effective ambient gain was about `3.0 * 0.36 = 1.08`.
The runtime loop used a 1.0 s crossfade.

### Hash comparison and restoration

The current GVA-2 file had been normalized during the first attempted fix and
did **not** match AVP (`86521516...`). It has been restored byte-for-byte to the
AVP runtime file (`679a6011...`). No unrelated soundtrack was substituted.

### Why it was inaudible

The raylib path was operating: packaged diagnostics reported audio device ready,
music file loaded, `music-on=1`, `playing=1`, and playback position advancing.
The defect was gain: GVA used `SetMusicVolume(..., 0.30f)` with a source whose
RMS is about -30 dBFS. That is roughly 11 dB quieter than AVP's effective ~1.08
gain and effectively below normal listening level. AVP's `M` mute/volume path
and gain 3.0 were lost in the raylib port.

Correction: restored the exact AVP file; `SetMusicVolume` now uses **1.80**,
which keeps peak headroom (source peak 9751 of 32767) and brings the ambience
above the previous inaudible level. `UpdateMusicStream` runs every interactive
frame. `M` toggles music, `N` sets the 1.80 reference volume, and
`--gva-music-test` plays the source at 1.80 through a short raylib window loop.
The stream is looped, paused/resumed by Glon `music-on`, never duplicated on
restart, and unloaded on exit. Existing weapon, impact, alien, door and wall
sound effects are unchanged.

## 3. Credits

The original AVP credits are restored verbatim in `gva_credits[]`:

    CONCEPT AND DIRECTION GRAHAM CHIU
    EXECUTION LANGUAGE GLON
    AI-ASSISTED DEVELOPMENT DEEPSEEK / OPENCODE
    ADDITIONAL ENGINEERING CHATGPT
    GRAPHICS SUPPLIED ART / PYTHON PILLOW
    AUDIO FREESOUND CONTRIBUTORS
    TOMMASO MOTTERAN / KENT / MASTERSOUND
    HERETIC4522 / F.M.AUDIO / RICKPLAYER / SDL2

The display adds only verified asset attribution: the soundtrack identity,
Freesound URL and CC BY 4.0 licence; QUOD by David St-Louis (Daivuk), CC0 1.0;
the supplied scuttler/cocoon source art; raylib and OpenKTG licence pointers.
No missing creator or website was invented.

`C` toggles the credits overlay during play and from the victory/death screens.
The overlay is drawn with raylib primitives and adds no GUI framework.

## Limits

Physical Windows listening and final movement feel remain owner acceptance.
The soundtrack is the exact AVP runtime file, not a substitute; the source
recording and all sound-effect credits remain in `LICENSING-PROVENANCE.md`.
