# GVA-2 clicking-sound correction

Branch `gva-scuttlers-cocoons`, from `ca2c420`. No audio asset was added,
removed or replaced. No frozen-S1 change.

## Audio inventory

| Event | Asset | Trigger |
|---|---|---|
| rifle | `rifle_shot.wav` | ammunition decreased |
| impact | `cargo_impact.wav` | `gva_shot.damage > 0` |
| thud | `wall_thud.wav` | player health decreased |
| shriek | `alien_shriek.wav` | adult attack event, adult state transition, victory transition |
| door open/close | `door_open.wav` / `door_close.wav` | door target changed |
| music | `ambient_loop.wav` | streamed ambient loop; M toggles |

Scuttler movement, lunge, attack, damage response, death and cocoon activity have
no dedicated sound triggers. A scuttler hit uses the shared impact sound, with
the actor ID/target state reported by the trace. Scuttlers do **not** reuse the
adult shriek: that trigger is bound to adult state/attack-event/victory.

## Trace and reproduction

`GVA_AUDIO_TRACE=1` logs event, asset, actor ID, actor state, timestamp and
reason. `--gva-click-test` exercises normal firing at the adult, idle frames,
then a scuttler hit. Evidence:

- `evidence/tests/gva-click-before-fix.txt`
- `evidence/tests/gva-click-after-fix.txt`
- `evidence/tests/gva-windows-click-test.txt`

Before the fix, after the fourth adult hit the trace repeatedly showed:

    GVA_AUDIO ... event=impact asset=cargo_impact.wav actor=0 state=4 why=damage this frame
    CLICK idle=0 shot_damage=25
    GVA_AUDIO ... event=impact ... actor=0 state=4 ...
    CLICK idle=1 shot_damage=25
    ...

The impact event fired on every idle frame after a hit, even with the adult dead
and scuttlers alive. After the fix, idle frames produce no impact event; a
scuttler hit produces one impact with `actor=1 state=1`.

## Root cause

`gva_shot.damage` was assigned only when `fire` was true:

    if (fire) gva_shot.damage = hit ? ... : 0;

The audio path then read `gva_shot.damage > 0` every frame. A hit left the value
at 25, so `cargo_impact.wav` was retriggered every frame, restarting/truncating
the same one-shot and producing the repetitive click. The clicking was not the
music, scuttler movement, scuttler lunge or cocoon activity. It could stop when a
later shot overwrote `gva_shot.damage` (including a miss), not intrinsically
because all scuttlers died; the physical timing was coincidental.

## Smallest correction

`gva_shot.damage` is now assigned every frame:

    gva_shot.damage = fire ? (hit ? actual_damage : 0) : 0;

Damage, hitmarker, feedback and all sound assets are otherwise unchanged. The
ambient music was checked independently with M muted; the click trace identified
`cargo_impact.wav`, not the music stream.

## Verification

Linux and packaged Windows `--gva-test`, `--gva-multi-test`, `--gva-e2e`,
`--gva-music-test` and `--gva-click-test` pass. Frozen S1 and existing gameplay
remain unchanged. The before/after traces show one impact per actual hit and none
on idle frames.
