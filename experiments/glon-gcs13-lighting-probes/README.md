# GCS-13 — Startup-generated environmental lighting

Experimental worktree from accepted GCS-12 commit `475612a`. GCS-12 and its
accepted rendering corrections are preserved; no GCS-12 file is modified.

Run from the packaged Windows directory:

    run-gcs13-bay.bat        generated indirect lighting enabled (default full)
    run-gcs13-direct.bat     generated lighting disabled for comparison

`GCS13_PROBE_MODE=full|only|off` (also `1|2|0`) selects combined, probe-only
or accepted direct lighting. `--probe-mode=...` is accepted by the host.

## Design

The Glon scene file `scenes/cargo-gcs13.gcs` controls the technique:

    probes enabled=1 room=5 nx=16 ny=12 nz=6 rays=4 bounces=4 intensity=0.25

The host builds one bounded field in the selected room after the architecture,
objects and materials are constructed. It ray-traces room boundaries and
object-local AABBs, stores compact RGB indirect radiance plus a visibility/AO
byte, and samples the field with trilinear interpolation for every lit vertex.
There is no custom shader and no per-frame probe regeneration. The existing
per-vertex lighting remains the renderer; generated lighting is an additional
CPU-side resource.

## Result

The experiment is implemented and measured, but **does not meet the central
acceptance criterion**: combined direct + generated indirect lighting is
visually very close to accepted GCS-12, with only small pixel-level differences.
The probe-only view proves the field is present and spatially varied, but is
too dark as a replacement. The recommendation is to retain the accepted GCS-12
lighting and leave this as an experimental branch. Details, measurements,
limitations and comparison images are in `GCS13-LIGHTING-EXPERIMENT.md`.
